#!/usr/bin/env bash
set -euo pipefail
LANGFLOW_URL="${LANGFLOW_URL:-http://localhost:7860}"
LANGFLOW_API_KEY="${LANGFLOW_API_KEY:?API key required}"
for f in langflow/flows/*.json; do
    echo "Importando $f..."
    curl -sS -X POST "$LANGFLOW_URL/api/v1/flows/upload/" \
        -H "x-api-key: $LANGFLOW_API_KEY" \
        -F "file=@$f"
    echo ""
done
