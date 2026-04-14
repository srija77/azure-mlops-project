#!/bin/bash
# ──────────────────────────────────────────────────────────────
# Phase 2: Build image and deploy to Azure Container Apps
#
# Prerequisites:
#   - 01_create_azure_resources.sh completed
#   - .env file configured
# ──────────────────────────────────────────────────────────────

set -euo pipefail
export MSYS_NO_PATHCONV=1

# ── Load config from .env ─────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

PG_HOST="${PG_SERVER}.postgres.database.azure.com"

MLFLOW_TRACKING_URI=$(az ml workspace show \
  --name $ML_WORKSPACE \
  --resource-group $RESOURCE_GROUP \
  --query mlflow_tracking_uri -o tsv)

ACR_PASSWORD=$(az acr credential show \
  --name $ACR_NAME \
  --query "passwords[0].value" -o tsv)

# ── 1. Build and push image ───────────────────────────────────
echo "==> Building and pushing image to ACR..."
az acr build \
  --registry $ACR_NAME \
  --image gmr-app:latest .

# ── 2. Deploy Container App ──────────────────────────────────
echo "==> Deploying to Container Apps..."
az containerapp create \
  --name gmr-app \
  --resource-group $RESOURCE_GROUP \
  --environment mlops-env \
  --image "${ACR_NAME}.azurecr.io/gmr-app:latest" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --registry-username $ACR_NAME \
  --registry-password "$ACR_PASSWORD" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 0 \
  --max-replicas 2 \
  --cpu 0.5 \
  --memory 1.0Gi \
  --env-vars \
    POSTGRES_HOST="$PG_HOST" \
    POSTGRES_PORT="5432" \
    POSTGRES_USER="$PG_ADMIN_USER" \
    POSTGRES_PASSWORD="$PG_ADMIN_PASSWORD" \
    POSTGRES_DB="$PG_DB" \
    MLFLOW_TRACKING_URI="$MLFLOW_TRACKING_URI"

# ── 3. Get app URL ────────────────────────────────────────────
APP_URL=$(az containerapp show \
  --name gmr-app \
  --resource-group $RESOURCE_GROUP \
  --query properties.configuration.ingress.fqdn -o tsv)

echo ""
echo "============================================"
echo " App deployed successfully!"
echo "============================================"
echo ""
echo "App URL:    https://${APP_URL}"
echo "Health:     https://${APP_URL}/health"
echo "Predict:    https://${APP_URL}/predict (POST)"
echo "Metrics:    https://${APP_URL}/metrics"
echo ""
echo "Next step: run 03_setup_alerts.sh"
