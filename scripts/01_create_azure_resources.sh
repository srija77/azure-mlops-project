#!/bin/bash
# ──────────────────────────────────────────────────────────────
# Phase 1: Create Azure resources
#   ACR, Container Apps, PostgreSQL,
#   Azure ML workspace + compute cluster
#
# Prerequisites:
#   - Azure CLI installed: https://learn.microsoft.com/en-us/cli/azure/install-azure-cli
#   - Logged in: az login
#   - Extensions: az extension add --name containerapp
#                 az extension add --name ml
#   - .env file configured (copy from .env.example)
# ──────────────────────────────────────────────────────────────

set -euo pipefail

# ── Prevent Git Bash from mangling Azure resource IDs ─────────
export MSYS_NO_PATHCONV=1

# ── Load config from .env ─────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found. Copy .env.example to .env and fill in your values."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

# ── 1. Resource Group ─────────────────────────────────────────
echo "==> Creating resource group..."
az group create --name $RESOURCE_GROUP --location $LOCATION

# ── 2. Azure Container Registry (Basic — ~$5/mo) ─────────────
echo "==> Creating Azure Container Registry..."
az acr create \
  --resource-group $RESOURCE_GROUP \
  --name $ACR_NAME \
  --sku Basic \
  --admin-enabled true
az acr login --name $ACR_NAME

# ── 3. Log Analytics Workspace ────────────────────────────────
echo "==> Creating Log Analytics workspace..."
az monitor log-analytics workspace create \
  --resource-group $RESOURCE_GROUP \
  --workspace-name mlops-logs \
  --location $LOCATION

LOG_ANALYTICS_ID=$(az monitor log-analytics workspace show \
  --resource-group $RESOURCE_GROUP \
  --workspace-name mlops-logs \
  --query customerId -o tsv)

LOG_ANALYTICS_KEY=$(az monitor log-analytics workspace get-shared-keys \
  --resource-group $RESOURCE_GROUP \
  --workspace-name mlops-logs \
  --query primarySharedKey -o tsv)

# ── 4. Container Apps Environment (~$0 when idle) ─────────────
echo "==> Creating Container Apps environment..."
az containerapp env create \
  --name mlops-env \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --logs-workspace-id "$LOG_ANALYTICS_ID" \
  --logs-workspace-key "$LOG_ANALYTICS_KEY"

# ── 5. Azure PostgreSQL Flexible Server (~$13/mo) ────────────
echo "==> Creating Azure PostgreSQL Flexible Server..."
az postgres flexible-server create \
  --resource-group $RESOURCE_GROUP \
  --name $PG_SERVER \
  --location $LOCATION \
  --admin-user $PG_ADMIN_USER \
  --admin-password "$PG_ADMIN_PASSWORD" \
  --sku-name Standard_B1ms \
  --tier Burstable \
  --version 15 \
  --yes

echo "==> Creating database..."
az postgres flexible-server db create \
  --resource-group $RESOURCE_GROUP \
  --server-name $PG_SERVER \
  --database-name $PG_DB

echo "==> Allowing Azure services to connect to PostgreSQL..."
az postgres flexible-server firewall-rule create \
  --resource-group $RESOURCE_GROUP \
  --name $PG_SERVER \
  --rule-name allow-azure \
  --start-ip-address 0.0.0.0 \
  --end-ip-address 0.0.0.0

# ── 6. Azure ML Workspace (free — pay only for compute) ──────
echo "==> Creating Azure ML workspace..."
az ml workspace create \
  --name $ML_WORKSPACE \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION

# Get MLflow tracking URI from Azure ML
MLFLOW_URI=$(az ml workspace show \
  --name $ML_WORKSPACE \
  --resource-group $RESOURCE_GROUP \
  --query mlflow_tracking_uri -o tsv)

# ── 7. Azure ML Compute Cluster (scales to 0 when idle) ──────
echo "==> Creating Azure ML compute cluster..."
cat <<EOF > /tmp/compute.yaml
\$schema: https://azuremlschemas.azureedge.net/latest/amlCompute.schema.json
name: mlops-training
type: amlcompute
size: Standard_D2s_v3
min_instances: 0
max_instances: 1
idle_time_before_scale_down: 300
EOF

az ml compute create \
  --file /tmp/compute.yaml \
  --resource-group $RESOURCE_GROUP \
  --workspace-name $ML_WORKSPACE 2>/dev/null || echo "Compute cluster already exists"

rm -f /tmp/compute.yaml

# ── Done ──────────────────────────────────────────────────────
echo ""
echo "============================================"
echo " All Azure resources created successfully!"
echo "============================================"
echo ""
echo "ACR Login Server:    ${ACR_NAME}.azurecr.io"
echo "PostgreSQL Host:     ${PG_SERVER}.postgres.database.azure.com"
echo "Azure ML MLflow:     ${MLFLOW_URI}"
echo "ML Compute Cluster:  mlops-training (auto-scales to 0)"
echo "Container Apps Env:  mlops-env"
echo ""
echo "Next step: run 02_deploy_app.sh"
