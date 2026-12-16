@echo off
chcp 65001 >nul
setlocal

REM ============================================
REM  学习助手 - 前端启动脚本 (Windows)
REM  启动前端静态服务（/api 转发到后端 5000）
REM ============================================

REM 切换到本脚本所在目录（项目根目录，相对定位）
cd /d "%~dp0"

REM 选择 Python 命令
set PY=python
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.9+ 并加入 PATH。
    pause
    exit /b 1
)

echo 正在启动前端服务 http://127.0.0.1:8000 ...
echo （请先启动后端：双击 start_backend.bat）
%PY% serve_frontend.py

pause
endlocal
