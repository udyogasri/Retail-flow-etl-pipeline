FROM apache/airflow:2.10.4-python3.12

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

USER airflow
COPY etl/pyproject.toml /tmp/etl/pyproject.toml
RUN pip install --no-cache-dir \
    "pandas>=2.2.2,<3.0.0" \
    "pandera>=0.20.4,<1.0.0" \
    "pydantic-settings>=2.5.0,<3.0.0" \
    "httpx>=0.27.0,<1.0.0" \
    "psycopg2-binary>=2.9.9,<3.0.0" \
    "dbt-core>=1.8.0,<2.0.0" \
    "dbt-postgres>=1.8.0,<2.0.0"
