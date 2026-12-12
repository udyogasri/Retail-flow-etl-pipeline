@echo off
setlocal EnableExtensions

cd /d "%~dp0"

echo ============================================================
echo   RetailFlow - Graceful Stop ^(Volumes Preserved^)
echo ============================================================
echo Project Directory: %CD%
echo.

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker CLI was not found on PATH.
    goto :fail
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [WARN] Docker Engine is not running. Nothing to stop.
    pause
    exit /b 0
)

echo [INFO] Stopping RetailFlow Compose services without deleting persistent volumes or database data...
docker compose stop
if errorlevel 1 (
    echo [ERROR] Failed to stop RetailFlow Compose services.
    goto :fail
)

echo.
echo [OK] RetailFlow Compose services stopped gracefully.
echo      Persistent PostgreSQL volume ^(postgres_data^) and local data files were preserved.
echo.
docker compose ps -a
echo.
pause
exit /b 0

:fail
echo.
echo Stop script encountered an error. Review the details above.
pause
exit /b 1
