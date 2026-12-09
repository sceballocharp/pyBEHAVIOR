@echo off
setlocal
cd /d "%~dp0"

".venv\Scripts\python.exe" --version >nul 2>nul
if not errorlevel 1 goto install

echo Creating a local Python environment for this computer...
set "MANAGED_PYTHON=%USERPROFILE%\AppData\Local\Python\bin\python.exe"
"%MANAGED_PYTHON%" --version >nul 2>nul
if not errorlevel 1 (
    "%MANAGED_PYTHON%" -m venv ".venv"
) else (
    python --version >nul 2>nul
    if not errorlevel 1 (
        python -m venv ".venv"
    ) else (
        py -3 -m venv ".venv"
    )
)
if errorlevel 1 goto setup_failed

:install
".venv\Scripts\python.exe" -m ensurepip --upgrade
if errorlevel 1 goto setup_failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto setup_failed

echo.
echo Done. Launch with run_pyBEHAVIOR_v8.bat.
endlocal
exit /b 0

:setup_failed
echo.
echo Setup failed. See the error above.
if /i "%~1"=="--no-pause" exit /b 1
pause
exit /b 1
