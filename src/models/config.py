from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SPLITS = ROOT / "data/features/splits"

MODEL_DIR = ROOT / "models"
RESULTS_DIR = ROOT / "results/models"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

TARGET = "retail_price_lkr"

CATEGORICAL_FEATURES = [
    "product_code",
    "category"
]

NUMERIC_FEATURES = [
    "month",
    "week_of_month",
    "month_sin",
    "month_cos",
    "trend_index",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_4",
    "lag_8",
    "lag_12",
    "lag_24",
    "lag_48",
    "rolling_mean_4",
    "rolling_mean_12",
    "rolling_std_4",
    "rolling_std_12",
    "rolling_min_4",
    "rolling_max_4",
    "price_change_1",
    "price_change_4",
    "momentum_4"
]

FEATURES = (
    CATEGORICAL_FEATURES
    + NUMERIC_FEATURES
)