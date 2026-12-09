import sys
from pathlib import Path
import json
import copy

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(
    0, str(ROOT / "src/models")
)

from forecast_service import ForecastService
from future_features import period_label


st.set_page_config(
    page_title="AgroMargin-LK",
    layout="wide",
    initial_sidebar_state="expanded"
)


@st.cache_resource
def load_service():
    from src.deployment.artifacts import require_artifacts, inventory
    from src.deployment.bootstrap import provision_if_needed
    if any(r['required'] and r['status'] != 'verified' for r in inventory(ROOT)):
        try:
            settings = dict(st.secrets.get('deployment', {}))
        except FileNotFoundError:
            settings = {}
        provision_if_needed(settings, ROOT)
    require_artifacts(ROOT)
    return ForecastService()


def deployment_settings():
    try:
        return dict(st.secrets.get('deployment', {}))
    except FileNotFoundError:
        return {}


@st.cache_resource
def load_official_service(_settings):
    from src.deployment.dataset import official_history
    from src.deployment.model_bundle import provision_models
    # _settings is never displayed/logged. A verified cached snapshot is reused
    # on disk, but the explicit public-use gate is checked first on startup.
    history_bytes = official_history(_settings, ROOT)
    provision_models(_settings, ROOT)
    return ForecastService(history_bytes=history_bytes, history_source='official_dcs')


@st.cache_data
def load_csv(path):
    try:
        return pd.read_csv(ROOT / path)
    except (OSError, ValueError):
        st.error(f'Required dashboard resource is unavailable or invalid: {path}. See DEPLOYMENT.md.')
        st.stop()


def optional_json(path):
    try:
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def optional_drift():
    try:
        drift = pd.read_csv(ROOT / 'results/monitoring/data_drift_report.csv')
        if not {'psi', 'feature', 'drift_category', 'context'}.issubset(drift.columns):
            return None
        drift['psi'] = pd.to_numeric(drift['psi'], errors='raise')
        return drift if np.isfinite(drift['psi']).all() else None
    except (OSError, ValueError):
        return None


def money(value):
    return f"LKR {value:,.2f}"


def chart(fig):

    fig.update_layout(
        template="plotly_white",
        margin=dict(l=20, r=20, t=40, b=20),
        font=dict(family="Arial", size=13),
        hovermode="closest"
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )


try:
    settings = deployment_settings()
    default_mode = 'local' if (ROOT/'data/processed/vegetables_2017_2026.csv').is_file() or settings.get('public_data_permission_confirmed') is True else 'upload'
    dataset_mode = settings.get('dataset_mode', default_mode)
    if dataset_mode == 'upload' or '_demo_service' in st.session_state:
        from src.deployment.demo import upload_service
        service = upload_service()
    elif dataset_mode == 'dcs':
        if settings.get('official_source_use_confirmed') is not True:
            raise ValueError('Official-source public processing/display permission is not confirmed; use session upload mode.')
        service = load_official_service(settings)
    elif dataset_mode == 'release':
        from src.deployment.bootstrap import require_release_permission
        require_release_permission(settings)
        service = load_service()
    elif dataset_mode == 'local':
        service = load_service()
    else:
        raise ValueError('dataset_mode must be release, upload, dcs or local')

except Exception as error:

    st.error('Forecasting cannot start because required release artifacts or compatible dependencies are unavailable.')
    st.error(str(error) if isinstance(error, (ValueError, FileNotFoundError)) else 'Check release files and production requirements using src/deployment/validate.py.')
    st.info('See DEPLOYMENT.md for approved artifact delivery, or use authorized files for a private session demonstration below.')
    from src.deployment.demo import upload_service
    service = upload_service()

upload_demo = service.history_source == 'session_upload'

from src.deployment.artifacts import CORE, inventory
resource_failures = [row['path'] for row in inventory(ROOT)
                     if row['required'] and row['path'] not in CORE and row['status'] != 'verified']
if resource_failures:
    st.error('Required dashboard resource integrity failed: ' + ', '.join(resource_failures))
    st.stop()


history = service.history.copy()

latest_period = int(
    history["period_index"].max()
)

forecast_period = period_label(
    latest_period + 1
)

products = (
    history[
        ["product_code", "commodity"]
    ]
    .drop_duplicates()
    .sort_values("commodity")
)

