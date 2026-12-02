"""Real browser upload smoke in a source-only checkout; optional local Playwright tool."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    from playwright.sync_api import sync_playwright
    parent = (ROOT/'reports/alternative_deployment').resolve(); parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='browser_checkout_', dir=parent) as directory:
        target = Path(directory).resolve()
        if not target.is_relative_to(parent): raise ValueError('Smoke checkout escapes intended target')
        tracked = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
        for relative in tracked:
            source = ROOT/relative
            if not source.is_file() or relative.startswith(('data/', 'models/')): continue
            destination = target/relative; destination.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, destination)
        shutil.copytree(ROOT/'src/deployment', target/'src/deployment', dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        log = (parent/'browser_server.log').open('w', encoding='utf-8')
        process = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'dashboard/app.py',
            '--server.address', '127.0.0.1', '--server.port', str(port), '--server.headless', 'true'],
            cwd=target, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        try:
            for _ in range(120):
                with socket.socket() as sock:
                    if sock.connect_ex(('127.0.0.1', port)) == 0: break
                time.sleep(.5)
            else: raise RuntimeError('Local demonstration server did not start')
            with sync_playwright() as p:
                browser = p.chromium.launch(channel='chrome', headless=True)
                context = browser.new_context(viewport={'width':1366, 'height':960})
                page = context.new_page(); page.goto(f'http://127.0.0.1:{port}')
                page.get_by_text('Upload-based university demonstration', exact=False).first.wait_for(timeout=120000)
                assert page.locator('input[type="file"]').count() == 2
                page.locator('input[type="file"]').nth(0).set_input_files(str(ROOT/'data/processed/vegetables_2017_2026.csv'))
                page.locator('input[type="file"]').nth(1).set_input_files(str(ROOT/'artifacts/model_only_bundle.zip'))
                page.get_by_text('I am authorized to upload and process these files for this session demonstration.', exact=True).click()
                page.get_by_role('button', name='Open demonstration', exact=True).click()
                page.get_by_role('heading', name='Market overview', exact=True).wait_for(timeout=180000)
                page.screenshot(path=str(parent/'upload_demo.png'))
                pages = [('Overview','Market overview'),('Price Forecasting','Vegetable price forecasting'),
                         ('Price Risk Analysis','Price uncertainty analysis'),('Explainable AI','Model explainability'),
                         ('Vegetable Comparison','Vegetable comparison'),('Model Performance','Model evaluation'),
                         ('Data & MLOps','Data provenance and model lifecycle'),('About','About AgroMargin-LK')]
                for label, heading in pages:
                    page.locator('[data-testid="stSidebar"]').get_by_text(label, exact=True).click()
                    page.get_by_role('heading', name=heading, exact=True).wait_for(timeout=120000)
                    page.wait_for_timeout(400)
                other = browser.new_context(); second = other.new_page(); second.goto(f'http://127.0.0.1:{port}')
                second.get_by_text('Upload-based university demonstration', exact=False).first.wait_for(timeout=120000)
                assert second.get_by_role('heading', name='Market overview', exact=True).count() == 0
                assert not (target/'data/processed/vegetables_2017_2026.csv').exists()
                assert not list((target/'models').glob('*.pkl'))
                browser.close()
            result = dict(status='passed', real_file_uploads=True, pages=8, isolated_second_browser=True,
                          uploaded_csv_written_to_shared_disk=False, uploaded_models_written_to_shared_disk=False,
                          public_permission_asserted=False, cloud_instance_verified=False)
            (parent/'browser_result.json').write_text(json.dumps(result, indent=2), encoding='utf-8'); print(json.dumps(result, indent=2))
        finally:
            if process.poll() is None:
                if os.name=='nt': subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'], capture_output=True)
                else: process.terminate(); process.wait(timeout=15)
            log.close()


if __name__ == '__main__': main()
