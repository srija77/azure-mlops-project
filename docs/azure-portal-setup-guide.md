# Azure Portal Setup Guide — Step by Step

This guide walks you through provisioning all Azure services from the Azure Portal (portal.azure.com) — no CLI needed.

## Prerequisites
- Azure account with an active subscription
- GitHub account with this repo pushed

---

## Step 1: Create Resource Group

1. Go to **portal.azure.com**
2. Search **"Resource groups"** → Click **+ Create**
3. Fill in:
   - Subscription: your subscription
   - Resource group: `rg-mlops`
   - Region: `East US`
4. Click **Review + Create** → **Create**

---

## Step 2: Create Azure Container Registry (ACR)

1. Search **"Container registries"** → Click **+ Create**
2. Fill in:
   - Resource group: `rg-mlops`
   - Registry name: `mlopsacraispry` (must be globally unique, alphanumeric only)
   - Location: `East US`
   - SKU: **Basic** (~$5/mo)
3. Click **Review + Create** → **Create**
4. After creation, go to the ACR resource → **Settings** → **Access keys**
   - Enable **Admin user** → toggle ON
   - Note down: **Login server**, **Username**, **Password** (you'll need these later)

---

## Step 3: Create Azure Database for PostgreSQL

1. Search **"Azure Database for PostgreSQL flexible servers"** → Click **+ Create**
2. Select **Flexible server** → **Create**
3. Fill in:
   - Resource group: `rg-mlops`
   - Server name: `mlops-pg-aispry`
   - Region: `East US 2` (or any region that allows it)
   - PostgreSQL version: **15**
   - Workload type: **Development** (auto-selects Burstable B1ms, ~$13/mo)
   - Authentication: PostgreSQL authentication only
   - Admin username: `mlops`
   - Password: `Mlops@2026!`
4. Click **Next: Networking**
   - Connectivity method: **Public access**
   - Check: **Allow public access from any Azure service within Azure**
5. Click **Review + Create** → **Create**
6. After creation, go to the resource → **Databases** → **+ Add**
   - Database name: `mlops`
   - Click **Save**

---

## Step 4: Create Azure Machine Learning Workspace

1. Search **"Azure Machine Learning"** → Click **+ Create**
2. Fill in:
   - Resource group: `rg-mlops`
   - Workspace name: `mlops-ml-workspace`
   - Region: `East US`
   - (Leave Storage, Key Vault, App Insights as auto-create)
3. Click **Review + Create** → **Create**
4. After creation, click **Launch studio** to open Azure ML Studio

### 4a: Create Compute Cluster

1. In ML Studio → **Manage** → **Compute** → **Compute clusters** → **+ New**
2. Fill in:
   - Compute name: `mlops-training`
   - Virtual machine size: `Standard_D2s_v3` (or any available D-series)
   - Minimum nodes: **0** (scales to zero when idle)
   - Maximum nodes: **1**
   - Idle seconds before scale down: **300**
3. Click **Create**

### 4b: Upload Training Data

1. In ML Studio → **Data** → **+ Create** → **From local files**
2. Fill in:
   - Name: `march-2025-prepared`
   - Type: **File (uri_file)**
3. Click **Next** → Select datastore: `workspaceblobstore`
4. Click **Upload** → select `data/prepared/march_2025_prepared.csv` from your local machine
5. Click **Next** → **Create**

### 4c: Run Training Job

1. In ML Studio → **Jobs** → **+ Create job** → **Command job**
2. Or open a **Terminal** in ML Studio Notebooks:
   ```
   git clone https://github.com/<your-username>/azure-mlops-project.git
   cd azure-mlops-project
   python training/submit_job.py --wait
   ```

### 4d: Create Managed Online Endpoint

1. In ML Studio → **Endpoints** → **+ Create**
2. Select **Managed online endpoint**
3. Fill in:
   - Endpoint name: `gmr-endpoint`
   - Authentication type: **Key**
4. Click **Next**
5. Select model: `xgboost-gmr` (the one registered by training)
6. Click **Next** → Deployment:
   - Deployment name: `xgboost-v1`
   - Virtual machine: `Standard_DS1_v2` (cheapest available)
   - Instance count: **1**
7. Click **Next** → Scoring script:
   - Upload `endpoint/score.py` from the repo
   - Environment: Create new from `endpoint/environment.yaml`
8. Click **Next** → Traffic: **100%** to this deployment
9. Click **Create**
10. After deployment (~10 min), note down:
    - **Scoring URI** (REST endpoint URL)
    - **Primary key** (from Keys tab)

---

## Step 5: Create Container Apps Environment

1. Search **"Container Apps"** → Click **+ Create Container App**
2. Fill in:
   - Resource group: `rg-mlops`
   - Container app name: `gmr-app`
   - Region: `East US`
   - Container Apps Environment: **Create new**
     - Environment name: `mlops-env`
     - Click **Create**
3. Click **Next: Container**
   - Uncheck "Use quickstart image"
   - Image source: **Azure Container Registry**
   - Registry: `mlopsacraispry`
   - Image: `gmr-app`
   - Image tag: `latest`
4. Click **Next: Bindings** → Skip
5. Click **Next: Ingress**
   - Enable Ingress: **Yes**
   - Ingress traffic: **Accepting traffic from anywhere**
   - Target port: **8000**
6. Click **Next: Environment variables** → Add these:

   | Name | Value |
   |---|---|
   | `POSTGRES_HOST` | `mlops-pg-aispry.postgres.database.azure.com` |
   | `POSTGRES_PORT` | `5432` |
   | `POSTGRES_USER` | `mlops` |
   | `POSTGRES_PASSWORD` | `Mlops@2026!` |
   | `POSTGRES_DB` | `mlops` |
   | `AZUREML_ENDPOINT_URL` | (scoring URI from step 4d) |
   | `AZUREML_ENDPOINT_KEY` | (primary key from step 4d) |

7. Click **Review + Create** → **Create**
8. After creation, note the **Application URL** (your app is live!)

---

## Step 6: Set Up Monitoring & Alerts

### Log Analytics (usually auto-created with Container Apps)

1. Search **"Monitor"** → **Alerts** → **+ Create** → **Alert rule**
2. Select scope: your Container App (`gmr-app`)
3. Add conditions:
   - **Condition 1**: Replica restart count > 3 in 15 min → Severity 2
   - **Condition 2**: Requests returning 5xx > 5 in 15 min → Severity 2
4. Add action group:
   - **+ Create action group**
   - Name: `mlops-alerts`
   - Notification type: **Email** → enter your email
5. Click **Create**

---

## Step 7: Set Up Microsoft Fabric

1. Go to **app.fabric.microsoft.com**
2. Click **Workspaces** → **+ New workspace**
   - Name: `mlops-energy`
   - License mode: **Trial** (60 days free) or **Fabric capacity (F2)**
3. Inside the workspace → **+ New** → **Lakehouse**
   - Name: `energy_data`
4. In the Lakehouse → **Files** → **Upload** → **Upload folder**
   - Upload the `data/raw/` folder contents:
     - `DAM_combined_23_25.csv`
     - `RTM_combined_23_25.csv`
     - `calendar.csv`
     - `generation.csv`
     - `weather/` folder (all city CSVs)
5. In the workspace → **+ New** → **Import notebook** (4 times):
   - Upload `fabric/notebooks/01_bronze_ingestion.py`
   - Upload `fabric/notebooks/02_silver_cleaning.py`
   - Upload `fabric/notebooks/03_gold_feature_engineering.py`
   - Upload `fabric/notebooks/04_train_model.py`
6. For each notebook: open it → **Lakehouse** panel → attach `energy_data`
7. Run notebooks in order: 01 → 02 → 03 → 04

### Create Data Pipeline (optional)

1. In workspace → **+ New** → **Data pipeline**
   - Name: `energy-data-pipeline`
2. Add 4 **Notebook activities** in sequence:
   - `01_bronze_ingestion` → `02_silver_cleaning` → `03_gold_feature_engineering` → `04_train_model`
3. Connect them with success arrows
4. Optionally add a **Schedule trigger** (daily at 6 AM)

---

## Step 8: Configure GitHub CI/CD

1. Go to your GitHub repo → **Settings** → **Secrets and variables** → **Actions**
2. Add these secrets:

   | Secret Name | Where to find it |
   |---|---|
   | `AZURE_ACR_NAME` | ACR name: `mlopsacraispry` |
   | `AZURE_ACR_USERNAME` | ACR → Access keys → Username |
   | `AZURE_ACR_PASSWORD` | ACR → Access keys → Password |
   | `AZURE_RESOURCE_GROUP` | `rg-mlops` |
   | `AZURE_CREDENTIALS` | See below |
   | `AZURE_ML_WORKSPACE` | `mlops-ml-workspace` |
   | `POSTGRES_HOST` | `mlops-pg-aispry.postgres.database.azure.com` |
   | `POSTGRES_USER` | `mlops` |
   | `POSTGRES_PASSWORD` | `Mlops@2026!` |
   | `POSTGRES_DB` | `mlops` |

### Create AZURE_CREDENTIALS (Service Principal)

Run this in Azure Cloud Shell (portal.azure.com → top bar → `>_` icon):

```bash
az ad sp create-for-rbac --name "github-actions-mlops" \
  --role contributor \
  --scopes /subscriptions/<your-subscription-id>/resourceGroups/rg-mlops \
  --sdk-auth
```

Copy the entire JSON output and paste as the value of `AZURE_CREDENTIALS` secret.

3. Push code to `main` → GitHub Actions will auto-trigger CI/CD

---

## Summary of Resources Created

| Resource | Type | Region | ~Cost/mo |
|---|---|---|---|
| `rg-mlops` | Resource Group | East US | Free |
| `mlopsacraispry` | Container Registry (Basic) | East US | ~$5 |
| `mlops-pg-aispry` | PostgreSQL Flexible (B1ms) | East US 2 | ~$13 |
| `mlops-ml-workspace` | Azure ML Workspace | East US | Free |
| `mlops-training` | ML Compute Cluster | East US | ~$2 (auto-scale 0) |
| `gmr-endpoint` | ML Managed Endpoint | East US | ~$3/day when active |
| `gmr-app` | Container App | East US | ~$0-5 |
| `mlops-energy` | Fabric Workspace | N/A | ~$9/day (F2) or free trial |
| **Total** | | | **~$25-30/mo** + Fabric |

---

## Cleanup (to stop billing)

```bash
# Delete everything at once
az group delete --name rg-mlops --yes --no-wait
```

Or via Portal: Resource Groups → `rg-mlops` → Delete resource group

For Fabric: Go to Fabric Admin → Delete/pause the capacity.
