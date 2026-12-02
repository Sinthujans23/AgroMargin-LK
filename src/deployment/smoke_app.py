"""Exercise all eight pages, or a clean clone's session-upload startup screen."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
PAGES = ['Overview', 'Price Forecasting', 'Price Risk Analysis', 'Explainable AI',
         'Vegetable Comparison', 'Model Performance', 'Data & MLOps', 'About']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect-missing', action='store_true')
    args = parser.parse_args()
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=180).run()
    if app.exception:
        raise RuntimeError('Dashboard startup raised an exception')
    if args.expect_missing:
        if app.sidebar.radio or not any('Upload-based university demonstration' in item.value for item in app.info):
            raise RuntimeError('Expected explicit upload demonstration screen without automatic forecasts')
        if len(app.get('file_uploader')) != 2:
            raise RuntimeError('Expected separate CSV and trusted model-only ZIP inputs')
        print('Clean-clone session-upload screen verified; automatic public inference was not run.')
        return
    if app.error:
        raise RuntimeError('Dashboard startup reported a required resource failure')
    for page in PAGES:
        app.sidebar.radio[0].set_value(page).run()
        if app.exception or app.error:
            raise RuntimeError('Dashboard page failed: ' + page)
    print('All eight dashboard pages verified with trusted artifacts.')


if __name__ == '__main__':
    main()
