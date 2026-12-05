"""Capture the recorded public GitHub Actions run in a fresh browser context."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'


def main():
    status=json.loads((ROOT/'reports/ci_status.json').read_text(encoding='utf-8'))
    url=status['url']
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':1600,'height':1100},device_scale_factor=1.25)
        page=context.new_page()
        response=page.goto(url,wait_until='domcontentloaded',timeout=90000)
        page.wait_for_timeout(6000)
        page.screenshot(path=str(OUT/'screenshots/github_actions.png'),full_page=True)
        evidence={'url':url,'http_status':response.status if response else None,
                  'title':page.title(),'captured_at':__import__('time').strftime('%Y-%m-%dT%H:%M:%SZ',__import__('time').gmtime()),
                  'recorded_run_commit':status['commit'],'jobs':status['jobs']}
        (OUT/'evidence/github_actions_capture.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        browser.close()
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':main()
