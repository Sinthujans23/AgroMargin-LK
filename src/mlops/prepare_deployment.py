"""Create an authorized local delivery archive, without publishing anything.

Usage: python src/mlops/prepare_deployment.py --output artifacts/deployment_bundle.zip
Full archive includes manifest inputs for reproducible verification/integration.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, write_json, timestamp
from src.mlops.create_model_manifest import verify_manifest
from src.mlops.deployment_readiness import main as readiness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error('Output already exists; choose a new archive filename')
    manifest = json.loads((ROOT/'artifacts/model_manifest.json').read_text())
    if any(r['status'] != 'verified' for r in verify_manifest(manifest)):
        raise ValueError('Release must verify before packaging')
    report = readiness()
    if report['missing_artifacts']:
        raise ValueError(f'Missing deployment inputs: {report["missing_artifacts"]}')
    files = {p['path'] for p in report['files']} | {a['path'] for a in manifest['artifacts']}
    # Full regression suite also exercises original baseline model bundles.
    files.update(str(p.relative_to(ROOT)).replace('\\', '/') for p in (ROOT/'models').glob('*.pkl'))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for relative in sorted(files):
            archive.write(ROOT/relative, relative)
    write_json(output.with_suffix('.json'), dict(created_at=timestamp(), archive=output.name,
               size_bytes=output.stat().st_size, sha256=sha256(output), files=sorted(files),
               distribution='Local only. Dataset redistribution permission remains unverified.'))
    print(f'Local archive: {output.name}; {output.stat().st_size:,} bytes; SHA-256 {sha256(output)}')


if __name__ == '__main__':
    main()
