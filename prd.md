# 企业多专家 Agent 系统 — PRD

> Product Requirements Document v0.1  
> 目标：教学项目 + 求职作品集 | 团队协作开发

---

## 1. 产品背景与动机

### 1.1 背景

企业内部有大量分散的知识（HR 政策、IT 运维手册、法务合规文档、财务报销流程），员工需要花大量时间在多个系统/文档之间切换。现有方案要么是纯关键词搜索（准确率低），要么是单一 Chatbot（一个模型回答所有领域，幻觉率高）。

### 1.2 目标

构建一个**多专家 Agent 系统**，每个 Agent 拥有独立的知识库和工具集，由 Orchestrator Agent 统一调度，实现：

- 员工用自然语言提问，系统自动路由到对应专家
- 复杂跨域问题自动协调多个 Agent 接力回答
- 每个 Agent 的回答基于其专属 RAG 知识库，降低幻觉

### 1.3 非目标（明确不做）

- 不涉及真实企业数据安全/权限（用模拟数据）
- 不做生产级高并发（不考虑多租户、负载均衡）
- 不做完整 UI（以 CLI / Streamlit demo 为主）
- 不接入真实企业系统（工具是 mock 或沙箱版）

---

## 2. 用户场景与 Persona

### 2.1 目标用户（Demo 视角）

| Persona | 典型问题 | 期望 |
|---------|---------|------|
| 普通员工 | "我今年还剩几天年假？" | 快速准确回答 |
| 员工 | "笔记本坏了怎么报修？"+ "病假工资怎么算？" | 一次提问覆盖两个领域 |
| 管理者 | "我们部门上季度报销超支了多少？" | 跨 Agent 汇总 |

### 2.2 面试官视角（关键）

面试官看的不是产品功能，而是**技术决策**：

- 为什么用 Multi-Agent 而不是一个 Agent 加长 prompt？
- Agent 交割协议怎么设计的？上下文如何传递？
- RAG 召回失败了有什么兜底？
- 路由错误了怎么恢复？

这些会反映在 PRD 的架构设计里。

---

## 3. 系统架构

### 3.1 整体架构

```
                    ┌─────────────────────┐
                    │    用户界面 (CLI)     │
                    └─────────┬───────────┘
                              │
                    ┌─────────▼───────────┐
                    │   Orchestrator      │
                    │   Agent (路由/规划)  │
                    │                     │
                    │  - 意图识别          │
                    │  - Agent 路由        │
                    │  - 跨 Agent 编排     │
                    │  - 兜底/降级         │
                    └──┬──┬──┬──┬──┬─────┘
                       │  │  │  │  │
          ┌────────────┘  │  │  │  └────────────┐
          │               │  │  │                │
    ┌─────▼─────┐  ┌─────▼──▼──▼──────┐  ┌─────▼─────┐
    │  HR Agent  │  │  IT Agent      │  │ 法务 Agent  │
    │            │  │                │  │            │
    │ RAG: 人事   │  │ RAG: 运维文档  │  │ RAG: 合规   │
    │ 制度/流程  │  │ 设备/工单      │  │ 合同/政策   │
    │            │  │                │  │            │
    │ Tools:     │  │ Tools:         │  │ Tools:     │
    │ · 查假期   │  │ · 查工单状态   │  │ · 查合同   │
    │ · 提交审批 │  │ · 重启服务     │  │ · 合规检查 │
    └────────────┘  └────────────────┘  └────────────┘
```

### 3.2 Agent 定义

#### 3.2.1 Orchestrator Agent

| 属性 | 说明 |
|------|------|
| 职责 | 接收用户输入，判断意图，路由到正确的 Specialist Agent，必要时协调多个 Agent |
| 输入 | 用户自然语言问题 + 历史对话上下文 |
| 输出 | 最终回答（或经 Agent 处理后的汇总） |
| 关键技术 | 意图分类（LLM based / lightweight classifier）、Agent 状态追踪 |
| 兜底策略 | 无法路由时 → 追问澄清；连续失败 → 降级为通用 LLM 回答 |

**跨 Agent 交割协议**：

```
交割消息格式:
{
  "from_agent": "orchestrator",
  "to_agent": "hr_agent",
  "context": {
    "user_id": "xxx",
    "query": "我下周请病假，工资怎么算？",
    "conversation_history": [...],
    "already_answered": []  // 已处理的部分
  },
  "expected_output": "病假工资计算方式",
  "handoff_type": "single"  // single | chain | parallel
}
```

#### 3.2.2 HR Agent

| 属性 | 说明 |
|------|------|
| RAG 知识库 | 人事制度、考勤政策、请假流程、薪酬福利文档 |
| 工具 | `get_leave_balance(user_id)`, `submit_leave_request(user_id, type, dates)`, `get_policy(policy_name)` |
| 典型场景 | "我今年年假还剩几天？" → RAG 检索 + 查工具 |
| 边界 | 不处理技术问题、不处理薪酬具体计算细节 |

