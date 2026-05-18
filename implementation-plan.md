# 实现执行规格书 — 按人分册

> 本文档是给 4 个协作者的**独立执行说明**。
> 每人只看自己那一章即可，外加读一遍 §0 公共约定。
> 所有代码路径、函数签名、接口契约均已定稿，直接照着写。

---

## §0 公共约定（全员必读）

### 0.1 项目根目录名

```
enterprise-multi-agent/
```

### 0.2 仓库地址

由 Person A 创建初始仓库，其他人 clone。

### 0.3 分支命名

| 人 | 分支名 |
|----|--------|
| Person A | `feat/orchestrator` |
| Person B | `feat/rag-and-hr` |
| Person C | `feat/it-agent` |
| Person D | `feat/legal-and-eval` |

### 0.4 统一依赖（poetry add 时对齐）

```toml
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
```

### 0.5 引包约定

```
import 一律用项目绝对路径：
  from src.protocol.types import AgentRequest, AgentResponse
  from src.rag.knowledge_base import KnowledgeBase
```

---

## §1 Person A：项目骨架 + Orchestrator

### 1.1 你负责什么

| 文件 | 说明 |
|------|------|
| `pyproject.toml` | 项目配置 + 全部依赖 |
| `.env.example` | API key 模板 |
| `.gitignore` | 忽略规则 |
| `src/protocol/types.py` | AgentRequest / AgentResponse / AgentRegistration dataclass |
| `src/protocol/handoff.py` | 交割上下文构造器和解析器 |
| `src/protocol/errors.py` | 异常类型 + 重试策略 |
| `src/agents/base_agent.py` | BaseAgent 基类（ReAct 循环） |
| `src/agents/orchestrator.py` | Orchestrator Agent（路由 + 编排 + 汇总） |
| `src/main.py` | CLI 入口 |

### 1.2 你的输出决定了所有人的依赖

| 你输出的 | 谁依赖 | 什么时候需要 |
|----------|--------|-------------|
| `protocol/types.py` | B / C / D | 第1周末 |
| `agents/base_agent.py` | B / C / D | 第2周初 |
| `agents/orchestrator.py` | 集成测试 | 第3周末 |

### 1.3 `protocol/types.py` —— 必须精确实现的 dataclass

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class AgentRequest:
    """Orchestrator → Specialist Agent 的请求"""
    query: str
    agent_name: str
    conversation_history: list[dict] = field(default_factory=list)
    extracted_entities: dict = field(default_factory=dict)
    handoff_context: dict | None = None
    max_tool_calls: int = 5
    temperature: float = 0.3


@dataclass
class AgentResponse:
    """Specialist Agent → Orchestrator 的返回"""
    agent_name: str
    answer: str
    confidence: float
    tool_calls: list[dict] = field(default_factory=list)
    retrieved_chunks: list[dict] = field(default_factory=list)
    handoff_suggestions: list[dict] | None = None
    status: str = "success"            # "success" | "partial" | "failed"
    error: str | None = None
    processing_time_ms: int = 0
    tokens_used: int = 0


@dataclass
class AgentRegistration:
    """Agent 注册信息（Orchestrator 路由用）"""
    agent_name: str
    display_name: str
    description: str                   # 能力描述，Orchestrator 路由时作为 prompt 输入
    tool_descriptions: list[str] = field(default_factory=list)
```

### 1.4 `protocol/handoff.py` —— 交割上下文

必须实现两个函数：

```python
def build_handoff(from_agent: str, response: AgentResponse,
                  shared_context: dict) -> dict:
    """用上一个 Agent 的输出构造交割上下文，传给下一个 Agent"""
    pass

def merge_results(responses: list[AgentResponse]) -> str:
    """汇总多个 Agent 的回答，输出给用户的最终文本"""
    pass
```

### 1.5 `agents/base_agent.py` —— ReAct 循环基类

```python
from src.protocol.types import AgentRequest, AgentResponse
from src.rag.knowledge_base import KnowledgeBase
from src.tools.base import ToolDef
from openai import OpenAI

