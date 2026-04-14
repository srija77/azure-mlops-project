"""
Model performance check.

Checks recent prediction metrics in PostgreSQL.
Outputs retrain=true if performance degrades.
Runs as part of the retrain GitHub Actions workflow.
"""

import os
import sys
import logging
import psycopg2

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Thresholds
MAX_AVG_LATENCY_MS = 500  # retrain if avg latency exceeds this
MIN_PREDICTIONS_WEEK = 10  # minimum predictions to evaluate


def get_recent_metrics():
    """Fetch prediction metrics from the past 7 days."""
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        dbname=os.getenv("POSTGRES_DB"),
    )
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*), AVG(latency_ms), MAX(latency_ms)
        FROM predictions
        WHERE created_at > NOW() - INTERVAL '7 days'
    """)
    count, avg_latency, max_latency = cur.fetchone()
    cur.close()
    conn.close()
    return count or 0, avg_latency or 0, max_latency or 0


def set_output(name, value):
    """Set GitHub Actions output variable."""
    output_file = os.getenv("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a") as f:
            f.write(f"{name}={value}\n")


def main():
    logger.info("Checking model performance metrics...")

    try:
        count, avg_latency, max_latency = get_recent_metrics()
    except Exception as e:
        logger.warning(f"Could not fetch metrics: {e}")
        logger.info("Skipping retrain check (no DB connection)")
        set_output("retrain", "false")
        sys.exit(0)

    logger.info(f"Past 7 days: {count} predictions, avg latency: {avg_latency:.1f}ms, max: {max_latency:.1f}ms")

    if count < MIN_PREDICTIONS_WEEK:
        logger.info(f"Not enough predictions ({count} < {MIN_PREDICTIONS_WEEK}). Skipping retrain.")
        set_output("retrain", "false")
        sys.exit(0)

    if avg_latency > MAX_AVG_LATENCY_MS:
        logger.warning(f"Avg latency {avg_latency:.1f}ms exceeds threshold {MAX_AVG_LATENCY_MS}ms.")
        set_output("retrain", "true")
    else:
        logger.info("Model performance is within acceptable range. No retraining needed.")
        set_output("retrain", "false")


if __name__ == "__main__":
    main()