product_names = dict(
    zip(
        products["product_code"],
        products["commodity"]
    )
)

TARGET = "retail_price_lkr"

BLUE = "#25476D"


# ------------------------------
# SIDEBAR
# ------------------------------

st.sidebar.title("AgroMargin-LK")

st.sidebar.caption(
    "Vegetable Retail Price Intelligence"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Price Forecasting",
        "Price Risk Analysis",
        "Explainable AI",
        "Vegetable Comparison",
        "Model Performance",
        "Data & MLOps",
        "About"
    ]
)

st.sidebar.divider()

st.sidebar.caption("Latest dataset period")

st.sidebar.write(
    period_label(latest_period)
)

st.sidebar.caption("Next dataset forecast")

st.sidebar.write(forecast_period)

st.sidebar.caption(
    "Source: Department of Census and Statistics, Sri Lanka"
)

st.sidebar.markdown(
    "[Official data source]"
    "(https://www.statistics.gov.lk/DashBoard/Prices/)"
)


# ------------------------------
# SHARED INPUTS
# ------------------------------

def select_product(key):

    return st.selectbox(
        "Select vegetable",
        options=list(product_names),
        format_func=lambda code:
            product_names[code],
        key=key
    )


def get_forecast(code, confidence=90):

    try:

        return cached_forecast(
            code,
            confidence=confidence
        )

    except ValueError as error:

        st.warning(str(error))
        st.stop()


@st.cache_data(show_spinner=False)
def cached_public_forecast(code, confidence=90):
    return service.forecast(code, confidence=confidence)


def cached_forecast(code, confidence=90):
    if upload_demo:
        cache = st.session_state.setdefault('_demo_forecasts', {})
        key = (code, confidence)
        if key not in cache:
            cache[key] = service.forecast(code, confidence=confidence)
        return copy.deepcopy(cache[key])
    return cached_public_forecast(code, confidence)


@st.cache_data(show_spinner="Building recursive forecasts…")
def cached_public_recursive_forecast(code, confidence, end_period):
    return service.forecast_until(code, end_period, confidence=confidence)


def cached_recursive_forecast(code, confidence, end_period):
    if upload_demo:
        cache = st.session_state.setdefault('_demo_recursive_forecasts', {})
        key = (code, confidence, int(end_period))
        if key not in cache:
            cache[key] = service.forecast_until(
                code, end_period, confidence=confidence
            )
        return copy.deepcopy(cache[key])
    return cached_public_recursive_forecast(code, confidence, int(end_period))


def forecast_table():

    rows = []

    for code in product_names:

        try:

            result = cached_forecast(code)

            rows.append({
                "Vegetable":
                    result["commodity"],
                "Previous Price":
                    result["previous_price"],
                "Forecast":
                    result["ngboost_prediction"],
                "Change (%)":
                    result["predicted_change_pct"],
                "Increase Probability (%)":
                    result["increase_probability"],
                "Lower Bound":
                    result["lower_bound"],
                "Upper Bound":
                    result["upper_bound"],
                "Uncertainty":
                    result["uncertainty_level"]
            })

        except ValueError:
            continue

    return pd.DataFrame(rows)


st.caption(
    "Historical dataset snapshot — not a live market feed"
)


# ------------------------------
# OVERVIEW
# ------------------------------

if page == "Overview":

    st.title("Market overview")

    st.write(
        "Machine learning-based vegetable retail "
        "price forecasting and uncertainty analysis."
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Vegetable varieties",
        len(product_names)
    )

    b.metric(
        "Historical records",
        f"{len(history):,}"
    )

    c.metric(
        "Available prices",
        f"{history[TARGET].count():,}"
    )

    d.metric(
        "Test MAE",
        "LKR 29.61"
    )

    st.subheader("Market price outlook")

    summary = forecast_table()

    if summary.empty:

        st.warning("No forecasts available.")

    else:

        fig = px.bar(
            summary.sort_values("Change (%)"),
            x="Change (%)",
            y="Vegetable",
            orientation="h",
            color="Change (%)",
            color_continuous_scale="RdBu",
            color_continuous_midpoint=0,
            title="Predicted price changes (%)"
        )

        fig.update_layout(height=650)

        chart(fig)

        st.dataframe(
            summary.round(2),
            width="stretch",
            hide_index=True
        )

        st.download_button(
            "Download forecast summary",
            summary.to_csv(index=False),
            "forecast_summary.csv",
            "text/csv"
        )


