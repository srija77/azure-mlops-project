"""
Azure ML Managed Online Endpoint — Scoring Script

Loads the XGBoost model from Azure ML registry and serves predictions.
Deployed as a managed online endpoint in Azure ML.
"""

import json
import logging
import os
import numpy as np
import mlflow

logger = logging.getLogger(__name__)

model = None


def init():
    """Called when the endpoint is deployed or restarted."""
    global model
    model_path = os.path.join(os.getenv("AZUREML_MODEL_DIR"), "model")
    model = mlflow.pyfunc.load_model(model_path)
    logger.info(f"Model loaded from {model_path}")


def run(raw_data):
    """Called for each prediction request."""
    try:
        data = json.loads(raw_data)
        features = np.array(data["features"])
        if features.ndim == 1:
            features = features.reshape(1, -1)

        predictions = model.predict(features).tolist()

        return json.dumps({
            "predictions": predictions,
            "count": len(predictions),
        })
    except Exception as e:
        logger.error(f"Prediction error: {e}")
        return json.dumps({"error": str(e)})
