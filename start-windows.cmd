@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto error
:deps
fc /b "requirements.txt" ".venv\installed.txt" >nul 2>&1
if not errorlevel 1 goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
copy /y requirements.txt ".venv\installed.txt" >nul
:run
".venv\Scripts\python.exe" server.py %*
if errorlevel 1 goto error
exit /b 0
:error
echo 启动失败，请检查 Python 版本、网络及上方错误信息。
pause
exit /b 1
