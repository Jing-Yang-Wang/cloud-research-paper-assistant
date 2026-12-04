#!/bin/bash
set -e

LLM_API_KEY="$(aws ssm get-parameter \
  --name "/cloud-research-paper-assistant/gemini-api-key" \
  --with-decryption \
  --region us-east-2 \
  --query 'Parameter.Value' \
  --output text)"

if [ -z "$LLM_API_KEY" ] || [ "$LLM_API_KEY" = "None" ]; then
    echo "Failed to load Gemini API key" >&2
    exit 1
fi

export LLM_API_KEY
echo "Gemini API key loaded successfully"

exec /opt/cloud-research-paper-assistant/backend/.venv/bin/python \
  -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000