#### 3.2.3 IT Agent

| 属性 | 说明 |
|------|------|
| RAG 知识库 | IT 运维手册、设备申领流程、常见故障排查指南 |
| 工具 | `check_ticket_status(ticket_id)`, `create_ticket(user_id, issue_type, description)`, `check_device_inventory(device_type)` |
| 典型场景 | "笔记本蓝屏怎么办？" → RAG 检索排查步骤 + 如需保修提工单 |
| 边界 | 不处理人事问题 |

#### 3.2.4 法务 Agent

| 属性 | 说明 |
|------|------|
| RAG 知识库 | 合规政策、合同模板、数据保护条例 |
| 工具 | `search_contract(contract_id)`, `check_compliance(doc_text)` |
| 典型场景 | "员工数据能存到境外服务器吗？" → RAG 检索合规条款 |
| 边界 | 不提供法律建议（带 disclaimer） |

### 3.3 RAG Pipeline（每个 Agent 独立一份）

```
文档 (PDF/MD) → 加载 → 分块 → Embedding → 向量库 (Chroma/Qdrant)
                                                    ↑
用户提问 → 意图路由 → [Agent] → 查询重写 → 向量检索 + BM25 混合
                                              ↓
                                          重排序
                                              ↓
                                          LLM 生成回答
```

**关键设计决策**：

| 决策 | 选择 | 理由 |
|------|------|------|
| 分块策略 | RecursiveCharacter + 按语义段落 | 企业文档段落边界清晰 |
| Embedding 模型 | text-embedding-3-small / BGE-M3 | 兼顾质量与成本 |
| 向量库 | Chroma（本地）/ Qdrant（可 docker） | 方便 demo；可升级 |
| 检索方式 | 向量 + BM25 混合 (Reciprocal Rank Fusion) | 关键词匹配兜底 |
| 重排序 | Cohere Rerank / BGE-Reranker | 提升 top-k 精度 |

---

## 4. 功能需求分级

### P0 — MVP 必做

| ID | 功能 | 涉及模块 |
|----|------|---------|
| F1 | 用户输入自然语言，系统返回回答 | 全链路 |
| F2 | Orchestrator 能正确识别意图并路由到对应 Agent | Orchestrator |
| F3 | HR Agent 能基于 RAG 回答人事政策问题 | HR Agent + RAG |
| F4 | IT Agent 能基于 RAG 回答 IT 问题 | IT Agent + RAG |
| F4b | 法务 Agent 能基于 RAG 回答合规/合同问题 | 法务 Agent + RAG |
| F5 | 每个 Agent 能调用至少一个 mock 工具（查假期/查工单/查合同） | 各 Agent |
| F6 | 每个 Agent 有独立的 RAG 知识库 | RAG Pipeline |

### P1 — 重要

| ID | 功能 | 涉及模块 |
|----|------|---------|
| F7 | Orchestrator 支持跨 Agent 串行编排（先问 HR 再问 IT） | Orchestrator |
| F8 | RAG 混合检索（向量 + BM25） | RAG |
| F9 | 重排序 | RAG |
| F10 | 对话历史记忆管理（记住本轮上下文） | All |

### P2 — 锦上添花

| ID | 功能 |
|----|------|
| F11 | （已升级至 P0） |
| F12 | Agent 并行调用（HR 和 IT 同时查） |
| F13 | Streamlit / Gradio 前端 |
| F14 | 评估脚本（路由准确率 + RAG 命中率） |
| F15 | Agent 超时/重试机制 |

---

## 5. 技术栈建议

| 层 | 技术 | 理由 |
|----|------|------|
| 语言 | Python 3.11+ | LLM 生态最成熟 |
| LLM | OpenAI API / 本地 Ollama | 开发用 OpenAI，面试可展示本地部署能力 |
| Agent 框架 | 自建简版 ReAct（或 LangGraph 做骨架） | 面试不变成"调包侠" |
| Embedding | OpenAI Embeddings / BGE-M3 | 灵活选择 |
| 向量库 | Chroma | 零配置，适合 demo |
| 重排序 | Cohere Rerank | API 简单 |
| CLI | Click / Typer | 快速搭建命令行界面 |
| Demo UI | Streamlit | 快速出效果 |
| 评估 | 自建 eval pipeline | 面试加分项 |

---

## 6. 数据 / 知识库

需要准备模拟的企业文档数据：

| 知识库 | 文档类型 | 建议来源 |
|--------|---------|---------|
| HR | 请假制度、考勤规则、薪酬福利说明 | 用公开企业制度改写 |
| IT | 设备申领流程、软件安装指南、报修流程 | 模仿企业 IT wiki |
| 法务 | 数据保护条例摘要、合同审批流程 | 用公开法律知识 |
| 通用 | 公司简介、组织架构 | 虚构一家公司 |

