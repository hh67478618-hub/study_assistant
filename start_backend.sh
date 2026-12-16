#!/bin/bash
# ============================================
#  学习助手 - 后端启动脚本 (macOS / Linux)
#  自动创建虚拟环境、安装依赖、启动后端
#  用法: bash start_backend.sh  或  ./start_backend.sh (需 chmod +x)
# ============================================

set -e

# 切换到本脚本所在目录下的 backend（相对定位，不依赖绝对路径）
cd "$(dirname "$0")/backend"

# 选择 Python 命令（优先 python3，回退 python）
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "[错误] 未找到 Python，请先安装 Python 3.9+。"
    exit 1
fi

# 1. 创建虚拟环境（首次）
if [ ! -x "venv/bin/python" ]; then
    echo "[1/3] 正在创建 Python 虚拟环境..."
    "$PY" -m venv venv
fi

# 激活虚拟环境
# shellcheck disable=SC1091
source venv/bin/activate

# 2. 安装依赖
echo "[2/3] 正在安装依赖..."
python -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

# 3. 启动后端
echo "[3/3] 正在启动后端服务 http://127.0.0.1:5000 ..."
python app.py
