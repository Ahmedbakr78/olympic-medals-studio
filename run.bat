@echo off
rem Windows version of run.sh: creates .venv on the first run, then runs the pipeline.
rem Usage: run.bat [--download | --sample 10 | --stage figures]
setlocal
cd /d "%~dp0"

.venv\Scripts\python.exe -c "import src" >nul 2>&1
if not errorlevel 1 goto run

set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if not errorlevel 1 goto setup
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if not errorlevel 1 goto setup
echo ERROR: Python 3.12 or newer is needed. Install it from https://www.python.org/downloads/
exit /b 1

:setup
echo First-time setup: creating .venv and installing packages (needs internet, once)...
%PY% -m venv --clear .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed

:run
.venv\Scripts\python.exe -m src.pipeline %*
exit /b %errorlevel%

:failed
echo ERROR: setup failed. Check the internet connection and run run.bat again.
exit /b 1
