#!/bin/bash
# ============================================
#  学习助手 - 前端启动脚本 (macOS / Linux)
#  启动前端静态服务（/api 转发到后端 5000）
#  用法: bash start_frontend.sh  或  ./start_frontend.sh (需 chmod +x)
# ============================================

# 切换到本脚本所在目录（项目根目录，相对定位）
cd "$(dirname "$0")"

# 选择 Python 命令（优先 python3，回退 python）
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "[错误] 未找到 Python，请先安装 Python 3.9+。"
    exit 1
fi

echo "正在启动前端服务 http://127.0.0.1:8000 ..."
echo "（请先启动后端：bash start_backend.sh）"
"$PY" serve_frontend.py