class BaseAgent:
    def __init__(
        self,
        name: str,
        tools: list[ToolDef],
        kb: KnowledgeBase,
        client: OpenAI
    ):
        self.name = name
        self.tools = tools
        self.kb = kb
        self.client = client

    def run(self, request: AgentRequest) -> AgentResponse:
        """
        ReAct 主循环：
        1. RAG 检索
        2. 构造 system prompt（检索结果做上下文）
        3. ReAct 循环（最多 max_tool_calls 次）
           - LLM 返回 tool_calls → 执行工具 → 把结果塞回对话
           - LLM 返回 content → 结束，返回 AgentResponse
        4. 达到上限 → 强制生成最终回答
        """
        raise NotImplementedError  # 你来实现

    def _build_system_prompt(self, query: str, retrieved: list[dict],
                             handoff: dict | None) -> str:
        """构造 system prompt：检索结果 + 交割上下文"""
        raise NotImplementedError  # 你来实现

    def _execute_tool(self, name: str, arguments: dict) -> dict:
        """执行工具并返回结果"""
        raise NotImplementedError  # 你来实现
```

### 1.6 `agents/orchestrator.py` —— 这是你最大的活

#### 1.6.1 AGENT_REGISTRY（硬编码的注册表）

```python
AGENT_REGISTRY = {
    "hr_agent": AgentRegistration(
        agent_name="hr_agent",
        display_name="HR 专家",
        description=(
            "负责回答人事制度、考勤、请假、薪酬福利、社保公积金相关问题。"
            "可以查询员工假期余额、提交请假申请。"
            "不处理技术和设备问题。"
        ),
        tool_descriptions=[
            "get_leave_balance(user_id) — 查询员工年假/病假剩余天数",
            "submit_leave_request(user_id, leave_type, start_date, end_date, reason) — 提交请假申请",
        ]
    ),
    "it_agent": AgentRegistration(
        agent_name="it_agent",
        display_name="IT 专家",
        description=(
            "负责回答 IT 设备申领、报修、软件安装、网络、密码和账号相关问题。"
            "可以查询工单状态、创建新工单、查询设备库存。"
            "不处理人事、法务问题。"
        ),
        tool_descriptions=[
            "check_ticket_status(ticket_id) — 查询工单处理状态",
            "create_ticket(user_id, issue_type, description, priority) — 创建 IT 工单",
            "check_device_inventory(device_type) — 查询设备库存",
        ]
    ),
    "legal_agent": AgentRegistration(
        agent_name="legal_agent",
        display_name="法务专家",
        description=(
            "负责回答合规、合同审批、数据保护、保密协议、知识产权相关法律政策问题。"
            "可以搜索合同条款、进行合规初步检查。"
            "不提供正式法律建议。"
        ),
        tool_descriptions=[
            "search_contract(keyword) — 搜索合同条款",
            "check_compliance(doc_summary) — 合规性初步检查",
        ]
    ),
    "fallback": AgentRegistration(
        agent_name="fallback",
        display_name="通用助手",
        description="当问题不属于以上任何领域时，提供通用兜底回答。",
        tool_descriptions=[],
    )
}
```

#### 1.6.2 Orchestrator 类

```python
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from typing import TypedDict, Annotated


class AgentState(TypedDict):
    """LangGraph 的全局 State"""
    messages: Annotated[list, add_messages]
    query: str
    route: str                              # "hr_agent" | "it_agent" | "legal_agent" | "fallback"
    handoff_context: dict
    final_answer: str
    agent_status: str


