# RAG 知识库系统 — 使用说明

## 项目简介

基于检索增强生成（RAG）的知识库问答系统。支持导入 PDF、Markdown、TXT 文档，通过语义分块、向量检索、查询重写和重排序，结合大语言模型生成带引用来源的准确回答。

提供 **CLI 命令行** 和 **Web 前端** 两种交互方式。

---

## 技术栈

| 层级 | 技术 |
|------|------|
| LLM | 通义千问 (qwen-plus / qwen3.7-max)，OpenAI 兼容接口 |
| 向量化 | text-embedding-v3 (DashScope) |
| 向量数据库 | ChromaDB (本地持久化) |
| 后端框架 | FastAPI + Uvicorn |
| 前端框架 | Vue 3 + TypeScript + Vite |
| UI 组件库 | Element Plus |
| CLI 框架 | Click + Rich |
| PDF 解析 | PyMuPDF |

---

## 目录结构

```
rag-blank/
├── config/settings.py          # 全局配置 (读取 .env)
├── models/schemas.py           # 数据模型定义
├── core/                       # 核心 RAG 管线
│   ├── pipeline.py             # 顶层管线编排
│   ├── loader.py               # 文档加载 (PDF/MD/TXT)
│   ├── chunker.py              # 语义分块 (Markdown/Text 两种策略)
│   ├── embedder.py             # 向量嵌入 (批量 + 单条)
│   ├── vectorstore.py          # ChromaDB 向量存储
│   ├── retriever.py            # 检索器 (查询重写 + 重排序)
│   └── generator.py            # LLM 生成器 (同步 + 流式)
├── api/                        # FastAPI Web 后端
│   ├── app.py                  # 应用入口、CORS、生命周期
│   ├── deps.py                 # 依赖注入
│   └── routes/
│       ├── chat.py             # 对话端点 (SSE 流式)
│       ├── documents.py        # 文档管理端点
│       └── stats.py            # 统计端点
├── web/                        # Vue 3 前端
│   └── src/
│       ├── api/index.ts        # API 客户端 (REST + SSE)
│       ├── views/
│       │   ├── ChatView.vue    # 对话页面
│       │   └── DocumentsView.vue # 文档管理页面
│       ├── components/         # UI 组件
│       └── router/index.ts     # 路由配置
├── cli/main.py                 # CLI 命令行入口
├── tests/                      # 单元测试
├── data/                       # 文档存储目录
├── chroma_data/                # ChromaDB 持久化数据
├── requirements.txt            # Python 依赖
└── .env                        # 环境变量配置
```

---

## 配置

在项目根目录创建 `.env` 文件：

```env
DASHSCOPE_API_KEY=sk-xxxxx
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
EMBEDDING_MODEL=text-embedding-v3
LLM_TEMPERATURE=0.3
CHUNK_SIZE=512
CHUNK_OVERLAP=64
TOP_K=5
RERANK_TOP_N=3
ENABLE_QUERY_REWRITE=true
CHROMA_PERSIST_DIR=./chroma_data
CHROMA_COLLECTION=documents
DOCUMENT_DIR=./data
```

---

## 启动方式

### 1. 安装依赖

```bash
# Python 依赖
python -m pip install -r requirements.txt

# 前端依赖
cd web && npm install
```

### 2. 启动 Web 服务

```bash
# 终端 1: 启动后端 (端口 8000)
python -m uvicorn api.app:app --reload --port 8000

# 终端 2: 启动前端 (端口 5173)
cd web && npm run dev
```

访问 `http://localhost:5173` 使用 Web 界面。
访问 `http://localhost:8000/docs` 查看自动生成的 API 文档。

### 3. CLI 命令行模式

```bash
# 导入文档
python cli/main.py ingest ./my_docs/

# 单次问答
python cli/main.py query "如何配置环境？"

# 交互式对话
python cli/main.py chat

# 查看文档列表
python cli/main.py list

# 删除文档
python cli/main.py delete "path/to/file.pdf"

# 知识库统计
python cli/main.py stats
```

---

## 已实现功能

### 核心 RAG 管线

- **多格式文档加载**: 支持 PDF、Markdown、TXT 文件，自动检测编码 (chardet)，递归扫描目录
- **语义分块**: 两种策略 — Markdown 按标题层级切分并保留章节面包屑；Text/PDF 按段落切分并映射页码。基于 tiktoken 精确控制 token 数 (默认 512 token/块，64 token 重叠)
- **向量嵌入**: 调用 DashScope text-embedding-v3，批量处理 (25 条/批)，自动重试
- **向量存储**: ChromaDB 本地持久化，余弦相似度检索，支持按来源 upsert 和删除
- **查询重写**: LLM 自动生成 2 条替代表述，扩大检索覆盖面
- **混合重排序**: 70% 向量相似度 + 30% 关键词覆盖率，取 Top 3 结果
- **引用生成**: LLM 回答中强制标注 `[1]`, `[2]` 等引用来源，信息不足时明确拒绝
- **流式输出**: `stream_generate()` 方法通过 OpenAI streaming API 逐 token 返回

### Web 后端 (FastAPI)

| 端点 | 方法 | 功能 |
|------|------|------|
| `/api/chat?question=...` | POST | 对话问答，SSE 流式返回 token 和引用来源 |
| `/api/documents` | GET | 获取已索引文档列表 |
| `/api/documents/upload` | POST | 上传文件并导入知识库 |
| `/api/documents/{source}` | DELETE | 删除指定文档 |
| `/api/stats` | GET | 获取知识库统计信息 |

- CORS 配置支持前后端分离开发
- SSE 流式端点使用线程队列实现真正的逐 token 推送
- 文件上传支持 multipart/form-data，自动保存到 DOCUMENT_DIR

### Web 前端 (Vue 3)

**对话页面 (`/`)**
- 消息列表展示用户提问和 AI 回答
- AI 回答支持 Markdown 渲染 (marked + DOMPurify)
- 流式逐字显示，带光标闪烁动画
- 回答底部展示引用来源列表 (文件名、页码、章节、相关度百分比)
- 点击引用来源弹出详情抽屉面板

**文档管理页面 (`/documents`)**
- 顶部统计面板: 文档总数、分块总数、集合名称、存储路径
- 拖拽上传区域: 支持 PDF/MD/TXT，上传后自动导入知识库并展示结果
- 文档列表表格: 显示来源路径、文件类型、分块数，支持单条删除 (带确认弹窗)

### CLI 命令行

- `ingest`: 导入单文件或整个目录
- `query`: 单次问答，带 Rich 格式化输出
- `chat`: 交互式对话循环 (quit/exit/q/退出 结束)
- `list`: 表格展示已索引文档
- `delete`: 按来源路径删除文档
- `stats`: 知识库统计信息
