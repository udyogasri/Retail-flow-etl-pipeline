# RetailFlow — End-to-End ETL Pipeline & Analytics Platform

**RetailFlow** is a modular, production-style data engineering application simulating an e-commerce company ingesting sales orders, customers, and products from CSV files, JSON payloads, and a paginated REST API into a multi-schema PostgreSQL data warehouse with Apache Airflow orchestration, dbt Core modeling, FastAPI REST APIs, and a Material UI React analytics console.

## Architecture & Tech Stack

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Material UI, Recharts, Axios, interactive SVG **Pipeline DAG & Stage Graph** (`PipelineDagGraph.tsx`), Vitest + React Testing Library
- **Backend REST API (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic (including live stage telemetry endpoint `GET /api/pipelines/{pipeline_id}/graph`)
- **Standalone ETL Engine (`etl/`)**: Python 3.12, Pandas, Pandera, SQLAlchemy Core, HTTPX
- **Orchestration (`airflow/`)**: Apache Airflow 2.10 (`LocalExecutor`) with 4 DAGs and failure/retry callbacks
- **Data Warehouse (`database/`, `dbt/`)**: PostgreSQL (`raw`, `staging`, `analytics`, `operations`, `dbt_staging`, `dbt_marts`) + dbt Core (`dbt-postgres`)
- **Simulated External Feed (`backend/mock_source_api/`)**: Paginated external REST sales feed supporting `updated_since` watermarks
- **Infrastructure (`docker/`, `docker-compose.yml`)**: Containerized multi-service deployment plus native Windows non-Docker launch scripts

## Live UI & Visual DAG Preview

### Platform Overview Dashboard
![RetailFlow Dashboard Overview](docs/images/dashboard-overview.png)

### Interactive Pipeline DAG & Stage Graph (Runs Without Docker)
Inspect pipeline topology, per-stage row telemetry (`In` / `Out` / `Rejected`), incremental skips, Pandera/FK quarantine paths, dbt marts status, and task logs directly in **Pipelines** and **Execution History**:

![RetailFlow Interactive Pipeline DAG Graph](docs/images/pipeline-dag-graph.png)

## Quick Start with Docker Compose

### Windows One-Click Scripts
- Start Docker Desktop (if needed) and bring up all services: `start-retailflow.bat`
- Gracefully stop services while preserving database volumes: `stop-retailflow.bat`

### Manual Setup
1. **Create environment configuration:**
   ```bash
   cp .env.example .env
   ```
2. **Start all services (PostgreSQL, Mock Sales API, FastAPI Backend, Airflow, React Frontend):**
   ```bash
   docker compose up --build -d
   ```
3. **Service URLs:**
   - **React Dashboard:** `http://localhost:5173`
   - **FastAPI Swagger Docs:** `http://localhost:8000/docs`
   - **Airflow Web UI:** `http://localhost:8080` (default credentials configured via `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD` in `.env`)
   - **Simulated External Sales API:** `http://localhost:8001/docs`

4. **Run dbt transformations & data tests inside Docker:**
   ```bash
   docker compose exec airflow-scheduler dbt run --project-dir /app/dbt --profiles-dir /app/dbt
   docker compose exec airflow-scheduler dbt test --project-dir /app/dbt --profiles-dir /app/dbt
   ```

## Local Development & Automated Testing

### Run Without Docker (Windows Native Stack)
- Start isolated local PostgreSQL (`127.0.0.1:5439`), Mock Sales API (`8001`), FastAPI Backend (`8000`), and React Frontend (`5173`): `start-retailflow-local.bat`
- Stop native services cleanly without deleting `retailflow.local/pgdata`: `stop-retailflow-local.bat`
- Run dbt models & tests against local PostgreSQL (`5439`):
  ```powershell
  $env:POSTGRES_HOST="127.0.0.1"; $env:POSTGRES_PORT="5439"; $env:POSTGRES_USER="retailflow"; $env:POSTGRES_PASSWORD="retailflow_dev_password"; $env:POSTGRES_DB="retailflow"
  .venv\Scripts\dbt.exe run --project-dir dbt --profiles-dir dbt
  .venv\Scripts\dbt.exe test --project-dir dbt --profiles-dir dbt
  ```
- Note: Apache Airflow (`8080`) requires Linux/WSL/Docker and is omitted in local non-Docker mode (the built-in **Pipeline DAG & Stage Graph** in the React UI provides live stage visualization without Docker).

### Python Backend, ETL & Airflow Tests
```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -e ./backend -e ./etl pytest ruff dbt-core dbt-postgres
.venv/Scripts/python.exe -m pytest
.venv/Scripts/ruff.exe check backend etl database airflow tests
```
- Note: By default, `tests/conftest.py` uses an isolated temporary SQLite test DB (`schema_translate_map`) so dev/prod databases are never touched. To execute tests against an isolated PostgreSQL test database, set `TEST_DATABASE_URL`:
  ```bash
  TEST_DATABASE_URL=postgresql+psycopg2://retailflow:retailflow_dev_password@localhost:5433/retailflow_test .venv/Scripts/python.exe -m pytest
  ```

### Frontend Build & React Testing Library
```bash
cd frontend
npm install
npm run build
npm test
```

### Standalone ETL CLI
```bash
.venv/Scripts/python.exe -m etl.pipelines.runner --pipeline complete_e2e_etl
.venv/Scripts/python.exe -m etl.pipelines.runner --pipeline daily_sales_csv_etl --backfill-start 2026-01-01 --backfill-end 2026-03-31
```

## Documentation

- [System Architecture](docs/architecture.md)
- [ETL Execution Flow](docs/etl-execution-flow.md)
- [Database ER Diagram & Schema Guide](docs/database-er-diagram.md)
- [Data Engineering Learning Guide](docs/learning-guide.md)
- [Phased Implementation Log](docs/phase-log.md)
- [Phase 9 Live Integration Verification](docs/phase9-live-verification.md)
- [Phase 10 Production Readiness Report](docs/phase10-production-readiness.md)
