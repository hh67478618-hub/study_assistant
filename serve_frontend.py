#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""前端静态服务器 + /api 反向代理到后端。

用途：前后端分离启动时使用。本脚本在 8000 端口提供 frontend 静态文件，
并把 /api 开头的请求转发到后端（127.0.0.1:5000），解决前端相对路径 /api 的跨端口问题。

依赖：仅 Python 标准库（http.server / urllib），无需额外安装。
用法：python serve_frontend.py
"""

import http.server
import os
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(HERE, 'frontend')
BACKEND = 'http://127.0.0.1:5000'
PORT = 8000


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def _proxy(self):
        """把 /api/* 请求转发到后端。"""
        length = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(length) if length > 0 else None

        req = urllib.request.Request(BACKEND + self.path, data=body, method=self.command)
        content_type = self.headers.get('Content-Type')
        if content_type:
            req.add_header('Content-Type', content_type)

        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = resp.read()
                self.send_response(resp.status)
                self.send_header('Content-Type', resp.headers.get('Content-Type', 'application/json'))
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            msg = '{"message": "Backend not running. Please start the backend first."}'.encode('utf-8')
            self.send_response(502)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)

    def do_GET(self):
        if self.path.startswith('/api/'):
            self._proxy()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path.startswith('/api/'):
            self._proxy()
        else:
            super().do_POST()

    def do_DELETE(self):
        if self.path.startswith('/api/'):
            self._proxy()
        else:
            super().do_DELETE()

    def log_message(self, fmt, *args):
        pass  # 静默访问日志


def main():
    with http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Handler) as httpd:
        print('Frontend running at http://127.0.0.1:%d' % PORT)
        print('API requests are proxied to %s (start the backend first)' % BACKEND)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print('\nStopped.')


if __name__ == '__main__':
    main()
