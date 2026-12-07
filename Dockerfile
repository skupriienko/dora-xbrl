FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml README.md LICENSE LICENSE-COMMERCIAL.md ./
COPY src/ ./src/

RUN pip install --no-cache-dir -e ".[api]"

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD dora-roi-lint healthcheck --url http://127.0.0.1:8080/health || exit 1

CMD ["uvicorn", "dora_roi_xbrlcsv_gate.api:app", "--host", "0.0.0.0", "--port", "8080"]
