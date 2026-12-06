@echo off
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
    echo Install uv first: https://docs.astral.sh/uv/getting-started/installation/
    exit /b 1
)
uv sync --locked --python 3.12
if errorlevel 1 exit /b 1
echo CPU installation ready. Start with: run.bat
