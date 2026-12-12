@echo off
setlocal EnableExtensions

cd /d "%~dp0"
set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "PGDATA=%ROOT_DIR%\retailflow.local\pgdata"

echo ============================================================
echo   RetailFlow - Stop Native Windows Stack ^(Data Preserved^)
echo ============================================================
echo Project Directory: %ROOT_DIR%
echo.

for %%P in (5173 8000 8001) do (
    for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do (
        echo [INFO] Stopping process PID %%A on port %%P ...
        taskkill /PID %%A /T /F >nul 2>&1
    )
)

set "PG_BIN="
if exist "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" set "PG_BIN=C:\Program Files\PostgreSQL\18\bin"
if not defined PG_BIN (
    for /f "delims=" %%I in ('where pg_ctl.exe 2^>nul') do set "PG_BIN=%%~dpI"
)
if defined PG_BIN (
    if "%PG_BIN:~-1%"=="\" set "PG_BIN=%PG_BIN:~0,-1%"
    if exist "%PGDATA%\postmaster.pid" (
        echo [INFO] Stopping isolated PostgreSQL ^(127.0.0.1:5439^) ...
        "%PG_BIN%\pg_ctl.exe" -D "%PGDATA%" -m fast stop
    ) else (
        echo [INFO] Local PostgreSQL ^(5439^) is not running.
    )
)

echo.
echo [OK] RetailFlow local services stopped. Data in retailflow.local\pgdata was preserved.
echo.
pause
exit /b 0
