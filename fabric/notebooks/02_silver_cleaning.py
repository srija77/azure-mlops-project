# Fabric Notebook — Silver Layer Cleaning
# ────────────────────────────────────────
# Purpose: Clean, validate, and join Bronze data into Silver tables.
# Input:   bronze_dam, bronze_rtm, bronze_weather, bronze_calendar, bronze_generation
# Output:  silver_dam, silver_rtm, silver_weather_avg, silver_calendar

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.getOrCreate()

# ── 1. Clean DAM ──────────────────────────────────────────────
print("==> Cleaning DAM data...")
df_dam = spark.table("bronze_dam")
df_dam_clean = (
    df_dam
    .withColumn("Datetime", F.to_timestamp("Datetime"))
    .filter(F.col("Datetime").isNotNull())
    .withColumnRenamed("Purchase Bid (MW)", "dam_purchase_bid")
    .withColumnRenamed("Sell Bid (MW)", "dam_sell_bid")
    .withColumnRenamed("MCV (MW)", "dam_mcv")
    .withColumnRenamed("Final Scheduled Volume (MW)", "dam_volume")
    .withColumnRenamed("MCP (Rs/MWh) *", "dam_mcp")
    .filter(F.col("dam_mcp").isNotNull())
    .filter((F.col("dam_mcp") >= 0) & (F.col("dam_mcp") < 20000))
    .dropDuplicates(["Datetime"])
    .withColumn("processed_at", F.current_timestamp())
)
df_dam_clean.write.format("delta").mode("overwrite").saveAsTable("silver_dam")
print(f"  silver_dam: {df_dam_clean.count()} rows")

# ── 2. Clean RTM ──────────────────────────────────────────────
print("==> Cleaning RTM data...")
df_rtm = spark.table("bronze_rtm")
df_rtm_clean = (
    df_rtm
    .withColumn("Datetime", F.to_timestamp("Datetime"))
    .filter(F.col("Datetime").isNotNull())
    .withColumnRenamed("Purchase Bid (MW)", "rtm_purchase_bid")
    .withColumnRenamed("Sell Bid (MW)", "rtm_sell_bid")
    .withColumnRenamed("MCV (MW)", "rtm_mcv")
    .withColumnRenamed("Final Scheduled Volume (MW)", "rtm_volume")
    .dropDuplicates(["Datetime"])
    .withColumn("processed_at", F.current_timestamp())
)
df_rtm_clean.write.format("delta").mode("overwrite").saveAsTable("silver_rtm")
print(f"  silver_rtm: {df_rtm_clean.count()} rows")

# ── 3. Aggregate Weather (avg across cities per hour) ─────────
print("==> Aggregating Weather data...")
df_weather = spark.table("bronze_weather")
df_weather_avg = (
    df_weather
    .withColumn("time", F.to_timestamp("time"))
    .filter(F.col("time").isNotNull())
    .groupBy("time")
    .agg(
        F.avg("temperature").alias("avg_temp"),
        F.avg("humidity").alias("avg_humidity"),
        F.avg("windspeed_100m").alias("avg_windspeed"),
        F.avg("cloud_cover").alias("avg_cloud_cover"),
        F.sum("rainfall").alias("total_rainfall"),
    )
    .withColumn("processed_at", F.current_timestamp())
)
df_weather_avg.write.format("delta").mode("overwrite").saveAsTable("silver_weather_avg")
print(f"  silver_weather_avg: {df_weather_avg.count()} rows")

# ── 4. Clean Calendar ─────────────────────────────────────────
print("==> Cleaning Calendar data...")
df_cal = spark.table("bronze_calendar")
df_cal_clean = (
    df_cal
    .withColumn("date", F.to_date("date", "dd-MM-yyyy"))
    .filter(F.col("date").isNotNull())
    .dropDuplicates(["date"])
    .withColumn("processed_at", F.current_timestamp())
)
df_cal_clean.write.format("delta").mode("overwrite").saveAsTable("silver_calendar")
print(f"  silver_calendar: {df_cal_clean.count()} rows")

print("\n==> Silver cleaning complete!")
