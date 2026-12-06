@echo off
setlocal
cd /d "%~dp0"
where podman >nul 2>&1
if errorlevel 1 (
  echo Install Podman Desktop: https://podman-desktop.io/downloads
  pause
  exit /b 1
)
where python >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.12 and add it to PATH: https://www.python.org/downloads/
  pause
  exit /b 1
)
podman info >nul 2>&1
if errorlevel 1 (
  echo Start your Podman machine in Podman Desktop first.
  echo For a new machine: podman machine init
  echo Then: podman machine start
  pause
  exit /b 1
)
python scripts/start_podman.py
if errorlevel 1 pause
