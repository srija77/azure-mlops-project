"""
Azure ML Pipeline Step 1: Prepare and validate data.

Loads the prepared dataset, validates it, and outputs a clean version
for the training step.
"""

import argparse
import os
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-path", type=str, required=True)
    parser.add_argument("--output-path", type=str, required=True)
    args = parser.parse_args()

    logger.info(f"Loading data from {args.input_path}")
    df = pd.read_csv(args.input_path, encoding="utf-8-sig")
    logger.info(f"Loaded {len(df)} rows, {len(df.columns)} columns")

    # Validate columns
    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    logger.info("All expected columns present")

    # Validate data quality
    initial_count = len(df)
    df = df.dropna(subset=["dam_mcp"])
    df = df.dropna(subset=EXPECTED_COLUMNS)
    df = df[df["dam_mcp"] >= 0]
    df = df[df["dam_mcp"] < 20000]
    dropped = initial_count - len(df)
    logger.info(f"Dropped {dropped} invalid rows, {len(df)} remaining")

    # Log stats
    logger.info(f"dam_mcp range: {df['dam_mcp'].min():.2f} - {df['dam_mcp'].max():.2f}")
    logger.info(f"dam_mcp mean: {df['dam_mcp'].mean():.2f}")

    # Save validated data
    os.makedirs(args.output_path, exist_ok=True)
    output_file = os.path.join(args.output_path, "validated_data.csv")
    df.to_csv(output_file, index=False)
    logger.info(f"Saved validated data to {output_file}")


if __name__ == "__main__":
    main()
