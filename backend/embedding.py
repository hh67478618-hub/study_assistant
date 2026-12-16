"""本地向量化（fastembed + BAAI/bge-small-zh-v1.5）。

模型首次加载会从 HuggingFace（走 hf-mirror 镜像）下载到本地缓存，之后加载不再联网。
向量维度 512。全程本地、免费、无云。
"""

import os

import numpy as np

# 国内下载走镜像（可用环境变量覆盖）
os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')

_model = None


def get_model():
    global _model
    if _model is None:
        from fastembed import TextEmbedding
        _model = TextEmbedding(model_name='BAAI/bge-small-zh-v1.5')
    return _model


def embed_texts(texts):
    """批量向量化，返回 list[np.ndarray]（float32）。"""
    model = get_model()
    return [np.asarray(v, dtype=np.float32) for v in model.embed(list(texts))]


def embed_one(text):
    return embed_texts([text])[0]


def cosine(a, b):
    """余弦相似度。"""
    denom = float(np.linalg.norm(a)) * float(np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)
