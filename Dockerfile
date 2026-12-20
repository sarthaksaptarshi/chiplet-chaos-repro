# Reproducible build: pinned base + pinned deps. Produces identical results
# to a local venv because the model is deterministic and version-pinned.
FROM python:3.11.9-slim

ENV PYTHONHASHSEED=0 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /work
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Default: run the canonical experiment, then confirm bit-identical repeats.
CMD ["bash", "-lc", "python src/run_experiment.py --config configs/default.yaml && \
     python src/aggregate.py repeat --config configs/default.yaml --repeats 5"]
