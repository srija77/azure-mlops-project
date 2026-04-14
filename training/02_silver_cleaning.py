"""
Azure ML Pipeline Step 2: Silver Layer Cleaning

Cleans, validates, and standardizes bronze data.
"""

import argparse
import os
import logging
import pandas as pd
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bronze-data", type=str, required=True)
    parser.add_argument("--silver-output", type=str, required=True)
    args = parser.parse_args()

    os.makedirs(args.silver_output, exist_ok=True)
    now = datetime.utcnow().isoformat()

    # 1. Clean DAM
    logger.info("==> Cleaning DAM data...")
    df_dam = pd.read_parquet(os.path.join(args.bronze_data, "bronze_dam.parquet"))
    df_dam["Datetime"] = pd.to_datetime(df_dam["Datetime"])
    df_dam = df_dam.dropna(subset=["Datetime"])
    df_dam = df_dam.rename(columns={
        "Purchase Bid (MW)": "dam_purchase_bid",
        "Sell Bid (MW)": "dam_sell_bid",
        "MCV (MW)": "dam_mcv",
        "Final Scheduled Volume (MW)": "dam_volume",
        "MCP (Rs/MWh) *": "dam_mcp",
    })
    df_dam = df_dam.dropna(subset=["dam_mcp"])
    df_dam = df_dam[(df_dam["dam_mcp"] >= 0) & (df_dam["dam_mcp"] < 20000)]
    df_dam = df_dam.drop_duplicates(subset=["Datetime"])
    df_dam["processed_at"] = now
    df_dam.to_parquet(os.path.join(args.silver_output, "silver_dam.parquet"), index=False)
    logger.info(f"  silver_dam: {len(df_dam)} rows")

    # 2. Clean RTM
    logger.info("==> Cleaning RTM data...")
    df_rtm = pd.read_parquet(os.path.join(args.bronze_data, "bronze_rtm.parquet"))
    df_rtm["Datetime"] = pd.to_datetime(df_rtm["Datetime"])
    df_rtm = df_rtm.dropna(subset=["Datetime"])
    df_rtm = df_rtm.rename(columns={
        "Purchase Bid (MW)": "rtm_purchase_bid",
        "Sell Bid (MW)": "rtm_sell_bid",
        "MCV (MW)": "rtm_mcv",
        "Final Scheduled Volume (MW)": "rtm_volume",
    })
    df_rtm = df_rtm.drop_duplicates(subset=["Datetime"])
    df_rtm["processed_at"] = now
    df_rtm.to_parquet(os.path.join(args.silver_output, "silver_rtm.parquet"), index=False)
    logger.info(f"  silver_rtm: {len(df_rtm)} rows")

    # 3. Aggregate Weather (avg across cities per hour)
    logger.info("==> Aggregating Weather data...")
    df_weather = pd.read_parquet(os.path.join(args.bronze_data, "bronze_weather.parquet"))
    df_weather["time"] = pd.to_datetime(df_weather["time"])
    df_weather = df_weather.dropna(subset=["time"])
    df_weather_avg = df_weather.groupby("time").agg(
        avg_temp=("temperature", "mean"),
        avg_humidity=("humidity", "mean"),
        avg_windspeed=("windspeed_100m", "mean"),
        avg_cloud_cover=("cloud_cover", "mean"),
        total_rainfall=("rainfall", "sum"),
    ).reset_index()
    df_weather_avg["processed_at"] = now
    df_weather_avg.to_parquet(os.path.join(args.silver_output, "silver_weather.parquet"), index=False)
    logger.info(f"  silver_weather: {len(df_weather_avg)} rows")

    # 4. Clean Calendar
    logger.info("==> Cleaning Calendar data...")
    df_cal = pd.read_parquet(os.path.join(args.bronze_data, "bronze_calendar.parquet"))
    df_cal["date"] = pd.to_datetime(df_cal["date"], format="%d-%m-%Y", errors="coerce")
    df_cal = df_cal.dropna(subset=["date"])
    df_cal = df_cal.drop_duplicates(subset=["date"])
    df_cal["processed_at"] = now
    df_cal.to_parquet(os.path.join(args.silver_output, "silver_calendar.parquet"), index=False)
    logger.info(f"  silver_calendar: {len(df_cal)} rows")

    logger.info("==> Silver cleaning complete!")


if __name__ == "__main__":
    main()
