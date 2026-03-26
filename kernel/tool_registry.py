from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .schemas import ToolExecutionResult


@dataclass
class ToolSpec:
    name: str
    description: str
    safe_mode: str
    schema_hint: dict[str, Any]
    handler: Any

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "safe_mode": self.safe_mode,
            "schema_hint": self.schema_hint,
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        if name not in self._tools:
            raise KeyError(f"未注册工具: {name}")
        return self._tools[name]

    def list_for_prompt(self) -> list[dict[str, Any]]:
        return [spec.to_prompt_dict() for spec in self._tools.values()]

    def execute(self, name: str, payload: dict[str, Any]) -> ToolExecutionResult:
        spec = self.get(name)
        try:
            return spec.handler(payload)
        except Exception as exc:
            return ToolExecutionResult(
                status="error",
                tool_name=name,
                summary=f"Tool execution failed for {name}",
                error=f"{type(exc).__name__}: {exc}",
            )
