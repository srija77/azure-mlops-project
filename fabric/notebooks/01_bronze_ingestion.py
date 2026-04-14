# Fabric Notebook — Bronze Layer Ingestion
# ─────────────────────────────────────────
# Purpose: Ingest raw energy market data into the Bronze layer.
# Sources: DAM, RTM, Weather, Calendar, Generation data (Mar 2024 – Mar 2025)
# Target:  Lakehouse tables: bronze_dam, bronze_rtm, bronze_weather,
#          bronze_calendar, bronze_generation
#
# To use: Import this into a Fabric Notebook attached to Lakehouse `energy_data`.
# Upload raw CSVs to Lakehouse Files/raw/ first.

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.getOrCreate()

# ── 1. DAM (Day-Ahead Market) ─────────────────────────────────
print("==> Ingesting DAM data...")
df_dam = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("Files/raw/DAM_combined_23_25.csv")
    .withColumn("ingested_at", F.current_timestamp())
)
df_dam.write.format("delta").mode("overwrite").saveAsTable("bronze_dam")
print(f"  bronze_dam: {df_dam.count()} rows")

# ── 2. RTM (Real-Time Market) ─────────────────────────────────
print("==> Ingesting RTM data...")
df_rtm = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("Files/raw/RTM_combined_23_25.csv")
    .withColumn("ingested_at", F.current_timestamp())
)
df_rtm.write.format("delta").mode("overwrite").saveAsTable("bronze_rtm")
print(f"  bronze_rtm: {df_rtm.count()} rows")

# ── 3. Weather (multi-city) ───────────────────────────────────
print("==> Ingesting Weather data...")
df_weather = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("Files/raw/weather/*.csv")
    .withColumn("source_file", F.input_file_name())
    .withColumn("ingested_at", F.current_timestamp())
)
df_weather.write.format("delta").mode("overwrite").saveAsTable("bronze_weather")
print(f"  bronze_weather: {df_weather.count()} rows")

# ── 4. Calendar ───────────────────────────────────────────────
print("==> Ingesting Calendar data...")
df_calendar = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("Files/raw/calendar.csv")
    .withColumn("ingested_at", F.current_timestamp())
)
df_calendar.write.format("delta").mode("overwrite").saveAsTable("bronze_calendar")
print(f"  bronze_calendar: {df_calendar.count()} rows")

# ── 5. Generation ─────────────────────────────────────────────
print("==> Ingesting Generation data...")
df_gen = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("Files/raw/generation.csv")
    .withColumn("ingested_at", F.current_timestamp())
)
df_gen.write.format("delta").mode("overwrite").saveAsTable("bronze_generation")
print(f"  bronze_generation: {df_gen.count()} rows")

print("\n==> Bronze ingestion complete!")
