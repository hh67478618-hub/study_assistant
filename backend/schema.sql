-- 学习助手数据库表（SQLite）
-- 检索升级：新增 document_chunks 表，解析后按段落分块存储，供「关键词/向量」召回，
-- 替代原来的「读 documents.content 全文硬截断」方案。

CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER DEFAULT 1,
    file_name     TEXT NOT NULL,
    file_type     TEXT NOT NULL,
    file_path     TEXT,
    content       TEXT,
    size          INTEGER,
    parse_status  TEXT DEFAULT 'pending',
    upload_time   TEXT
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    chunk_index INTEGER,
    content     TEXT,
    location    TEXT,
    embedding   BLOB
);

CREATE TABLE IF NOT EXISTS conversations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER DEFAULT 1,
    title      TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role            TEXT NOT NULL,
    content         TEXT NOT NULL,
    sources         TEXT,
    created_at      TEXT
);

CREATE TABLE IF NOT EXISTS quizzes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER DEFAULT 1,
    document_ids TEXT,
    total_score  REAL,
    created_at   TEXT
);

CREATE TABLE IF NOT EXISTS questions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id            INTEGER NOT NULL,
    type               TEXT NOT NULL,
    stem               TEXT NOT NULL,
    options            TEXT,
    correct_answer     TEXT,
    key_points         TEXT,
    source             TEXT,
    knowledge_point_id INTEGER
);

CREATE TABLE IF NOT EXISTS answers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id     INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    user_answer TEXT,
    score       REAL,
    is_correct  INTEGER,
    reason      TEXT
);

CREATE TABLE IF NOT EXISTS knowledge_points (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL,
    source_document_id INTEGER
);

CREATE TABLE IF NOT EXISTS user_knowledge_mastery (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER DEFAULT 1,
    knowledge_point_id INTEGER NOT NULL,
    status             TEXT NOT NULL,
    score              REAL,
    updated_at         TEXT
);

CREATE TABLE IF NOT EXISTS mastery_history (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    knowledge_point_id INTEGER NOT NULL,
    score              REAL,
    status             TEXT,
    created_at         TEXT
);

CREATE TABLE IF NOT EXISTS review_schedule (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id    INTEGER NOT NULL,
    next_review_at TEXT,
    interval_days  INTEGER,
    review_count   INTEGER DEFAULT 0,
    mastered       INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS weekly_reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER DEFAULT 1,
    week_start TEXT,
    week_end   TEXT,
    content    TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS document_notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    content     TEXT,
    updated_at  TEXT
);
