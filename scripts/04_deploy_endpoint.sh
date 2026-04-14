#!/bin/bash
# ──────────────────────────────────────────────────────────────
# Phase 4: Deploy Azure ML Managed Online Endpoint
#
# Prerequisites:
#   - Azure ML workspace created
#   - Model registered (training job completed)
#   - .env file configured
# ──────────────────────────────────────────────────────────────

set -euo pipefail
export MSYS_NO_PATHCONV=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"
set -a && source "$ENV_FILE" && set +a

# ── 1. Create Online Endpoint ─────────────────────────────────
echo "==> Creating managed online endpoint..."
az ml online-endpoint create \
  --file endpoint/endpoint.yaml \
  --resource-group $RESOURCE_GROUP \
  --workspace-name $ML_WORKSPACE

# ── 2. Deploy model to endpoint ──────────────────────────────
echo "==> Deploying model to endpoint..."
az ml online-deployment create \
  --file endpoint/deployment.yaml \
  --resource-group $RESOURCE_GROUP \
  --workspace-name $ML_WORKSPACE \
  --all-traffic

# ── 3. Get endpoint details ──────────────────────────────────
SCORING_URI=$(az ml online-endpoint show \
  --name gmr-endpoint \
  --resource-group $RESOURCE_GROUP \
  --workspace-name $ML_WORKSPACE \
  --query scoring_uri -o tsv)

API_KEY=$(az ml online-endpoint get-credentials \
  --name gmr-endpoint \
  --resource-group $RESOURCE_GROUP \
  --workspace-name $ML_WORKSPACE \
  --query primaryKey -o tsv)

echo ""
echo "============================================"
echo " Endpoint deployed successfully!"
echo "============================================"
echo ""
echo "Scoring URI: $SCORING_URI"
echo "API Key:     $API_KEY"
echo ""
echo "Test with:"
echo "  curl -X POST $SCORING_URI \\"
echo "    -H 'Authorization: Bearer $API_KEY' \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"features\": [0.1, 0.2, ...]}'"
