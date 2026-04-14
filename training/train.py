"""
Azure ML Training Script — Energy Market Price Prediction (DAM MCP)

Runs as an Azure ML job on cloud compute.
Trains XGBoost on real energy market data (DAM, RTM, weather, calendar, generation).
Target: dam_mcp (Day-Ahead Market Clearing Price)
Logs metrics and registers model in Azure ML MLflow.
"""

import argparse
import os
import mlflow
import mlflow.xgboost
import xgboost as xgb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score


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

TARGET_COL = "dam_mcp"


def load_data(data_path):
    """Load prepared dataset from CSV."""
    df = pd.read_csv(data_path, encoding="utf-8-sig")
    df = df.dropna(subset=[TARGET_COL])
    df = df.dropna(subset=FEATURE_COLS)
    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-path", type=str, default="data/prepared/march_2025_prepared.csv")
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--max-depth", type=int, default=6)
    parser.add_argument("--learning-rate", type=float, default=0.1)
    parser.add_argument("--subsample", type=float, default=0.8)
    parser.add_argument("--model-name", type=str, default="xgboost-gmr")
    args = parser.parse_args()

    # Load data (path comes from Azure ML input or local)
    data_path = args.data_path
    df = load_data(data_path)

    X = df[FEATURE_COLS].values
    y = df[TARGET_COL].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    mlflow.set_experiment("gmr-training")

    with mlflow.start_run(run_name="xgboost-dam-mcp") as run:
        # Log params
        params = {
            "n_estimators": args.n_estimators,
            "max_depth": args.max_depth,
            "learning_rate": args.learning_rate,
            "subsample": args.subsample,
            "colsample_bytree": 0.8,
            "objective": "reg:squarederror",
        }
        mlflow.log_params(params)
        mlflow.log_param("num_features", len(FEATURE_COLS))
        mlflow.log_param("train_size", len(X_train))
        mlflow.log_param("test_size", len(X_test))
        mlflow.log_param("target", TARGET_COL)
        mlflow.log_param("data_source", args.data_path)

        # Train
        model = xgb.XGBRegressor(**params)
        model.fit(X_train, y_train)

        # Evaluate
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

        # Register model
        mlflow.xgboost.log_model(
            model,
            artifact_path="model",
            registered_model_name=args.model_name,
        )

        print(f"Run ID: {run.info.run_id}")
        print(f"RMSE: {rmse:.2f}, MAE: {mae:.2f}, R2: {r2:.4f}")
        print(f"Top features: {[f[0] for f in top_features[:5]]}")
        print(f"Model registered as: {args.model_name}")


if __name__ == "__main__":
    main()
