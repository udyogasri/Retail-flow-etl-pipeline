@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"
set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

set "LOCAL_DIR=%ROOT_DIR%\retailflow.local"
set "PGDATA=%LOCAL_DIR%\pgdata"
set "LOG_DIR=%LOCAL_DIR%\logs"

if not exist "%LOCAL_DIR%" mkdir "%LOCAL_DIR%"
if not exist "%PGDATA%" mkdir "%PGDATA%"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

echo ============================================================
echo   RetailFlow - Start Native Windows Stack ^(No Docker^)
echo ============================================================
echo Project Directory: %ROOT_DIR%
echo.

REM Locate PostgreSQL binaries
set "PG_BIN="
if exist "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" set "PG_BIN=C:\Program Files\PostgreSQL\18\bin"
if not defined PG_BIN (
    for /f "delims=" %%I in ('where pg_ctl.exe 2^>nul') do set "PG_BIN=%%~dpI"
)
if not defined PG_BIN (
    echo [ERROR] PostgreSQL pg_ctl.exe was not found. Install PostgreSQL 18 or add its bin folder to PATH.
    goto :fail
)
if "%PG_BIN:~-1%"=="\" set "PG_BIN=%PG_BIN:~0,-1%"

REM Verify Python virtualenv and Node
if not exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Python virtualenv was not found at .venv\Scripts\python.exe
    goto :fail
)
where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm was not found on PATH. Install Node.js to run the React frontend.
    goto :fail
)

REM Process-scoped env overrides (does NOT modify Docker .env)
set "POSTGRES_HOST=127.0.0.1"
set "POSTGRES_PORT=5439"
set "POSTGRES_USER=retailflow"
set "POSTGRES_PASSWORD=retailflow_dev_password"
set "POSTGRES_DB=retailflow"
set "PGPASSWORD=retailflow_dev_password"
set "DATABASE_URL=postgresql+psycopg2://retailflow:retailflow_dev_password@127.0.0.1:5439/retailflow"
set "EXTERNAL_SALES_API_URL=http://127.0.0.1:8001"
set "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
set "API_HOST=127.0.0.1"
set "API_PORT=8000"
set "PYTHONPATH=%ROOT_DIR%;%ROOT_DIR%\backend"
set "PYTHONUNBUFFERED=1"
set "VITE_API_BASE_URL=/api"
set "VITE_PROXY_TARGET=http://127.0.0.1:8000"

REM 1. Initialize isolated PostgreSQL data cluster if missing
if exist "%PGDATA%\PG_VERSION" goto :start_postgres
echo [INFO] Initializing isolated PostgreSQL cluster in %PGDATA% ...
set "PWFILE=%LOCAL_DIR%\init_pw.tmp"
> "%PWFILE%" <nul set /p "=retailflow_dev_password"
"%PG_BIN%\initdb.exe" -D "%PGDATA%" -U retailflow --auth=scram-sha-256 --encoding=UTF8 --pwfile="%PWFILE%"
set "INIT_ERR=%ERRORLEVEL%"
if exist "%PWFILE%" del /f /q "%PWFILE%" >nul 2>&1
if not "%INIT_ERR%"=="0" (
    echo [ERROR] PostgreSQL initdb failed.
    goto :fail
)

:start_postgres
"%PG_BIN%\pg_isready.exe" -h 127.0.0.1 -p 5439 -U retailflow -d retailflow >nul 2>&1
if not errorlevel 1 (
    echo [OK] Local PostgreSQL ^(127.0.0.1:5439^) is already running.
    goto :prepare_db
)

echo [INFO] Starting isolated PostgreSQL 18 on 127.0.0.1:5439 ...
"%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" -l "%LOG_DIR%\postgres.log" -o "-p 5439 -h 127.0.0.1" start
if errorlevel 1 (
    echo [ERROR] Failed to start local PostgreSQL on port 5439. Check %LOG_DIR%\postgres.log
    goto :fail
)

