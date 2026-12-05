"""Stage verified v1.0.0 release assets locally; never upload or regenerate a release."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.deployment.artifacts import inventory, require_artifacts
from src.deployment.dataset import DATASET_PATH, validate_history_bytes
from src.deployment.diagnose import diagnose
from src.deployment.model_bundle import read_model_archive
from src.mlops.create_model_manifest import verify_manifest
from src.mlops.common import sha256, timestamp, write_json


def copy_identical(source, destination):
    """Publication data must retain the exact frozen bytes, including line endings."""
    destination = Path(destination)
    if destination.exists() and sha256(destination) != sha256(source):
        raise ValueError('Existing publication file differs; refusing to overwrite: ' + str(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        shutil.copyfile(source, destination)
    return sha256(destination)


def prepare(root=ROOT):
    root = Path(root).resolve()
    config = json.loads((root/'release/v1.0.0.json').read_text(encoding='utf-8'))
    require_artifacts(root)
    if any(r['status'] == 'mismatch' for r in inventory(root)):
        raise ValueError('An optional deployment artifact differs from its frozen hash')
    model_manifest = json.loads((root/'artifacts/model_manifest.json').read_text(encoding='utf-8'))
    research = verify_manifest(model_manifest, root)
    if any(row['status'] != 'verified' for row in research):
        raise ValueError('Original research release verification failed')
    source = root/DATASET_PATH
    frame = validate_history_bytes(source.read_bytes(), root)
    archive = root/config['production_bundle']
    diagnosis = diagnose(archive, root)
    if (diagnosis['archive']['sha256'] != config['production_bundle_sha256'] or
            archive.stat().st_size != config['production_bundle_size_bytes'] or
            sha256(source) != config['dataset_sha256']):
        raise ValueError('v1.0.0 config differs from the verified archive/dataset; review the release, do not rebaseline silently')
    fallback = root/'artifacts/model_only_bundle.zip'
    fallback_sidecar = json.loads(fallback.with_suffix('.json').read_text(encoding='utf-8'))
    fallback_members = read_model_archive(fallback.read_bytes(), root, fallback_sidecar['sha256'])
    if fallback.stat().st_size != fallback_sidecar['size_bytes']:
        raise ValueError('Optional upload-fallback model bundle size differs from its sidecar')
    publication = root/'data/publication/vegetable_retail_prices_2017_2026.csv'
    copy_identical(source, publication)
    dataset = dict(rows=len(frame), columns=list(frame.columns),
                   missing_prices=int(frame.retail_price_lkr.isna().sum()),
                   vegetable_count=int(frame.product_code.nunique()),
                   reporting_periods=int(frame.period_index.nunique()),
                   categories=frame.groupby('category').product_code.nunique().to_dict(),
                   date_range=[frame.reporting_period.min(), frame.reporting_period.max()],
                   sha256=sha256(publication), source_sha256=sha256(source),
                   size_bytes=publication.stat().st_size,
                   publication_status='LOCAL ONLY; applicable redistribution/public app-use rights not established')
    write_json(publication.with_suffix('.json'), dict(prepared_at=timestamp(), **dataset))
    staging = root/'artifacts/release-v1.0.0'
    staging.mkdir(parents=True, exist_ok=True)
    # Only generated staging copies can change. Original bytes/manifests/results
    # are never rewritten; the existing verified production ZIP is reused.
    sources = {archive.name: archive, publication.name: publication,
               'DATASET_CARD.md': root/'DATASET_CARD.md',
               'deployment_manifest.json': root/'artifacts/deployment_manifest.json'}
    for name, path in sources.items():
        shutil.copyfile(path, staging/name)
    assets = [dict(name=name, size_bytes=(staging/name).stat().st_size, sha256=sha256(staging/name))
              for name in sorted(sources)]
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    manifest = dict(tag_name=config['tag_name'], prepared_at=timestamp(), source_commit=commit,
                    working_tree_dirty=bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True).strip()),
                    production_archive_rebuilt=False, dataset=dataset, assets=assets,
                    original_research_artifacts_verified=len(research),
                    deployment_members_verified=diagnosis['archive']['members'],
                    publication_status=config['publication_status'],
                    rights_evidence=config['rights_evidence'], published=False)
    write_json(staging/'release_manifest.json', manifest)
    names = sorted([*sources, 'release_manifest.json'])
    (staging/'SHA256SUMS.txt').write_text(''.join(f'{sha256(staging/name)}  {name}\n' for name in names), encoding='utf-8', newline='\n')
    # Exact local GitHub API request: deliberately a draft. It is not sent, and
    # draft status does not authorize uploading uncleared binary assets.
    write_json(staging/'release_request.json', dict(tag_name=config['tag_name'], target_commitish=commit,
               name=config['name'], body=(root/config['notes_file']).read_text(encoding='utf-8'),
               draft=True, prerelease=False))
    if set(config['assets']) != set(names) | {'SHA256SUMS.txt'}:
        raise ValueError('Staged release asset set differs from versioned configuration')
    report = dict(status='prepared_not_published', checked_at=timestamp(), source_commit=commit,
                  staging_directory=str(staging), dataset=dataset, archive=diagnosis['archive'],
                  archive_rebuilt=False, original_research_artifacts_verified=len(research),
                  upload_fallback_bundle=dict(size_bytes=fallback.stat().st_size, sha256=sha256(fallback),
                                              verified_members=len(fallback_members), published=False),
                  publication_rights_established=False, public_instance_verified=False,
                  expected_bundle_url_not_published=config['expected_bundle_url_after_publication'])
    write_json(root/'reports/publication_readiness.json', report)
    return report


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(prepare(), indent=2))
