# 任务分解与分工方案

> 本文档定义每个人的具体任务、模块依赖关系、交付物和时间安排。
> 基于 PRD + INTERFACE_PROTOCOL.md，团队需先一起过一遍接口协议再开工。

---

## 0. 依赖关系全景图

```
                    Phase 1（第1周）
                    ┌───────────────┐
                    │  rag/ 模块    │ ← Person B
                    │ (loader/     │
                    │  chunker/    │
                    │  embedder/   │
                    │  retriever/  │
                    │  reranker/   │
                    │  kb)         │
                    └───────┬───────┘
                            │ 所有人依赖
                            ▼
                 ┌──────────────────────┐
                 │  protocol/types.py   │ ← Person A
                 │  base_agent.py       │    (第1周可独立开发)
                 └──────────┬───────────┘
                            │
         ┌──────────────────┼──────────────────┐
         ▼                  ▼                  ▼
   ┌──────────┐      ┌──────────┐      ┌──────────┐
   │ hr_agent │      │ it_agent │      │legal_agent│
   │ hr_tools │      │ it_tools │      │legal_tools│
   │ HR 知识库│      │ IT 知识库│      │法务知识库 │
   └──────────┘      └──────────┘      └──────────┘
   Person B (第2周)   Person C (第2周)   Person D (第2周)
                            │
                            ▼
                   ┌──────────────────┐
                   │ orchestrator     │ ← Person A
                   │ 路由 + 交割 + 汇总│   (第3周)
                   └──────────────────┘
                            │
                            ▼
                   ┌──────────────────┐
                   │ 集成测试 + Demo   │ ← 全团队 (第4-5周)
                   │ 评估 + Streamlit  │
                   └──────────────────┘
```

---

## 1. Person A：架构 + Orchestrator

### 职责范围
- Agent 框架（base_agent.py、ReAct 循环）
- Orchestrator（路由、交割、汇总、兜底）
- 协议类型定义（protocol/ 目录）
- 最终集成

### 详细任务

| 周次 | 任务 | 交付物 | 依赖 |
|------|------|--------|------|
| 第1周 | 搭建项目骨架：目录结构、pyproject.toml、依赖配置 | 可运行的脚手架 | 无 |
| 第1周 | 实现 `protocol/types.py`：AgentRequest、AgentResponse、AgentRegistration dataclass | types.py | 无 |
| 第1周 | 实现 `protocol/handoff.py`：交割上下文构造器 | handoff.py | 无 |
| 第1周 | 实现 `protocol/errors.py`：错误类型 + 重试逻辑 | errors.py | 无 |
| 第2周 | 实现 `agents/base_agent.py`：ReAct 循环核心 | base_agent.py | protocol/types.py |
| 第2周 | 实现 `agents/orchestrator_agent.py`：意图路由（LLM Routing）| orchestrator_agent.py | base_agent.py, AGENT_REGISTRY |
| 第3周 | 实现跨 Agent 串行编排：交割 + 汇总逻辑 | orchestrator_agent.py（补充） | 各 specialist agent |
| 第3周 | 集成：将所有 Agent 接入 Orchestrator | 可运行版本 | 全部 Agent |
| 第4周 | 错误处理、兜底策略完善 | — | 集成测试反馈 |
| 第5周 | Demo 配合、走查 | — | — |

### 需要了解的技术
- ReAct 循环原理（Thought → Action → Observation → Final Answer）
- LLM 函数调用（tool calling）
- Python dataclass / Pydantic
- asyncio（可选，用于超时控制）

---

## 2. Person B：RAG 检索 + HR Agent

### 职责范围
- RAG Pipeline 全链路（所有人依赖）
- HR Agent + HR 知识库
- HR 工具

### 详细任务

