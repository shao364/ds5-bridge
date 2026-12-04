@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  DS5 Bridge - 打开图形客户端
echo ============================================
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
    echo [错误] 未找到 Python，请先安装 Python 3.8+ 并加入 PATH
    pause
    exit /b 1
)
%PY% app.py
if errorlevel 1 pause
