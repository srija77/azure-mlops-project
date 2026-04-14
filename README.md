b# Azure MLOps Project — Energy Market Price Prediction

End-to-end MLOps pipeline deployed entirely on Azure-native services.
Predicts Day-Ahead Market Clearing Price (DAM MCP) for Indian energy markets.

## Architecture

```
                        GitHub Push
                            │
                            ▼
                  ┌──────────────────┐
                  │  GitHub Actions  │
                  │  CI/CD Pipeline  │
                  └────────┬─────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
          Run tests   Build image   Deploy to
                           │       Container Apps
                           ▼            │
                    ┌──────────┐        ▼
                    │   ACR    │  ┌──────────────────┐
                    │ (images) │  │ Container Apps   │
                    └──────────┘  │ gmr-app (Flask)  │
                                  │ auto-scale 0-2   │
                                  └────────┬─────────┘
                                           │
                              ┌────────────┼────────────┐
                              ▼            ▼            ▼
                        Azure         Azure ML      Azure
                      PostgreSQL     (MLflow)      Monitor
                     (predictions)  (models)      (alerts)


┌─────────────────────────────────────────────────────────────────┐
│  Microsoft Fabric (Data Engineering)                            │
│                                                                 │
│  Files/raw/          Bronze Tables       Silver Tables    Gold  │
│  DAM, RTM,     →    bronze_dam      →   silver_dam    ┐       │
│  Weather,           bronze_rtm          silver_rtm     ├→ gold │
│  Calendar,          bronze_weather      silver_weather  │       │
│  Generation         bronze_calendar     silver_calendar ┘       │
│                                                           │     │
│                                                     04_train    │
│                                                           │     │
└───────────────────────────────────────────────────────────┼─────┘
                                                            ▼
                                                  ┌──────────────────┐
                                                  │    Azure ML      │
                                                  │ Compute Cluster  │
                                                  │ (auto-scale 0)   │
                                                  │ Train + Register  │
                                                  └──────────────────┘
```

## Azure Services Used

| MLOps Pillar | Azure Service | Purpose |
|---|---|---|
| Source Control | GitHub | Code versioning |
| CI/CD | GitHub Actions | Test, build, deploy |
| Container Registry | Azure Container Registry (Basic) | Store Docker images |
| Model Serving | Azure Container Apps (serverless) | Serve predictions, auto-scale to 0 |
| Model Training | Azure ML Compute Cluster | Train on cloud compute (auto-scale to 0) |
| Model Registry | Azure ML (MLflow API) | Track experiments, version models |
| Data Engineering | Microsoft Fabric (Lakehouse) | Medallion architecture (Bronze/Silver/Gold) |
| Database | Azure PostgreSQL Flexible Server | Store predictions and metrics |
| Monitoring | Log Analytics + Container Apps logs | App health, request logs |
| Alerting | Azure Monitor Alerts | Email on errors, high latency |
| Retraining | GitHub Actions → Azure ML | Weekly check, retrain if degraded |

## Estimated Monthly Cost

| Resource | ~Cost |
|---|---|
| Container Apps (auto-scale to 0) | ~$0-5 |
| Azure PostgreSQL (Burstable B1ms) | ~$13 |
| ACR (Basic) | ~$5 |
| Azure ML workspace | Free |
| Azure ML Compute (training) | ~$2 (30 min/week) |
| Log Analytics | Free (5GB/mo) |
| GitHub Actions | Free (2000 min/mo) |
| Fabric (F2, temporary) | ~$9/day |
| **Total (without Fabric)** | **~$20-25/mo** |

## Project Structure

```
azure-mlops-project/
├── app/
│   └── app.py                 # Flask app (predict, health, metrics)
├── training/
│   ├── train.py               # Azure ML training script (XGBoost)
│   ├── environment.yaml       # Conda env for Azure ML compute
│   └── submit_job.py          # Submit training job to Azure ML
├── fabric/
│   ├── notebooks/             # Spark notebooks (medallion architecture)
│   │   ├── 01_bronze_ingestion.py
│   │   ├── 02_silver_cleaning.py
│   │   ├── 03_gold_feature_engineering.py
│   │   └── 04_train_model.py
│   └── pipelines/
│       └── pipeline_definition.md
├── data/
│   ├── raw/                   # Raw CSVs (DAM, RTM, weather, calendar, generation)
│   └── prepared/              # Feature-engineered dataset
├── .github/workflows/
│   ├── ci-cd.yaml             # CI/CD: test → build → deploy to Container Apps
│   └── retrain.yaml           # Weekly: check metrics → retrain on Azure ML
├── scripts/
│   ├── 01_create_azure_resources.sh  # Provision all Azure resources
│   ├── 02_deploy_app.sh              # Build image + deploy to Container Apps
│   ├── 03_setup_alerts.sh            # Azure Monitor alert rules
│   └── retrain_check.py              # Model performance check logic
├── Dockerfile
├── docker-compose.yaml        # Local development
├── .env.example               # Config template
└── requirements.txt
```

## Setup Guide

### Prerequisites

- Azure CLI with extensions: `containerapp`, `ml`
- GitHub repository

### Step 1: Configure

```bash
cp .env.example .env
# Edit .env with your values
```

### Step 2: Provision Azure Resources

```bash
bash scripts/01_create_azure_resources.sh
```

### Step 3: Deploy App

```bash
bash scripts/02_deploy_app.sh
```

### Step 4: Set Up Alerts

```bash
bash scripts/03_setup_alerts.sh
```

### Step 5: Train Initial Model

```bash
python training/submit_job.py --wait
```

### Step 6: Set Up Fabric

1. Create Fabric workspace `mlops-energy` with F2 capacity
2. Create Lakehouse `energy_data`
3. Upload `data/raw/` contents to Lakehouse → Files/raw/
4. Import notebooks from `fabric/notebooks/`
5. Run pipeline: Bronze → Silver → Gold → Train
6. (Delete Fabric capacity after demo to stop billing)

### Step 7: Push to GitHub

```bash
git push origin main
```

Add GitHub secrets (Settings → Secrets → Actions):
`AZURE_ACR_NAME`, `AZURE_ACR_USERNAME`, `AZURE_ACR_PASSWORD`,
`AZURE_RESOURCE_GROUP`, `AZURE_CREDENTIALS`, `AZURE_ML_WORKSPACE`,
`POSTGRES_HOST`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`

## Local Development

```bash
docker-compose up
```
