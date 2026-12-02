"""Content-addressed release manifest. Only load locally trusted pickle artifacts."""
import argparse
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, timestamp, write_json

REQUIRED = {
    'models/ebm_optimized.pkl': 'explainable_point_forecast',
    'models/ngboost_optimized.pkl': 'primary_point_forecast',
    'models/ngboost_probabilistic.pkl': 'predictive_distribution',
    'models/calibration.json': 'interval_calibration',
    'data/processed/vegetables_2017_2026.csv': 'processed_dataset',
}
CONFIGS = ['results/models/ebm_best_config.json', 'results/models/ngboost_best_config.json',
           'results/models/ngboost_probabilistic_config.json', 'results/models/calibration_config.json']


def validate_manifest(manifest):
    for field in ['release_version', 'created_at', 'git_commit', 'python', 'dependencies', 'dataset', 'artifacts']:
        if field not in manifest:
            raise ValueError(f'Missing manifest field: {field}')
    paths = set()
    for artifact in manifest['artifacts']:
        path = Path(artifact['path'])
        if path.is_absolute() or '..' in path.parts or artifact['path'] in paths:
            raise ValueError('Invalid or duplicate artifact path')
        paths.add(artifact['path'])
        checksum = artifact['sha256']
        if len(checksum) != 64 or any(c not in '0123456789abcdef' for c in checksum) or artifact['size_bytes'] < 0:
            raise ValueError('Invalid checksum or size')
    if not set(REQUIRED).issubset(paths):
        raise ValueError('Required release artifacts missing from manifest')
    return True


def verify_manifest(manifest, root=ROOT):
    validate_manifest(manifest)
    root = Path(root).resolve()
    results = []
    for entry in manifest['artifacts']:
        path = (root / entry['path']).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Artifact escapes repository')
        status = 'missing' if not path.is_file() else 'verified' if (
            path.stat().st_size == entry['size_bytes'] and sha256(path) == entry['sha256']) else 'mismatch'
        results.append({'path': entry['path'], 'status': status})
    return results


def build_manifest(version='1.0.0', root=ROOT):
    import pandas as pd
    root = Path(root)
    data = pd.read_csv(root / 'data/processed/vegetables_2017_2026.csv')
    files = dict(REQUIRED)
    files.update({p: 'training_configuration' for p in CONFIGS})
    files.update({f'data/features/splits/{s}.csv': 'chronological_split' for s in ['train', 'validation', 'test']})
    files['data/features/vegetable_ml_features.csv'] = 'engineered_features'
    entries = [dict(path=p, name=Path(p).stem, role=role, size_bytes=(root/p).stat().st_size,
                    sha256=sha256(root/p)) for p, role in files.items()]
    source_revision = root/'source_revision.json'
    commit = (json.loads(source_revision.read_text())['source_commit'] if source_revision.exists() else
              subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip())
    manifest = dict(release_version=version, created_at=timestamp(), git_commit=commit,
                    git_dirty=bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True).strip()),
                    python=platform.python_version(), platform=platform.platform(),
                    dependencies={d.metadata['Name']: d.version for d in importlib.metadata.distributions() if d.metadata['Name']},
                    dataset=dict(version='sha256:' + sha256(root/'data/processed/vegetables_2017_2026.csv'),
                                 provenance=data.source_agency.dropna().unique().tolist(),
                                 source_urls=data.source_url.dropna().unique().tolist(),
                                 date_range=[data.reporting_period.min(), data.reporting_period.max()],
                                 record_count=len(data), vegetable_count=int(data.product_code.nunique()),
                                 redistribution_permission='Unverified; no license or explicit permission located'),
                    training_configuration_references=CONFIGS,
                    split_policy='train <=2024; validation 2025; test 2026; rolling one-period evaluation using observed prior prices',
                    artifacts=entries)
    validate_manifest(manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='1.0.0')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'artifacts/model_manifest.json'
    if args.verify:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    else:
        manifest = build_manifest(args.version)
        write_json(path, manifest)
    status = verify_manifest(manifest)
    print(json.dumps(status, indent=2))
    if any(row['status'] != 'verified' for row in status):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
