"""Idempotent retrospective import of frozen evaluation results; never fits models."""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient
from src.mlops.common import sha256, timestamp, write_json

EXPERIMENT = 'AgroMargin-LK-Forecasting'
TRACKING_URI = 'sqlite:///' + (ROOT / 'mlflow.db').as_posix()
MODEL_FILES = {'Optimized_EBM': 'ebm_optimized.pkl', 'Optimized_NGBoost': 'ngboost_optimized.pkl',
               'Original_EBM': 'ebm_model.pkl', 'Original_NGBoost': 'ngboost_model.pkl',
               'Linear_Regression': 'linear_regression.pkl', 'Random_Forest': 'random_forest.pkl'}
CONFIGS = {'Optimized_EBM': 'ebm_best_config.json', 'Optimized_NGBoost': 'ngboost_best_config.json',
           'Probabilistic_NGBoost': 'ngboost_probabilistic_config.json'}


def metrics(values, prefix):
    result = {}
    for key, value in values.items():
        if isinstance(value, (int, float)) and math.isfinite(value):
            result[f'{prefix}.{key}'] = float(value)
    return result


def import_results(root=ROOT, tracking_uri=TRACKING_URI):
    root = Path(root)
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(EXPERIMENT)
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(
        EXPERIMENT, artifact_location=(root/'mlartifacts').resolve().as_uri())
    final = pd.read_csv(root/'results/final_evaluation/final_model_comparison.csv')
    validation = pd.read_csv(root/'results/models/model_comparison.csv')
    if len(final) != 8 or final.Model.nunique() != 8:
        raise ValueError('Expected eight unique frozen point evaluations')
    # All input content participates: changing any saved evidence produces a new import.
    sources = sorted((root/'results/models').glob('*.json')) + sorted((root/'results/models').glob('*validation.csv'))
    sources += sorted((root/'results/final_evaluation').glob('*.csv')) + sorted((root/'results/final_evaluation').glob('*.json'))
    sources += [root/'results/models/model_comparison.csv']
    sources += [root/'models'/p for p in MODEL_FILES.values()] + [root/'models/ngboost_probabilistic.pkl']
    import hashlib
    fingerprint = hashlib.sha256(''.join(str(p.relative_to(root))+sha256(p) for p in sources).encode()).hexdigest()
    runs = []
    for name in final.Model.tolist() + ['Probabilistic_NGBoost']:
        existing = client.search_runs([experiment_id], filter_string=f"tags.import_fingerprint = '{fingerprint}' and tags.model_name = '{name}' and attributes.status = 'FINISHED'")
        if existing:
            runs.append(existing[0].info.run_id)
            continue
        with mlflow.start_run(experiment_id=experiment_id, run_name=f'Retrospective - {name}') as run:
            mlflow.set_tags({'tracking_mode': 'retrospective', 'model_name': name, 'import_fingerprint': fingerprint,
                             'evaluation_policy': 'frozen held-out 2026; validation 2025; no retraining',
                             'calibration_warning': '2025 reused for model selection and calibration; not independent'})
            if name != 'Probabilistic_NGBoost':
                mlflow.log_metrics(metrics(final.loc[final.Model == name].iloc[0].to_dict(), 'test'))
                alias = {'Original_EBM': 'EBM', 'Original_NGBoost': 'NGBoost'}.get(name, name)
                row = validation.loc[validation.Model == alias]
                if not row.empty:
                    mlflow.log_metrics(metrics(row.iloc[0].to_dict(), 'validation'))
            config_path = root/'results/models'/CONFIGS.get(name, '_absent')
            if config_path.exists():
                config = json.loads(config_path.read_text())
                mlflow.log_params({k: json.dumps(v) if isinstance(v, (dict, list)) else v
                                   for k, v in config.items() if k != 'validation_metrics'})
                mlflow.log_metrics(metrics(config.get('validation_metrics', {}), 'validation'))
                mlflow.log_metrics(metrics({k: v for k, v in config.items() if k.startswith('validation_')}, 'config'))
            if name in MODEL_FILES:
                import joblib
                obj = joblib.load(root/'models'/MODEL_FILES[name])
                estimator = obj['model'] if isinstance(obj, dict) else obj
                mlflow.log_params({'estimator.'+k: str(v)[:1000] for k, v in estimator.get_params(deep=False).items()})
            elif name in {'Naive', 'Seasonal_Naive'}:
                mlflow.log_params({'lag': 1 if name == 'Naive' else 48, 'fallback': 'lag_1', 'fit_required': False})
            if name == 'Probabilistic_NGBoost':
                intervals = pd.read_csv(root/'results/final_evaluation/probabilistic_evaluation.csv')
                for row in intervals.to_dict('records'):
                    mlflow.log_metrics(metrics(row, f"test.{row['Method']}.{int(row['Confidence'])}"))
                mlflow.log_metrics(metrics(json.loads((root/'results/final_evaluation/distribution_metrics.json').read_text()), 'test'))
                for row in pd.read_csv(root/'results/models/calibration_validation.csv').to_dict('records'):
                    mlflow.log_metrics(metrics(row, f"calibration_validation.{int(row['Confidence'])}"))
                mlflow.log_dict(json.loads((root/'results/models/calibration_config.json').read_text()), 'calibration.json')
            # Saved metrics/configs contain no raw records or individual predictions.
            for path in sources:
                if path.suffix in {'.csv', '.json'} and 'predictions' not in path.name:
                    mlflow.log_artifact(str(path), artifact_path=str(path.parent.relative_to(root)).replace('\\', '/'))
            runs.append(run.info.run_id)
    found = client.search_runs([experiment_id], filter_string=f"tags.import_fingerprint = '{fingerprint}' and attributes.status = 'FINISHED'")
    if len(found) != 9 or {r.data.tags['model_name'] for r in found} != set(final.Model) | {'Probabilistic_NGBoost'}:
        raise RuntimeError('Imported MLflow run verification failed')
    summary = dict(verified_at=timestamp(), experiment=EXPERIMENT, experiment_id=experiment_id,
                   tracking_uri=tracking_uri, import_fingerprint=fingerprint, expected_run_count=9,
                   verified_run_count=len(found), total_finished_run_count=len(client.search_runs([experiment_id], filter_string="attributes.status = 'FINISHED'")),
                   run_ids=runs, tracking_mode='retrospective')
    write_json(root/'results/mlops/tracking_summary.json', summary)
    return summary


