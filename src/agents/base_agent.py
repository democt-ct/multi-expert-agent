from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from src.protocol.types import AgentRequest, AgentResponse
from src.tools.base import ToolDef

if TYPE_CHECKING:
    from openai import OpenAI
    from src.rag.knowledge_base import KnowledgeBase


class BaseAgent:
    """Agent 基类 — ReAct 循环骨架。

    子类需实现 _build_system_prompt()，其余方法可直接复用。
    """

    def __init__(
        self,
        name: str,
        tools: list[ToolDef],
        kb: KnowledgeBase,
        client: OpenAI,
    ) -> None:
        self.name = name
        self.tools = tools
        self.kb = kb
        self.client = client

    def run(self, request: AgentRequest) -> AgentResponse:
        """ReAct 主循环。

        1. RAG 检索
        2. 构造 system prompt（检索结果做上下文）
        3. ReAct 循环（最多 max_tool_calls 次）
           - LLM 返回 tool_calls → 执行工具 → 将结果塞回对话
           - LLM 返回 content → 结束，返回 AgentResponse
        4. 达到上限 → 强制生成最终回答
        """
        raise NotImplementedError("子类必须实现 run() 方法")

    def _build_system_prompt(
        self,
        query: str,
        retrieved: list[dict[str, Any]],
        handoff_context: dict[str, Any] | None = None,
    ) -> str:
        """构造 system prompt，将检索结果和交割上下文注入。

        Args:
            query: 用户原始问题。
            retrieved: RAG 检索结果（[{content, source, score}, ...]）。
            handoff_context: 来自前序 Agent 的交割上下文。

        Returns:
            完整的 system prompt 字符串。
        """
        raise NotImplementedError("子类必须实现 _build_system_prompt() 方法")

    def _execute_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """执行工具并返回结果。

        Args:
            name: 工具名称。
            arguments: 工具参数字典。

        Returns:
            工具执行结果字典。
        """
        tool_map = {t.name: t for t in self.tools}
        tool = tool_map.get(name)
        if tool is None:
            return {"error": f"未知工具: {name}"}

        try:
            result = tool.implementation(**arguments)
            if isinstance(result, dict):
                return result
            return {"result": result}
        except Exception as e:
            return {"error": str(e)}
