"""
Azure ML Pipeline Step 1: Bronze Layer Ingestion

Loads raw CSVs from Azure ML data input and saves as bronze parquet files.
Replaces the Fabric Spark notebook — uses pandas instead.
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
    parser.add_argument("--raw-data", type=str, required=True, help="Path to raw data folder")
    parser.add_argument("--bronze-output", type=str, required=True, help="Output path for bronze data")
    args = parser.parse_args()

    os.makedirs(args.bronze_output, exist_ok=True)
    now = datetime.utcnow().isoformat()

    # 1. DAM
    logger.info("==> Ingesting DAM data...")
    df_dam = pd.read_csv(os.path.join(args.raw_data, "DAM_combined_23_25.csv"))
    df_dam["ingested_at"] = now
    df_dam.to_parquet(os.path.join(args.bronze_output, "bronze_dam.parquet"), index=False)
    logger.info(f"  bronze_dam: {len(df_dam)} rows")

    # 2. RTM
    logger.info("==> Ingesting RTM data...")
    df_rtm = pd.read_csv(os.path.join(args.raw_data, "RTM_combined_23_25.csv"))
    df_rtm["ingested_at"] = now
    df_rtm.to_parquet(os.path.join(args.bronze_output, "bronze_rtm.parquet"), index=False)
    logger.info(f"  bronze_rtm: {len(df_rtm)} rows")

    # 3. Weather (combine all city CSVs)
    logger.info("==> Ingesting Weather data...")
    weather_dir = os.path.join(args.raw_data, "weather")
    weather_dfs = []
    for f in os.listdir(weather_dir):
        if f.endswith(".csv"):
            df = pd.read_csv(os.path.join(weather_dir, f))
            df["city"] = f.replace(".csv", "")
            weather_dfs.append(df)
    df_weather = pd.concat(weather_dfs, ignore_index=True)
    df_weather["ingested_at"] = now
    df_weather.to_parquet(os.path.join(args.bronze_output, "bronze_weather.parquet"), index=False)
    logger.info(f"  bronze_weather: {len(df_weather)} rows")

    # 4. Calendar
    logger.info("==> Ingesting Calendar data...")
    df_cal = pd.read_csv(os.path.join(args.raw_data, "calendar.csv"))
    df_cal["ingested_at"] = now
    df_cal.to_parquet(os.path.join(args.bronze_output, "bronze_calendar.parquet"), index=False)
    logger.info(f"  bronze_calendar: {len(df_cal)} rows")

    # 5. Generation
    logger.info("==> Ingesting Generation data...")
    df_gen = pd.read_csv(os.path.join(args.raw_data, "generation.csv"))
    df_gen["ingested_at"] = now
    df_gen.to_parquet(os.path.join(args.bronze_output, "bronze_generation.parquet"), index=False)
    logger.info(f"  bronze_generation: {len(df_gen)} rows")

    logger.info("==> Bronze ingestion complete!")


if __name__ == "__main__":
    main()
