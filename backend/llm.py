"""大模型调用封装（OpenAI 兼容接口）。

配置来自 app.config 的 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL。
提供：chat（带重试）、strip_code_fence（去 ```json``` 包裹）、chat_json（返回解析后的 JSON）。
"""

import json
import re
import time

import requests
from flask import current_app


class ConfigError(RuntimeError):
    """大模型未配置，重试无意义，直接抛出。"""


def _chat_once(messages):
    """单次调用，失败抛异常。"""
    base = current_app.config['LLM_BASE_URL'].rstrip('/')
    key = current_app.config['LLM_API_KEY']
    model = current_app.config['LLM_MODEL']

    if not base or not key or not model:
        raise ConfigError('大模型未配置：请在 backend/.env 填写 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL')

    resp = requests.post(
        base + '/chat/completions',
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
        json={'model': model, 'messages': messages},
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    return data['choices'][0]['message']['content']


def chat(messages, retries=3):
    """发送 messages，失败自动重试（最多 retries 次）。配置错误不重试。"""
    last = None
    for attempt in range(max(1, retries)):
        try:
            return _chat_once(messages)
        except ConfigError:
            raise
        except Exception as e:
            last = e
            if attempt < retries - 1:
                time.sleep(1.5)
    raise last


def chat_stream(messages):
    """流式调用，逐段 yield 增量文本（OpenAI 兼容 SSE 解析）。

    注意：流式不重试（重试会重复输出），失败由调用方处理。
    """
    base = current_app.config['LLM_BASE_URL'].rstrip('/')
    key = current_app.config['LLM_API_KEY']
    model = current_app.config['LLM_MODEL']

    if not base or not key or not model:
        raise ConfigError('大模型未配置：请在 backend/.env 填写 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL')

    resp = requests.post(
        base + '/chat/completions',
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
        json={'model': model, 'messages': messages, 'stream': True},
        stream=True,
        timeout=120,
    )
    resp.raise_for_status()
    for raw in resp.iter_lines():
        if not raw:
            continue
        line = raw.decode('utf-8', errors='ignore').strip()
        if not line.startswith('data:'):
            continue
        data = line[5:].strip()
        if data == '[DONE]':
            break
        try:
            chunk = json.loads(data)
            delta = chunk['choices'][0]['delta'].get('content')
            if delta:
                yield delta
        except (json.JSONDecodeError, KeyError, IndexError):
            continue


def strip_code_fence(text):
    """去掉 AI 在 JSON 外面包的 ```json ... ``` 或 ``` ... ```。"""
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*\n?', '', text)
    text = re.sub(r'\n?```\s*$', '', text)
    return text.strip()


def chat_json(messages, retries=3):
    """调用大模型并解析为 JSON 对象（自动去代码块包裹）。"""
    text = chat(messages, retries)
    return json.loads(strip_code_fence(text))
