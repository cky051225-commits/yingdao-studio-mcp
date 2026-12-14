@echo off
setlocal
call "%~dp0install.cmd" --check
set "YINGDAO_EXIT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %YINGDAO_EXIT%