| 周次 | 任务 | 交付物 | 依赖 |
|------|------|--------|------|
| 第1周 | **优先**实现 `rag/loader.py`：PDF / MD / TXT 文档加载 | loader.py | 无 |
| 第1周 | 实现 `rag/chunker.py`：RecursiveCharacterTextSplitter + 语义段落分割 | chunker.py | loader.py |
| 第1周 | 实现 `rag/embedder.py`：OpenAI Embeddings 封装 | embedder.py | 无 |
| 第1周 | 实现 `rag/retriever.py`：向量检索 + BM25 混合（RRF）| retriever.py | embedder.py |
| 第1周 | 实现 `rag/reranker.py`：Cohere Rerank 封装 | reranker.py | 无 |
| 第1周 | 实现 `rag/knowledge_base.py`：知识库管理（构建索引、检索接口）| knowledge_base.py | 以上所有 |
| 第2周 | 用 rag/ 模块构建 HR 知识库（3-5 份文档）| HR 知识库索引 | knowledge_base.py |
| 第2周 | 实现 `tools/hr_tools.py`：get_leave_balance, submit_leave_request | hr_tools.py | protocol/types.py |
| 第2周 | 实现 `agents/hr_agent.py`：继承 base_agent，绑定 HR RAG + 工具 | hr_agent.py | base_agent.py, knowledge_base.py |
| 第3周 | HR Agent 独立测试 + 调优 | 测试结果 | — |
| 第4周 | RAG 调优（chunk 大小、top-k、rerank） | 调优报告 | 评估反馈 |
| 第5周 | Demo 配合 | — | — |

### RAG 模块对外接口（其他人在第2周怎么用）

```python
# 其他人只需这样用 RAG：
from rag.knowledge_base import KnowledgeBase

# 初始化（在 Agent 启动时）
kb = KnowledgeBase(
    kb_name="hr_kb",
    docs_dir="data/hr/",
    embedding_model="text-embedding-3-small"
)
kb.build_index()  # 或加载已有索引

# 检索
results = kb.query("年假还剩几天", top_k=5)
# 返回：[{"content": "...", "source": "...", "score": 0.94}, ...]
```

### 需要了解的技术
- 文本分块策略（chunk size / overlap / 边界感知）
- Embedding 模型调用
- 向量检索（余弦相似度）
- BM25 关键词检索
- Reciprocal Rank Fusion（混合检索融合算法）
- 重排序（Rerank）

---

## 3. Person C：IT Agent + IT 知识库

### 职责范围
- IT Agent（复用 base_agent）
- IT 知识库文档收集/编写
- IT 工具

### 详细任务

| 周次 | 任务 | 交付物 | 依赖 |
|------|------|--------|------|
| 第1周 | 收集/编写 IT 知识库文档（3-5 份）| data/it/ 下的文档 | 无 |
| 第1周 | 熟悉 protocol/types.py 和 base_agent 接口 | — | Person A 完成后 |
| 第2周 | 实现 `tools/it_tools.py`：check_ticket_status, create_ticket, check_device_inventory | it_tools.py | tools/base_tool.py |
| 第2周 | 实现 `agents/it_agent.py`：继承 base_agent，绑定 IT RAG + 工具 | it_agent.py | base_agent.py, knowledge_base.py |
| 第3周 | IT Agent 独立测试 + 调优 | 测试结果 | — |
| 第3周 | 准备 IT 领域的 Demo 场景数据 | — | — |
| 第4周 | 与 Orchestrator 联调 | — | orchestrator 就绪 |
| 第5周 | Demo 配合 | — | — |

### 需要了解的技术
- ReAct Agent 的使用（继承 base_agent）
- LLM 函数调用（tool calling）
- 领域知识库构建（IT 运维领域）

---

## 4. Person D：法务 Agent + 评估体系 + 前端

### 职责范围
- 法务 Agent（复用 base_agent）
- 法务知识库文档
- 法务工具
- 评估测试集 + 跑分脚本
- Streamlit 前端

### 详细任务

| 周次 | 任务 | 交付物 | 依赖 |
|------|------|--------|------|
| 第1周 | 收集/编写法务知识库文档（3-5 份）| data/legal/ 下的文档 | 无 |
| 第1周 | 设计评估测试集（路由准确率、RAG 命中率、端到端满意度）| tests/eval_dataset.json | 无 |
| 第1周 | 实现 `tools/legal_tools.py`：search_contract, check_compliance | legal_tools.py | tools/base_tool.py |
| 第2周 | 实现 `agents/legal_agent.py`：继承 base_agent，绑定法务 RAG + 工具 | legal_agent.py | base_agent.py, knowledge_base.py |
| 第3周 | 法务 Agent 独立测试 + 调优 | 测试结果 | — |
| 第3周 | 实现 `scripts/eval.py`：评估脚本（跑所有测试集，出指标报告）| eval.py | 所有 Agent |
| 第4周 | 实现 Streamlit 前端：对话界面 + Agent 路由可视化 | app.py | 全系统集成 |
| 第4周 | 跑第一轮全量评估，输出指标 | 评估报告 | eval.py |
| 第5周 | Demo 配合、演示脚本、前端美化 | — | — |

