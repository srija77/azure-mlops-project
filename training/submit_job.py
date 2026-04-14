"""
Submit a training job to Azure ML compute.

Usage:
  python training/submit_job.py
  python training/submit_job.py --wait
"""

import argparse
from azure.ai.ml import MLClient, command, Input
from azure.ai.ml.entities import Environment, AmlCompute, Data
from azure.ai.ml.constants import AssetTypes
from azure.identity import DefaultAzureCredential


SUBSCRIPTION_ID = "b8beb6c9-c51b-41f1-ac3f-57b0abce5d7f"
RESOURCE_GROUP = "rg-mlops"
WORKSPACE_NAME = "mlops-ml-workspace"
COMPUTE_NAME = "mlops-training"
COMPUTE_SIZE = "Standard_D2s_v3"


def get_or_create_compute(ml_client):
    """Get existing compute or create a new one (auto-scales to 0 when idle)."""
    try:
        compute = ml_client.compute.get(COMPUTE_NAME)
        print(f"Using existing compute: {COMPUTE_NAME}")
        return compute
    except Exception:
        print(f"Creating compute cluster: {COMPUTE_NAME}...")
        compute = AmlCompute(
            name=COMPUTE_NAME,
            type="amlcompute",
            size=COMPUTE_SIZE,
            min_instances=0,       # scale to 0 when idle (no cost)
            max_instances=1,
            idle_time_before_scale_down=300,  # 5 min idle → shutdown
        )
        ml_client.compute.begin_create_or_update(compute).result()
        print(f"Compute cluster created: {COMPUTE_NAME}")
        return compute


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wait", action="store_true", help="Wait for job to complete")
    args = parser.parse_args()

    # Connect to Azure ML
    credential = DefaultAzureCredential()
    ml_client = MLClient(credential, SUBSCRIPTION_ID, RESOURCE_GROUP, WORKSPACE_NAME)

    # Ensure compute exists
    get_or_create_compute(ml_client)

    # Create environment
    env = Environment(
        name="gmr-training-env",
        conda_file="training/environment.yaml",
        image="mcr.microsoft.com/azureml/openmpi4.1.0-ubuntu22.04:latest",
    )

    # Use registered data asset as input
    data_input = Input(
        type=AssetTypes.URI_FILE,
        path="azureml:march-2025-prepared:1",
    )

    # Define training job
    job = command(
        code="./training",
        command="python train.py --data-path ${{inputs.training_data}} --n-estimators 200 --max-depth 6 --learning-rate 0.1 --model-name xgboost-gmr",
        environment=env,
        compute=COMPUTE_NAME,
        inputs={"training_data": data_input},
        display_name="gmr-xgboost-training",
        experiment_name="gmr-training",
    )

    # Submit
    returned_job = ml_client.jobs.create_or_update(job)
    print(f"Job submitted: {returned_job.name}")
    print(f"Studio URL: {returned_job.studio_url}")

    if args.wait:
        print("Waiting for job to complete...")
        ml_client.jobs.stream(returned_job.name)
        print("Job completed.")


if __name__ == "__main__":
    main()