# ------------------------------
# PRICE FORECASTING
# ------------------------------

elif page == "Price Forecasting":

    st.title("Vegetable price forecasting")

    left, right = st.columns(2)

    with left:
        code = select_product("forecast_product")

    with right:
        confidence = st.selectbox(
            "Prediction interval level",
            [80, 90, 95],
            index=1
        )

    december_period = (latest_period // 48) * 48 + 47
    end_options = list(range(latest_period + 1, december_period + 1))
    if not end_options:
        end_options = list(range(latest_period + 1, latest_period + 5))
    forecast_end = st.selectbox(
        "Forecast through",
        options=end_options,
        index=len(end_options) - 1,
        format_func=period_label,
    )
    forecast_path = cached_recursive_forecast(
        code, confidence, forecast_end
    )
    result = forecast_path[-1]

    st.caption(
        f"Recursive forecast: {period_label(latest_period + 1)} through "
        f"{result['reporting_period']}"
    )
    st.caption(
        f"Based on the dataset ending {period_label(latest_period)}. "
        "After the first step, each NGBoost point forecast is fed into the "
        "next step as if it were an observed price. Forecast error can accumulate. "
        "Displayed intervals are conditional one-step intervals and do not capture "
        "that accumulated error. This is not live pricing."
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Previous price",
        money(result["previous_price"])
    )

    b.metric(
        "NGBoost forecast",
        money(result["ngboost_prediction"]),
        f"{result['predicted_change_pct']:+.2f}%"
    )

    c.metric(
        "EBM forecast",
        money(result["ebm_prediction"])
    )

    d.metric(
        "Increase probability",
        f"{result['increase_probability']:.2f}%"
    )

    st.subheader("Historical trend and forecast")

    periods = st.slider(
        "Historical reporting periods",
        12, 96, 48, 12
    )

    selected = history[
        history["product_code"] == code
    ].sort_values(
        "period_index"
    ).tail(periods)

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=selected["period_index"],
            y=selected[TARGET],
            customdata=selected["reporting_period"],
            mode="lines",
            name="Observed price",
            connectgaps=False,
            line=dict(color=BLUE),
            hovertemplate=(
                "%{customdata}<br>"
                "LKR %{y:.2f}<extra></extra>"
            )
        )
    )

    targets = [item["period_index"] for item in forecast_path]

    fig.add_trace(
        go.Scatter(
            x=targets,
            y=[item["ngboost_prediction"] for item in forecast_path],
            mode="lines+markers",
            name="NGBoost point forecast",
            marker=dict(
                size=12,
                color="#25476D",
                symbol="diamond"
            )
        )
    )

    medians = [item["probabilistic_median"] for item in forecast_path]

    fig.add_trace(
        go.Scatter(
            x=targets,
            y=medians,
            mode="lines+markers",
            name="Probabilistic median",
            marker=dict(
                size=10,
                color="#64748B"
            ),
            customdata=[
                [item["lower_bound"], item["upper_bound"], item["reporting_period"]]
                for item in forecast_path
            ],
            error_y=dict(type="data", symmetric=False,
                         array=[item["upper_bound"] - item["probabilistic_median"] for item in forecast_path],
                         arrayminus=[item["probabilistic_median"] - item["lower_bound"] for item in forecast_path],
                         thickness=1),
            hovertemplate="%{customdata[2]}<br>Median LKR %{y:.2f}<br>Interval LKR %{customdata[0]:.2f}–%{customdata[1]:.2f}<extra></extra>",
        )
    )

    forecast_frame = pd.DataFrame([{
        "Reporting period": item["reporting_period"],
        "NGBoost forecast (LKR/kg)": item["ngboost_prediction"],
        "EBM forecast (LKR/kg)": item["ebm_prediction"],
        f"{confidence}% lower bound": item["lower_bound"],
        "Probabilistic median (LKR/kg)": item["probabilistic_median"],
        f"{confidence}% upper bound": item["upper_bound"],
        "Increase probability (%)": item["increase_probability"],
    } for item in forecast_path])
    st.subheader("Recursive forecast by reporting period")
    st.dataframe(forecast_frame.round(2), hide_index=True, use_container_width=True)
    st.download_button(
        "Download recursive forecast CSV",
        forecast_frame.to_csv(index=False).encode("utf-8"),
        file_name=f"{code}_recursive_forecast_{period_label(forecast_end)}.csv",
        mime="text/csv",
    )

    tick_values = list(
        selected["period_index"].iloc[::8]
    ) + targets

    fig.update_xaxes(
        tickmode="array",
        tickvals=tick_values,
        ticktext=[
            period_label(int(p))
            for p in tick_values
        ]
    )

    fig.update_yaxes(
        title="Retail price (LKR/kg)"
    )

    chart(fig)

    median = result["probabilistic_median"]

    st.subheader(
        f"{confidence}% prediction interval"
    )

    a, b, c = st.columns(3)

    a.metric(
        "Lower bound",
        money(result["lower_bound"])
    )

    b.metric(
        "Probabilistic median",
        money(median)
    )

    c.metric(
        "Upper bound",
        money(result["upper_bound"])
    )

    st.caption(
        "The interval belongs to a separate "
        "probabilistic NGBoost model. "
        "It is not centered on the primary "
        "point forecast."
    )

    with st.expander("Model input features"):

        st.dataframe(
            result["features"].T.astype(str),
            width="stretch"
        )


