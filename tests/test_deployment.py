"""Independent deployment checks plus explicit trusted-artifact smoke tests."""
import ast
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tomllib
import zipfile

import pytest

from src.deployment.artifacts import CORE, RESOURCES, MANIFEST, safe_path, inventory, require_artifacts, production_pins
from src.deployment.bootstrap import install_archive, provision_if_needed

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def deployment_tree(tmp_path):
    files = []
    for relative in set(CORE) | set(RESOURCES):
        content = b'fixture-content'
        path = tmp_path/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        files.append(dict(path=relative, role='fixture', required=True, size_bytes=len(content),
                          sha256=hashlib.sha256(content).hexdigest()))
    manifest = tmp_path/MANIFEST
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({'schema_version': 1, 'files': files}))
    return tmp_path


def test_required_artifact_inventory(deployment_tree):
    assert all(r['status'] == 'verified' for r in require_artifacts(deployment_tree, check_versions=False))


def test_required_artifact_missing(deployment_tree):
    (deployment_tree/next(iter(CORE))).unlink()
    with pytest.raises(ValueError, match='missing'):
        require_artifacts(deployment_tree, check_versions=False)


def test_checksum_failure_before_loading(deployment_tree):
    (deployment_tree/next(iter(CORE))).write_bytes(b'changed-content')
    with pytest.raises(ValueError, match='mismatch'):
        require_artifacts(deployment_tree, core_only=True, check_versions=False)


@pytest.mark.parametrize('path', ['../escape', '/etc/passwd', 'C:/secret', 'models\\bad.pkl'])
def test_delivery_path_security(tmp_path, path):
    with pytest.raises(ValueError):
        safe_path(tmp_path, path)


def test_permission_gate_does_not_download(deployment_tree, monkeypatch):
    (deployment_tree/next(iter(CORE))).unlink()
    monkeypatch.setattr('urllib.request.urlopen', lambda *a, **k: pytest.fail('Unapproved network access'))
    with pytest.raises(ValueError, match='permission'):
        provision_if_needed({}, deployment_tree)


def test_invalid_archive_digest(deployment_tree):
    with pytest.raises(ValueError, match='checksum'):
        install_archive(b'invalid', 'a'*64, deployment_tree)


def test_archive_rejects_unexpected_files(deployment_tree):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('../outside', b'x')
    content = stream.getvalue()
    with pytest.raises(ValueError, match='unexpected'):
        install_archive(content, hashlib.sha256(content).hexdigest(), deployment_tree)


def test_archive_roundtrip(deployment_tree):
    stream = io.BytesIO()
    manifest = json.loads((deployment_tree/MANIFEST).read_text())
    with zipfile.ZipFile(stream, 'w') as archive:
        for entry in manifest['files']:
            archive.write(deployment_tree/entry['path'], entry['path'])
    for entry in manifest['files']:
        (deployment_tree/entry['path']).unlink()
    content = stream.getvalue()
    install_archive(content, hashlib.sha256(content).hexdigest(), deployment_tree)
    assert all(r['status'] == 'verified' for r in inventory(deployment_tree))


def fixture_archive(root):
    stream = io.BytesIO()
    manifest = json.loads((root/MANIFEST).read_text())
    with zipfile.ZipFile(stream, 'w') as archive:
        for entry in manifest['files']:
            archive.write(root/entry['path'], entry['path'])
    return stream.getvalue()


@pytest.mark.parametrize('flag', [False, 'true', 1, None])
def test_permission_is_an_explicit_boolean(deployment_tree, monkeypatch, flag):
    (deployment_tree/next(iter(CORE))).unlink()
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', lambda *a: pytest.fail('Unapproved network access'))
    with pytest.raises(ValueError, match='permission'):
        provision_if_needed({'public_data_permission_confirmed': flag}, deployment_tree)


