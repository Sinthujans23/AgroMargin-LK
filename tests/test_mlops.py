import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.monitoring.data_drift import psi, classify_psi, compare_features
from src.mlops.create_model_manifest import REQUIRED, validate_manifest, verify_manifest
from src.mlops.common import sha256

ROOT = Path(__file__).resolve().parents[1]


def test_identical_distributions():
    data = np.arange(1000)
    assert psi(data, data) == pytest.approx(0)


def test_significant_shift():
    rng = np.random.default_rng(42)
    assert psi(rng.normal(size=1000), rng.normal(4, 1, 1000)) > .25


@pytest.mark.parametrize('value,expected', [(0, 'stable'), (.099, 'stable'), (.1, 'moderate'), (.249, 'moderate'), (.25, 'significant')])
def test_thresholds(value, expected):
    assert classify_psi(value) == expected


def test_constants():
    assert psi([1]*100, [1]*100) == 0
    assert psi([1]*100, [2]*100) > .25


def test_missing_invalid():
    a = [1, 2, np.nan, np.inf, 'bad']
    assert psi(a, a) == 0
    assert np.isfinite(psi(a, [None]*10))
    assert psi([None]*10, [1]*10) > .25


def test_categorical_missing_and_unseen():
    assert psi(['a', None], ['a', None], categorical=True) == 0
    assert psi(['a']*100, ['new']*100, categorical=True) > .25


def test_empty_input():
    with pytest.raises(ValueError):
        psi([], [1])


def test_monitoring_report_schema():
    a = pd.DataFrame({'lag_1': [1., 2., 3., None], 'product_code': ['a']*4})
    b = pd.DataFrame({'lag_1': [20., np.inf, 30., None], 'product_code': ['b']*4})
    report = compare_features(a, b, features=['lag_1', 'product_code'])
    assert {'feature', 'psi', 'ks_statistic', 'ks_pvalue', 'reference_missing_rate', 'recent_missing_rate',
            'missing_rate_change', 'drift_category', 'context'}.issubset(report.columns)
    assert report.loc[0, 'missing_rate_change'] == .25
    assert report.loc[1, 'context'] == 'unexpected_feature_change'


@pytest.fixture
def manifest_fixture(tmp_path):
    entries = []
    for relative, role in REQUIRED.items():
        path = tmp_path/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'trusted-test-fixture')
        entries.append(dict(path=relative, role=role, size_bytes=path.stat().st_size, sha256=sha256(path)))
    return dict(release_version='test', created_at='2026-12-02T00:00:00+00:00', git_commit='a'*40,
                python='3.13', dependencies={}, dataset={}, artifacts=entries)


def test_manifest_validation(manifest_fixture):
    assert validate_manifest(manifest_fixture)
    del manifest_fixture['release_version']
    with pytest.raises(ValueError):
        validate_manifest(manifest_fixture)


def test_checksum_verification(manifest_fixture, tmp_path):
    assert all(r['status'] == 'verified' for r in verify_manifest(manifest_fixture, tmp_path))


def test_tampering_detection(manifest_fixture, tmp_path):
    path = tmp_path/manifest_fixture['artifacts'][0]['path']
    original = path.read_bytes()
    path.write_bytes(b'X' + original[1:])  # same-size tampering must still fail
    assert verify_manifest(manifest_fixture, tmp_path)[0]['status'] == 'mismatch'


def test_missing_artifact(manifest_fixture, tmp_path):
    (tmp_path/manifest_fixture['artifacts'][0]['path']).unlink()
    assert verify_manifest(manifest_fixture, tmp_path)[0]['status'] == 'missing'


def test_manifest_path_traversal(manifest_fixture):
    manifest_fixture['artifacts'][0]['path'] = '../escape'
    with pytest.raises(ValueError):
        validate_manifest(manifest_fixture)


@pytest.mark.integration
def test_actual_release_integrity():
    manifest = json.loads((ROOT/'artifacts/model_manifest.json').read_text())
    assert all(r['status'] == 'verified' for r in verify_manifest(manifest))


@pytest.mark.integration
def test_mlflow_tracking_verification():
    from mlflow.tracking import MlflowClient
    from src.mlops.track_experiments import import_results, TRACKING_URI
    first = import_results()
    second = import_results()
    assert first['run_ids'] == second['run_ids']
    assert first['total_finished_run_count'] == second['total_finished_run_count']
    assert second['verified_run_count'] == 9
    client = MlflowClient(tracking_uri=TRACKING_URI)
    for run_id in second['run_ids']:
        run = client.get_run(run_id)
        assert run.info.status == 'FINISHED'
        assert run.data.tags['tracking_mode'] == 'retrospective'
        assert any(k.startswith('test.') for k in run.data.metrics)