# ------------------------------
# PRICE RISK ANALYSIS
# ------------------------------

elif page == "Price Risk Analysis":

    st.title("Price uncertainty analysis")

    code = select_product("risk_product")

    result = get_forecast(code)

    a, b, c = st.columns(3)

    a.metric(
        "Uncertainty level",
        result["uncertainty_level"]
    )

    b.metric(
        "Relative interval width",
        f"{result['relative_interval_width_pct']:.2f}%"
    )

    c.metric(
        "Price increase probability",
        f"{result['increase_probability']:.2f}%"
    )

    probability = result[
        "increase_probability"
    ]

    fig = go.Figure(
        go.Pie(
            labels=[
                "Price increase",
                "No price increase"
            ],
            values=[
                probability,
                100 - probability
            ],
            hole=0.65,
            marker=dict(
                colors=[
                    "#25476D",
                    "#CBD5E1"
                ]
            )
        )
    )

    chart(fig)

    intervals = []

    for level in [80, 90, 95]:

        forecast = get_forecast(
            code, level
        )

        intervals.append({
            "Interval Level": f"{level}%",
            "Lower Bound":
                forecast["lower_bound"],
            "Upper Bound":
                forecast["upper_bound"],
            "Width":
                forecast["upper_bound"]
                - forecast["lower_bound"]
        })

    st.dataframe(
        pd.DataFrame(intervals).round(2),
        hide_index=True,
        width="stretch"
    )

    st.info(
        "Uncertainty categories are heuristic "
        "labels based on relative interval width. "
        "They are not trained risk classifications."
    )

    st.caption(
        "Increase probability is estimated by "
        "the uncalibrated probabilistic model."
    )


# ------------------------------
# EXPLAINABLE AI
# ------------------------------

