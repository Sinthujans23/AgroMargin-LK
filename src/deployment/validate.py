"""Validate production files and pins before optional trusted inference smoke testing."""
import argparse
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.deployment.artifacts import inventory, compatibility, require_artifacts
from src.mlops.common import timestamp, write_json


def validate(root=ROOT, smoke=False):
    report = dict(checked_at=timestamp(), platform=platform.platform(),
                  artifacts=inventory(root), dependencies=compatibility(root),
                  linux_executed=sys.platform.startswith('linux'), smoke_executed=False)
    require_artifacts(root)
    if smoke:
        import numpy as np
        sys.path.insert(0, str(Path(root)/'src/models'))
        from forecast_service import ForecastService
        service = ForecastService()
        results, unavailable = [], []
        for code in service.history.product_code.unique():
            try:
                result = service.forecast(code)
            except ValueError as error:
                unavailable.append({'product_code': code, 'reason': str(error)})
                continue
            if not np.isfinite([result['ngboost_prediction'], result['ebm_prediction'], result['lower_bound'], result['upper_bound']]).all():
                raise ValueError('Nonfinite production prediction')
            if not 0 <= result['lower_bound'] <= result['probabilistic_median'] <= result['upper_bound']:
                raise ValueError('Invalid prediction interval ordering')
            results.append(code)
        if not results or 'mlflow' in sys.modules:
            raise ValueError('Production smoke failed or imported MLflow')
        report.update(smoke_executed=True, forecastable_products=len(results), unavailable_products=unavailable,
                      latest_dataset_period=service.history.reporting_period.max(),
                      forecast_period=result['reporting_period'], mlflow_imported=False)
    report['status'] = 'passed'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--report', type=Path, default=ROOT/'reports/deployment_validation.json')
    args = parser.parse_args()
    try:
        report = validate(smoke=args.smoke)
    except Exception as error:
        write_json(args.report, dict(checked_at=timestamp(), status='failed', error=str(error), platform=platform.platform()))
        raise
    write_json(args.report, report)
    print(json.dumps({k: v for k, v in report.items() if k not in {'artifacts', 'dependencies'}}, indent=2))


if __name__ == '__main__':
    main()
