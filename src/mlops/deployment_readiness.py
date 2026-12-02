"""Inventory deployment inputs without distributing or uploading any artifact."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, timestamp, write_json
from src.mlops.create_model_manifest import REQUIRED


def main():
    paths = set(REQUIRED) | {'dashboard/app.py', 'dashboard/requirements.txt', 'artifacts/model_manifest.json',
                             'reports/vegetable_data_quality.csv', 'results/eda/price_volatility.csv',
                             'results/explainability/ebm_global_importance.csv',
                             'results/explainability/ngboost_permutation_importance.csv',
                             'results/final_evaluation/final_model_comparison.csv',
                             'results/final_evaluation/probabilistic_evaluation.csv',
                             'results/final_evaluation/vegetable_wise_metrics.csv',
                             'results/monitoring/data_drift_report.csv', 'results/mlops/tracking_summary.json'}
    paths.update(str(p.relative_to(ROOT)).replace('\\', '/') for p in (ROOT/'results/explainability').glob('shape_*.png'))
    inventory = [dict(path=p, exists=(ROOT/p).is_file(), size_bytes=(ROOT/p).stat().st_size if (ROOT/p).is_file() else 0,
                      sha256=sha256(ROOT/p) if (ROOT/p).is_file() else None) for p in sorted(paths)]
    report = dict(created_at=timestamp(), status='local preparation only; public deployment unverified',
                  files=inventory, total_size_bytes=sum(p['size_bytes'] for p in inventory),
                  core_release_size_bytes=sum((ROOT/p).stat().st_size for p in REQUIRED if (ROOT/p).exists()),
                  missing_artifacts=[p['path'] for p in inventory if not p['exists']],
                  linux_compatibility=['Windows model loading verified locally; Linux wheel installation and pickle loading require Linux integration CI.',
                                       'Use pathlib and case-sensitive filenames. No absolute Windows paths required.',
                                       'Raw extraction and preprocessing are excluded from verification; use the validated processed snapshot.'],
                  dependency_compatibility='dashboard/requirements.txt pins installed inference dependencies; Linux resolution not yet verified. Full requirements retains training environment.',
                  redistribution_permission='Unverified: official source attribution does not grant redistribution rights. No models or datasets published.',
                  delivery='After permission, supply a private, access-controlled archive preserving repository paths; verify SHA-256 against manifest before trusted pickle loading. Do not commit data or model binaries.',
                  community_cloud=['GitHub repository/branch and dashboard/app.py entrypoint; choose Python 3.13 in Advanced settings.',
                                   'Install dashboard/requirements.txt beside entrypoint. Use platform secrets for credentials.',
                                   'Ignored models and processed data are absent on clean clone; provision authorized artifacts before app startup.',
                                   'Free Community Cloud account, GitHub access, suitable memory/CPU and internet access are required. No deployment has been performed.'],
                  sources=['https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy',
                           'https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization',
                           'https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management'])
    write_json(ROOT/'reports/deployment_readiness.json', report)
    print(json.dumps({k:v for k,v in report.items() if k != 'files'}, indent=2))
    return report


if __name__ == '__main__':
    main()
