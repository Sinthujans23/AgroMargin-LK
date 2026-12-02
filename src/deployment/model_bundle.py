"""Four-file model-only bundle. No historical CSV, rows, features or predictions."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import sys
import zipfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.deployment.artifacts import CORE, load_manifest, inventory, compatibility, safe_path
from src.deployment.bootstrap import download_archive
from src.mlops.common import sha256, timestamp, write_json

MODEL_PATHS = set(CORE) - {'data/processed/vegetables_2017_2026.csv'}
MAX_MODEL_BUNDLE_BYTES = 4 * 1024 * 1024


def verify_model_payloads(payloads, root=ROOT):
    entries = {e['path']: e for e in load_manifest(root)['files'] if e['path'] in MODEL_PATHS}
    if set(payloads) != MODEL_PATHS:
        raise ValueError('Model bundle must contain exactly the three release models and calibration.json')
    for name, content in payloads.items():
        expected = entries[name]
        if len(content) != expected['size_bytes'] or hashlib.sha256(content).hexdigest() != expected['sha256']:
            raise ValueError('Trusted model checksum/size failed: ' + name)
    return payloads


def read_model_archive(content, root=ROOT, expected_sha256=None):
    if len(content) > MAX_MODEL_BUNDLE_BYTES or (expected_sha256 is not None and
            hashlib.sha256(content).hexdigest() != expected_sha256):
        raise ValueError('Model-only archive size/checksum failed')
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            if len(names) != 4 or set(names) != MODEL_PATHS:
                raise ValueError('Model-only ZIP must contain exactly the four model/calibration paths; no dataset')
            if sum(i.file_size for i in archive.infolist()) > MAX_MODEL_BUNDLE_BYTES:
                raise ValueError('Expanded model archive exceeds its size limit')
            payloads = {name: archive.read(name) for name in names}
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ValueError('Model-only ZIP is corrupt, encrypted or unsupported; upload the original trusted bundle') from error
    return verify_model_payloads(payloads, root)


def installed_model_payloads(root=ROOT):
    failures = [r['path'] for r in inventory(root, core_only=True)
                if r['path'] in MODEL_PATHS and r['status'] != 'verified']
    if failures:
        raise ValueError('Trusted model files are unavailable. Upload the checksum-approved model-only ZIP.')
    return verify_model_payloads({p: (Path(root)/p).read_bytes() for p in MODEL_PATHS}, root)


def require_model_compatibility(root=ROOT):
    if any(row['status'] != 'verified' for row in compatibility(root)):
        raise ValueError('Production dependency versions do not match the trusted model environment')


def provision_models(settings, root=ROOT):
    try:
        installed_model_payloads(root)
        return False
    except ValueError:
        pass
    if settings.get('model_artifact_use_confirmed') is not True:
        raise ValueError('Model artifact hosting/use rights are not confirmed. '
                         'Use the trusted model-only ZIP upload for an authorized session demonstration.')
    url, digest = settings.get('model_bundle_url', ''), settings.get('model_bundle_sha256', '')
    if not isinstance(url, str) or not isinstance(digest, str):
        raise ValueError('Model bundle URL and checksum must be strings')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('An approved HTTPS model_bundle_url and model_bundle_sha256 are required')
    payloads = read_model_archive(download_archive(url, settings.get('model_bundle_token')), root, digest)
    for relative, content in payloads.items():
        path = safe_path(root, relative); path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix+'.tmp'); temporary.write_bytes(content); temporary.replace(path)
    return True


def prepare(output, root=ROOT):
    output = Path(output)
    if output.exists():
        raise ValueError('Choose a fresh model-only archive filename')
    payloads = installed_model_payloads(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative in sorted(payloads):
            # Stable timestamps make repeated bundles byte reproducible.
            info = zipfile.ZipInfo(relative, date_time=(2026, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payloads[relative])
    report = dict(prepared_at=timestamp(), filename=output.name, size_bytes=output.stat().st_size,
                  sha256=sha256(output), uncompressed_bytes=sum(map(len, payloads.values())),
                  files=sorted(payloads), contains_historical_dataset=False,
                  publication_rights='Not independently cleared. No historical CSV is included, but model parameters and calibration are data-derived. No upload performed.')
    write_json(output.with_suffix('.json'), report)
    return report


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(prepare(parser.parse_args().output), indent=2))
