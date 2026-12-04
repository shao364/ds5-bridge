@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  DS5 Bridge - 环境自检
echo ============================================
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
    echo [错误] 未找到 Python，请先安装 Python 3.8+ 并加入 PATH
    pause
    exit /b 1
)
%PY% selftest.py
echo.
echo 提示：交互验证（验证硬卡点与触控板）请运行：
echo    %PY% selftest.py --interactive
echo.
pause
