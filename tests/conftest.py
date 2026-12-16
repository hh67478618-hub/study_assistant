import os
import sys

# 把 backend 目录加入 sys.path，使测试能 import backend 的模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
