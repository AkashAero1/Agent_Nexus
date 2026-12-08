FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.models

WORKDIR /app

# CPU-only PyTorch first: the default Linux wheel bundles ~2 GB of CUDA libraries.
RUN pip install --upgrade pip \
    && pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY pyproject.toml README.md ./
COPY backend/__init__.py backend/__init__.py
RUN pip install ".[local]"

# Bake the embedding and re-ranking models into the image (no download at runtime).
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

COPY backend/ backend/
COPY scripts/ scripts/
COPY sample_docs/ sample_docs/

RUN useradd --create-home nexus && mkdir -p uploads generated data && chown -R nexus /app
USER nexus

EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
