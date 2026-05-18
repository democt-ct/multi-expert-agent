# 技术选型 + 协作规范

> 本文档敲定所有技术选择（具体库/模型/版本），以及团队代码管理流程。
> 不再讨论"用A还是B"，直接照这个来。

---

## 1. 技术选型（所有决策已敲定）

### 1.1 总表

| 层 | 选择 | 版本 | 理由 |
|----|------|------|------|
| 语言 | Python | ≥3.11 | 生态最全 |
| 包管理 | Poetry | latest | 锁版本，比 pip freeze 好协作 |
| LLM | OpenAI API | gpt-4o-mini | 便宜、稳定、团队各自用自己 key |
| Embedding | OpenAI `text-embedding-3-small` | — | 同上，不需要额外部署 |
| 向量库 | Chroma | ≥0.6 | 零配置、内嵌运行、无 Docker |
| 重排序 | Cohere Rerank v2 | — | 免费额度够用，API 调用简单 |
| BM25 | `rank-bm25` | latest | 实现标准、轻量 |
| 文档加载 | `pypdf` + `python-docx` | latest | 字节数少、够用，不引 Unstructured |
| 分块 | LangChain `RecursiveCharacterTextSplitter` | latest | 企业文档段落规则，分块最稳 |
| Agent 框架 | **LangGraph（图编排） + 手写 ReAct（节点内）** | ≥0.2 | 图编排解决多 Agent 路由/交割；节点内 Agent 循环自己写 |
| 前端 | Streamlit | ≥1.40 | 5 分钟出效果，展示思维链方便 |
| 测试 | pytest | ≥8 | 标准 |
| 格式化 | ruff | latest | 快，一管二（lint + format） |

### 1.2 为什么不选那些热门替代

| 被拒绝 | 为什么不用 |
|--------|-----------|
| CrewAI | Manager Agent 是黑箱，控制不了路由和上下文传递——和我们的交割协议冲突 |
| AutoGen | 太重，适合研究不适合教学项目 |
| LangChain AgentExecutor | 高层封装、黑箱——我们用 LangGraph 的图编排 + 自己写 Agent 循环 |
| BGE-M3 本地 Embedding | 需要每人下载 2GB 模型 + 可能有 GPU 差异，协作麻烦 |
| Qdrant | 需要 Docker，不是所有人都想装 |
| Unstructured | 依赖重、安装慢，MVP 文档量根本不需要 |
| Semantic Chunking | 多调一次 LLM，效果提升有限，投入产出不成比例 |
| FastAPI | 不需要真正的后端服务，Streamlit 够了 |

### 1.3 RAG Pipeline 具体参数

| 参数 | 值 | 理由 |
|------|----|------|
| chunk_size | 500 tokens | 企业文档段落通常在 300-800 之间 |
| chunk_overlap | 80 tokens | 保留上下文过渡，避免截断关键句 |
| top_k（初次检索） | 10 | 保证召回，后续 reranker 再压缩 |
| top_k（重排序后） | 3 | 3 段足够回答一个事实性问题 |
| RRF k 值 | 60 | 向量检索引擎和 BM25 的权重平衡标准值 |
| Embedding 维度 | 512 | text-embedding-3-small 默认 |
| 相似度阈值 | 0.3 | 低于这个分数的 chunk 直接丢弃 |

### 1.4 LLM 调用参数

| 场景 | model | temperature |
|------|-------|-------------|
| Agent 回答问题 | gpt-4o-mini | 0.3 |
| Orchestrator 路由 | gpt-4o-mini | 0.0（贪婪，路由要稳定） |
| 重写检索 query | gpt-4o-mini | 0.1 |

---

## 2. 项目目录结构（定稿）

