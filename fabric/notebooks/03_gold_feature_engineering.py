# Fabric Notebook — Gold Layer Feature Engineering
# ─────────────────────────────────────────────────
# Purpose: Join Silver tables and create model-ready features.
# Input:   silver_dam, silver_rtm, silver_weather_avg, silver_calendar
# Output:  gold_training_dataset (ready for ML training)

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

spark = SparkSession.builder.getOrCreate()

# ── Load Silver tables ─────────────────────────────────────────
df_dam = spark.table("silver_dam")
df_rtm = spark.table("silver_rtm")
df_weather = spark.table("silver_weather_avg")
df_calendar = spark.table("silver_calendar")

# ── Join DAM + RTM (on Datetime) ──────────────────────────────
print("==> Joining DAM + RTM...")
df = df_dam.join(df_rtm, on="Datetime", how="left")

# ── Join Weather (round to hour) ──────────────────────────────
print("==> Joining Weather...")
df = df.withColumn("weather_hour", F.date_trunc("hour", "Datetime"))
df_weather = df_weather.withColumnRenamed("time", "weather_hour")
df = df.join(df_weather.drop("processed_at"), on="weather_hour", how="left")

# ── Join Calendar (on date) ───────────────────────────────────
print("==> Joining Calendar...")
df = df.withColumn("cal_date", F.to_date("Datetime"))
df_calendar = df_calendar.withColumnRenamed("date", "cal_date")
df = df.join(
    df_calendar.select(
        "cal_date", "is_ipl_match", "is_event", "is_festival",
        "is_muhurat", "is_election_period", "is_polling_day", "impact"
    ),
    on="cal_date", how="left"
)

# ── Feature Engineering ────────────────────────────────────────
print("==> Engineering features...")
w = Window.orderBy("Datetime")
w4 = Window.orderBy("Datetime").rowsBetween(-16, -1)   # 4 hours (16 blocks)
w24 = Window.orderBy("Datetime").rowsBetween(-96, -1)  # 24 hours (96 blocks)

df_gold = (
    df
    # Time features (cyclical encoding)
    .withColumn("hour_of_day", F.hour("Datetime"))
    .withColumn("hour_sin", F.sin(2 * 3.14159 * F.col("hour_of_day") / 24))
    .withColumn("hour_cos", F.cos(2 * 3.14159 * F.col("hour_of_day") / 24))
    .withColumn("dow", F.dayofweek("Datetime"))
    .withColumn("dow_sin", F.sin(2 * 3.14159 * F.col("dow") / 7))
    .withColumn("dow_cos", F.cos(2 * 3.14159 * F.col("dow") / 7))
    .withColumn("block_of_day", (F.hour("Datetime") * 4 + F.minute("Datetime") / 15).cast("int"))
    .withColumn("block_sin", F.sin(2 * 3.14159 * F.col("block_of_day") / 96))
    .withColumn("block_cos", F.cos(2 * 3.14159 * F.col("block_of_day") / 96))
    .withColumn("day_of_month", F.dayofmonth("Datetime"))
    .withColumn("is_weekend", F.when(F.dayofweek("Datetime").isin(1, 7), 1).otherwise(0))
    .withColumn("is_peak_hour", F.when(F.col("hour_of_day").between(9, 21), 1).otherwise(0))
    .withColumn("is_morning_ramp", F.when(F.col("hour_of_day").between(6, 9), 1).otherwise(0))
    .withColumn("is_off_peak", F.when(F.col("hour_of_day").between(0, 5), 1).otherwise(0))
    # DAM features
    .withColumn("dam_bid_imbalance",
        F.when(F.col("dam_purchase_bid") + F.col("dam_sell_bid") > 0,
            (F.col("dam_sell_bid") - F.col("dam_purchase_bid")) /
            (F.col("dam_purchase_bid") + F.col("dam_sell_bid"))
        ).otherwise(0))
    # MCP spread (DAM - RTM lag)
    .withColumn("mcp_spread", F.col("dam_mcp") - F.lag("dam_mcp", 1).over(w))
    # Lag features
    .withColumn("dam_mcp_lag_1d", F.lag("dam_mcp", 96).over(w))
    .withColumn("dam_mcp_lag_2d", F.lag("dam_mcp", 192).over(w))
    .withColumn("dam_mcp_lag_7d", F.lag("dam_mcp", 672).over(w))
    # Rolling averages
    .withColumn("dam_mcp_roll_4h", F.avg("dam_mcp").over(w4))
    .withColumn("dam_mcp_roll_24h", F.avg("dam_mcp").over(w24))
    .withColumn("dam_mcp_roll_std_24h", F.stddev("dam_mcp").over(w24))
    # Fill nulls for calendar columns
    .fillna(0, subset=["is_ipl_match", "is_event", "is_festival",
                        "is_muhurat", "is_election_period", "is_polling_day"])
    .fillna(1.0, subset=["impact"])
    # Drop rows without lag features
    .dropna(subset=["dam_mcp_lag_1d", "dam_mcp_roll_24h"])
    # Select final columns
    .select(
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
    )
    .withColumn("feature_created_at", F.current_timestamp())
)

# ── Write to Gold ──────────────────────────────────────────────
df_gold.write.format("delta").mode("overwrite").saveAsTable("gold_training_dataset")

print(f"\n==> Gold feature engineering complete!")
print(f"  Rows: {df_gold.count()}")
print(f"  Columns: {len(df_gold.columns)}")
