"""Private Linux HTTPS release-loader smoke; not a public deployment/rights assertion."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.deployment.artifacts import inventory
from src.deployment.diagnose import diagnose
from src.mlops.common import sha256, timestamp, write_json

PAGES = ['Overview', 'Price Forecasting', 'Price Risk Analysis', 'Explainable AI',
         'Vegetable Comparison', 'Model Performance', 'Data & MLOps', 'About']


def main():
    if not sys.platform.startswith('linux'):
        raise ValueError('Run this isolated production smoke on Linux with openssl and production requirements')
    archive = ROOT/'artifacts/production_bundle_cloud.zip'
    diagnosis = diagnose(archive)
    content = archive.read_bytes()
    protected = [p for parent in ['models', 'results/final_evaluation'] for p in (ROOT/parent).glob('*') if p.is_file()]
    protected.append(ROOT/'data/processed/vegetables_2017_2026.csv')
    before = {p: sha256(p) for p in protected}
    parent = (ROOT/'reports/automatic_deployment').resolve(); parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='linux_https_', dir=parent) as directory:
        work = Path(directory).resolve()
        if not work.is_relative_to(parent): raise ValueError('Smoke workspace escapes intended root')
        target = work/'checkout'; target.mkdir()
        for relative in subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines():
            source = ROOT/relative
            if not source.is_file() or relative.startswith(('data/', 'models/', 'tests/')): continue
            destination = target/relative; destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        shutil.copytree(ROOT/'src/deployment', target/'src/deployment', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__'))
        missing = [r['path'] for r in inventory(target) if r['required'] and r['status'] == 'missing']
        assert len(missing) == 5
        cert, key = work/'loopback-cert.pem', work/'loopback-key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-keyout', str(key), '-out', str(cert), '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1'],
                       check=True, capture_output=True)
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != '/production_bundle_cloud.zip':
                    self.send_error(404); return
                requests.append(self.path)
                self.send_response(200)
                self.send_header('Content-Type', 'application/zip')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers(); self.wfile.write(content)
            def log_message(self, *_): pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(cert, key)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        previous_ca = os.environ.get('SSL_CERT_FILE'); os.environ['SSL_CERT_FILE'] = str(cert)
        try:
            # Only a loopback fixture receives this test authorization. No public
            # app secret, release setting or rights document is changed.
            settings = dict(dataset_mode='release', public_data_permission_confirmed=True,
                            artifact_url=f'https://localhost:{server.server_port}/production_bundle_cloud.zip',
                            artifact_sha256=hashlib.sha256(content).hexdigest())
            from streamlit.testing.v1 import AppTest
            app = AppTest.from_file(str(target/'dashboard/app.py'), default_timeout=180)
            app.secrets['deployment'] = settings; app.run()
            assert not app.exception and not app.error and app.sidebar.radio
            assert not app.get('file_uploader')
            assert all(r['status'] == 'verified' for r in inventory(target) if r['required'])
            for page in PAGES:
                app.sidebar.radio[0].set_value(page).run()
                assert not app.exception and not app.error, page
            # All model/data modules now resolve to the isolated checkout.
            from forecast_service import ForecastService
            service = ForecastService()
            forecasts = [service.forecast(code) for code in service.history.product_code.unique()]
            assert len(forecasts) == 24 and 'mlflow' not in sys.modules
            second = AppTest.from_file(str(target/'dashboard/app.py'), default_timeout=180)
            second.secrets['deployment'] = settings; second.run()
            assert not second.exception and not second.error and second.sidebar.radio
            assert not second.get('file_uploader')
            assert len(requests) == 1, 'Verified installed artifacts should avoid repeat downloads'
            app.secrets['deployment']['public_data_permission_confirmed'] = False
            app.run()
            assert not app.exception and not app.sidebar.radio
            assert any('permission' in e.value for e in app.error)
            assert len(app.get('file_uploader')) == 2
        finally:
            if previous_ca is None: os.environ.pop('SSL_CERT_FILE', None)
            else: os.environ['SSL_CERT_FILE'] = previous_ca
            server.shutdown(); server.server_close(); thread.join(timeout=5)
    assert all(sha256(path) == checksum for path, checksum in before.items())
    report = dict(checked_at=timestamp(), status='passed', platform=sys.platform,
                  production_archive=diagnosis['archive'], initial_missing_runtime_files=missing,
                  transport='real loopback HTTPS with certificate verification; no mocked downloader',
                  isolation='fresh source-only checkout; existing Linux production virtual environment',
                  successful_downloads=len(requests), all_pages=len(PAGES), forecastable_vegetables=len(forecasts),
                  second_session_needs_no_upload=True, revoked_permission_blocks_warm_cache=True,
                  upload_fallback_available=True, protected_checksums_unchanged=True,
                  test_fixture_permission_flag=True, public_permission_asserted=False,
                  public_release_published=False, public_instance_verified=False)
    write_json(parent/'result.json', report); print(json.dumps(report, indent=2))


if __name__ == '__main__': main()