```
enterprise-multi-agent/
├── pyproject.toml            # Poetry 配置 + 依赖
├── .env.example              # API key 配置模板
├── .gitignore
├── README.md
│
├── PRD.md                    # 产品需求（已有）
├── TASK_BREAKDOWN.md         # 分工（已有）
├── docs/
│   └── INTERFACE_PROTOCOL.md # 接口协议（已有）
│
├── src/
│   ├── __init__.py
│   ├── main.py               # CLI 入口
│   │
│   ├── protocol/             # Person A
│   │   ├── __init__.py
│   │   ├── types.py          # AgentRequest / AgentResponse / AgentRegistration
│   │   ├── handoff.py        # 交割上下文构造
│   │   └── errors.py         # 错误类型 + 重试
│   │
│   ├── agents/               # Person A + B + C + D
│   │   ├── __init__.py
│   │   ├── base_agent.py     # ReAct 循环（Person A）
│   │   ├── orchestrator.py   # 路由 + 编排（Person A）
│   │   ├── hr_agent.py       # HR Agent（Person B）
│   │   ├── it_agent.py       # IT Agent（Person C）
│   │   └── legal_agent.py    # 法务 Agent（Person D）
│   │
│   ├── rag/                  # Person B
│   │   ├── __init__.py
│   │   ├── loader.py         # 文档加载
│   │   ├── chunker.py        # 分块
│   │   ├── embedder.py       # 向量化
│   │   ├── retriever.py      # 混合检索
│   │   ├── reranker.py       # 重排序
│   │   └── knowledge_base.py # 知识库管理（主对外接口）
│   │
│   ├── tools/                # Person B + C + D
│   │   ├── __init__.py
│   │   ├── base.py           # ToolDef 定义
│   │   ├── mock_data.py      # Mock 数据集中管理
│   │   ├── hr_tools.py
│   │   ├── it_tools.py
│   │   └── legal_tools.py
│   │
│   └── frontend/             # Person D
│       └── app.py            # Streamlit 界面
│
├── data/                     # 知识库原始文档（所有人）
│   ├── hr/
│   │   ├── 年假管理制度.md
│   │   ├── 考勤政策.md
│   │   ├── 薪酬福利说明.md
│   │   ├── 请假审批流程.md
│   │   └── 社保公积金政策.md
│   ├── it/
│   │   ├── 设备申领流程.md
│   │   ├── 报修指南.md
│   │   ├── 软件安装申请.md
│   │   ├── 密码和账号管理.md
│   │   └── 网络安全和VPN.md
│   └── legal/
│       ├── 数据保护条例.md
│       ├── 合同审批流程.md
│       ├── 保密协议说明.md
│       ├── 合规检查清单.md
│       └── 知识产权政策.md
│
├── tests/                    # Person D
│   ├── __init__.py
│   ├── test_rag.py           # RAG 检索准确性测试
│   ├── test_agents.py        # 各 Agent 独立测试
│   ├── test_orchestrator.py  # 路由 + 编排测试
│   ├── test_integration.py   # 端到端测试
│   └── eval_dataset.json     # 评估测试集
│
└── scripts/                  # 辅助脚本
    ├── build_kbs.py          # 一键构建 3 个知识库
    ├── eval.py               # 评估跑分
    └── demo.py               # Demo 专用脚本
```

---

## 3. 代码协作流程

### 3.1 Git 分支策略

```
main ─────────────────●──────────────────●────────── (保护分支，只进不出)
      ┌─────────────┐  │  ┌─────────────┐  │
      │ feat/rag     │──┘  │ feat/frontend│──┘
      └─────────────┘     └─────────────┘
      
# 分支命名规则
feat/<module>       # 新功能分支
fix/<thing>         # 修复分支
```

规则：
- **main 是唯一长期分支**，保护、不允许直接 push
- **每人从 main 拉自己的分支**，命名 `feat/<your-module>`，如 `feat/rag` `feat/hr-agent` `feat/it-agent` `feat/orchestrator`
- **每天至少 pull 一次 main**（有冲突立即解决，不要攒到 PR 时）
- **PR 必须有一个人 approve** 才能合入 main（不要自己批自己）
- **commit 信息用中文**，格式：`动词+模块: 做了什么`，如 `实现 rag/loader 的 PDF 和 MD 文档加载`

### 3.2 每个人第一次动手前

```bash
# 1. clone 仓库
git clone <repo-url>
cd enterprise-multi-agent

# 2. 安装 Poetry（如果没有）
pip install poetry

# 3. 安装依赖
poetry install

# 4. 配置自己的 API key
cp .env.example .env
# 编辑 .env，填入自己的 OPENAI_API_KEY 和 COHERE_API_KEY

# 5. 创建自己的工作分支
git checkout -b feat/<your-module>

# 6. 跑一下测试确认环境正常
poetry run pytest
```

### 3.3 每日协作节奏

```
上午开工 → git pull origin main（拿别人昨天合入的代码）
白天开发 → 在自己的分支上干活
收工前   → git push origin feat/<X>（推到远程，做远程备份）
准备合入 → 发 PR 到 main，找一个人 review
```

### 3.4 PR Review 检查清单

reviewer 至少检查这 4 点：

- [ ] 能否 import？（没有语法错误）
- [ ] 类型对不对？（AgentRequest/AgentResponse 字段对得上协议文档）
- [ ] 有没有硬编码的路径？（所有路径应该用项目根目录的相对路径）
- [ ] 有没有把 API key 写进代码？（只能从 `.env` 读）

### 3.5 接口变更同步

如果自己的模块需要改接口（比如给 AgentResponse 加字段），走这个流程：

1. **先在 protocol/types.py 加字段**，确保向后兼容（加可选字段，不要改已有字段名）
2. **更新 docs/INTERFACE_PROTOCOL.md** 对应章节
3. **在团队群/群里说一声**："AgentResponse 加了 X 字段，大家拉一下 main"
4. **其他人拉 main 后**在自己的 Agent 里支持新字段

---

## 4. 环境配置

### .env.example（提交到 Git）

```
OPENAI_API_KEY=sk-your-key-here
COHERE_API_KEY=your-cohere-key-here
```

### pyproject.toml 依赖（Person A 第一周创建）

