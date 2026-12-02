"""Verification by default; full runs execute in a fresh isolated workspace."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, timestamp, write_json
from src.mlops.create_model_manifest import build_manifest, verify_manifest


def validate_data(root=ROOT):
    import numpy as np
    import pandas as pd
    from src.models.config import FEATURES, TARGET
    history = pd.read_csv(root/'data/processed/vegetables_2017_2026.csv')
    if history.duplicated(['product_code', 'period_index']).any() or history.product_code.nunique() != 24:
        raise ValueError('Invalid processed dataset keys/products')
    splits = [pd.read_csv(root/f'data/features/splits/{name}.csv') for name in ['train', 'validation', 'test']]
    for split in splits:
        if split.empty or not set(FEATURES + [TARGET]).issubset(split.columns):
            raise ValueError('Missing split records or required columns')
        if not np.isfinite(split[TARGET]).all() or (split[TARGET] <= 0).any():
            raise ValueError('Invalid targets')
        if split.duplicated(['product_code', 'period_index']).any():
            raise ValueError('Duplicate split keys')
    train, val, test = splits
    if not (train.year.max() <= 2024 and val.year.eq(2025).all() and test.year.eq(2026).all()
            and train.period_index.max() < val.period_index.min() and val.period_index.max() < test.period_index.min()):
        raise ValueError('Chronological split policy violated')
    return {name: len(df) for name, df in zip(['train', 'validation', 'test'], splits)}


def run(command, root=ROOT):
    subprocess.run([sys.executable, *command], cwd=root, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['verify', 'full'], default='verify')
    parser.add_argument('--output-dir', type=Path, help='Required fresh workspace for full training; source releases never overwritten')
    args = parser.parse_args()
    if args.mode == 'full':
        if args.output_dir is None:
            parser.error('--output-dir is required for full mode')
        destination = args.output_dir.resolve()
        if destination.exists() or destination.is_relative_to(ROOT) or ROOT.is_relative_to(destination):
            parser.error('Full output must be a nonexistent directory outside the source repository')
        destination.mkdir(parents=True)
        for folder in ['src', 'tests', 'dashboard', 'data', 'reports']:
            shutil.copytree(ROOT/folder, destination/folder, ignore=shutil.ignore_patterns('__pycache__'))
        for file in ['requirements.txt', 'pytest.ini']:
            shutil.copy2(ROOT/file, destination/file)
        subprocess.run(['git', 'init'], cwd=destination, check=True)
        # Record source revision without requiring a synthetic commit in the training workspace.
        write_json(destination/'source_revision.json', {'source_commit': subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()})
        validate_data(destination)
        for script in ['features/build_features', 'features/split_dataset', 'models/train_baselines',
                       'models/train_ebm', 'models/train_ngboost', 'models/optimize_ebm', 'models/optimize_ngboost',
                       'models/compare_models', 'models/calibrate_uncertainty', 'evaluation/final_evaluation',
                       'explainability/generate_explanations']:
            run([f'src/{script}.py'], destination)
        # Preserve source Git identity in manifest while hashing the new isolated artifacts.
        manifest = build_manifest(root=destination, version='1.0.0-retrained')
        write_json(destination/'artifacts/model_manifest.json', manifest)
        run(['src/mlops/pipeline.py', '--mode', 'verify'], destination)
        return
    protected = list((ROOT/'models').glob('*')) + list((ROOT/'results/final_evaluation').glob('*'))
    before = {str(p): sha256(p) for p in protected if p.is_file()}
    status = dict(started_at=timestamp(), mode='verify', stages={}, ci_status='not queried', deployment='not verified')
    status_path = ROOT/'results/mlops/pipeline_status.json'
    status['status'] = 'running'
    write_json(status_path, status)
    try:
        status['stages']['data_validation'] = validate_data()
        manifest_path = ROOT/'artifacts/model_manifest.json'
        if not manifest_path.exists():
            write_json(manifest_path, build_manifest())
        manifest = json.loads(manifest_path.read_text())
        integrity = verify_manifest(manifest)
        if any(p['status'] != 'verified' for p in integrity):
            raise ValueError('Release integrity failed; existing manifest was not overwritten')
        status['stages']['artifact_integrity'] = 'verified'
        from src.mlops.track_experiments import import_results
        status['stages']['tracking'] = import_results()['verified_run_count']
        # MLflow prepends packaged code paths to sys.path. Keep that loading
        # behavior isolated so later stages resolve this workspace's source.
        run(['src/mlops/track_experiments.py', '--register-models'])
        status['stages']['registry'] = json.loads((ROOT/'results/mlops/registry_summary.json').read_text())
        from src.monitoring.data_drift import main as drift
        drift()
        status['stages']['monitoring'] = 'completed offline held-out comparison'
        from src.mlops.deployment_readiness import main as deployment
        deployment()
        status['stages']['training_optimization_evaluation_calibration_explainability'] = 'existing artifacts verified by integration tests; not rerun'
        run(['-m', 'pytest', '-q', '--junitxml=results/mlops/pytest.xml'])
        import xml.etree.ElementTree as ET
        suites = ET.parse(ROOT/'results/mlops/pytest.xml').getroot()
        status['tests'] = {key: sum(int(s.get(key, 0)) for s in suites.iter('testsuite')) for key in ['tests', 'failures', 'errors', 'skipped']}
        status['tests']['report_sha256'] = sha256(ROOT/'results/mlops/pytest.xml')
        status['status'] = 'passed'
    except Exception as exc:
        status['status'] = 'failed'
        status['error'] = str(exc)
        raise
    finally:
        status['protected_artifacts_unchanged'] = before == {str(p): sha256(p) for p in protected if p.is_file()}
        status['finished_at'] = timestamp()
        write_json(status_path, status)
        if not status['protected_artifacts_unchanged']:
            raise RuntimeError('Protected release artifacts changed during verification')


if __name__ == '__main__':
    main()
