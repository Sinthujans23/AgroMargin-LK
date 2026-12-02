"""Record real Linux production dependency, inference and eight-page execution."""
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import timestamp, write_json


def main():
    if not sys.platform.startswith('linux'):
        raise SystemExit('This check must execute under Linux')
    report = dict(started_at=timestamp(), platform=platform.platform(), python=platform.python_version(),
                  isolated_environment=sys.prefix != sys.base_prefix, status='running')
    path = ROOT/'reports/linux_validation.json'
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'check'], cwd=ROOT, check=True)
        report['dependency_check'] = 'passed'
        from src.deployment.validate import validate
        report['inference'] = validate(smoke=True)
        subprocess.run([sys.executable, 'src/deployment/smoke_app.py'], cwd=ROOT, check=True)
        report['dashboard_pages'] = 8
        report['status'] = 'passed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = str(error)
        raise
    finally:
        report['finished_at'] = timestamp()
        write_json(path, report)
        print(json.dumps({k:v for k,v in report.items() if k != 'inference'}, indent=2))


if __name__ == '__main__':
    main()