elif page == "Explainable AI":

    st.title("Model explainability")

    local, global_tab, ngb_tab, shap_tab = st.tabs([
        "Local EBM explanation",
        "Global EBM explanation",
        "NGBoost sensitivity",
        "SHAP forecast explanation"
    ])

    with local:

        code = select_product("xai_product")

        result = get_forecast(code)

        explanation = result["explanation"]

        a, b = st.columns(2)

        a.metric(
            "Model reference price",
            money(explanation["base_price"])
        )

        b.metric(
            "EBM predicted price",
            money(explanation["predicted_price"])
        )

        contributions = explanation[
            "contributions"
        ].copy()

        top = contributions.head(12)

        fig = px.bar(
            top.sort_values(
                "Price_Contribution_LKR"
            ),
            x="Price_Contribution_LKR",
            y="Feature",
            orientation="h",
            color="Direction",
            color_discrete_map={
                "Increase": "#25476D",
                "Decrease": "#B45353",
                "Neutral": "#94A3B8"
            },
            title="Feature contributions"
        )

        chart(fig)

        st.dataframe(
            contributions.round(4),
            hide_index=True,
            width="stretch"
        )

        st.caption(
            "Contributions are proportional "
            "allocations of EBM log-return effects "
            "to the price scale. They are not "
            "causal effects or SHAP values."
        )

    with global_tab:

        importance = load_csv(
            "results/explainability/"
            "ebm_global_importance.csv"
        )

        fig = px.bar(
            importance.head(15).sort_values(
                "Importance_pct"
            ),
            x="Importance_pct",
            y="Feature",
            orientation="h",
            color_discrete_sequence=[BLUE]
        )

        chart(fig)

        shapes = sorted(
            (
                ROOT / "results/explainability"
            ).glob("shape_*.png")
        )

        if shapes:

            selected_shape = st.selectbox(
                "Feature shape function",
                shapes,
                format_func=lambda p:
                    p.stem.replace("shape_", "")
            )

            st.image(str(selected_shape))

    with ngb_tab:

        importance = load_csv(
            "results/explainability/"
            "ngboost_permutation_importance.csv"
        )

        fig = px.bar(
            importance.head(15).sort_values(
                "MAE_Increase"
            ),
            x="MAE_Increase",
            y="Feature",
            orientation="h",
            error_x="Importance_Std",
            color_discrete_sequence=[BLUE]
        )

        chart(fig)

        st.caption(
            "Lag 1 is the hybrid forecasting "
            "anchor. Its importance includes "
            "the persistence component. "
            "Correlated features limit causal "
            "interpretation."
        )

    with shap_tab:

        st.markdown(
            "SHAP attributes the NGBoost point forecast across its input "
            "features. Select a vegetable and calculate an on-demand local "
            "explanation plus a small historical global summary."
        )
        shap_code = select_product("shap_product")
        shap_forecast = get_forecast(shap_code)
        selection_key = (
            id(service),
            shap_code,
            shap_forecast["period_index"],
        )

        if st.button("Calculate SHAP values", key="calculate_shap"):
            with st.spinner("Calculating SHAP values for the NGBoost forecast…"):
                try:
                    st.session_state["shap_result"] = service.explain_shap(
                        shap_forecast["features"],
                        global_samples=6,
                    )
                    st.session_state["shap_selection"] = selection_key
                except Exception as error:
                    st.session_state.pop("shap_result", None)
                    st.session_state.pop("shap_selection", None)
                    st.error(
                        "SHAP explanation could not be calculated: "
                        + (str(error) if isinstance(error, (ValueError, ImportError)) else type(error).__name__)
                    )

        explanation = st.session_state.get("shap_result")
        if explanation is not None and st.session_state.get("shap_selection") == selection_key:
            metric_a, metric_b, metric_c = st.columns(3)
            metric_a.metric("SHAP baseline", money(explanation["base_value_lkr"]))
            metric_b.metric("NGBoost forecast", money(explanation["prediction_lkr"]))
            metric_c.metric(
                "Reconstructed forecast",
                money(explanation["reconstructed_lkr"]),
            )

            contributions = explanation["local"].head(12).sort_values(
                "SHAP_Value_LKR"
            )
            local_fig = px.bar(
                contributions,
                x="SHAP_Value_LKR",
                y="Feature",
                orientation="h",
                color="Direction",
                color_discrete_map={
                    "Raises forecast": "#25476D",
                    "Lowers forecast": "#B45353",
                    "No change": "#94A3B8",
                },
                title="Local SHAP contributions to this forecast",
                labels={"SHAP_Value_LKR": "SHAP contribution (LKR/kg)"},
            )
            chart(local_fig)
            st.dataframe(
                explanation["local"].round(4),
                hide_index=True,
                width="stretch",
            )

            global_importance = explanation["global"].head(15).sort_values(
                "Mean_Absolute_SHAP_LKR"
            )
            global_fig = px.bar(
                global_importance,
                x="Mean_Absolute_SHAP_LKR",
                y="Feature",
                orientation="h",
                color_discrete_sequence=[BLUE],
                title="Global SHAP importance on historical reference rows",
                labels={"Mean_Absolute_SHAP_LKR": "Mean |SHAP| (LKR/kg)"},
            )
            chart(global_fig)
            st.caption(
                f"Reference: {explanation['background_rows']} prior-only feature rows "
                f"from the training era; global summary covers "
                f"{explanation['global_rows_explained']} rows. SHAP contributions "
                "explain model output; they are not causal effects. Correlated lag "
                "and rolling features can share or redistribute attribution."
            )
        else:
            st.info(
                "SHAP runs only when requested because model-agnostic explanations "
                "require extra model evaluations."
            )


