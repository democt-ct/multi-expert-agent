<# 企业多专家 Agent 系统

企业内部有大量分散的知识（HR 政策、IT 运维手册、法务合规文档、财务报销流程），员工需要花大量时间在多个系统/文档之间切换。本系统构建一个**多专家 Agent 系统**，每个 Agent 拥有独立的知识库和工具集，由 Orchestrator Agent 统一调度。

## 架构概览

```
用户输入 → Orchestrator Agent (路由/编排)
               ├── HR Agent    (人事制度/考勤/请假)
               ├── IT Agent    (设备/报修/工单)
               └── 法务 Agent   (合规/合同/数据保护)
```

## 快速开始

```bash
# 安装依赖
poetry install

# 配置 API Key
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY 和 COHERE_API_KEY

# 运行 CLI
poetry run python -m src.main
```

## 项目结构

```
src/
├── main.py              # CLI 入口
├── protocol/            # 协议层 (AgentRequest/Response/交割)
├── agents/              # Agent 实现 (BaseAgent + 各 Specialist)
├── rag/                 # RAG Pipeline (加载/分块/检索/重排序)
├── tools/               # 工具定义 (HR/IT/法务 mock 工具)
└── frontend/            # Streamlit 前端
data/                    # 知识库原始文档
tests/                   # 测试 + 评估数据集
scripts/                 # 辅助脚本
```

## 技术栈

| 层 | 技术 |
|----|------|
| 语言 | Python ≥3.11 |
| LLM | OpenAI GPT-4o-mini |
| Agent 编排 | LangGraph + 手写 ReAct |
| 向量库 | Chroma |
| 重排序 | Cohere Rerank |
| 前端 | Streamlit |

## 角色分工

| 角色 | 模块 |
|------|------|
| Person A | 项目骨架 + Protocol + BaseAgent + Orchestrator |
| Person B | RAG Pipeline + HR Agent + HR 知识库 |
| Person C | IT Agent + IT 知识库 |
| Person D | 法务 Agent + 评估体系 + Streamlit 前端 |

