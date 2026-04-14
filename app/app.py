import os
import time
import logging
import requests
import psycopg2
import numpy as np
from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Prometheus metrics ──────────────────────────────────────
REQUEST_COUNT = Counter("inference_requests_total", "Total inference requests")
REQUEST_LATENCY = Histogram("inference_latency_seconds", "Inference latency")

# ── Configuration (from environment / secrets) ───────────────
AZUREML_ENDPOINT_URL = os.getenv("AZUREML_ENDPOINT_URL", "")
AZUREML_ENDPOINT_KEY = os.getenv("AZUREML_ENDPOINT_KEY", "")
MODEL_NAME = os.getenv("MLFLOW_MODEL_NAME", "xgboost-gmr")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_USER = os.getenv("POSTGRES_USER", "mlops")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "mlops")
POSTGRES_DB = os.getenv("POSTGRES_DB", "mlops")


def get_db_connection():
    """Create a PostgreSQL connection."""
    return psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        dbname=POSTGRES_DB,
    )


def init_db():
    """Create predictions table if it doesn't exist."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id SERIAL PRIMARY KEY,
                model_name VARCHAR(100),
                prediction FLOAT,
                latency_ms FLOAT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        cur.close()
        conn.close()
        logger.info("Database initialized")
    except Exception as e:
        logger.warning(f"Could not initialize database: {e}")


@app.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "model_name": MODEL_NAME,
        "endpoint_configured": bool(AZUREML_ENDPOINT_URL),
    })


@app.route("/predict", methods=["POST"])
def predict():
    REQUEST_COUNT.inc()
    start = time.time()

    if not AZUREML_ENDPOINT_URL:
        return jsonify({"error": "Azure ML endpoint not configured"}), 503

    try:
        # Get features from request or generate sample
        data = request.get_json(silent=True)
        if data and "features" in data:
            features = data["features"]
        else:
            features = np.random.rand(1, 39).tolist()

        # Call Azure ML managed endpoint
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {AZUREML_ENDPOINT_KEY}",
        }
        payload = {"features": features}

        response = requests.post(
            AZUREML_ENDPOINT_URL,
            headers=headers,
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        result = response.json()

        latency_ms = (time.time() - start) * 1000
        REQUEST_LATENCY.observe(latency_ms / 1000)

        prediction = result.get("predictions", [None])[0]

        # Store prediction in PostgreSQL
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO predictions (model_name, prediction, latency_ms) VALUES (%s, %s, %s)",
                (MODEL_NAME, prediction, latency_ms),
            )
            conn.commit()
            cur.close()
            conn.close()
        except Exception as e:
            logger.warning(f"Could not store prediction: {e}")

        return jsonify({
            "model": MODEL_NAME,
            "prediction": round(prediction, 2) if prediction else None,
            "latency_ms": round(latency_ms, 1),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": "text/plain"}


# ── Startup ─────────────────────────────────────────────────
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