# ------------------------------
# VEGETABLE COMPARISON
# ------------------------------

elif page == "Vegetable Comparison":

    st.title("Vegetable comparison")

    codes = st.multiselect(
        "Select vegetables",
        options=list(product_names),
        default=list(product_names)[:3],
        format_func=lambda code:
            product_names[code]
    )

    if not codes:

        st.info("Select at least one vegetable.")
        st.stop()

    selected = history[
        history["product_code"].isin(codes)
    ].sort_values("period_index")

    fig = px.line(
        selected,
        x="period_index",
        y=TARGET,
        color="commodity",
        title="Historical retail price comparison"
    )

    ticks = sorted(
        selected["period_index"].unique()
    )[::48]

    fig.update_xaxes(
        tickmode="array",
        tickvals=ticks,
        ticktext=[
            period_label(int(p))
            for p in ticks
        ]
    )

    fig.update_yaxes(
        title="Retail price (LKR/kg)"
    )

    chart(fig)

    seasonal = (
        selected.groupby(
            ["commodity", "month"]
        )[TARGET]
        .median()
        .reset_index()
    )

    fig = px.line(
        seasonal,
        x="month",
        y=TARGET,
        color="commodity",
        markers=True,
        title="Historical monthly median prices"
    )

    chart(fig)

    volatility = load_csv(
        "results/eda/price_volatility.csv"
    )

    st.subheader("Historical price volatility")

    st.dataframe(
        volatility,
        hide_index=True,
        width="stretch"
    )


# ------------------------------
# MODEL PERFORMANCE
# ------------------------------

elif page == "Model Performance":

    st.title("Model evaluation")

    st.caption(
        "Held-out test period: "
        "January–September 2026 · 850 records"
    )

    comparison = load_csv(
        "results/final_evaluation/"
        "final_model_comparison.csv"
    )

    metric = st.selectbox(
        "Evaluation metric",
        ["MAE", "RMSE", "R2", "MAPE", "WAPE"]
    )

    ordered = comparison.sort_values(
        metric,
        ascending=(metric == "R2")
    )

    fig = px.bar(
        ordered,
        x=metric,
        y="Model",
        orientation="h",
        color_discrete_sequence=[BLUE]
    )

    chart(fig)

    st.dataframe(
        comparison.round(4),
        hide_index=True,
        width="stretch"
    )

    st.subheader("Probabilistic evaluation")

    intervals = load_csv(
        "results/final_evaluation/"
        "probabilistic_evaluation.csv"
    )

    st.dataframe(
        intervals.round(4),
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Calibration increased test interval "
        "coverage but also increased interval "
        "width and interval scores. "
        "Both versions are reported."
    )

    st.subheader("Vegetable-wise performance")

    st.dataframe(
        load_csv(
            "results/final_evaluation/"
            "vegetable_wise_metrics.csv"
        ),
        hide_index=True,
        width="stretch"
    )


# ------------------------------
# DATA AND MLOPS
# ------------------------------

