"""
Azure ML Pipeline — Full Data + Training Pipeline

Runs the complete workflow on Azure ML:
  Step 1: Bronze ingestion (raw CSV → parquet)
  Step 2: Silver cleaning (validate, standardize, aggregate)
  Step 3: Gold feature engineering (join, lag, rolling features)
  Step 4: Train XGBoost and register model

Usage:
  python training/pipeline.py
  python training/pipeline.py --wait
"""

import argparse
from azure.ai.ml import MLClient, command, Input, Output
from azure.ai.ml.entities import Environment
from azure.ai.ml.dsl import pipeline
from azure.ai.ml.constants import AssetTypes
from azure.identity import DefaultAzureCredential


SUBSCRIPTION_ID = "b8beb6c9-c51b-41f1-ac3f-57b0abce5d7f"
RESOURCE_GROUP = "rg-mlops"
WORKSPACE_NAME = "mlops-ml-workspace"
COMPUTE_NAME = "mlops-training"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()

    credential = DefaultAzureCredential()
    ml_client = MLClient(credential, SUBSCRIPTION_ID, RESOURCE_GROUP, WORKSPACE_NAME)

    env = Environment(
        name="gmr-training-env",
        conda_file="training/environment.yaml",
        image="mcr.microsoft.com/azureml/openmpi4.1.0-ubuntu22.04:latest",
    )

    # Raw data input (uploaded as data asset)
    raw_data_input = Input(type=AssetTypes.URI_FOLDER, path="azureml:energy-raw-data:1")

    # Step 1: Bronze
    bronze_step = command(
        name="bronze_ingestion",
        display_name="Step 1: Bronze Ingestion",
        code="./training",
        command="python 01_bronze_ingestion.py --raw-data ${{inputs.raw_data}} --bronze-output ${{outputs.bronze_data}}",
        environment=env,
        compute=COMPUTE_NAME,
        inputs={"raw_data": Input(type=AssetTypes.URI_FOLDER)},
        outputs={"bronze_data": Output(type=AssetTypes.URI_FOLDER)},
    )

    # Step 2: Silver
    silver_step = command(
        name="silver_cleaning",
        display_name="Step 2: Silver Cleaning",
        code="./training",
        command="python 02_silver_cleaning.py --bronze-data ${{inputs.bronze_data}} --silver-output ${{outputs.silver_data}}",
        environment=env,
        compute=COMPUTE_NAME,
        inputs={"bronze_data": Input(type=AssetTypes.URI_FOLDER)},
        outputs={"silver_data": Output(type=AssetTypes.URI_FOLDER)},
    )

    # Step 3: Gold
    gold_step = command(
        name="gold_feature_engineering",
        display_name="Step 3: Gold Feature Engineering",
        code="./training",
        command="python 03_gold_feature_engineering.py --silver-data ${{inputs.silver_data}} --gold-output ${{outputs.gold_data}}",
        environment=env,
        compute=COMPUTE_NAME,
        inputs={"silver_data": Input(type=AssetTypes.URI_FOLDER)},
        outputs={"gold_data": Output(type=AssetTypes.URI_FOLDER)},
    )

    # Step 4: Train
    train_step = command(
        name="train_model",
        display_name="Step 4: Train & Register Model",
        code="./training",
        command="python train.py --data-path ${{inputs.gold_data}}/gold_training_dataset.csv --n-estimators 200 --max-depth 6 --learning-rate 0.1 --model-name xgboost-gmr",
        environment=env,
        compute=COMPUTE_NAME,
        inputs={"gold_data": Input(type=AssetTypes.URI_FOLDER)},
    )

    @pipeline(
        name="gmr-data-training-pipeline",
        display_name="GMR Energy: Data Engineering + Training",
        experiment_name="gmr-training",
        compute=COMPUTE_NAME,
    )
    def full_pipeline(raw_data):
        bronze = bronze_step(raw_data=raw_data)
        silver = silver_step(bronze_data=bronze.outputs.bronze_data)
        gold = gold_step(silver_data=silver.outputs.silver_data)
        train = train_step(gold_data=gold.outputs.gold_data)
        return {}

    pipeline_job = full_pipeline(raw_data=raw_data_input)
    returned_job = ml_client.jobs.create_or_update(pipeline_job)
    print(f"Pipeline submitted: {returned_job.name}")
    print(f"Studio URL: {returned_job.studio_url}")

    if args.wait:
        print("Waiting for pipeline to complete...")
        ml_client.jobs.stream(returned_job.name)
        print("Pipeline completed.")


if __name__ == "__main__":
    main()