class Orchestrator:
    def __init__(self, client: OpenAI):
        self.client = client
        self.graph = self._build_graph()
        self.app = self.graph.compile()

    def _build_graph(self) -> StateGraph:
        """构造 LangGraph 图"""
        graph = StateGraph(AgentState)

        graph.add_node("orchestrator", self._orchestrator_node)
        graph.add_node("hr_agent", self._agent_node_factory("hr_agent"))
        graph.add_node("it_agent", self._agent_node_factory("it_agent"))
        graph.add_node("legal_agent", self._agent_node_factory("legal_agent"))
        graph.add_node("fallback", self._fallback_node)

        graph.set_entry_point("orchestrator")
        graph.add_conditional_edges("orchestrator", self._route_decision, {
            "hr_agent": "hr_agent",
            "it_agent": "it_agent",
            "legal_agent": "legal_agent",
            "fallback": "fallback",
        })
        for node in ["hr_agent", "it_agent", "legal_agent", "fallback"]:
            graph.add_edge(node, END)

        return graph

    def _orchestrator_node(self, state: AgentState) -> dict:
        """意图路由节点：用 LLM 判断问题归属"""
        # 把 AGENT_REGISTRY 的 description 塞进 prompt
        # LLM 返回 JSON: {"primary": "hr_agent", "secondary": null}
        # 返回 {"route": "hr_agent", ...}
        pass  # 你来写

    def _route_decision(self, state: AgentState) -> str:
        return state["route"]

    def _agent_node_factory(self, agent_name: str):
        """生成 Agent 节点的工厂函数"""
        def agent_node(state: AgentState) -> dict:
            agent = AGENT_INSTANCES[agent_name]  # 预初始化的 Agent 实例
            request = AgentRequest(
                query=state["query"],
                agent_name=agent_name,
                conversation_history=state["messages"],
                handoff_context=state.get("handoff_context"),
            )
            response = agent.run(request)
            return {
                "final_answer": response.answer,
                "agent_status": response.status,
                "handoff_context": build_handoff(agent_name, response, {}),
            }
        return agent_node

    def _fallback_node(self, state: AgentState) -> dict:
        return {
            "final_answer": "这个问题不在我的知识范围内。你可以询问以下领域的问题：请假、报修、合规、合同。",
            "agent_status": "partial",
        }

    def chat(self, query: str, history: list[dict] = None) -> str:
        """用户直接调用的入口"""
        result = self.app.invoke({
            "messages": history or [],
            "query": query,
            "route": "",
            "handoff_context": {},
            "final_answer": "",
            "agent_status": "",
        })
        return result["final_answer"]
```

### 1.7 意图路由设计 —— 这是关键的面试素材

**你在 Orchestrator 里要把这个 prompt 写清楚：**

```
你是一个问题路由专家。根据用户的问题，判断应该由以下哪个专家来处理。

专家列表：
- hr_agent (HR 专家): 负责回答人事制度、考勤、请假、薪酬福利...不处理技术和设备问题
- it_agent (IT 专家): 负责回答 IT 设备申领、报修、软件安装...不处理人事和法务问题
- legal_agent (法务专家): 负责回答合规、合同审批、数据保护...

如果用户问题同时涉及多个领域：
- 返回 primary（最核心的领域）
- 返回 secondary（次要领域，如果有的话）

如果问题不属于任何领域，返回 primary: "fallback"。

用户问题：{query}

请返回 JSON 格式：
{"primary": "agent_name", "secondary": "agent_name | null"}
```

**路由逻辑代码**：

```python
import json

def classify_intent(self, query: str) -> dict:
    response = self.client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": ROUTING_PROMPT},
            {"role": "user", "content": query}
        ],
        temperature=0.0,          # 路由必须稳定，不要变来变去
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)
```

**如果置信度低怎么办？**（这面试一定会被问）

```
策略：
1. 如果 LLM 返回的 primary 是 "fallback" → 走兜底节点
2. 如果 LLM 多次路由到不同 Agent（同一条 query 每次结果不一样）→ 
   加一个简单的规则层：先做关键词匹配（"请假"→hr，"报修"→it，"合同"→legal），
   关键词命中了就用规则结果，忽略 LLM 路由
3. 如果 primary 置信度不高 → 追问用户澄清：
   "你问的是请假问题还是设备问题？请确认一下。"
