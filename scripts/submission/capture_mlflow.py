"""Capture the actual MLflow model-training table rather than its GenAI landing view."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1000},device_scale_factor=1.5)
        page.goto('http://127.0.0.1:5000/#/experiments/1',wait_until='domcontentloaded')
        page.get_by_text('Model training',exact=True).click(timeout=90000)
        page.get_by_text('Retrospective',exact=False).first.wait_for(timeout=90000)
        page.mouse.click(1564,36)  # close the optional assistant pane; actual UI interaction
        search=page.locator('input[placeholder*="metrics.rmse"]')
        if search.count():
            search.fill("tags.tracking_mode = 'retrospective'")
            search.press('Enter')
        page.wait_for_timeout(2500)
        page.screenshot(path=str(ROOT/'deliverables/screenshots/mlflow_experiments.png'))
        (ROOT/'deliverables/evidence/mlflow_capture_url.txt').write_text(page.url,encoding='utf-8')
        print('Captured actual MLflow training runs:',page.url)
        browser.close()


if __name__=='__main__':main()
