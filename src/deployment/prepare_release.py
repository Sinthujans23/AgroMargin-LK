"""Prepare metadata and a local-only publication CSV; never upload any data."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, timestamp, write_json
from src.deployment.artifacts import CORE, RESOURCES, OPTIONAL, MANIFEST, production_pins


def main():
    import pandas as pd
    from mlflow.tracking import MlflowClient
    from src.mlops.track_experiments import TRACKING_URI
    source = ROOT/'data/processed/vegetables_2017_2026.csv'
    data = pd.read_csv(source)
    if data.duplicated(['product_code', 'period_index']).any() or data.product_code.nunique() != 24:
        raise ValueError('Publication source failed key/product validation')
    available = data.retail_price_lkr.dropna()
    if not (available > 0).all() or not data.price_available.eq(data.retail_price_lkr.notna()).all():
        raise ValueError('Publication source failed price validation')
    tracking = json.loads((ROOT/'results/mlops/tracking_summary.json').read_text())
    client = MlflowClient(tracking_uri=TRACKING_URI)
    runs = [client.get_run(run_id) for run_id in tracking['run_ids']]
    if len(runs) != 9 or any(r.info.status != 'FINISHED' or r.data.tags.get('tracking_mode') != 'retrospective' for r in runs):
        raise ValueError('Tracking evidence verification failed')
    write_json(ROOT/'artifacts/experiment_summary.json', dict(verified_at=timestamp(),
               experiment=tracking['experiment'], retrospective_run_count=len(runs),
               import_fingerprint=tracking['import_fingerprint'], evidence_scope='local SQLite verified; hosted CI and deployment not asserted',
               runs=[dict(model=r.data.tags['model_name'], metrics=r.data.metrics) for r in runs]))
    release = json.loads((ROOT/'artifacts/model_manifest.json').read_text())
    paths = dict(CORE)
    paths.update({p: 'dashboard_resource' for p in RESOURCES})
    paths.update({p: 'optional_monitoring' for p in OPTIONAL})
    paths.update({p.relative_to(ROOT).as_posix(): 'optional_explanation_shape' for p in (ROOT/'results/explainability').glob('shape_*.png')})
    entries = []
    optional = set(OPTIONAL) | {p for p, role in paths.items() if role == 'optional_explanation_shape'}
    release_index = {a['path']: a for a in release['artifacts']}
    for relative, role in paths.items():
        path = ROOT/relative
        if not path.exists() and relative in optional:
            continue
        checksum = sha256(path)
        if relative in release_index and checksum != release_index[relative]['sha256']:
            raise ValueError('Existing release differs: ' + relative)
        entries.append(dict(path=relative, role=role, required=relative not in optional,
                            size_bytes=path.stat().st_size, sha256=checksum))
    manifest = dict(schema_version=1, release_version=release['release_version'], prepared_at=timestamp(),
                    python='3.13', production_dependencies=production_pins(),
                    public_redistribution_permission='unverified; publication blocked',
                    core_inference_size_bytes=sum(e['size_bytes'] for e in entries if e['path'] in CORE),
                    required_size_bytes=sum(e['size_bytes'] for e in entries if e['required']),
                    files=entries,
                    excluded_training_artifacts=['models/random_forest.pkl', 'models/linear_regression.pkl',
                        'models/ebm_model.pkl', 'models/ngboost_model.pkl', 'data/features/', 'mlflow.db', 'mlartifacts/'])
    write_json(ROOT/MANIFEST, manifest)
    output = ROOT/'data/publication/vegetable_retail_prices_2017_2026.csv'
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output)
    write_json(output.with_suffix('.json'), dict(prepared_at=timestamp(), rows=len(data), columns=list(data.columns),
               missing_prices=int(data.retail_price_lkr.isna().sum()), vegetable_count=int(data.product_code.nunique()),
               categories=data.groupby('category').product_code.nunique().to_dict(),
               reporting_periods=int(data.period_index.nunique()), date_range=[data.reporting_period.min(), data.reporting_period.max()],
               sha256=sha256(output), source_sha256=sha256(source), size_bytes=output.stat().st_size,
               publication_status='LOCAL ONLY; redistribution permission unverified; not uploaded'))
    print(f'Prepared {len(entries)} deployment manifest entries; local publication CSV {len(data):,} rows. No upload.')


if __name__ == '__main__':
    main()
