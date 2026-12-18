@echo off
setlocal
cd /d "%~dp0"

".venv\Scripts\python.exe" --version >nul 2>nul
if not errorlevel 1 goto install

echo Creating a local Python environment for this computer...
py -3.13-64 --version >nul 2>nul
if not errorlevel 1 (
    py -3.13-64 -m venv ".venv"
    if errorlevel 1 goto setup_failed
    goto install
)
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
".venv\Scripts\python.exe" -c "import struct, sys; print(sys.version.split()[0], str(struct.calcsize('P') * 8) + '-bit', sys.executable)"
if errorlevel 1 goto setup_failed
".venv\Scripts\python.exe" -m ensurepip --upgrade
if errorlevel 1 goto setup_failed
".venv\Scripts\python.exe" -m pip install --only-binary=h5py -r requirements.txt
if errorlevel 1 goto install_failed
".venv\Scripts\python.exe" -c "import h5py, pynwb; f = h5py.File('setup-check.h5', 'w', driver='core', backing_store=False); f['check'] = [1]; f.close(); print('HDF5 and NWB dependencies verified.')"
if errorlevel 1 goto install_failed

echo.
echo Done. Launch with run_pyBEHAVIOR_v9.bat.
endlocal
exit /b 0

:install_failed
echo.
echo If pip reports no matching h5py wheel, check that your package index provides Windows wheels.
echo For an incompatible Python, install 64-bit Python 3.13, rename .venv to keep a backup, and rerun setup.

:setup_failed
echo.
echo Setup failed. See the error above.
if /i "%~1"=="--no-pause" exit /b 1
pause
exit /b 1
