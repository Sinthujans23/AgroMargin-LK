"""Optional approved artifact delivery. Never fetch without an explicit permission gate."""
import hashlib
import io
import os
import re
from pathlib import Path
import urllib.request
import urllib.error
from urllib.parse import urlsplit
import zipfile

from src.deployment.artifacts import ROOT, inventory, load_manifest, safe_path, require_artifacts

MAX_ARCHIVE_BYTES = 20 * 1024 * 1024


def require_release_permission(settings):
    """Check public-release authority on every app rerun, including warm caches."""
    if settings.get('public_data_permission_confirmed') is not True:
        raise ValueError('Public release dataset/model delivery and app-display permission is not confirmed. '
                         'Keep release mode disabled until applicable rights are established; '
                         'authorized session upload remains available.')


class HTTPSArtifactRedirect(urllib.request.HTTPRedirectHandler):
    """Preserve HTTPS and never forward a private-host token to another origin."""
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        destination = urlsplit(newurl)
        if destination.scheme != 'https' or destination.username or destination.password:
            raise ValueError('Artifact redirects must use HTTPS without embedded credentials')
        redirected = super().redirect_request(request, fp, code, msg, headers, newurl)
        if redirected is not None and (destination.hostname, destination.port or 443) != (
                urlsplit(request.full_url).hostname, urlsplit(request.full_url).port or 443):
            redirected.remove_header('Authorization')
        return redirected


def download_archive(url, token=None):
    headers = {'User-Agent': 'AgroMargin-LK-ArtifactDelivery/1', 'Accept': 'application/octet-stream'}
    if token:
        if not isinstance(token, str) or any(c in token for c in '\r\n'):
            raise ValueError('Artifact access token is invalid; check platform secrets')
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(HTTPSArtifactRedirect())
    try:
        with opener.open(request, timeout=60) as response:
            if urlsplit(response.url).scheme != 'https':
                raise ValueError('Artifact response must use HTTPS')
            return response.read(MAX_ARCHIVE_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code in {401, 403}:
            message = 'Artifact host denied access (HTTP 401/403). Check artifact_token and repository access.'
        elif error.code == 404:
            message = 'Artifact download returned HTTP 404. Upload the approved bundle and use its direct file URL.'
        else:
            message = f'Artifact host returned HTTP {error.code}; retry or check the approved host.'
        raise ValueError(message) from None
    except Exception:
        # Host errors may embed signed URLs or credentials; expose no original exception.
        raise ValueError('Artifact download failed. Check HTTPS access and platform secrets.') from None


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
            if archive.getinfo(name).file_size != entry['size_bytes']:
                raise ValueError('Delivery artifact size failed: ' + name)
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
    invalid = [r for r in inventory(root) if r['required'] and r['status'] != 'verified']
    if not invalid:
        return False
    if settings.get('public_data_permission_confirmed') is not True:
        files = ', '.join(r['path'] + ' (' + r['status'] + ')' for r in invalid)
        raise ValueError('Required release files are absent or invalid: ' + files + '. '
                         'Public data permission has not been confirmed; artifact delivery is disabled. '
                         'Do not enable it without applicable permission. See DEPLOYMENT.md.')
    url = settings.get('artifact_url', '')
    checksum = settings.get('artifact_sha256', '')
    if not isinstance(url, str) or not isinstance(checksum, str):
        raise ValueError('Artifact URL and SHA-256 must be TOML strings')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or not re.fullmatch('[a-fA-F0-9]{64}', checksum):
        raise ValueError('Approved HTTPS artifact URL and SHA-256 are required in platform secrets')
    content = download_archive(url, settings.get('artifact_token'))
    if len(content) > MAX_ARCHIVE_BYTES or hashlib.sha256(content).hexdigest() != checksum.lower():
        raise ValueError('Downloaded archive size/checksum failed. Use the SHA-256 of the exact ZIP bytes; no files were installed.')
    install_archive(content, checksum.lower(), root)
    require_artifacts(root, check_versions=False)
    return True
