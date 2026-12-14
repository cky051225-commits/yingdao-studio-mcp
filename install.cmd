@echo off
setlocal
py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
    set "YINGDAO_PYTHON=py -3"
    goto start
)
python -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
    set "YINGDAO_PYTHON=python"
    goto start
)
echo Python 3.11 or newer is required. Enable the py launcher or add Python to PATH.
if "%~1"=="" pause
exit /b 1

:start
if "%~1"=="--check" (
    %YINGDAO_PYTHON% -X utf8 -I "%~dp0smoke.py"
) else (
    %YINGDAO_PYTHON% -X utf8 -I "%~dp0install.py" %*
)
set "YINGDAO_EXIT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %YINGDAO_EXIT%
