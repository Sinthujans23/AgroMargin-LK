"""Capture actual localhost Streamlit and MLflow screens; no generated mockups."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'deliverables/screenshots'
PAGES = [('overview','Overview','Market overview'), ('price_forecasting','Price Forecasting','Vegetable price forecasting'),
         ('price_risk_analysis','Price Risk Analysis','Price uncertainty analysis'),
         ('explainable_ai','Explainable AI','Model explainability'),
         ('vegetable_comparison','Vegetable Comparison','Vegetable comparison'),
         ('model_performance','Model Performance','Model evaluation'),
         ('data_mlops','Data & MLOps','Data provenance and model lifecycle'),
         ('about','About','About AgroMargin-LK')]


def alive(port):
    with socket.socket() as sock:
        return sock.connect_ex(('127.0.0.1',port)) == 0


def main():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True,exist_ok=True)
    (ROOT/'deliverables/evidence').mkdir(parents=True,exist_ok=True)
    processes, handles = [], []
    flags = subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    specs = [(8501,[sys.executable,'-m','streamlit','run','dashboard/app.py','--server.address','127.0.0.1','--server.port','8501','--server.headless','true']),
             (5000,[sys.executable,'-m','mlflow','ui','--backend-store-uri','sqlite:///mlflow.db','--host','127.0.0.1','--port','5000'])]
    evidence = []
    try:
        for port, command in specs:
            if not alive(port):
                handle = (ROOT/f'deliverables/evidence/service_{port}.log').open('w',encoding='utf-8')
                handles.append(handle)
                processes.append(subprocess.Popen(command,cwd=ROOT,stdout=handle,stderr=subprocess.STDOUT,creationflags=flags))
            for _ in range(120):
                if alive(port):
                    break
                time.sleep(.5)
            else:
                raise RuntimeError(f'Local service {port} did not start')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chrome',headless=True)
            page = browser.new_page(viewport={'width':1366,'height':960},device_scale_factor=1.5)
            page.goto('http://127.0.0.1:8501',wait_until='domcontentloaded',timeout=120000)
            for slug, label, title in PAGES:
                page.locator('[data-testid="stSidebar"]').get_by_text(label,exact=True).click(timeout=60000)
                page.get_by_role('heading',name=title,exact=True).wait_for(timeout=180000)
                page.wait_for_timeout(2000)
                page.locator('[data-testid="stMain"]').evaluate('(element) => element.scrollTo(0, 0)')
                # Wait for the actual Plotly rendering, without changing application content.
                if slug not in ('data_mlops', 'about'):
                    page.locator('.js-plotly-plot').first.wait_for(timeout=120000)
                page.screenshot(path=str(OUT/f'{slug}.png'),full_page=False)
                main = page.locator('[data-testid="stMain"]').first
                box = main.bounding_box()
                clip = {'x':box['x']+12,'y':max(box['y'],0)+48,
                        'width':min(box['width']-24,1366-box['x']-12),'height':760}
                page.screenshot(path=str(OUT/f'{slug}_detail.png'),clip=clip)
                evidence.append(dict(file=f'{slug}.png',page=label,url=page.url,title=title,captured_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
                if slug == 'data_mlops':
                    page.get_by_text('Offline feature drift',exact=True).scroll_into_view_if_needed()
                    page.wait_for_timeout(1200)
                    page.screenshot(path=str(OUT/'data_drift_monitoring.png'),full_page=False)
                    evidence.append(dict(file='data_drift_monitoring.png',page=label,
                                         description='Actual Offline feature drift section in the local dashboard',
                                         captured_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
            page.goto('http://127.0.0.1:5000/#/experiments/1',wait_until='domcontentloaded',timeout=120000)
            page.get_by_text('Model training',exact=True).click(timeout=90000)
            page.get_by_text('Retrospective',exact=False).first.wait_for(timeout=90000)
            page.mouse.click(1564,36)  # close the optional assistant pane
            search=page.locator('input[placeholder*="metrics.rmse"]')
            if search.count():
                search.fill("tags.tracking_mode = 'retrospective'")
                search.press('Enter')
            page.wait_for_timeout(4000)
            page.screenshot(path=str(OUT/'mlflow_experiments.png'),full_page=False)
            evidence.append(dict(file='mlflow_experiments.png',page='Actual MLflow experiment',url=page.url,
                                 description='Nine retrospective current-import evaluations; three separate registry-packaging runs also exist'))
            browser.close()
        (ROOT/'deliverables/evidence/screenshots.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        print(f'Captured {len(evidence)} actual application/MLflow screens plus seven detail views.')
    finally:
        for process in processes:
            if process.poll() is None:
                if os.name == 'nt':
                    subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
                else:
                    process.terminate()
        for handle in handles:
            handle.close()


if __name__=='__main__':
    main()