def register_models():
    """Register trusted bundles and compare pyfunc predictions to native inference."""
    import numpy as np
    import joblib
    from src.mlops.model_wrapper import ForecastWrapper
    from src.models.inference import predict_ebm, predict_ngboost, predict_distribution
    from src.mlops.create_model_manifest import verify_manifest
    manifest = json.loads((ROOT/'artifacts/model_manifest.json').read_text())
    if any(r['status'] != 'verified' for r in verify_manifest(manifest)):
        raise ValueError('Integrity verification required before loading trusted bundles')
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)
    client = MlflowClient()
    sample = pd.read_csv(ROOT/'data/features/splits/test.csv').head(5)
    registrations = []
    for kind, filename, native in [('ebm', 'ebm_optimized.pkl', predict_ebm),
                                   ('ngboost', 'ngboost_optimized.pkl', predict_ngboost),
                                   ('probabilistic', 'ngboost_probabilistic.pkl', predict_distribution)]:
        path = ROOT/'models'/filename
        name = 'AgroMargin-LK-' + kind
        checksum = sha256(path)
        matches = [v for v in client.search_model_versions(f"name = '{name}'") if v.tags.get('sha256') == checksum]
        if matches:
            version = matches[0].version
        else:
            with mlflow.start_run(run_name=f'Registry packaging - {kind}', tags={'tracking_mode': 'artifact_packaging'}):
                info = mlflow.pyfunc.log_model(name=kind, python_model=ForecastWrapper(kind),
                    artifacts={'bundle': str(path)}, code_paths=[str(ROOT/'src')],
                    pip_requirements=[f'{k}=={manifest["dependencies"][k]}' for k in
                                      ['mlflow', 'joblib', 'numpy', 'pandas', 'scipy', 'scikit-learn', 'interpret-core', 'ngboost']])
                registered = mlflow.register_model(info.model_uri, name)
                version = registered.version
                client.set_model_version_tag(name, version, 'sha256', checksum)
        loaded = mlflow.pyfunc.load_model(f'models:/{name}/{version}')
        actual = loaded.predict(sample)
        expected = native(joblib.load(path), sample)
        if isinstance(expected, dict):
            for key, values in expected.items():
                np.testing.assert_allclose(actual[key], values)
        else:
            np.testing.assert_allclose(actual, expected)
        registrations.append(dict(name=name, version=version, sha256=checksum, loading_verified=True))
    write_json(ROOT/'results/mlops/registry_summary.json', dict(verified_at=timestamp(), models=registrations))
    return registrations


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--register-models', action='store_true')
    args = parser.parse_args()
    print(json.dumps(import_results(), indent=2))
    if args.register_models:
        print(register_models())