def test_approved_delivery_and_cache(deployment_tree, monkeypatch):
    content = fixture_archive(deployment_tree)
    (deployment_tree/next(iter(CORE))).unlink()
    def download(url, token):
        assert url == 'https://example.invalid/artifacts.zip'
        assert token == 'unit-test-token'
        return content
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', download)
    settings = dict(public_data_permission_confirmed=True, artifact_url='https://example.invalid/artifacts.zip',
                    artifact_sha256=hashlib.sha256(content).hexdigest(), artifact_token='unit-test-token')
    assert provision_if_needed(settings, deployment_tree) is True
    assert all(r['status'] == 'verified' for r in inventory(deployment_tree))
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', lambda *a: pytest.fail('Unnecessary download'))
    assert provision_if_needed({}, deployment_tree) is False


def test_invalid_digest_prevents_network(deployment_tree, monkeypatch):
    (deployment_tree/next(iter(CORE))).unlink()
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', lambda *a: pytest.fail('Invalid settings downloaded'))
    with pytest.raises(ValueError, match='SHA-256'):
        provision_if_needed(dict(public_data_permission_confirmed=True, artifact_url='https://example.invalid/a.zip',
                                 artifact_sha256='g'*64), deployment_tree)


def test_corrupt_required_file_can_be_repaired(deployment_tree, monkeypatch):
    content = fixture_archive(deployment_tree)
    (deployment_tree/next(iter(CORE))).write_bytes(b'tampered')
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', lambda *a: content)
    assert provision_if_needed(dict(public_data_permission_confirmed=True, artifact_url='https://example.invalid/a.zip',
                                   artifact_sha256=hashlib.sha256(content).hexdigest()), deployment_tree)
    assert all(r['status'] == 'verified' for r in inventory(deployment_tree))


def test_download_checksum_failure_installs_nothing(deployment_tree, monkeypatch):
    target = deployment_tree/next(iter(CORE))
    target.unlink()
    monkeypatch.setattr('src.deployment.bootstrap.download_archive', lambda *a: b'untrusted-download')
    with pytest.raises(ValueError, match='no files were installed'):
        provision_if_needed(dict(public_data_permission_confirmed=True, artifact_url='https://example.invalid/a.zip',
                                 artifact_sha256='a'*64), deployment_tree)
    assert not target.exists()


def test_redirect_drops_token_only_across_origins():
    from urllib.request import Request
    from src.deployment.bootstrap import HTTPSArtifactRedirect
    request = Request('https://host.invalid/private.zip', headers={'Authorization': 'Bearer unit-test-token'})
    handler = HTTPSArtifactRedirect()
    other = handler.redirect_request(request, None, 302, 'Found', {}, 'https://cdn.invalid/download.zip')
    same = handler.redirect_request(request, None, 302, 'Found', {}, 'https://host.invalid/another.zip')
    assert other.get_header('Authorization') is None
    assert same.get_header('Authorization') == 'Bearer unit-test-token'
    with pytest.raises(ValueError, match='HTTPS'):
        handler.redirect_request(request, None, 302, 'Found', {}, 'http://cdn.invalid/download.zip')


@pytest.mark.parametrize('status', [401, 403, 404])
def test_private_host_errors_hide_urls_and_tokens(monkeypatch, status):
    from urllib.error import HTTPError
    from src.deployment.bootstrap import download_archive
    class Opener:
        def open(self, request, timeout):
            raise HTTPError('https://host.invalid/a?secret=private-value', status, 'private-value', {}, None)
    monkeypatch.setattr('urllib.request.build_opener', lambda *a: Opener())
    with pytest.raises(ValueError) as error:
        download_archive('https://host.invalid/a?secret=private-value', 'private-token')
    assert 'private-value' not in str(error.value)
    assert 'private-token' not in str(error.value)
    assert 'https://' not in str(error.value)


def test_authenticated_download_uses_header(monkeypatch):
    from src.deployment.bootstrap import download_archive
    class Response(io.BytesIO):
        url = 'https://host.invalid/f.zip'
    class Opener:
        def open(self, request, timeout):
            assert request.get_header('Authorization') == 'Bearer unit-test-token'
            assert timeout == 60
            return Response(b'fixture-zip-bytes')
    monkeypatch.setattr('urllib.request.build_opener', lambda *a: Opener())
    assert download_archive('https://host.invalid/f.zip', 'unit-test-token') == b'fixture-zip-bytes'