elif page == "Data & MLOps":

    st.title("Data provenance and model lifecycle")

    a, b, c = st.columns(3)

    a.metric(
        "Dataset records",
        f"{len(history):,}"
    )

    b.metric(
        "Missing prices",
        f"{history[TARGET].isna().sum():,}"
    )

    c.metric(
        "Duplicate keys",
        history.duplicated(
            ["product_code", "period_index"]
        ).sum()
    )

    st.subheader("Dataset information")

    st.write({
        "Source": "DCS Sri Lanka",
        "First period": period_label(
            int(history["period_index"].min())
        ),
        "Last period": period_label(latest_period),
        "Products": len(product_names),
        "Price unit": "LKR/kg",
        "Target": "Retail price"
    })

    st.subheader("Training methodology")

    st.table(
        pd.DataFrame({
            "Stage": [
                "Training",
                "Validation",
                "Final test"
            ],
            "Period": [
                "2017–2024",
                "2025",
                "January–September 2026"
            ],
            "Records": [
                8393,
                1130,
                850
            ]
        })
    )

    st.subheader("Data quality")

    st.dataframe(
        load_csv(
            "reports/vegetable_data_quality.csv"
        ),
        width="stretch",
        hide_index=True
    )

    st.subheader("Lifecycle status")

    from src.deployment.artifacts import inventory
    manifest_path = ROOT / 'artifacts/model_manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        st.metric('Model release', manifest['release_version'])
        st.write({'Dataset version': manifest['dataset']['version'],
                  'Provenance': manifest['dataset']['provenance'],
                  'Source': manifest['dataset']['source_urls'],
                  'Release source commit': manifest['git_commit']})
        try:
            integrity = pd.DataFrame(inventory(ROOT))
            if service.history_source in {'session_upload', 'official_dcs'}:
                integrity.loc[integrity.path.eq('data/processed/vegetables_2017_2026.csv'), 'status'] = (
                    'verified (session upload)' if upload_demo else 'verified (official checksum cache)')
            if service.models_source == 'session_bundle':
                from src.deployment.model_bundle import MODEL_PATHS
                integrity.loc[integrity.path.isin(MODEL_PATHS), 'status'] = 'verified (session model bundle)'
            mandatory = integrity[integrity.required]
            st.metric('Required artifact integrity', 'Verified' if mandatory.status.str.startswith('verified').all() else 'Attention required')
            st.dataframe(integrity, hide_index=True, width='stretch')
        except (ValueError, KeyError) as exc:
            st.error(f'Invalid release manifest: {exc}')
    else:
        st.info('Release manifest has not been generated in this environment.')
    st.subheader('Offline feature drift')
    drift = optional_drift()
    if drift is not None:
        fig = px.bar(drift.sort_values('psi'), x='psi', y='feature', orientation='h',
                     color='drift_category', hover_data=['context'],
                     color_discrete_map={'stable': '#94A3B8', 'moderate': '#527DA5', 'significant': '#172E4D'})
        fig.add_vline(x=.1, line_dash='dash', line_color='#64748B')
        fig.add_vline(x=.25, line_dash='dash', line_color='#B45353')
        chart(fig)
        st.dataframe(drift, hide_index=True, width='stretch')
        st.caption('Training through 2024 vs held-out 2026. PSI thresholds 0.10 / 0.25 are heuristics. '
                   'Time and seasonal composition can shift by design. Drift alone does not prove model degradation; no automatic retraining.')
    else:
        st.info('Optional offline drift report is absent or invalid in this deployment.')
    st.subheader('Experiment tracking and verification evidence')
    for label, relative in [('Verified retrospective experiments', 'artifacts/experiment_summary.json'),
                            ('Latest local pipeline execution', 'results/mlops/pipeline_status.json')]:
        evidence = optional_json(relative)
        if evidence is not None:
            with st.expander(label):
                st.json(evidence)
        else:
            st.caption(f'{label}: no evidence recorded here.')
    st.caption('Local evidence reflects its recorded timestamp. Hosted CI and public deployment are unverified.')

    st.markdown(
        "[GitHub repository]"
        "(https://github.com/Sinthujans23/"
        "AgroMargin-LK)"
    )


# ------------------------------
# ABOUT
# ------------------------------

elif page == "About":

    st.title("About AgroMargin-LK")

    st.write(
        "An explainable and probabilistic "
        "machine learning system for Sri Lankan "
        "vegetable retail price forecasting."
    )

    st.subheader("Machine learning models")

    st.markdown(
        """
        **Optimized EBM**

        Explainable Boosting Machine with
        log-return forecasting.

        **Optimized NGBoost**

        Natural Gradient Boosting with residual
        learning and persistence blending.

        **Probabilistic NGBoost**

        Log-return distribution forecasting
        for prediction intervals and price
        increase probabilities.
        """
    )

    st.subheader("Limitations")

    st.markdown(
        """
        - Historical data snapshot, not live prices.
        - Retail prices only; no farmer profit estimates.
        - One reporting period ahead forecasting.
        - No weather or supply-chain variables.
        - Sudden market shocks may be difficult to predict.
        - Prediction intervals are not guarantees.
        """
    )

    st.subheader("Academic project")

    st.write(
        "CM3720 — Machine Learning\n\n"
        "Faculty of Information Technology\n\n"
        "University of Moratuwa"
    )

