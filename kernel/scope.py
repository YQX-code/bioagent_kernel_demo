from __future__ import annotations

from pathlib import Path
from typing import Any

from .schemas import ScopeItem


class ScopeManager:
    def __init__(self) -> None:
        self._counter = 0

    def new_item(
        self,
        scope: str,
        path: str,
        label: str,
        description: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> ScopeItem:
        self._counter += 1
        item_id = f"scope_{self._counter:04d}"
        return ScopeItem(
            item_id=item_id,
            scope=scope,
            path=str(Path(path)),
            label=label,
            description=description,
            metadata=metadata or {},
        )

    def summarize(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "item_id": item.get("item_id"),
                "scope": item.get("scope"),
                "label": item.get("label"),
                "path": item.get("path"),
                "description": item.get("description", ""),
                "metadata": item.get("metadata", {}),
            }
            for item in items
        ]
