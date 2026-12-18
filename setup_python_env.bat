@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CHECK=import sys, sysconfig; sys.exit(not (sys.implementation.name == 'cpython' and sys.version_info[:2] in ((3, 14), (3, 13)) and sysconfig.get_platform() == 'win-amd64' and not sysconfig.get_config_var('Py_GIL_DISABLED')))"
".venv\Scripts\python.exe" -c "%PYTHON_CHECK%" >nul 2>nul
if not errorlevel 1 goto install

set "SETUP_PYTHON=py -3.14-64"
%SETUP_PYTHON% -c "%PYTHON_CHECK%" >nul 2>nul
if not errorlevel 1 goto create_env
set "SETUP_PYTHON=py -3.13-64"
%SETUP_PYTHON% -c "%PYTHON_CHECK%" >nul 2>nul
if not errorlevel 1 goto create_env
set "MANAGED_PYTHON=%USERPROFILE%\AppData\Local\Python\bin\python.exe"
set "SETUP_PYTHON="%MANAGED_PYTHON%""
%SETUP_PYTHON% -c "%PYTHON_CHECK%" >nul 2>nul
if not errorlevel 1 goto create_env
set "SETUP_PYTHON=python"
%SETUP_PYTHON% -c "%PYTHON_CHECK%" >nul 2>nul
if not errorlevel 1 goto create_env
echo Install standard 64-bit Python 3.14 for Windows x64, then rerun this script.
goto setup_failed

:create_env
if not exist ".venv" goto create_venv
set /a BACKUP_NUMBER=0
:backup_name
set /a BACKUP_NUMBER+=1
set "VENV_BACKUP=.venv-backup-%BACKUP_NUMBER%"
if exist "%VENV_BACKUP%" goto backup_name
ren ".venv" "%VENV_BACKUP%"
if errorlevel 1 goto setup_failed
echo Saved the incompatible environment as %VENV_BACKUP%.

:create_venv
echo Creating a local Python environment...
%SETUP_PYTHON% -m venv ".venv"
if errorlevel 1 goto setup_failed

:install
".venv\Scripts\python.exe" -c "import struct, sys; print(sys.version.split()[0], str(struct.calcsize('P') * 8) + '-bit', sys.executable)"
if errorlevel 1 goto setup_failed
".venv\Scripts\python.exe" -m ensurepip --upgrade
if errorlevel 1 goto setup_failed
if exist "wheels\" (
    ".venv\Scripts\python.exe" -m pip install --only-binary=h5py --find-links "wheels" -r requirements.txt
) else (
    ".venv\Scripts\python.exe" -m pip install --only-binary=h5py -r requirements.txt
)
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
echo You can also place compatible wheels in the wheels folder and rerun setup.

:setup_failed
echo.
echo Setup failed. See the error above.
if /i "%~1"=="--no-pause" exit /b 1
pause
exit /b 1
