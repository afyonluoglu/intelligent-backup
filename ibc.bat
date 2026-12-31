@echo off
setlocal
set "IB_DIR=%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
python "%IB_DIR%ib_cli_main.py" %*
set "IB_RC=%ERRORLEVEL%"
endlocal & exit /b %IB_RC%
