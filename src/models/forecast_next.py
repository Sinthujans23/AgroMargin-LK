import pandas as pd

from config import RESULTS_DIR
from forecast_service import ForecastService


print("=" * 75)
print("AGROMARGIN-LK - NEXT PERIOD FORECAST")
print("=" * 75)

service = ForecastService()

products = service.history[
    "product_code"
].unique()

results = []
failures = []

for code in products:

    try:

        forecast = service.forecast(
            code,
            confidence=90
        )

        results.append({
            key: value
            for key, value in forecast.items()
            if key not in [
                "explanation",
                "features"
            ]
        })

    except ValueError as error:

        failures.append({
            "product_code": code,
            "reason": str(error)
        })


summary = pd.DataFrame(results)

summary.to_csv(
    RESULTS_DIR / "next_period_forecasts.csv",
    index=False
)

pd.DataFrame(
    failures,
    columns=["product_code", "reason"]
).to_csv(
    RESULTS_DIR / "forecast_unavailable.csv",
    index=False
)

print("\nTotal vegetables:", len(products))

print("Successful forecasts:", len(results))

print("Unavailable forecasts:", len(failures))

if not summary.empty:

    print("\nFORECAST RESULTS")

    print(
        summary[
            [
                "commodity",
                "reporting_period",
                "previous_price",
                "ngboost_prediction",
                "ebm_prediction",
                "lower_bound",
                "upper_bound",
                "increase_probability",
                "uncertainty_level"
            ]
        ].round(2).to_string(index=False)
    )

if failures:

    print("\nUNAVAILABLE FORECASTS")

    print(
        pd.DataFrame(failures)
        .to_string(index=False)
    )

print("\nForecast generation completed.")
