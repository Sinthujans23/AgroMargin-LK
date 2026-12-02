from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]

APP = ROOT / "dashboard/app.py"


def test_dashboard_loads():

    app = AppTest.from_file(
        str(APP),
        default_timeout=120
    )

    app.run()

    assert not app.exception


def test_forecasting_page():

    app = AppTest.from_file(
        str(APP),
        default_timeout=120
    )

    app.run()

    app.sidebar.radio[0].set_value(
        "Price Forecasting"
    ).run()

    assert not app.exception


def test_all_dashboard_pages():

    app = AppTest.from_file(
        str(APP),
        default_timeout=120
    )

    app.run()

    pages = [
        "Price Risk Analysis",
        "Explainable AI",
        "Vegetable Comparison",
        "Model Performance",
        "Data & MLOps",
        "About"
    ]

    for page in pages:

        app.sidebar.radio[0].set_value(
            page
        ).run()

        assert not app.exception, page