```toml
[tool.poetry]
name = "enterprise-multi-agent"
version = "0.1.0"
description = "企业多专家 Agent 系统"
python = ">=3.11"

[tool.poetry.dependencies]
python = ">=3.11"
openai = ">=1.50"
langgraph = ">=0.2"
chromadb = ">=0.6"
langchain-text-splitters = ">=0.3"
pypdf = ">=5"
python-docx = ">=1"
rank-bm25 = ">=0.2"
cohere = ">=5"
python-dotenv = ">=1"
streamlit = ">=1.40"
click = ">=8"
pytest = ">=8"
ruff = ">=0.7"

[tool.poetry.group.dev.dependencies]

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]
```

### .gitignore

```
.env
__pycache__/
*.pyc
.venv/
.chroma/
chroma_db/
*.egg-info/
dist/
.streamlit/
```

---

## 5. Agent 框架使用方式：LangGraph 做编排 + 手写 ReAct 做节点

### 5.1 分界线

| 谁管 | 范围 |
|------|------|
| **LangGraph** | 图结构、节点调度、State 在节点间流转、条件路由 |
| **我们自己写** | 每个节点内部的 Agent 循环（ReAct）、RAG 检索、工具调用 |

**一句话：LangGraph 管"谁调谁"，我们管"怎么想"。**

### 5.2 面试话术（关键）

面试官问"为什么用 LangGraph？"时的回答：

> "我们的设计本质上是 **有向图**——Orchestrator 做意图路由，根据结果走不同分支。
> LangGraph 的 `StateGraph` + `conditional_edges` 天然匹配这个结构。
> 但我们没有用它的 `create_react_agent` 高层封装——每个节点的 Agent 循环、
> RAG 检索、工具调用都是自己写的。框架只帮我们管了'节点怎么连'
> 和'State 怎么流转'这两件事，核心的推理逻辑是我们自己的。"

### 5.3 节点内 ReAct 骨架

> **以下代码 LangGraph 不管——这是你自己写在每个 `*_agent_node` 函数里的。**

```python
class BaseAgent:
    def __init__(self, name, tools, kb, llm_client):
        self.name = name
        self.tools = tools          # list[ToolDef]
        self.kb = kb                # KnowledgeBase 实例
        self.client = llm_client    # OpenAI client

    def run(self, request: AgentRequest) -> AgentResponse:
        """ReAct 核心循环"""
        
        # Step 1: 检索相关知识
        retrieved = self.kb.query(request.query, top_k=10)
        
        # Step 2: 构造 prompt
        system_prompt = self._build_system_prompt(retrieved)
        messages = [{"role": "system", "content": system_prompt}]
        messages += request.conversation_history
        messages.append({"role": "user", "content": request.query})
        
        # Step 3: ReAct 循环（最多 5 次工具调用）
        tool_call_log = []
        for _ in range(request.max_tool_calls):
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=[t.to_openai_format() for t in self.tools],
                temperature=0.3
            )
            msg = response.choices[0].message
            
            if msg.content and not msg.tool_calls:
                # Agent 决定直接回答（不再调用工具）
                return AgentResponse(
                    agent_name=self.name,
                    answer=msg.content,
                    confidence=0.85,
                    tool_calls=tool_call_log,
                    retrieved_chunks=retrieved,
                    status="success"
                )
            
            if msg.tool_calls:
                # Agent 要调用工具 → 执行 → 把观察结果塞回对话
                for tc in msg.tool_calls:
                    result = self._execute_tool(tc.function.name, tc.function.arguments)
                    tool_call_log.append({...})
                    messages.append(msg)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result)
                    })
        
        # 达到最大调用次数仍无最终回答 → 强制生成
        messages.append({"role": "user", "content": "请基于以上信息给出最终回答。"})
        final = self.client.chat.completions.create(
            model="gpt-4o-mini", messages=messages, temperature=0.3
        )
        return AgentResponse(
            agent_name=self.name, answer=final.choices[0].message.content,
            confidence=0.6, tool_calls=tool_call_log,
            retrieved_chunks=retrieved, status="partial"
        )
    
    def _build_system_prompt(self, retrieved):
        """把检索结果拼进 system prompt"""
        ctx = "\n\n".join(
            f"[来源: {r['source']} · 相关度 {r['score']:.2f}]\n{r['content']}"
            for r in retrieved
        )
        return f"""你是{self.name}，基于知识库回答用户问题。
知识库找不到信息时明确告知，不要编造。

【知识库内容】
{ctx}"""
```

---

## 6. 常见问题（开工前必读）

| 问题 | 答案 |
|------|------|
| 我能不能用 pip 而不是 Poetry？ | 用 Poetry，不然版本锁不住，合代码时会互相踩 |
| OpenAI key 团队公用一个？ | 各用自己的，在 `.env` 里填自己的 key，`.env` 不提交 |
| 我能不能改别人的代码？ | 可以，但要先打招呼 + 单独的 fix 分支 + 对方 review |
| 什么时候需要重构？ | 当三个 Agent 里有重复代码时，提出来放到 base_agent 或工具函数里 |
| 环境怎么统一？ | `poetry.lock` 提交到 git，每个人都用 `poetry install` 装一样的版本 |
