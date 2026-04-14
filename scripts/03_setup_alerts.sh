#!/bin/bash
# ──────────────────────────────────────────────────────────────
# Phase 3: Set up Azure Monitor alert rules
#
# Creates alerts for:
#   - Container App replica failures
#   - High response time
#   - Server errors (5xx)
#
# Prerequisites:
#   - 01_create_azure_resources.sh completed
#   - 02_deploy_app.sh completed
#   - .env file configured (with ALERT_EMAIL)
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

ACTION_GROUP_NAME="mlops-alerts"

CONTAINER_APP_ID=$(az containerapp show \
  --name gmr-app \
  --resource-group $RESOURCE_GROUP \
  --query id -o tsv)

LOG_ANALYTICS_ID=$(az monitor log-analytics workspace show \
  --resource-group $RESOURCE_GROUP \
  --workspace-name mlops-logs \
  --query id -o tsv)

# ── 1. Create Action Group (email notifications) ──────────
echo "==> Creating alert action group..."
az monitor action-group create \
  --name $ACTION_GROUP_NAME \
  --resource-group $RESOURCE_GROUP \
  --short-name mlops \
  --action email admin "$ALERT_EMAIL"

ACTION_GROUP_ID=$(az monitor action-group show \
  --name $ACTION_GROUP_NAME \
  --resource-group $RESOURCE_GROUP \
  --query id -o tsv)

# ── 2. Alert: Container App replica failures ───────────────
echo "==> Creating replica failure alert..."
az monitor scheduled-query create \
  --name "container-app-failures" \
  --resource-group $RESOURCE_GROUP \
  --scopes "$LOG_ANALYTICS_ID" \
  --condition "count > 3" \
  --condition-query "ContainerAppConsoleLogs_CL | where ContainerAppName_s == 'gmr-app' | where Log_s contains 'error' or Log_s contains 'ERROR' | summarize count() by bin(TimeGenerated, 15m)" \
  --evaluation-frequency 5m \
  --window-size 15m \
  --severity 2 \
  --action-groups "$ACTION_GROUP_ID" \
  --description "Alert when gmr-app has repeated errors"

# ── 3. Alert: High response time (via log query) ──────────
echo "==> Creating high latency alert..."
az monitor scheduled-query create \
  --name "high-response-time" \
  --resource-group $RESOURCE_GROUP \
  --scopes "$LOG_ANALYTICS_ID" \
  --condition "count > 5" \
  --condition-query "ContainerAppConsoleLogs_CL | where ContainerAppName_s == 'gmr-app' | where Log_s contains 'latency' | summarize count() by bin(TimeGenerated, 15m)" \
  --evaluation-frequency 5m \
  --window-size 15m \
  --severity 3 \
  --action-groups "$ACTION_GROUP_ID" \
  --description "Alert on high response times"

echo ""
echo "============================================"
echo " Alert rules created successfully!"
echo "============================================"
echo ""
echo "Alerts configured:"
echo "  - Container app error count > 3 (Severity 2)"
echo "  - High response time (Severity 3)"
echo "  - Notifications sent to: $ALERT_EMAIL"
echo ""
echo "View alerts: Azure Portal → Monitor → Alerts"
