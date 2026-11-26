# Hugging Face Docker Space for ForgeAI: Streamlit UI + Ollama (CPU) with the same models as the demos.
# Build context = repository root:  docker build -f deploy/hf-space/Dockerfile .
FROM ollama/ollama:0.40.18

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv

# Spaces run as uid 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    OLLAMA_MODELS=/home/user/.ollama/models \
    OLLAMA_HOST=http://127.0.0.1:11434 \
    OLLAMA_KEEP_ALIVE=24h \
    FORGEAI_DISABLE_BUILD=1 \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_PREFERENCE=only-managed
WORKDIR /home/user/app

# Bake the models into the image so a Space restart does not re-download 3.3 GB.
RUN (ollama serve > /tmp/ollama.log 2>&1 &) \
 && for i in $(seq 1 30); do curl -sf $OLLAMA_HOST/api/version && break; sleep 1; done \
 && ollama pull gemma3:4b && ollama pull nomic-embed-text

COPY --chown=user pyproject.toml uv.lock .python-version ./
COPY --chown=user src ./src
RUN uv sync --extra ui --no-dev --frozen
COPY --chown=user . .

EXPOSE 7860
ENTRYPOINT []
CMD ["bash", "deploy/hf-space/start.sh"]
