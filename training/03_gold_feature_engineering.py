"""
Azure ML Pipeline Step 3: Gold Layer Feature Engineering

Joins Silver tables and creates model-ready features.
"""

import argparse
import os
import logging
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--silver-data", type=str, required=True)
    parser.add_argument("--gold-output", type=str, required=True)
    args = parser.parse_args()

    os.makedirs(args.gold_output, exist_ok=True)

    # Load silver tables
    df_dam = pd.read_parquet(os.path.join(args.silver_data, "silver_dam.parquet"))
    df_rtm = pd.read_parquet(os.path.join(args.silver_data, "silver_rtm.parquet"))
    df_weather = pd.read_parquet(os.path.join(args.silver_data, "silver_weather.parquet"))
    df_calendar = pd.read_parquet(os.path.join(args.silver_data, "silver_calendar.parquet"))

    # Join DAM + RTM
    logger.info("==> Joining DAM + RTM...")
    df = df_dam.merge(df_rtm[["Datetime", "rtm_purchase_bid", "rtm_sell_bid", "rtm_mcv", "rtm_volume"]],
                      on="Datetime", how="left")

    # Join Weather (round to hour)
    logger.info("==> Joining Weather...")
    df["weather_hour"] = df["Datetime"].dt.floor("h")
    df_weather = df_weather.rename(columns={"time": "weather_hour"})
    df = df.merge(df_weather[["weather_hour", "avg_temp", "avg_humidity", "avg_windspeed",
                               "avg_cloud_cover", "total_rainfall"]],
                  on="weather_hour", how="left")

    # Join Calendar
    logger.info("==> Joining Calendar...")
    df["cal_date"] = df["Datetime"].dt.date
    df_calendar["cal_date"] = df_calendar["date"].dt.date
    cal_cols = ["cal_date", "is_ipl_match", "is_event", "is_festival",
                "is_muhurat", "is_election_period", "is_polling_day", "impact"]
    df = df.merge(df_calendar[cal_cols], on="cal_date", how="left")

    # Feature Engineering
    logger.info("==> Engineering features...")
    df = df.sort_values("Datetime").reset_index(drop=True)

    # Time features (cyclical)
    hour = df["Datetime"].dt.hour
    dow = df["Datetime"].dt.dayofweek
    block = hour * 4 + df["Datetime"].dt.minute // 15

    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    df["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    df["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    df["block_sin"] = np.sin(2 * np.pi * block / 96)
    df["block_cos"] = np.cos(2 * np.pi * block / 96)
    df["day_of_month"] = df["Datetime"].dt.day
    df["is_weekend"] = dow.isin([5, 6]).astype(int)
    df["is_peak_hour"] = hour.between(9, 21).astype(int)
    df["is_morning_ramp"] = hour.between(6, 9).astype(int)
    df["is_off_peak"] = hour.between(0, 5).astype(int)

    # DAM features
    df["dam_bid_imbalance"] = np.where(
        (df["dam_purchase_bid"] + df["dam_sell_bid"]) > 0,
        (df["dam_sell_bid"] - df["dam_purchase_bid"]) / (df["dam_purchase_bid"] + df["dam_sell_bid"]),
        0
    )
    df["mcp_spread"] = df["dam_mcp"].diff()

    # Lag features
    df["dam_mcp_lag_1d"] = df["dam_mcp"].shift(96)
    df["dam_mcp_lag_2d"] = df["dam_mcp"].shift(192)
    df["dam_mcp_lag_7d"] = df["dam_mcp"].shift(672)

    # Rolling features
    df["dam_mcp_roll_4h"] = df["dam_mcp"].rolling(16).mean()
    df["dam_mcp_roll_24h"] = df["dam_mcp"].rolling(96).mean()
    df["dam_mcp_roll_std_24h"] = df["dam_mcp"].rolling(96).std()

    # Fill calendar nulls
    for col in ["is_ipl_match", "is_event", "is_festival", "is_muhurat",
                "is_election_period", "is_polling_day"]:
        df[col] = df[col].fillna(0)
    df["impact"] = df["impact"].fillna(1.0)

    # Drop rows without lag features
    df = df.dropna(subset=["dam_mcp_lag_1d", "dam_mcp_roll_24h"])

    # Select final columns
    feature_cols = [
        "Datetime",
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
        "dam_mcp",
    ]
    df_gold = df[feature_cols].copy()

    # Save
    output_file = os.path.join(args.gold_output, "gold_training_dataset.csv")
    df_gold.to_csv(output_file, index=False)
    logger.info(f"==> Gold feature engineering complete! {len(df_gold)} rows, {len(df_gold.columns)} columns")


if __name__ == "__main__":
    main()
