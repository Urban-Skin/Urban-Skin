FROM python:3.11-slim AS builder

WORKDIR /build
COPY pyproject.toml ./
COPY src ./src
RUN python -m pip wheel --no-cache-dir --wheel-dir=/wheels .
RUN python -m pip install --no-cache-dir --prefix=/install \
    --no-index --find-links=/wheels urban-skin
RUN python -m pip install --no-cache-dir --prefix=/install \
    --index-url https://download.pytorch.org/whl/cpu torch
RUN python -m pip install --no-cache-dir --prefix=/install "onnxruntime>=1.18,<2"

FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /install/ /usr/local/
COPY backend ./backend
COPY reports/model_results.json ./reports/model_results.json
COPY reports/model_comparison_corrosion_weighted.json ./reports/model_comparison_corrosion_weighted.json
COPY reports/monitoring_reference.json ./reports/monitoring_reference.json

EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
