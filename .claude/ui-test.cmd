@echo off
rem Launch the Streamlit UI for local preview. FORGEAI_RUNS_DIR is optional (defaults to .\runs).
cd /d "%~dp0.."
if "%FORGEAI_RUNS_DIR%"=="" if exist "%TEMP%\forgeai_ui_test" set FORGEAI_RUNS_DIR=%TEMP%\forgeai_ui_test
".venv\Scripts\streamlit.exe" run app.py --server.port 8501 --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
