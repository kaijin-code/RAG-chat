# RAG 知识库系统

基于通义千问 + ChromaDB 的本地 RAG（检索增强生成）系统，支持 PDF/Markdown/TXT 文档的智能问答，重点保障回答准确率。

## 技术栈

| 类别 | 选型 |
|------|------|
| 语言 | Python 3.10+ |
| 向量数据库 | ChromaDB（本地持久化） |
| LLM | 通义千问 qwen-plus |
| Embedding | 通义千问 text-embedding-v3 |
| PDF 解析 | PyMuPDF |
| CLI | Click + Rich |

## 快速开始

### 1. 环境准备

```bash
# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境
# Git Bash:
source .venv/Scripts/activate
# CMD:
.venv\Scripts\activate
# PowerShell:
.venv\Scripts\Activate.ps1

# 安装依赖
python -m pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
# 复制配置模板
cp .env.example .env
```

编辑 `.env` 文件，填入通义千问 API Key：

```
DASHSCOPE_API_KEY=sk-your-actual-api-key
```

> API Key 获取地址：https://dashscope.console.aliyun.com/

### 3. 导入文档

将文档放入 `data/` 目录，然后执行导入：

```bash
# 导入单个文件
python cli/main.py ingest data/chromadb-guide.txt

# 导入整个目录（递归扫描）
python cli/main.py ingest ./data
```

支持的文件类型：`.pdf`、`.md`、`.markdown`、`.txt`、`.text`

### 4. 提问

```bash
# 单次查询
python cli/main.py query "ChromaDB 支持哪些距离度量？"

# 交互式对话
python cli/main.py chat
```

## CLI 命令

| 命令 | 说明 | 示例 |
|------|------|------|
| `ingest <path>` | 导入文档或目录 | `python cli/main.py ingest ./data` |
| `query <question>` | 单次查询 | `python cli/main.py query "如何配置连接池？"` |
| `chat` | 交互式对话 | `python cli/main.py chat` |
| `list` | 列出已索引文档 | `python cli/main.py list` |
| `delete <source>` | 删除指定文档 | `python cli/main.py delete docs/old.pdf` |
| `stats` | 查看知识库统计 | `python cli/main.py stats` |

## 项目结构

```
rag-blank/
├── .env.example          # 环境变量模板
├── requirements.txt      # Python 依赖
├── config/
│   └── settings.py       # 配置管理（pydantic-settings）
├── models/
│   └── schemas.py        # 数据模型
├── core/
│   ├── loader.py         # 文档加载（PDF/MD/TXT）
│   ├── chunker.py        # 语义分块策略
│   ├── embedder.py       # Embedding 生成
│   ├── vectorstore.py    # ChromaDB 向量存储
│   ├── retriever.py      # 检索 + 查询改写 + 重排序
│   ├── generator.py      # LLM 生成 + 来源引用
│   └── pipeline.py       # RAG 管线编排
├── cli/
│   └── main.py           # CLI 入口
├── data/                 # 文档存放目录
├── chroma_data/          # ChromaDB 持久化数据（自动生成）
└── tests/                # 测试文件
```

## 配置项

所有配置项均可通过 `.env` 文件或环境变量覆盖：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `DASHSCOPE_API_KEY` | （必填） | 通义千问 API Key |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | API 地址 |
| `LLM_MODEL` | `qwen-plus` | 对话模型 |
| `EMBEDDING_MODEL` | `text-embedding-v3` | 向量模型 |
| `LLM_TEMPERATURE` | `0.3` | 生成温度（越低越准确） |
| `CHUNK_SIZE` | `512` | 分块目标大小（token 数） |
| `CHUNK_OVERLAP` | `64` | 块间重叠（token 数） |
| `TOP_K` | `5` | 初始检索数量 |
| `RERANK_TOP_N` | `3` | 重排序后保留数量 |
| `ENABLE_QUERY_REWRITE` | `True` | 是否启用查询改写 |
| `CHROMA_PERSIST_DIR` | `./chroma_data` | 向量库存储路径 |
| `CHROMA_COLLECTION` | `documents` | Collection 名称 |

## 准确率设计

系统通过以下策略保障回答准确率：

1. **语义分块** — Markdown 按标题层级切分，PDF/TXT 按段落边界切分，保持语义完整
2. **Token 精确计量** — 使用 tiktoken 计算 token 数，而非字符估算
3. **块间重叠** — 64 token 重叠，避免关键信息被边界切断
4. **查询改写** — LLM 生成 2 个改写查询，多角度检索提高召回率
5. **轻量重排序** — 向量相似度 (70%) + 关键词覆盖率 (30%) 加权排序
6. **强制引用** — LLM 必须用 [1][2] 标注来源，回答可追溯
7. **拒答机制** — 资料不足时明确说明"无法回答"，不编造信息
8. **低温度生成** — temperature=0.3，减少幻觉

## 运行测试

```bash
python tests/test_loader.py
python tests/test_chunker.py
```

## 常见问题

**Q: PDF 是扫描版（图片），无法提取文本？**

系统暂不支持 OCR，仅处理文字版 PDF。扫描版 PDF 会被跳过并提示警告。

**Q: 更换了 Embedding 模型后无法检索？**

不同 Embedding 模型生成的向量维度不同，需要重新导入所有文档。删除 `chroma_data/` 目录后重新执行 `ingest`。

**Q: 如何添加新的文档类型支持？**

在 `core/loader.py` 的 `SUPPORTED_EXTENSIONS` 中添加扩展名，并在 `DocumentLoader` 中实现对应的 `_load_xxx` 方法。
