@echo off
chcp 65001 >nul
setlocal

REM ============================================
REM  学习助手 - 后端启动脚本 (Windows)
REM  自动创建虚拟环境、安装依赖、启动后端
REM ============================================

REM 切换到本脚本所在目录下的 backend（相对定位，不依赖绝对路径）
cd /d "%~dp0backend"

REM 选择 Python 命令
set PY=python
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.9+ 并加入 PATH。
    pause
    exit /b 1
)

REM 1. 创建虚拟环境（首次）
if not exist "venv\Scripts\python.exe" (
    echo [1/3] 正在创建 Python 虚拟环境...
    %PY% -m venv venv
    if errorlevel 1 (
        echo [错误] 创建虚拟环境失败。
        pause
        exit /b 1
    )
)

REM 激活虚拟环境
call "venv\Scripts\activate.bat"

REM 2. 安装依赖
echo [2/3] 正在安装依赖...
python -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
if errorlevel 1 (
    echo [错误] 依赖安装失败，可尝试手动执行：
    echo   venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

REM 3. 启动后端
echo [3/3] 正在启动后端服务 http://127.0.0.1:5000 ...
python app.py

pause
endlocal
