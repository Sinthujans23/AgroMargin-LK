"""Cross-check academic claims from frozen local evidence; no training or evaluation writes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, write_json, timestamp
from src.mlops.create_model_manifest import verify_manifest


def audit():
    import pandas as pd
    from mlflow.tracking import MlflowClient
    from src.mlops.track_experiments import TRACKING_URI
    data = pd.read_csv(ROOT/'data/processed/vegetables_2017_2026.csv')
    features = pd.read_csv(ROOT/'data/features/vegetable_ml_features.csv')
    splits = {n: pd.read_csv(ROOT/f'data/features/splits/{n}.csv') for n in ['train','validation','test']}
    comparison = pd.read_csv(ROOT/'results/final_evaluation/final_model_comparison.csv')
    ebm_trials = pd.read_csv(ROOT/'results/models/ebm_optimization.csv')
    ngb_trials = pd.read_csv(ROOT/'results/models/ngboost_optimization.csv')
    manifest = json.loads((ROOT/'artifacts/model_manifest.json').read_text())
    integrity = verify_manifest(manifest)
    tracking = json.loads((ROOT/'artifacts/experiment_summary.json').read_text())
    client = MlflowClient(tracking_uri=TRACKING_URI)
    experiment = client.get_experiment_by_name('AgroMargin-LK-Forecasting')
    runs = client.search_runs([experiment.experiment_id], filter_string="tags.tracking_mode = 'retrospective' and attributes.status = 'FINISHED'")
    current = [r for r in runs if r.data.tags.get('import_fingerprint') == tracking['import_fingerprint']]
    ngb = comparison.set_index('Model').loc['Optimized_NGBoost']
    naive = comparison.set_index('Model').loc['Naive']
    improvement = (naive.MAE-ngb.MAE)/naive.MAE*100
    assert len(data) == 11232 and data.product_code.nunique() == 24
    assert data.retail_price_lkr.notna().sum() == 10983 and len(features) == 10373
    assert [len(splits[n]) for n in splits] == [8393,1130,850]
    assert splits['train'].period_index.max() < splits['validation'].period_index.min() < splits['test'].period_index.min()
    assert len(comparison) == 8 and abs(ngb.MAE-29.613033015032663) < 1e-10
    assert abs(improvement-ngb.MAE_Improvement_pct) < 1e-10 and len(current) == 9
    assert len(integrity) == 13 and all(r['status']=='verified' for r in integrity)
    release = json.loads((ROOT/'deliverables/evidence/release_asset_verification.json').read_text())
    assert release['release_is_public'] and release['download_probe']['http_status'] in (200,206)
    assert release['dataset_sha256'] == '8d4c922a761115bf4defb6fbfc0dc8cd5fa285107cdf2fc8defbf308312821d7'
    assert release['asset_size_bytes'] == 2238873
    protected = list((ROOT/'models').glob('*')) + list((ROOT/'results/final_evaluation').glob('*'))
    result = dict(checked_at=timestamp(), source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        historical_rows=len(data), valid_prices=int(data.retail_price_lkr.notna().sum()), missing_prices=int(data.retail_price_lkr.isna().sum()),
        vegetable_count=int(data.product_code.nunique()), date_range=[data.reporting_period.min(),data.reporting_period.max()],
        feature_rows=len(features), splits={n:len(s) for n,s in splits.items()}, point_models=len(comparison),
        best_point_model='Optimized_NGBoost', ngboost_metrics=ngb.to_dict(), improvement_pct=float(improvement),
        ebm_metrics=comparison.set_index('Model').loc['Optimized_EBM'].to_dict(),
        model_comparison=comparison.to_dict('records'), interval_results=pd.read_csv(ROOT/'results/final_evaluation/probabilistic_evaluation.csv').to_dict('records'),
        distribution_metrics=json.loads((ROOT/'results/final_evaluation/distribution_metrics.json').read_text()),
        optimization=dict(ebm_fit_count=int(ebm_trials.experiment.nunique()), ebm_candidate_rows=len(ebm_trials),
                          ngboost_fit_count=int(ngb_trials.experiment.nunique()), ngboost_candidate_rows=len(ngb_trials)),
        retrospective_current_runs=len(current), registry_packaging_runs=3, verified_release_artifacts=len(integrity),
        linux_evidence=json.loads((ROOT/'reports/linux_validation.json').read_text()),
        ci_evidence=json.loads((ROOT/'reports/ci_status.json').read_text()),
        protected_checksums={p.relative_to(ROOT).as_posix():sha256(p) for p in protected if p.is_file()},
        official_assignment_brief='Assessment_Guidelines.pdf supplied and reviewed; no separate points rubric was included',
        public_dataset_url=None, public_deployment_url=None, student_details='Not provided')
    live_path=ROOT/'deliverables/evidence/live_deployment_verification.json'
    if live_path.exists():
        live=json.loads(live_path.read_text(encoding='utf-8'))
        result['live_deployment_evidence']=live
        if live.get('status')=='verified_all_eight_pages':
            result['public_deployment_url']=live.get('url')
    release_path=ROOT/'deliverables/evidence/release_asset_verification.json'
    if release_path.exists():
        release=json.loads(release_path.read_text(encoding='utf-8'))
        result['dataset_release_evidence']=release
        if release.get('download_probe',{}).get('http_status') in (200,206):
            result['public_dataset_url']=release.get('dataset_asset_url')
    write_json(ROOT/'reports/submission_audit.json', result)
    write_json(ROOT/'deliverables/evidence/audit.json', result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['protected_checksums','linux_evidence','model_comparison','interval_results']},indent=2))
    return result


if __name__ == '__main__':
    audit()
