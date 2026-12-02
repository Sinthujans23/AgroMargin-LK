"""Optional approved artifact delivery. Never fetch without an explicit permission gate."""
import hashlib
import io
import os
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit
import zipfile

from src.deployment.artifacts import ROOT, inventory, load_manifest, safe_path

MAX_ARCHIVE_BYTES = 20 * 1024 * 1024


def install_archive(content, expected_sha256, root=ROOT):
    if len(content) > MAX_ARCHIVE_BYTES or hashlib.sha256(content).hexdigest() != expected_sha256:
        raise ValueError('Delivery archive size/checksum verification failed')
    entries = {e['path']: e for e in load_manifest(root)['files']}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or any(n not in entries for n in names):
            raise ValueError('Archive has unexpected or duplicate paths')
        if not {n for n, e in entries.items() if e['required']}.issubset(names):
            raise ValueError('Archive omits mandatory deployment artifacts')
        if sum(i.file_size for i in archive.infolist()) > MAX_ARCHIVE_BYTES:
            raise ValueError('Expanded archive exceeds delivery limit')
        verified = {}
        for name in names:
            path = safe_path(root, name)
            entry = entries[name]
            content = archive.read(name)
            if len(content) != entry['size_bytes'] or hashlib.sha256(content).hexdigest() != entry['sha256']:
                raise ValueError('Delivery artifact checksum failed: ' + name)
            verified[path] = content
        # Verify every member before writing any trusted artifact. Never extractall.
        for path, content in verified.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + '.delivery.tmp')
            temporary.write_bytes(content)
            os.replace(temporary, path)


def provision_if_needed(settings, root=ROOT):
    missing = [r for r in inventory(root) if r['required'] and r['status'] == 'missing']
    if not missing:
        return False
    if settings.get('public_data_permission_confirmed') is not True:
        raise ValueError('Required release files are absent. Public data permission has not been confirmed; '
                         'artifact delivery is disabled. See DEPLOYMENT.md.')
    url = settings.get('artifact_url', '')
    checksum = settings.get('artifact_sha256', '')
    if urlsplit(url).scheme != 'https' or len(checksum) != 64:
        raise ValueError('Approved HTTPS artifact URL and SHA-256 are required in platform secrets')
    request = urllib.request.Request(url, headers={'User-Agent': 'AgroMargin-LK-ArtifactDelivery/1'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if urlsplit(response.url).scheme != 'https':
                raise ValueError('Insecure artifact redirect')
            content = response.read(MAX_ARCHIVE_BYTES + 1)
        install_archive(content, checksum, root)
    except Exception:
        # Signed URLs can contain credentials; never expose network exception URLs.
        raise ValueError('Approved artifact delivery failed. Check the source and checksum in platform secrets.') from None
    return True
