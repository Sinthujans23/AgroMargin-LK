"""Create the small dashboard-only delivery archive, without publishing anything.

Usage: python src/mlops/prepare_deployment.py --output artifacts/deployment_bundle.zip
Training models, feature splits, local databases and individual predictions are excluded.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, write_json, timestamp
from src.deployment.artifacts import load_manifest, require_artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error('Output already exists; choose a new archive filename')
    require_artifacts(ROOT)
    manifest = load_manifest(ROOT)
    files = {e['path'] for e in manifest['files'] if (ROOT/e['path']).is_file()}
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
