"""Check the user-provided public Streamlit deployment in a fresh browser session."""
import json
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'
URL='https://agromargin-lk.streamlit.app/'
PAGES=[('Overview','Market overview','overview'),
       ('Price Forecasting','Vegetable price forecasting','price_forecasting'),
       ('Price Risk Analysis','Price uncertainty analysis','price_risk_analysis'),
       ('Explainable AI','Model explainability','explainable_ai'),
       ('Vegetable Comparison','Vegetable comparison','vegetable_comparison'),
       ('Model Performance','Model evaluation','model_performance'),
       ('Data & MLOps','Data provenance and model lifecycle','data_mlops'),
       ('About','About AgroMargin-LK','about')]


def main():
    OUT.joinpath('screenshots').mkdir(parents=True,exist_ok=True)
    results={'url':URL,'checked_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'pages':[]}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':1366,'height':960},device_scale_factor=1.25)
        page=context.new_page()
        try:
            response=page.goto(URL,wait_until='domcontentloaded',timeout=120000)
            results['http_status']=response.status if response else None
            page.wait_for_timeout(10000)
            results['title']=page.title()
            frame_info=[]
            app_frame=None
            for frame in page.frames:
                try:
                    body=frame.locator('body').inner_text(timeout=5000)
                    frame_info.append({'url':frame.url,'text_start':body[:1000]})
                    if 'Market overview' in body and 'Overview' in body:
                        app_frame=frame
                except Exception as exc:
                    frame_info.append({'url':frame.url,'error':str(exc)[:300]})
            results['frames']=frame_info
            if app_frame is None: app_frame=page.main_frame
            results['initial_text']=app_frame.locator('body').inner_text(timeout=30000)[:6000]
            page.screenshot(path=str(OUT/'screenshots'/'deployed_initial.png'),full_page=True)
            for label,heading,slug in PAGES:
                entry={'page':label,'expected_heading':heading}
                try:
                    radio=app_frame.get_by_role('radio',name=label,exact=True)
                    if label!='Overview': radio.check(force=True,timeout=30000)
                    app_frame.get_by_role('heading',name=heading,exact=True).wait_for(timeout=60000)
                    page.wait_for_timeout(1200)
                    page.screenshot(path=str(OUT/'screenshots'/f'deployed_{slug}.png'),full_page=False)
                    entry.update(status='verified',heading=heading)
                except Exception as exc:
                    entry.update(status='failed',error=str(exc)[:1200],
                                 visible_text=page.locator('body').inner_text(timeout=10000)[:3000])
                results['pages'].append(entry)
                if entry['status']!='verified':break
        except Exception as exc:
            results.update(status='navigation_failed',error=str(exc)[:2000])
            if page:
                try: results['page_text']=page.locator('body').inner_text(timeout=10000)[:6000]
                except Exception: pass
        else:
            results['status']='verified_all_eight_pages' if len(results['pages'])==8 and all(x['status']=='verified' for x in results['pages']) else 'partially_verified'
        finally:
            browser.close()
    (OUT/'evidence'/'live_deployment_verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in results.items() if k!='initial_text'},indent=2))
    if results.get('status')!='verified_all_eight_pages': raise SystemExit(1)


if __name__=='__main__':main()
