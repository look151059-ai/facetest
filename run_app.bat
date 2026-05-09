@echo off
setlocal

set "VENV_DIR=.venv_py312"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "LOCAL_TMP=.tmp"

if not exist "%LOCAL_TMP%" mkdir "%LOCAL_TMP%"
set "TEMP=%CD%\%LOCAL_TMP%"
set "TMP=%CD%\%LOCAL_TMP%"

if exist "%VENV_PY%" goto RUN

echo [INFO] Creating virtual environment in %VENV_DIR% ...
python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python not found in PATH.
  echo Please install Python 3.12+ and check "Add python.exe to PATH".
  exit /b 1
)

python -m venv "%VENV_DIR%"
if errorlevel 1 (
  echo [ERROR] Failed to create virtual environment.
  exit /b 1
)

echo [INFO] Installing core dependencies...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Failed to install requirements.
  exit /b 1
)

:RUN
echo [INFO] Using interpreter: %VENV_PY%
"%VENV_PY%" --version

echo [INFO] Checking core dependencies...
"%VENV_PY%" -c "import flask, cv2, numpy, PIL" >nul 2>&1
if errorlevel 1 (
  echo [INFO] Installing/repairing core dependencies...
  "%VENV_PY%" -m pip install --upgrade pip
  "%VENV_PY%" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [ERROR] Failed to install requirements.
    exit /b 1
  )
)

"%VENV_PY%" app.py
