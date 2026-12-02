"""Exercise all eight pages, or a clean clone's explicit missing-artifact screen."""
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
        if not app.error or app.sidebar.radio:
            raise RuntimeError('Expected explicit missing-artifact startup screen')
        print('Clean-clone startup error screen verified; inference integration was not run.')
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
