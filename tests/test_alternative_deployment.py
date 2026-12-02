"""Independent contracts and real-file integration for the alternative runtime."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

import pytest

from src.deployment.artifacts import CORE, RESOURCES, MANIFEST
from src.deployment.dataset import validate_history_bytes, expected_history, cached_official_history, official_history, reconstruct_history
from src.deployment.model_bundle import MODEL_PATHS, read_model_archive, prepare, provision_models

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def contract(tmp_path):
    content = ('product_code,period_index,reporting_period,retail_price_lkr,commodity,category,year,month,week_of_month,unit\r\n'
               'fixture,97248,2026-01-W1,100,Fixture,Fixture,2026,1,1,1kg\r\n').encode()
    entries = []
    for relative in set(CORE) | set(RESOURCES):
        payload = content if relative.endswith('vegetables_2017_2026.csv') else ('trusted-fixture:' + relative).encode()
        path = tmp_path/relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(payload)
        entries.append(dict(path=relative, role='fixture', required=True, size_bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest()))
    path = tmp_path/MANIFEST; path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'schema_version': 1, 'files': entries}))
    return tmp_path, content


def zip_models(root, extra=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        for relative in sorted(MODEL_PATHS):
            archive.write(root/relative, relative)
        if extra is not None:
            archive.writestr(*extra)
    return stream.getvalue()


def test_upload_requires_exact_frozen_csv(contract):
    root, content = contract
    assert len(validate_history_bytes(content, root)) == 1
    with pytest.raises(ValueError, match='frozen snapshot'):
        validate_history_bytes(content.replace(b'100', b'200'), root)


def test_model_bundle_excludes_dataset(contract):
    root, _ = contract
    assert set(read_model_archive(zip_models(root), root)) == MODEL_PATHS
    with pytest.raises(ValueError, match='corrupt'):
        read_model_archive(b'not-a-zip', root)
    with pytest.raises(ValueError, match='no dataset'):
        read_model_archive(zip_models(root, ('data/processed/vegetables_2017_2026.csv', b'rows')), root)


def test_unknown_pickle_rejected_before_loading(contract):
    root, _ = contract
    (root/'models/ebm_optimized.pkl').write_bytes(b'unknown-pickle')
    with pytest.raises(ValueError, match='checksum'):
        read_model_archive(zip_models(root), root)


@pytest.mark.parametrize('flag', [False, None, 'true', 1])
def test_dcs_gate_applies_before_cache_or_network(contract, monkeypatch, flag):
    root, _ = contract
    monkeypatch.setattr('src.deployment.dataset.cached_official_history', lambda *a: pytest.fail('Unapproved source use'))
    with pytest.raises(ValueError, match='permission'):
        official_history({'official_source_use_confirmed': flag}, root)


def test_verified_history_cache_avoids_repeated_requests(contract, monkeypatch):
    root, content = contract
    calls = []
    monkeypatch.setattr('src.deployment.dataset.fetch_pinned_payload', lambda: calls.append('fetch') or b'fixture')
    monkeypatch.setattr('src.deployment.dataset.reconstruct_history', lambda payload, directory: content)
    assert cached_official_history(root) == content
    assert cached_official_history(root) == content
    assert calls == ['fetch']


def test_corrupt_history_cache_is_never_used(contract, monkeypatch):
    root, content = contract
    path = root/'.cache/agromargin/history'/f"{expected_history(root)['sha256']}.csv"
    path.parent.mkdir(parents=True); path.write_bytes(b'tampered')
    monkeypatch.setattr('src.deployment.dataset.fetch_pinned_payload', lambda: pytest.fail('Corrupt cache silently refetched'))
    with pytest.raises(ValueError, match='frozen snapshot'):
        cached_official_history(root)


def test_changed_official_payload_is_rejected_before_parsing(contract):
    with pytest.raises(ValueError, match='before parsing'):
        reconstruct_history(b'changed-source', contract[0])


def test_model_hosting_has_separate_explicit_gate(contract, monkeypatch):
    root, _ = contract
    (root/'models/ebm_optimized.pkl').unlink()
    monkeypatch.setattr('src.deployment.model_bundle.download_archive', lambda *a: pytest.fail('Model host use not approved'))
    with pytest.raises(ValueError, match='rights'):
        provision_models({'public_data_permission_confirmed': True, 'model_artifact_use_confirmed': False}, root)


def test_model_bundle_reproducible_and_four_members(contract):
    root, _ = contract
    one, two = root/'one.zip', root/'two.zip'
    first, second = prepare(one, root), prepare(two, root)
    assert first['sha256'] == second['sha256']
    assert first['contains_historical_dataset'] is False
    assert len(first['files']) == 4


@pytest.mark.integration
def test_real_uploaded_service_has_no_dataset_disk_requirement(tmp_path):
    from src.deployment.demo import create_demo_service
    output = tmp_path/'models.zip'
    prepare(output, ROOT)
    csv = (ROOT/'data/processed/vegetables_2017_2026.csv').read_bytes()
    service = create_demo_service(csv, output.read_bytes())
    assert service.history_source == 'session_upload' and service.models_source == 'session_bundle'
    assert service.history.product_code.nunique() == 24
    from forecast_service import ForecastService
    local = ForecastService()
    code = service.history.product_code.iloc[0]
    assert service.forecast(code)['ngboost_prediction'] == pytest.approx(local.forecast(code)['ngboost_prediction'])


@pytest.mark.integration
def test_upload_session_is_not_a_shared_resource():
    from streamlit.testing.v1 import AppTest
    from src.deployment.demo import create_demo_service
    csv = (ROOT/'data/processed/vegetables_2017_2026.csv').read_bytes()
    first = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180)
    first.secrets['deployment'] = {'dataset_mode': 'upload'}
    first.session_state['_demo_service'] = create_demo_service(csv)
    first.run()
    assert not first.exception and not first.error and first.sidebar.radio
    second = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180)
    second.secrets['deployment'] = {'dataset_mode': 'upload'}
    second.run()
    assert not second.exception and not second.error and not second.sidebar.radio
    assert '_demo_service' not in second.session_state


@pytest.mark.parametrize('flag', [False, None, 'true', 1])
def test_release_permission_is_checked_independently_of_installed_files(flag):
    from src.deployment.bootstrap import require_release_permission
    with pytest.raises(ValueError, match='permission'):
        require_release_permission({'public_data_permission_confirmed': flag})


def test_publication_copy_preserves_exact_bytes(tmp_path):
    from src.deployment.prepare_publication import copy_identical
    source = tmp_path/'source.csv'; source.write_bytes(b'original\r\nbytes\r\n')
    destination = tmp_path/'publication/candidate.csv'
    assert copy_identical(source, destination) == hashlib.sha256(source.read_bytes()).hexdigest()
    assert destination.read_bytes() == source.read_bytes()
    assert copy_identical(source, destination) == hashlib.sha256(source.read_bytes()).hexdigest()


def test_publication_copy_refuses_replacing_different_data(tmp_path):
    from src.deployment.prepare_publication import copy_identical
    source, destination = tmp_path/'source.csv', tmp_path/'candidate.csv'
    source.write_bytes(b'original'); destination.write_bytes(b'different')
    with pytest.raises(ValueError, match='refusing to overwrite'):
        copy_identical(source, destination)
    assert source.read_bytes() == b'original' and destination.read_bytes() == b'different'


def test_v1_release_configuration_does_not_claim_publication():
    config = json.loads((ROOT/'release/v1.0.0.json').read_text())
    assert config['tag_name'] == 'v1.0.0' and config['target_branch'] == 'feature/cloud-deployment'
    assert config['automatic_publication_enabled'] is False
    assert config['expected_bundle_url_after_publication'].endswith('/v1.0.0/production_bundle_cloud.zip')
    assert 'NOT PUBLISHED' in config['publication_status']
    entries = {e['path']: e for e in json.loads((ROOT/'artifacts/deployment_manifest.json').read_text())['files']}
    assert config['dataset_sha256'] == entries['data/processed/vegetables_2017_2026.csv']['sha256']


@pytest.mark.integration
def test_release_permission_revocation_blocks_cached_service():
    from streamlit.testing.v1 import AppTest
    import streamlit as st
    st.cache_resource.clear()
    # Authorized local test fixture only; no public instance/rights assertion.
    app = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180)
    app.secrets['deployment'] = {'dataset_mode': 'release', 'public_data_permission_confirmed': True}
    app.run()
    assert not app.exception and not app.error and app.sidebar.radio
    app.secrets['deployment']['public_data_permission_confirmed'] = False
    app.run()
    assert not app.exception and not app.sidebar.radio
    assert any('permission' in error.value for error in app.error)
    assert len(app.get('file_uploader')) == 2
    st.cache_resource.clear()