:prepare_db
"%PG_BIN%\psql.exe" -h 127.0.0.1 -p 5439 -U retailflow -d retailflow -w -c "SELECT 1" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Creating database retailflow ...
    "%PG_BIN%\createdb.exe" -h 127.0.0.1 -p 5439 -U retailflow -w retailflow
    if errorlevel 1 (
        echo [ERROR] Failed to create database retailflow.
        goto :fail
    )
)

echo [INFO] Applying Alembic migrations and seed data ...
"%ROOT_DIR%\.venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 (
    echo [ERROR] Alembic migration failed.
    goto :fail
)
"%ROOT_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%\database\seed.py"
if errorlevel 1 (
    echo [ERROR] Database seed failed.
    goto :fail
)

REM 2. Start Mock Sales API on 127.0.0.1:8001
netstat -ano | findstr /R /C:":8001 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [OK] Mock Sales API ^(8001^) is already listening.
) else (
    echo [INFO] Starting Mock Sales API on http://127.0.0.1:8001 ...
    start "RetailFlow Mock API (8001)" /min cmd /c ""%ROOT_DIR%\.venv\Scripts\uvicorn.exe" mock_source_api.app:app --app-dir "%ROOT_DIR%\backend" --host 127.0.0.1 --port 8001 > "%LOG_DIR%\mock_api.log" 2>&1"
)

REM 3. Start FastAPI Backend on 127.0.0.1:8000
netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [OK] FastAPI Backend ^(8000^) is already listening.
) else (
    echo [INFO] Starting FastAPI Backend on http://127.0.0.1:8000 ...
    start "RetailFlow Backend (8000)" /min cmd /c ""%ROOT_DIR%\.venv\Scripts\uvicorn.exe" app.main:app --app-dir "%ROOT_DIR%\backend" --host 127.0.0.1 --port 8000 > "%LOG_DIR%\backend.log" 2>&1"
)

REM 4. Start React + Vite Frontend on port 5173
netstat -ano | findstr /R /C:":5173 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [OK] React Frontend ^(5173^) is already listening.
) else (
    echo [INFO] Starting React Frontend on http://localhost:5173 ...
    start "RetailFlow Frontend (5173)" /min cmd /c "cd /d "%ROOT_DIR%\frontend" && npm.cmd run dev > "%LOG_DIR%\frontend.log" 2>&1"
)

echo.
echo [INFO] Waiting for services to start listening ...
set /a WAIT_COUNT=0
:wait_services
set "READY=1"
netstat -ano | findstr /R /C:":8001 .*LISTENING" >nul 2>&1 || set "READY=0"
netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul 2>&1 || set "READY=0"
netstat -ano | findstr /R /C:":5173 .*LISTENING" >nul 2>&1 || set "READY=0"
if "!READY!"=="1" goto :services_ready

set /a WAIT_COUNT+=1
if !WAIT_COUNT! GEQ 20 (
    echo [WARN] Timed out waiting for one or more ports. Check logs in %LOG_DIR%.
    goto :services_ready
)
ping -n 3 127.0.0.1 >nul
goto :wait_services

:services_ready
echo.
echo ============================================================
echo   RetailFlow Local Stack ^(No Docker^) URLs
echo ============================================================
echo   Frontend Dashboard : http://localhost:5173
echo   Backend REST API   : http://127.0.0.1:8000
echo   Swagger API Docs   : http://localhost:8000/docs
echo   Mock Sales API     : http://127.0.0.1:8001/docs
echo   PostgreSQL ^(Local^) : 127.0.0.1:5439 ^(db: retailflow^)
echo   Note: Apache Airflow UI ^(8080^) requires Docker / WSL.
echo ============================================================
echo.
echo Logs directory: %LOG_DIR%
echo Stop cleanly:   stop-retailflow-local.bat
echo.
pause
exit /b 0

:fail
echo.
echo Local startup failed. Review errors above and logs in %LOG_DIR%.
pause
exit /b 1
