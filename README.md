# 学习助手（Study Assistant）

> 一款**把学习资料变成可交互 AI 学习工具**的个人学习助手：上传资料 → 围绕资料对话 → AI 自动出题测评 → 查看掌握进度 → 生成学习周报，形成「学—练—测—查—结」闭环。

[![Python](https://img.shields.io/badge/Python-3.9+-blue)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-green)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## 功能

| 模块 | 能力 |
| --- | --- |
| 📚 资料库 | 上传 PDF / PPT / Word / Markdown / TXT，自动解析分块 + 本地向量索引 |
| 💬 学习 | 选资料和 AI 对话，**流式逐字输出**、引用具体段落、AI 主动抛「追问」 |
| 📝 测评 | 自定义题型与难度，AI 出题（选择 / 判断 / 简答）自动批改，每题点评 |
| 🔁 错题本 | 答错自动收录，按遗忘曲线间隔重复（1/3/7/15 天），连续对 3 次攻克 |
| 📈 进度 | 三态掌握度（未测/学习中/已掌握）+ 0–100 连续分 + 雷达图 + 资料笔记 |
| 📊 报告 | 学习周报 + 成绩趋势折线图 + 掌握分布图，可下载 |
| 🔥 每日一练 | 连续学习 streak + 到期错题提醒 |

**核心亮点**：本地向量检索（RAG）、流式输出（SSE）、三态掌握度模型、错题本间隔重复。

---

## 技术栈

- **前端**：纯 HTML / CSS / JavaScript（无框架、无构建，零依赖开箱即用）
- **后端**：Python Flask + SQLite
- **大模型**：DeepSeek（OpenAI 兼容接口），四套系统提示词扮演「学习导师 / 命题官 / 阅卷官 / 报告撰写人」
- **检索**：分块 + 本地向量检索（fastembed + bge-small-zh-v1.5，512 维）+ 关键词召回兜底
- **测试**：pytest

---

## 快速启动

### 一键脚本（推荐）

| 系统 | 后端 | 前端 |
| --- | --- | --- |
| Windows | 双击 `start_backend.bat` | 双击 `start_frontend.bat` |
| macOS / Linux | `bash start_backend.sh` | `bash start_frontend.sh` |

脚本会自动创建虚拟环境、安装依赖、启动服务。

### 手动启动

```bash
# 1. 配置大模型
cp backend/.env.example backend/.env   # 然后编辑 .env 填入三项配置

# 2. 安装依赖
cd backend
python -m pip install -r requirements.txt

# 3. 启动（后端已托管前端）
python app.py
# 浏览器打开 http://127.0.0.1:5000
```

> 国内网络安装慢？加阿里云镜像：`python -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/`

### 30 秒演示

见 [`demo/demo.md`](demo/demo.md)——上传 `demo/示例讲义_大模型基础.md` 即可跑通完整闭环。

---

## 技术决策（为什么这么设计）

### 1. 为什么纯本地、不接云？

学习资料是个人数据，本地 SQLite + 本地向量模型意味着**数据全程不出本机**，无需部署服务器、无需联网（除首次下载模型外）。这是个人学习工具最贴合隐私与成本的选择。

### 2. 为什么 SQLite 而不是 MySQL/PostgreSQL？

单机个人使用，无并发、无多用户、无分布式需求。SQLite 零配置、零运维、单文件即库，是「够用且最简」的方案。若未来要多端同步，再引入服务端数据库不迟。

### 3. 为什么前端无框架、无构建？

5 个标签页的单页应用，交互复杂度可控。纯 HTML/CSS/JS 意味着：无 `node_modules`、无构建步骤、无版本锁死，任何人拿到仓库直接跑，**演示门槛降到最低**——这对「放 GitHub 展示」至关重要。

### 4. 检索演进：全文直喂 → 分块 + 关键词召回 → 本地向量检索

- **问题**：最初把整份资料全文直接喂给 LLM，超出上下文窗口（约 1.2 万字）就硬截断——**长文档后半部分 AI 完全看不到**，答案会基于不完整的上下文编造。
- **当前方案（分块 + 本地向量检索）**：上传解析后按段落切块（约 500 字/块，相邻块重叠 50 字避免切断语义），用本地 embedding 模型（fastembed + BAAI/bge-small-zh-v1.5，512 维）给每块算向量。提问时算问题向量 → 余弦相似度召回「最相关的 Top-N 段」喂给 LLM。**全程本地、免费、无云**。引用来源从「全文」变成「具体段落」（如「第 40 段」）；向量不可用或未命中时，自动退化为关键词召回兜底。

### 5. 为什么流式输出（SSE）？

传统「一次请求等完整结果」的体验像「提交表单」，用户盯着空白等 10–30 秒。改为 SSE 流式后，**首 token 延迟（TTFT）降到 2 秒内**，用户秒级看到第一个字，体验从「工具」变「对话」——这是「学习体验粘性」的第一抓手。

### 6. 掌握度模型：二值 → 三态 + 连续分 + 遗忘曲线

- **问题**：最初掌握度只有「掌握 / 未掌握」两档，且「没测过」被误判成「未掌握」——上传一门课提取出 50 个知识点、只测了 10 个，进度页会显示「40 个未掌握」，用户被「我啥都不会」的假象打击。
- **方案**：引入「未测（unseen）/ 学习中（learning）/ 已掌握（mastered）」三态 + 0–100 连续掌握分（基于最近 5 次作答平均分）+ 遗忘曲线衰减（掌握分随距上次作答天数 × 0.9^天 衰减），让掌握度真实反映「会到多熟」，并为后续「快忘了就提醒复习」打基础。

---

## 目录结构

```
项目根目录/
├── frontend/              # 前端（纯静态，由后端托管）
│   ├── index.html
│   ├── css/               # reset / layout / components / pages
│   └── js/                # app / api / chat / library / quiz / progress / report
├── backend/               # 后端
│   ├── app.py             # 启动入口（含前端托管）
│   ├── config.py          # 配置（读 .env）
│   ├── retrieval.py       # 分块 + 关键词召回（检索核心）
│   ├── llm.py             # 大模型调用（含流式）
│   ├── parsers.py         # 五格式文本提取
│   ├── prompts.py         # 四套系统提示词
│   ├── schema.sql         # 建表语句
│   └── routes/            # documents / chat / quiz / progress / reports
├── tests/                 # pytest 测试
├── demo/                  # 示例资料 + 演示指南
├── start_backend.bat/.sh  # 后端一键启动
├── start_frontend.bat/.sh # 前端一键启动
└── serve_frontend.py      # 前端静态服务 + /api 代理
```

---

## 测试

```bash
python -m pip install pytest
python -m pytest tests/
```

覆盖检索分块/召回、文本提取、题型配比等核心纯函数。

---

## 常见问题

- **装依赖失败/慢** → 用阿里云镜像（见上方）。
- **聊天/出题报「大模型未配置」** → 检查 `backend/.env` 三项是否填好。
- **上传 `.doc`/`.ppt` 失败** → 只支持 `.pdf`/`.pptx`/`.docx`/`.md`/`.txt`，老格式请另存为 `.docx`/`.pptx`。
- **扫描版 PDF 读不出文字** → 扫描件无文字层，需 OCR（暂不支持）。

---

## License

MIT（个人学习用途）
