FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir fastapi uvicorn

COPY backend/mock_source_api /app/mock_source_api

EXPOSE 8001

CMD ["uvicorn", "mock_source_api.app:app", "--host", "0.0.0.0", "--port", "8001"]
