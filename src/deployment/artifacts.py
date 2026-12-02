"""Stdlib-only deployment inventory. No MLflow, model loading, or network on import."""
import importlib.metadata
import json
import platform
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256

MANIFEST = 'artifacts/deployment_manifest.json'
CORE = {
    'models/ebm_optimized.pkl': 'explainable_point_forecast',
    'models/ngboost_optimized.pkl': 'primary_point_forecast',
    'models/ngboost_probabilistic.pkl': 'predictive_distribution',
    'models/calibration.json': 'interval_calibration',
    'data/processed/vegetables_2017_2026.csv': 'processed_dataset',
}
RESOURCES = [
    'artifacts/model_manifest.json', 'artifacts/experiment_summary.json',
    'reports/vegetable_data_quality.csv', 'results/eda/price_volatility.csv',
    'results/explainability/ebm_global_importance.csv',
    'results/explainability/ngboost_permutation_importance.csv',
    'results/final_evaluation/final_model_comparison.csv',
    'results/final_evaluation/probabilistic_evaluation.csv',
    'results/final_evaluation/vegetable_wise_metrics.csv',
]
OPTIONAL = ['results/monitoring/data_drift_report.csv', 'results/monitoring/summary.json',
            'results/monitoring/feature_drift.png']
SERIALIZATION = ['numpy', 'scipy', 'pandas', 'scikit-learn', 'interpret-core', 'ngboost', 'joblib']


def production_pins(root=ROOT):
    result = {}
    for line in (Path(root)/'requirements.txt').read_text(encoding='utf-8-sig').splitlines():
        line = line.split('#')[0].strip()
        if line:
            name, version = line.split('==')
            result[name] = version
    return result


def safe_path(root, relative):
    if not isinstance(relative, str) or not relative or '\\' in relative or ':' in relative:
        raise ValueError('Artifact paths must be repository-relative POSIX paths')
    path = Path(relative)
    root = Path(root).resolve()
    resolved = (root/path).resolve()
    if path.is_absolute() or '..' in path.parts or not resolved.is_relative_to(root):
        raise ValueError('Artifact path escapes deployment root')
    return resolved


def load_manifest(root=ROOT):
    manifest = json.loads((Path(root)/MANIFEST).read_text(encoding='utf-8'))
    if manifest.get('schema_version') != 1 or not isinstance(manifest.get('files'), list):
        raise ValueError('Unsupported deployment manifest schema')
    paths = set()
    for entry in manifest['files']:
        safe_path(root, entry['path'])
        if entry['path'] in paths or not re.fullmatch('[a-f0-9]{64}', entry['sha256']):
            raise ValueError('Duplicate artifact or invalid checksum')
        if not isinstance(entry['size_bytes'], int) or entry['size_bytes'] <= 0 or type(entry['required']) is not bool:
            raise ValueError('Invalid artifact size or required flag')
        paths.add(entry['path'])
    required = {e['path'] for e in manifest['files'] if e['required']}
    if not (set(CORE) | set(RESOURCES)).issubset(required):
        raise ValueError('Deployment manifest omits mandatory inputs')
    return manifest


def inventory(root=ROOT, core_only=False):
    root = Path(root)
    manifest = load_manifest(root)
    rows = []
    for entry in manifest['files']:
        if core_only and entry['path'] not in CORE:
            continue
        path = safe_path(root, entry['path'])
        status = ('missing' if not path.is_file() else 'verified' if
                  path.stat().st_size == entry['size_bytes'] and sha256(path) == entry['sha256'] else 'mismatch')
        rows.append(dict(path=entry['path'], required=entry['required'], role=entry['role'],
                         size_bytes=entry['size_bytes'], status=status))
    return rows


def compatibility(root=ROOT):
    expected = production_pins(root)
    rows = []
    for name, version in expected.items():
        try:
            actual = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            actual = None
        rows.append(dict(package=name, expected=version, installed=actual,
                         status='verified' if version == actual else 'mismatch'))
    rows.append(dict(package='python', expected='3.13.x', installed=platform.python_version(),
                     status='verified' if sys.version_info[:2] == (3, 13) else 'mismatch'))
    return rows


def require_artifacts(root=ROOT, core_only=False, check_versions=True):
    rows = inventory(root, core_only)
    failures = [r['path'] + ' (' + r['status'] + ')' for r in rows if r['required'] and r['status'] != 'verified']
    if check_versions:
        failures += [r['package'] + ': expected ' + r['expected'] for r in compatibility(root) if r['status'] != 'verified']
    if failures:
        raise ValueError('Deployment validation failed: ' + '; '.join(failures))
    return rows
