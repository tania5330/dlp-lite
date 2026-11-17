#!/usr/bin/env bash
set -euo pipefail
N8N_URL="${N8N_URL:-http://localhost:5678/api/v1}"
N8N_API_KEY="${N8N_API_KEY:?API key required}"
for f in workflows/n8n/*.json; do
    echo "Importando $f..."
    curl -sS -X POST "$N8N_URL/workflows" \
        -H "X-N8N-API-KEY: $N8N_API_KEY" \
        -H "Content-Type: application/json" \
        --data-binary "@$f"
    echo ""
done
