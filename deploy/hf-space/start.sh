#!/usr/bin/env bash
set -e
ollama serve > /tmp/ollama.log 2>&1 &
for i in $(seq 1 60); do curl -sf "$OLLAMA_HOST/api/version" > /dev/null && break; sleep 1; done
exec uv run --extra ui --no-dev streamlit run app.py \
  --server.port 7860 --server.address 0.0.0.0 --server.headless true --browser.gatherUsageStats false
