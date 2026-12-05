"""Evaluate frozen DCS caching and isolated upload sessions without a public-rights claim."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import sha256, timestamp, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-dcs', action='store_true', help='Explicit local technical source reconstruction; not a public permission grant')
    parser.add_argument('--model-bundle', type=Path, default=ROOT/'artifacts/model_only_bundle.zip')
    args = parser.parse_args()
    from src.deployment.dataset import cached_official_history, validate_history_bytes
    from src.deployment.demo import create_demo_service
    from src.deployment.model_bundle import read_model_archive
    protected = list((ROOT/'models').glob('*')) + list((ROOT/'results/final_evaluation').glob('*'))
    before = {p: sha256(p) for p in protected if p.is_file()}
    report = dict(checked_at=timestamp(), platform=sys.platform, public_permission_asserted=False,
                  public_instance_verified=False, model_publication_performed=False)
    if args.check_dcs:
        # Explicitly requested local technical evaluation invokes the low-level
        # cache, not public app settings. Production official_history stays gated.
        parent = (ROOT/'reports/alternative_deployment').resolve(); parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='fresh_source_', dir=parent) as directory:
            probe = Path(directory).resolve()
            if not probe.is_relative_to(parent): raise ValueError('Evaluation workspace escapes intended root')
            for relative in ['artifacts/deployment_manifest.json', 'src/ingestion/extract_dashboard_data.py', 'src/preprocessing/clean_dcs_data.py']:
                target = probe/relative; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/relative, target)
            content = cached_official_history(probe)
            from unittest.mock import patch
            with patch('src.deployment.dataset.fetch_pinned_payload', side_effect=RuntimeError('Cache should avoid network')):
                second = cached_official_history(probe)
        assert content == second
        frame = validate_history_bytes(content)
        report['official_reconstruction'] = dict(exact_frozen_hash=True, rows=len(frame),
            sha256=__import__('hashlib').sha256(content).hexdigest(), second_access_no_network=True)
    csv = (ROOT/'data/processed/vegetables_2017_2026.csv').read_bytes()
    bundle = args.model_bundle.read_bytes()
    models = read_model_archive(bundle)
    service = create_demo_service(csv, bundle)
    forecasts = [service.forecast(code) for code in service.history.product_code.unique()]
    assert len(forecasts) == 24
    from streamlit.testing.v1 import AppTest
    # Each AppTest has separate session state. Neither cache_resource nor the
    # root model/data paths receive uploaded contents.
    demo = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180)
    demo.secrets['deployment'] = {'dataset_mode': 'upload'}
    demo.run()
    assert not demo.exception and not demo.error and not demo.sidebar.radio
    demo.session_state['_demo_service'] = service
    demo.session_state['_demo_forecasts'] = {}
    demo.run()
    pages = ['Overview', 'Price Forecasting', 'Price Risk Analysis', 'Explainable AI',
             'Vegetable Comparison', 'Model Performance', 'Data & MLOps', 'About']
    for page in pages:
        demo.sidebar.radio[0].set_value(page).run()
        assert not demo.exception and not demo.error, page
    independent = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180)
    independent.secrets['deployment'] = {'dataset_mode': 'upload'}
    independent.run()
    assert not independent.exception and not independent.error and not independent.sidebar.radio
    assert '_demo_service' not in independent.session_state
    assert all(sha256(p) == digest for p, digest in before.items())
    report.update(status='passed', upload_pages=len(pages), upload_forecasts=len(forecasts),
                  separate_session_has_no_history_or_forecasts=True, protected_artifacts_unchanged=True,
                  model_bundle_bytes=len(bundle), model_bundle_members=len(models),
                  application_status='Working upload-based local/production-environment demonstration, not a verified public forecasting deployment')
    write_json(ROOT/'reports/alternative_deployment/result.json', report)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
