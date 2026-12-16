"""配置：从 .env 读取环境变量，提供默认值。"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_env(path):
    """极简 .env 加载：KEY=VALUE 每行一条，支持 # 注释。"""
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(os.path.join(BASE_DIR, '.env'))


class Config:
    BASE_DIR = BASE_DIR
    DATABASE = os.path.join(BASE_DIR, 'study_assistant.db')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 单文件上限 50MB

    # 大模型（OpenAI 兼容）
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', '')
    LLM_API_KEY = os.environ.get('LLM_API_KEY', '')
    LLM_MODEL = os.environ.get('LLM_MODEL', '')