def test_streamlit_config_and_entrypoint():
    config = tomllib.loads((ROOT/'.streamlit/config.toml').read_text())
    assert config['server']['headless'] is True
    assert config['server']['enableXsrfProtection'] is True
    assert config['theme']['primaryColor'] == '#25476D'
    assert (ROOT/'dashboard/app.py').is_file()
    assert not (ROOT/'dashboard/requirements.txt').exists(), 'Root production requirements must be authoritative'


def test_production_dependencies():
    pins = production_pins()
    assert pins['scikit-learn'] == '1.9.1'
    assert pins['interpret-core'] == '0.7.8'
    assert pins['ngboost'] == '0.6.1'
    assert pins['shap'] == '0.54.1'
    assert not {'mlflow', 'pytest', 'pywin32', 'interpret'} & set(pins)


def test_production_import_audit():
    allowed = set(sys.stdlib_module_names) | {'numpy', 'pandas', 'scipy', 'joblib', 'streamlit', 'plotly',
                  'shap', 'src', 'config', 'forecast_service', 'future_features', 'ebm_explainer',
                  'shap_explainer', 'inference'}
    for relative in ['dashboard/app.py', 'src/models/forecast_service.py', 'src/features/future_features.py',
                     'src/models/inference.py', 'src/explainability/ebm_explainer.py',
                     'src/explainability/shap_explainer.py']:
        tree = ast.parse((ROOT/relative).read_text(encoding='utf-8-sig'))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(n.name.split('.')[0] for n in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split('.')[0])
        assert imported <= allowed, (relative, imported-allowed)


@pytest.mark.integration
def test_actual_production_artifacts_and_imports():
    subprocess.run([sys.executable, 'src/deployment/validate.py', '--smoke'], cwd=ROOT, check=True)


@pytest.mark.integration
def test_optional_monitoring_missing_and_corrupt():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=120).run()
    assert not app.exception and not app.error
    # Patch only optional reads; leave required artifacts and their checksums intact.
    app.run()  # functions are freshly defined by Streamlit on every rerun
    code = """
from pathlib import Path
from unittest.mock import patch
import pandas as pd
original = pd.read_csv
def optional_missing(path, *args, **kwargs):
    if str(path).replace('\\\\', '/').endswith('results/monitoring/data_drift_report.csv'):
        raise ValueError('simulated malformed optional CSV')
    return original(path, *args, **kwargs)
with patch('pandas.read_csv', optional_missing):
    exec(compile(Path('dashboard/app.py').read_text(encoding='utf-8-sig'), 'dashboard/app.py', 'exec'), {'__file__': str(Path('dashboard/app.py').resolve())})
"""
    app = AppTest.from_string(code, default_timeout=120).run()
    app.sidebar.radio[0].set_value('Data & MLOps').run()
    assert not app.exception and not app.error
    assert any('absent or invalid' in element.value for element in app.info)


@pytest.mark.integration
def test_required_failure_has_clear_startup_message():
    from streamlit.testing.v1 import AppTest
    code = """
from pathlib import Path
from unittest.mock import patch
with patch('src.deployment.artifacts.require_artifacts', side_effect=ValueError('Missing required model (missing)')):
    exec(compile(Path('dashboard/app.py').read_text(encoding='utf-8-sig'), 'dashboard/app.py', 'exec'), {'__file__': str(Path('dashboard/app.py').resolve())})
"""
    # Clear global resource cache so a previous valid service cannot hide this failure.
    import streamlit as st
    st.cache_resource.clear()
    app = AppTest.from_string(code, default_timeout=120).run()
    assert not app.exception
    assert any('required release artifacts' in error.value for error in app.error)
    st.cache_resource.clear()
