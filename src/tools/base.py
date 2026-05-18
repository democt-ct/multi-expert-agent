from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class ToolDef:
    """工具定义。

    Attributes:
        name: 工具名称（LLM 调用时使用的函数名）。
        description: 工具描述（LLM 判断是否调用此工具的依据）。
        parameters: JSON Schema 格式的参数定义。
        implementation: 实际执行的 Python 函数。
    """

    name: str
    description: str
    parameters: dict[str, Any]
    implementation: Callable[..., Any]

    def to_openai_format(self) -> dict[str, Any]:
        """转换为 OpenAI function calling 格式。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
