"""MLflow wrapper preserves the repository's transformations and blending."""
import joblib
import mlflow.pyfunc
import pandas as pd


class ForecastWrapper(mlflow.pyfunc.PythonModel):
    def __init__(self, kind):
        self.kind = kind

    def load_context(self, context):
        self.bundle = joblib.load(context.artifacts['bundle'])

    def predict(self, context, model_input, params=None):
        from src.models.inference import predict_ebm, predict_ngboost, predict_distribution
        if self.kind == 'ebm':
            return predict_ebm(self.bundle, model_input)
        if self.kind == 'ngboost':
            return predict_ngboost(self.bundle, model_input)
        return pd.DataFrame(predict_distribution(self.bundle, model_input))
