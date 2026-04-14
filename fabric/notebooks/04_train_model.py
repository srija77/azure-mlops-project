# Fabric Notebook — Model Training with MLflow
# ──────────────────────────────────────────────
# Purpose: Train XGBoost on Gold data, log to Fabric MLflow.
# Input:   gold_training_dataset
# Output:  Registered model in Fabric MLflow / Azure ML
#
# Note: This notebook runs in Fabric. For Azure ML compute training,
#       use training/submit_job.py instead.

import mlflow
import mlflow.xgboost
import xgboost as xgb
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()

# ── Configuration ───────────────────────────────────────────
EXPERIMENT_NAME = "gmr-training"
MODEL_NAME = "xgboost-gmr"
TARGET_COL = "dam_mcp"
FEATURE_COLS = [
    "hour_sin", "hour_cos", "dow_sin", "dow_cos",
    "block_sin", "block_cos", "day_of_month",
    "is_weekend", "is_peak_hour", "is_morning_ramp", "is_off_peak",
    "dam_purchase_bid", "dam_sell_bid", "dam_mcv", "dam_volume", "dam_bid_imbalance",
    "rtm_purchase_bid", "rtm_sell_bid", "rtm_mcv", "rtm_volume",
    "mcp_spread",
    "dam_mcp_lag_1d", "dam_mcp_lag_2d", "dam_mcp_lag_7d",
    "dam_mcp_roll_4h", "dam_mcp_roll_24h", "dam_mcp_roll_std_24h",
    "avg_temp", "avg_humidity", "avg_windspeed", "avg_cloud_cover", "total_rainfall",
    "is_ipl_match", "is_event", "is_festival", "is_muhurat",
    "is_election_period", "is_polling_day", "impact",
]

# ── Load Gold data ──────────────────────────────────────────
df = spark.table("gold_training_dataset").toPandas()

X = df[FEATURE_COLS].values
y = df[TARGET_COL].values

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ── Train with MLflow tracking ─────────────────────────────
mlflow.set_experiment(EXPERIMENT_NAME)

with mlflow.start_run(run_name="xgboost-fabric-gold") as run:
    params = {
        "n_estimators": 200,
        "max_depth": 6,
        "learning_rate": 0.1,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "objective": "reg:squarederror",
    }
    mlflow.log_params(params)
    mlflow.log_param("num_features", len(FEATURE_COLS))
    mlflow.log_param("train_size", len(X_train))
    mlflow.log_param("test_size", len(X_test))
    mlflow.log_param("target", TARGET_COL)

    model = xgb.XGBRegressor(**params)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    mae = float(mean_absolute_error(y_test, y_pred))
    r2 = float(r2_score(y_test, y_pred))

    mlflow.log_metric("rmse", rmse)
    mlflow.log_metric("mae", mae)
    mlflow.log_metric("r2", r2)

    # Log feature importance
    importance = dict(zip(FEATURE_COLS, model.feature_importances_.tolist()))
    top_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:10]
    for feat, imp in top_features:
        mlflow.log_metric(f"importance_{feat}", round(imp, 4))

    mlflow.xgboost.log_model(
        model,
        artifact_path="model",
        registered_model_name=MODEL_NAME,
    )

    print(f"Run ID: {run.info.run_id}")
    print(f"RMSE: {rmse:.2f}, MAE: {mae:.2f}, R2: {r2:.4f}")
    print(f"Top features: {[f[0] for f in top_features[:5]]}")
    print(f"Model registered as: {MODEL_NAME}")
