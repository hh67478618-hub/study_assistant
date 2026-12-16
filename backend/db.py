"""SQLite 连接管理。"""

import os
import sqlite3

from flask import current_app, g


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db(app):
    """启动时执行 schema.sql 建表（IF NOT EXISTS，幂等），再做增量迁移。"""
    schema = os.path.join(app.config['BASE_DIR'], 'schema.sql')
    with app.app_context():
        db = get_db()
        with open(schema, encoding='utf-8') as f:
            db.executescript(f.read())
        db.commit()
        _migrate(db)


def _migrate(db):
    """旧库增量迁移：补缺失字段（幂等，字段存在则跳过）。"""
    cols = [r[1] for r in db.execute('PRAGMA table_info(user_knowledge_mastery)')]
    if 'score' not in cols:
        db.execute('ALTER TABLE user_knowledge_mastery ADD COLUMN score REAL')
        db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