```

### 1.8 Person A 第一周交付物检查清单

- [ ] `pyproject.toml` 可用，`poetry install` 不报错
- [ ] `.env.example` 和 `.gitignore` 在仓库根目录
- [ ] `src/protocol/types.py` 3 个 dataclass 可 import
- [ ] `src/protocol/handoff.py` 两个函数通过单元测试
- [ ] `src/protocol/errors.py` 异常类可 import
- [ ] `src/agents/base_agent.py` 类骨架可 import（`run` 可以抛 NotImplementedError）
- [ ] `src/main.py` 可以 `poetry run python -m src.main` 启动（哪怕空壳）

---

## §2 Person B：RAG Pipeline + HR Agent

### 2.1 你负责什么

| 文件 | 说明 |
|------|------|
| `src/rag/loader.py` | 加载 PDF / MD / TXT / DOCX 文档 |
| `src/rag/chunker.py` | 分块（RecursiveCharacterTextSplitter） |
| `src/rag/embedder.py` | 向量化（OpenAI Embeddings） |
| `src/rag/retriever.py` | 混合检索（向量 + BM25 + RRF） |
| `src/rag/reranker.py` | 重排序（Cohere Rerank） |
| `src/rag/knowledge_base.py` | 知识库管理类（统一对外的接口） |
| `src/agents/hr_agent.py` | HR Agent（继承 BaseAgent） |
| `src/tools/hr_tools.py` | HR 工具（get_leave_balance, submit_leave_request） |
| `data/hr/*.md` | HR 知识库文档（3-5 份） |

### 2.2 RAG Pipeline 对外接口（C 和 D 只用这一个类）

```python
from src.rag.knowledge_base import KnowledgeBase

# 初始化（在 Agent 启动时做一次）
kb = KnowledgeBase(
    kb_name="hr_kb",
    docs_dir="data/hr/",
    embedding_model="text-embedding-3-small",
    chunk_size=500,
    chunk_overlap=80,
)

# 构建索引（第一次或文档变更后）
kb.build_index()

# 后续加载已有索引（重启时）
kb = KnowledgeBase(kb_name="hr_kb", docs_dir="data/hr/")
kb.load_index()

# 检索
results: list[dict] = kb.query("年假还剩几天", top_k=10)
# 返回格式：
# [
#   {"content": "...", "source": "年假管理制度.md", "chunk_index": 3, "score": 0.94},
#   ...
# ]
```

### 2.3 `rag/retriever.py` —— 混合检索具体实现

```python
from rank_bm25 import BM25Okapi
import numpy as np

def hybrid_search(query: str, chunks: list[dict], embeddings: list, 
                  vector_weight: float = 0.7) -> list[dict]:
    """
    混合检索 = 向量余弦相似度 × 0.7 + BM25 关键词匹配 × 0.3
    
    融合方式：Reciprocal Rank Fusion (RRF)
    
    score(chunk) = 1/(k + rank_vector(chunk)) + 1/(k + rank_bm25(chunk))
    其中 k = 60
    """
    # 你来实现
    pass
```

### 2.4 `rag/reranker.py` —— Cohere Rerank

```python
import cohere

def rerank(query: str, chunks: list[dict], top_k: int = 3) -> list[dict]:
    """
    对检索结果重排序。
    输入：top-10 检索结果（向量+BM25 混合后的）
    输出：top-3 重排序结果，score 字段更新为重排序分数
    """
    co = cohere.Client(os.getenv("COHERE_API_KEY"))
    response = co.rerank(
        query=query,
        documents=[c["content"] for c in chunks],
        top_n=top_k,
        model="rerank-v3.5",
    )
    # 按 rerank 结果重新排序并返回
    pass
```

### 2.5 `agents/hr_agent.py` —— HR Agent

继承 BaseAgent，无需重写 `run()`，只需：

1. 传入 HR 专属的工具列表 + HR 知识库实例
2. 实现 `_build_system_prompt()`（如果基类不够定制）

```python
from src.agents.base_agent import BaseAgent
from src.tools.hr_tools import HR_TOOLS

class HRAgent(BaseAgent):
    def __init__(self, client, kb):
        super().__init__(
            name="HR 专家",
            tools=HR_TOOLS,
            kb=kb,
            client=client,
        )
```

### 2.6 `tools/hr_tools.py` —— HR 工具定义

```python
from src.tools.base import ToolDef

def get_leave_balance_mock(user_id: str) -> dict:
    """Mock：返回假期余额"""
    MOCK = {
        "EMP001": {"annual": 7, "sick": 5},
        "EMP002": {"annual": 12, "sick": 3},
    }
    return MOCK.get(user_id, {"annual": 5, "sick": 5})


def submit_leave_request_mock(user_id: str, leave_type: str,
                               start_date: str, end_date: str,
                               reason: str) -> dict:
    """Mock：提交请假申请"""
    return {"status": "approved", "request_id": f"LR-{user_id}-{start_date}"}


HR_TOOLS = [
    ToolDef(
        name="get_leave_balance",
        description="查询员工假期余额（年假和病假）。输入员工 ID，返回剩余天数。",
        parameters={
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "员工 ID，如 EMP001"}
            },
            "required": ["user_id"],
        },
        implementation=get_leave_balance_mock,
    ),
    ToolDef(
        name="submit_leave_request",
        description="提交请假申请。输入员工 ID、假期类型、起止日期、理由。",
        parameters={
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "leave_type": {"type": "string", "enum": ["annual", "sick", "personal"]},
                "start_date": {"type": "string", "description": "格式 YYYY-MM-DD"},
                "end_date": {"type": "string", "description": "格式 YYYY-MM-DD"},
                "reason": {"type": "string"},
            },
            "required": ["user_id", "leave_type", "start_date", "end_date"],
        },
        implementation=submit_leave_request_mock,
    ),
]
```

### 2.7 HR 知识库文档清单

在 `data/hr/` 下创建以下 5 份 markdown 文档（每份 500-1500 字）：

| 文件名 | 内容 |
|--------|------|
| `年假管理制度.md` | 年假天数、累计规则、结转上限、审批流程 |
| `考勤政策.md` | 上下班时间、迟到处理、外勤打卡 |
| `薪酬福利说明.md` | 工资结构、社保公积金、年终奖 |
| `请假审批流程.md` | 各类假的申请方式、审批人、时效 |
| `病假和医疗期规定.md` | 病假工资比例、医疗期计算、证明材料要求 |

### 2.8 Person B 交付物检查清单

- [ ] RAG 全链路可跑通（一份测试文档 → 分块 → 索引 → 检索出相关内容）
- [ ] `KnowledgeBase.query()` 返回正确格式的 list[dict]
- [ ] 混合检索可切换（纯向量 / BM25 / 混合 + RRF）
- [ ] 重排序有效果（rerank 后的 score 和 order 发生变化）
- [ ] HR Agent 独立可跑：`agent.run(AgentRequest(...))` 返回 AgentResponse
- [ ] HR Agent 调用 `get_leave_balance` 工具成功
- [ ] 所有 HR 测试用例通过（至少 5 条）

---

## §3 Person C：IT Agent

### 3.1 你负责什么

| 文件 | 说明 |
|------|------|
| `src/agents/it_agent.py` | IT Agent（继承 BaseAgent）|
| `src/tools/it_tools.py` | IT 工具（check_ticket_status, create_ticket, check_device_inventory）|
| `data/it/*.md` | IT 知识库文档（3-5 份） |

### 3.2 `tools/it_tools.py`

三个 mock 工具：

```python
# 1. check_ticket_status(ticket_id) → {"status": "处理中", "assigned_to": "张三", "eta": "2个工作日"}
# 2. create_ticket(user_id, issue_type, description, priority) → {"ticket_id": "IT-1024", "status": "已创建"}
# 3. check_device_inventory(device_type) → {"available": 3, "model": "MacBook Pro M3"}
```

### 3.3 IT 知识库文档清单

| 文件名 | 内容 |
|--------|------|
| `设备申领流程.md` | 申请条件、审批流程、到货时间 |
| `报修指南.md` | 报修方式、故障分类、响应时效 |
| `软件安装申请.md` | 软件白名单、安装权限、常见问题 |
| `密码和账号管理.md` | 密码重置、双因素认证、账号锁定 |
| `网络和VPN配置.md` | VPN 安装、网络故障排查 |

### 3.4 `agents/it_agent.py`

和 Person B 的 HR Agent 完全相同的模式：

```python
from src.agents.base_agent import BaseAgent
from src.tools.it_tools import IT_TOOLS

class ITAgent(BaseAgent):
    def __init__(self, client, kb):
        super().__init__(name="IT 专家", tools=IT_TOOLS, kb=kb, client=client)
```

### 3.5 注意

- 你不需要写 RAG 模块——直接 `from src.rag.knowledge_base import KnowledgeBase`
- 你不需要写 BaseAgent——直接继承
- 你的核心工作：写好 `data/it/` 文档 + 注册工具 + 测试

### 3.6 Person C 交付物检查清单

- [ ] IT Agent 独立可跑
- [ ] IT Agent 调用 `create_ticket` 工具成功
- [ ] IT Agent 基于 RAG 正确回答设备申领问题
- [ ] 所有 IT 测试用例通过（至少 5 条）

---

## §4 Person D：法务 Agent + 评估 + 前端

### 4.1 你负责什么

| 文件 | 说明 |
|------|------|
| `src/agents/legal_agent.py` | 法务 Agent（继承 BaseAgent）|
| `src/tools/legal_tools.py` | 法务工具（search_contract, check_compliance）|
| `data/legal/*.md` | 法务知识库文档（3-5 份） |
| `tests/eval_dataset.json` | 评估测试集（20-30 条） |
| `scripts/eval.py` | 评估脚本 |
| `src/frontend/app.py` | Streamlit 前端 |

### 4.2 `tools/legal_tools.py`

两个 mock 工具：

```python
# 1. search_contract(keyword) → {"matches": [...], "total": N}
# 2. check_compliance(doc_summary) → {"compliant": True/False, "issues": [...], "risk_level": "low/medium/high"}
```

### 4.3 法务知识库文档清单

| 文件名 | 内容 |
|--------|------|
| `数据保护条例.md` | 个人信息保护、数据跨境、存储期限 |
| `合同审批流程.md` | 合同类型、审批权限、签约流程 |
| `保密协议说明.md` | 保密义务、违约金、竞业限制 |
| `合规检查清单.md` | 常规合规项、检查频率、违规处理 |
| `知识产权政策.md` | 职务作品归属、专利申请、商标保护 |

### 4.4 `tests/eval_dataset.json` —— 评估测试集

结构：

```json
[
  {
    "id": "test-001",
    "query": "我今年还剩几天年假？",
    "expected_route": "hr_agent",
    "expected_tool": "get_leave_balance",
    "expected_answer_contains": ["年假", "天"],
    "note": "单 Agent 简单路由测试"
  },
  {
    "id": "test-002",
    "query": "笔记本蓝屏了怎么办？",
    "expected_route": "it_agent",
    "expected_tool": "create_ticket",
    "expected_answer_contains": ["报修", "工单"],
    "note": "单 Agent + 工具调用"
  },
  {
    "id": "test-003",
    "query": "员工数据能存到境外服务器吗？",
    "expected_route": "legal_agent",
    "expected_tool": null,
    "expected_answer_contains": ["数据保护", "合规"],
    "note": "单 Agent 纯 RAG 回答"
  },
  {
    "id": "test-004",
    "query": "我今天晚饭吃什么？",
    "expected_route": "fallback",
    "expected_tool": null,
    "expected_answer_contains": ["不在", "范围"],
    "note": "兜底路由测试"
  },
  {
    "id": "test-005",
    "query": "我请病假顺便笔记本报修",
    "expected_route": "hr_agent",
    "expected_tool": null,
    "expected_answer_contains": ["病假", "报修"],
    "note": "跨域问题（HR 为主）——测试 Agent 是否会提出 handoff"
  }
  // ... 共 20-30 条
]
```

### 4.5 `scripts/eval.py` —— 评估指标

```python
# 输出以下指标：
# 1. 路由准确率 = 正确路由次数 / 总测试次数
# 2. 工具调用准确率 = 正确调用工具次数 / 应调用工具次数
# 3. RAG 命中率 = 回答基于检索片段的次数 / 总测试次数
# 4. 端到端成功率 = 人工判断回答合格次数 / 总测试次数
```

### 4.6 `src/frontend/app.py` —— Streamlit 前端

页面结构：

```
┌──────────────────────────────────────────────┐
│  🏢 企业多专家助手                 [侧边栏]   │
├──────────────────────────────────────────────┤
│                                              │
│  ┌─ 对话区 ──────────────────────────────┐   │
│  │                                       │   │
│  │  👤 用户：我下周请病假，笔记本想报修    │   │
│  │                                       │   │
│  │  ┌─────────────────────┐              │   │
│  │  │ 🔀 Orchestrator      │              │   │
│  │  │ → 路由到 HR Agent   │              │   │  ← 展示路由决策
│  │  └─────────────────────┘              │   │
│  │  ┌─────────────────────┐              │   │
│  │  │ 🏥 HR Agent          │              │   │
│  │  │ 📄 RAG: 检索到3段    │              │   │  ← 展示 RAG 检索
│  │  │ 🛠 调用: get_leave   │              │   │  ← 展示工具调用
│  │  │ ✅ 返回: 病假已审批   │              │   │
│  │  └─────────────────────┘              │   │
│  │  ┌─────────────────────┐              │   │
│  │  │ 🔀 Orchestrator      │              │   │
│  │  │ 交割 → IT Agent     │              │   │
│  │  └─────────────────────┘              │   │
│  │  ┌─────────────────────┐              │   │
│  │  │ 💻 IT Agent          │              │   │
│  │  │ 🛠 调用: create_     │              │   │
│  │  │    ticket            │              │   │
│  │  │ ✅ 工单 #1024 已创建  │              │   │
│  │  └─────────────────────┘              │   │
│  │                                       │   │
│  │  🤖 最终回答：                        │   │
│  │  病假已审批...工单 #1024 已创建...     │   │
│  └───────────────────────────────────────┘   │
│                                              │
│  ┌──────────────────────────────────────┐    │
│  │ 输入框...                    [发送]   │    │
│  └──────────────────────────────────────┘    │
└──────────────────────────────────────────────┘
```

注意：每个 Agent 节点在前端显示为可折叠卡片，包含 RAG 检索内容、工具调用记录和返回结果。

### 4.7 Person D 交付物检查清单

- [ ] 法务 Agent 独立可跑
- [ ] 评估测试集 20-30 条，覆盖路由 / 工具 / RAG / 兜底
- [ ] `eval.py` 跑得出 4 个指标分数
- [ ] Streamlit 前端可以对话，展示 Agent 路由过程
- [ ] 至少 3 个 Demo 场景跑通

---

## §5 集成顺序（全团队）

```
第1周末：
  Person A 完成 §1.8（项目骨架 + protocol + base_agent 空壳）
  Person B 完成 RAG 全链路 + KnowledgeBase 接口
  Person C 完成 IT 知识库文档
  Person D 完成法务知识库文档 + 评估测试集草稿

第2周末：
  Person A 完成 base_agent.py 可工作的 ReAct 循环
  Person B 完成 HR Agent + HR 工具（用 Person A 的 base_agent）
  Person C 完成 IT Agent + IT 工具（用 Person A 的 base_agent + Person B 的 KnowledgeBase）
  Person D 完成法务 Agent + 法务工具

第3周末：
  Person A 完成 Orchestrator + LangGraph 图
  全团队联调：Orchestrator 能正确路由到 3 个 Agent

第4周末：
  Person D 评估跑分
  Person A 错误处理 + 兜底完善

第5周：
  Person D 前端美化
  全团队 Demo 彩排
```