### Streamlit 前端设计要点

```
┌──────────────────────────────────────────────┐
│  企业多专家助手                          user │
├──────────────────────────────────────────────┤
│                                              │
│  ┌────────────────────────────────────────┐  │
│  │ 用户：我下周请3天病假，笔记本最近很卡   │  │
│  │                                        │  │
│  │ 🤖 Orchestrator → 路由到 HR Agent      │  │  ← Agent 路由可视化
│  │ 📄 HR RAG → 检索病假政策...             │  │  ← RAG 检索过程
│  │ 🛠 HR Agent → submit_leave_request()    │  │  ← 工具调用
│  │ 🤖 Orchestrator → 路由到 IT Agent      │  │
│  │ 📄 IT RAG → 检索报修流程...             │  │
│  │ 🛠 IT Agent → create_ticket()           │  │
│  │                                        │  │
│  │ **已完成以下处理：**                     │  │  ← 最终回答
│  │ 病假已审批... 工单已提交 #1024...       │  │
│  └────────────────────────────────────────┘  │
│                                              │
│  [ 输入框...                     ] [发送]    │
└──────────────────────────────────────────────┘
```

### 需要了解的技术
- ReAct Agent 的使用（继承 base_agent）
- 评估体系设计（测试集构建、指标计算）
- Streamlit 快速原型
- 前端展示 Agent 思维链

---

## 5. 关键依赖与里程碑

### 时间线

```
第1周              第2周              第3周              第4周              第5周
├───────────────────┼───────────────────┼───────────────────┼───────────────────┤
                      
A: 项目骨架 ─── protocol ─── base_agent ─── orchestrator ─── 集成 ─── demo准备
                       ↘               ↘
B: rag/模块完全体 ─────→ hr_agent ─────── RAG调优 ────────
C: IT文档收集 ─────────→ it_agent ─────── 联调 ────────────
D: 法务文档收集 ───────→ legal_agent ──── eval ─── frontend ─ demo准备
```

### 关键里程碑

| 时间 | 里程碑 | 检查标准 |
|------|--------|---------|
| 第1周末 | RAG Pipeline 可跑通 | 对一份测试文档，query 能返回相关段落 |
| 第2周末 | 3 个 Agent 各自可独立运行 | 每人能在 CLI 单独调用自己的 Agent |
| 第3周末 | 全链路打通 | Orchestrator 能路由+管理3个Agent+串行编排 |
| 第4周末 | 评估达标 | 路由准确率 > 85%，RAG 命中率 > 80% |
| 第5周末 | Demo 就绪 | 3 个场景流畅运行，前端展示 Agent 思维链 |

---

## 6. 每人第一周的具体行动

### 👤 Person A
1. 创建项目目录结构（按 INTERFACE_PROTOCOL.md §8）
2. 创建 `pyproject.toml`，定好依赖（openai, chromadb, sentence-transformers, streamlit 等）
3. 实现 `protocol/types.py` 全部 dataclass
4. 实现 `protocol/handoff.py`（交割上下文构造/解析）
5. 实现 `protocol/errors.py`（重试 + 超时逻辑）
6. **交付出：** 一个空壳但可 import 的 `base_agent.py`

### 👤 Person B
1. 搭建 `rag/` 目录，安装依赖（langchain-text-splitters, chromadb, openai, rank-bm25）
2. 实现 loader → chunker → embedder → retriever → reranker → knowledge_base 完整链路
3. 找/写 1 份测试文档跑通全流程
4. **交付出：** `KnowledgeBase` 类，其他人能在第2周直接用

### 👤 Person C
1. 写 3-5 份 IT 知识库文档（设备申领流程、报修流程、软件安装指南、密码重置步骤、网络故障排查）
2. 阅读 INTERFACE_PROTOCOL.md，熟悉 Agent 和 Tool 接口
3. 定义 IT 工具的 mock 数据（`tools/mock_data.py` 里添加 IT 部分）
4. **交付出：** IT 知识库文档（markdown 格式）

### 👤 Person D
1. 写 3-5 份法务知识库文档（数据保护条例、合同审批流程、保密协议模板、合规检查清单）
2. 设计评估测试集：20-30 条测试用例，覆盖路由 + RAG + 工具调用
3. 定义法务工具的 mock 数据
4. **交付出：** 法务知识库文档 + `tests/eval_dataset.json`