每份知识库预计 5-10 份文档，每份 500-2000 字，总量可控。

---

## 7. 评估指标

| 指标 | 定义 | 目标 |
|------|------|------|
| **路由准确率** | Orchestrator 正确分配到 Agent 的比例 | > 90% |
| **RAG 命中率** | LLM 回答基于检索到的正确文档片段 | > 85% |
| **工具调用正确率** | Agent 在正确时机调用了正确的工具 | > 90% |
| **端到端满意度** | 人工判断回答是否完整正确 | > 80% |
| **跨 Agent 成功率** | 多步编排完整走完的比例 | > 70% |

每个评估指标要有测试集（20-50 条测试用例）。

---

## 8. 阶段规划

### Phase 1：RAG Pipeline（1 周）
- RAG 加载 → 分块 → Embedding → 检索
- 用一份测试文档跑通全流程
- 确定分块策略和 Embedding 模型

### Phase 2：Agent + 3 个 Specialist（2 周）
- 自建简版 ReAct Agent 循环
- HR Agent + HR RAG 知识库（至少 3 份文档）
- IT Agent + IT RAG 知识库
- 法务 Agent + 法务 RAG 知识库
- 每个 Agent 配至少一个 mock 工具
- CLI 交互

### Phase 3：Orchestrator + 编排（1 周）
- Orchestrator 意图识别 + 路由
- 跨 Agent 串行编排 + 交割协议
- 兜底和降级策略

### Phase 4：效果打磨（1 周）
- 混合检索 + 重排序
- 对话记忆
- 评估测试集 + 指标跑分

### Phase 5：Demo 准备（1 周）
- Streamlit 前端
- 准备 3 个 demo 场景
- 走查和彩排

---

## 9. 团队分工建议（以 4 人为例）

| 角色 | 负责模块 | 面试时能讲什么 |
|------|---------|-------------|
| A: 架构+编排 | Orchestrator、Agent 交割协议、ReAct 循环 | 多 Agent 编排设计、容错、状态管理 |
| B: RAG 检索 | RAG Pipeline（分块/Embedding/检索/重排序） | 分块策略选型、混合检索实现、rerank 效果提升 |
| C: HR Agent | HR Agent + HR 知识库 + 工具 | Agent 内部实现、RAG + Tool 融合决策 |
| D: 法务 Agent + 评估 | 法务 Agent + 法务 RAG + 评估体系 | Agent 实现 + 评估指标设计 |
| 公共（每人） | 各自 Agent 的 3-5 份知识库文档 | 数据构建、领域知识梳理 |

每个人有**独立可展示的模块**，同时每个模块又能串成完整 demo。

---

## 10. Demo 场景脚本

### 场景 1：单 Agent 简单查询（展示 RAG 效果）

> **用户**：我今年年假还剩几天？  
> **预期**：Orchestrator 路由到 HR Agent → RAG 检索出年假政策 → 调用 `get_leave_balance()` → 返回结果

### 场景 2：跨 Agent 复合查询（展示 Multi-Agent 亮点）

> **用户**：我下周请 3 天病假，顺便笔记本最近很卡想报修  
> **预期**：
> 1. Orchestrator 判断跨 HR + IT 两个领域
> 2. → HR Agent：查病假政策 + 提交请假申请
> 3. → 交割给 IT Agent：RAG 检索报修流程 + 创建工单
> 4. → 汇总回答："病假已审批（工资按 80% 计算），IT 工单已提交 #1024"

### 场景 3：边界情况（展示兜底）

> **用户**：今天的晚饭吃什么？  
> **预期**：Orchestrator 无法路由 → 兜底："这个问题不在我的知识范围内，你可以问：请假、报修、合同相关的问题"

---

## 11. 已确认决策（2025 团队共识）

| 决策项 | 结论 | 理由 |
|-------|------|------|
| Agent 通信模式 | **Orchestrator 中转** | 集中调度便于 demo 展示和 debug，加新 Agent 只需加路由规则 |
| LLM 方案 | **OpenAI API（各自用自己的 key）** | 质量稳定、无需本地 GPU，团队各自管理额度 |
| MVP Agent 数量 | **3 个（HR + IT + 法务）** | 分工刚好匹配 3-4 人团队，知识库各有特色 |
| 知识库语言 | **中文** | 中文企业文档更好找，团队也最熟悉 |
| 工具实现 | **Mock 优先**，后期可接真实 API 沙箱 | MVP 聚焦逻辑正确性，不依赖外部系统 |
| 开发语言 | **Python 3.11+** | LLM/RAG 生态最成熟 |

### 待继续讨论的问题

1. Agent 间上下文传递的格式是标准化 schema 还是自由文本？
2. 是否使用 Agent 框架（LangGraph / 自建）？

---

*本文档为初始 PRD，后续随讨论迭代。*
