@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"

echo ============================================================
echo   RetailFlow - Start Complete Application Stack
echo ============================================================
echo Project Directory: %CD%
echo.

REM 1. Ensure .env exists without overwriting any existing configuration
if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" >nul
        echo [OK] Created .env from .env.example
    ) else (
        echo [ERROR] Neither .env nor .env.example was found in %CD%.
        goto :fail
    )
) else (
    echo [OK] Using existing .env configuration
)

REM Read configured host ports from .env (with defaults)
set "FRONTEND_PORT=5173"
set "API_PORT=8000"
set "AIRFLOW_WEBSERVER_PORT=8080"
set "POSTGRES_HOST_PORT=5433"
for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
    set "KEY=%%~A"
    if /i "!KEY!"=="FRONTEND_PORT" set "FRONTEND_PORT=%%~B"
    if /i "!KEY!"=="API_PORT" set "API_PORT=%%~B"
    if /i "!KEY!"=="AIRFLOW_WEBSERVER_PORT" set "AIRFLOW_WEBSERVER_PORT=%%~B"
    if /i "!KEY!"=="POSTGRES_HOST_PORT" set "POSTGRES_HOST_PORT=%%~B"
)

REM 2. Check Docker CLI availability
where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker CLI was not found on PATH.
    echo         Please install Docker Desktop and reopen this terminal.
    goto :fail
)

REM 3. Check if Docker Engine is ready; start Docker Desktop if needed
docker info >nul 2>&1
if not errorlevel 1 goto :docker_ready

echo [INFO] Docker Engine is not responding yet. Checking Docker Desktop...
tasklist /FI "IMAGENAME eq Docker Desktop.exe" 2>nul | find /I "Docker Desktop.exe" >nul
if errorlevel 1 (
    set "DOCKER_DESKTOP_EXE="
    if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
        set "DOCKER_DESKTOP_EXE=%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
    ) else if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
        set "DOCKER_DESKTOP_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    )

    if defined DOCKER_DESKTOP_EXE (
        echo [INFO] Launching Docker Desktop: "!DOCKER_DESKTOP_EXE!"
        start "" "!DOCKER_DESKTOP_EXE!"
    ) else (
        echo [INFO] Attempting to start Docker Desktop via CLI...
        docker desktop start >nul 2>&1
    )
) else (
    echo [INFO] Docker Desktop process is already running; waiting for engine...
)

echo [INFO] Waiting up to 90 seconds for Docker Engine to become ready...
set /a WAIT_COUNT=0
:wait_docker
docker info >nul 2>&1
if not errorlevel 1 goto :docker_ready

set /a WAIT_COUNT+=1
if !WAIT_COUNT! GEQ 30 (
    echo.
    echo [ERROR] Docker Engine did not become ready within 90 seconds.
    echo.
    echo WSL Status:
    wsl --status 2>&1
    echo.
    echo Required Action if WSL is not installed:
    echo   1. Open PowerShell or Command Prompt as Administrator.
    echo   2. Run: wsl --install
    echo   3. Restart Windows if prompted.
    echo   4. Run start-retailflow.bat again.
    goto :fail
)
timeout /t 3 /nobreak >nul
goto :wait_docker

:docker_ready
echo [OK] Docker Engine is ready.
echo.

REM 4. Validate and start Docker Compose stack
echo [INFO] Validating docker-compose.yml configuration...
docker compose config --quiet
if errorlevel 1 (
    echo [ERROR] docker compose configuration validation failed.
    goto :fail
)

echo [INFO] Starting RetailFlow services ^(docker compose up -d^)...
docker compose up -d
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to start one or more RetailFlow services.
    echo         Inspect logs with: docker compose logs --tail 50
    goto :fail
)

echo.
echo [OK] RetailFlow services started. Current status:
echo.
docker compose ps
echo.
echo ============================================================
echo   RetailFlow Application URLs
echo ============================================================
echo   Frontend Dashboard : http://localhost:!FRONTEND_PORT!
echo   Backend REST API   : http://localhost:!API_PORT!
echo   Swagger API Docs   : http://localhost:!API_PORT!/docs
echo   Airflow Web UI     : http://localhost:!AIRFLOW_WEBSERVER_PORT!  ^(admin / admin^)
echo   PostgreSQL ^(Host^)  : localhost:!POSTGRES_HOST_PORT!
echo ============================================================
echo.
echo Note: Initial startup may take 1-2 minutes while Airflow initializes.
echo       View logs:      docker compose logs -f
echo       Stop safely:    stop-retailflow.bat
echo.
pause
exit /b 0

:fail
echo.
echo Startup failed. Review the error details above.
pause
exit /b 1
