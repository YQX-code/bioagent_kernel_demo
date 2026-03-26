from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..schemas import ToolExecutionResult
from ..utils import read_text, truncate_text
from .base import ToolRuntime


def make_read_text_tool(runtime: ToolRuntime):
    def handler(payload: dict[str, Any]) -> ToolExecutionResult:
        path = str(payload.get("path", "")).strip()
        max_chars = int(payload.get("max_chars", 4000) or 4000)
        if not path:
            return ToolExecutionResult(
                status="error",
                tool_name="read_text_file",
                summary="missing path",
                error="缺少 path",
            )
        file_path = Path(path)
        if not file_path.exists():
            return ToolExecutionResult(
                status="error",
                tool_name="read_text_file",
                summary=f"path not found: {path}",
                error=f"路径不存在: {path}",
            )
        if file_path.is_dir():
            return ToolExecutionResult(
                status="error",
                tool_name="read_text_file",
                summary=f"path is a directory: {path}",
                error=f"目标是目录而不是文件: {path}",
            )
        text = read_text(file_path, max_chars=max_chars)
        preview_path = runtime.artifacts_dir / f"step_{runtime.step_index}_read_preview.txt"
        preview_path.write_text(text, encoding="utf-8")
        return ToolExecutionResult(
            status="success",
            tool_name="read_text_file",
            summary=f"Read {path}",
            output_text=truncate_text(text, 4000),
            output_json={"path": path, "max_chars": max_chars},
            artifacts=[
                {
                    "path": str(preview_path),
                    "label": "read_preview",
                    "scope": "derived",
                    "description": f"Preview content from {path}",
                }
            ],
        )

    return handler


def make_write_note_tool(runtime: ToolRuntime):
    def handler(payload: dict[str, Any]) -> ToolExecutionResult:
        title = str(payload.get("title", "note")).strip() or "note"
        content = str(payload.get("content", ""))
        filename = str(payload.get("filename", f"{title}.md")).strip() or f"{title}.md"
        target = runtime.artifacts_dir / filename
        target.write_text(content, encoding="utf-8")
        return ToolExecutionResult(
            status="success",
            tool_name="write_note_artifact",
            summary=f"Wrote note artifact {filename}",
            output_text=truncate_text(content, 3000),
            output_json={"title": title, "path": str(target)},
            artifacts=[
                {
                    "path": str(target),
                    "label": title,
                    "scope": "derived",
                    "description": "User-facing note artifact",
                }
            ],
        )

    return handler


def make_stat_path_tool(runtime: ToolRuntime):
    def handler(payload: dict[str, Any]) -> ToolExecutionResult:
        path = str(payload.get("path", "")).strip()
        if not path:
            return ToolExecutionResult(
                status="error",
                tool_name="stat_path",
                summary="missing path",
                error="缺少 path",
            )

        target = Path(path)
        exists = target.exists()
        info = {
            "path": str(target),
            "exists": exists,
            "is_file": target.is_file() if exists else False,
            "is_dir": target.is_dir() if exists else False,
        }
        if exists and target.is_dir():
            try:
                children = sorted(child.name for child in target.iterdir())
            except Exception:
                children = []
            info["child_count"] = len(children)
            info["children_preview"] = children[:20]
        artifact_path = runtime.artifacts_dir / f"step_{runtime.step_index}_path_stat.json"
        artifact_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        return ToolExecutionResult(
            status="success",
            tool_name="stat_path",
            summary=f"Inspected path {path}",
            output_text=truncate_text(json.dumps(info, ensure_ascii=False, indent=2), 4000),
            output_json=info,
            artifacts=[
                {
                    "path": str(artifact_path),
                    "label": "path_stat",
                    "scope": "derived",
                    "description": f"Stat information for {path}",
                }
            ],
        )

    return handler


def make_list_directory_tool(runtime: ToolRuntime):
    def handler(payload: dict[str, Any]) -> ToolExecutionResult:
        path = str(payload.get("path", "")).strip()
        max_entries = int(payload.get("max_entries", 100) or 100)
        if not path:
            return ToolExecutionResult(
                status="error",
                tool_name="list_directory",
                summary="missing path",
                error="缺少 path",
            )

        target = Path(path)
        if not target.exists():
            return ToolExecutionResult(
                status="error",
                tool_name="list_directory",
                summary=f"path not found: {path}",
                error=f"路径不存在: {path}",
            )
        if not target.is_dir():
            return ToolExecutionResult(
                status="error",
                tool_name="list_directory",
                summary=f"path is not a directory: {path}",
                error=f"目标不是目录: {path}",
            )

        entries = []
        for child in sorted(target.iterdir(), key=lambda p: p.name)[:max_entries]:
            entries.append(
                {
                    "name": child.name,
                    "kind": "directory" if child.is_dir() else "file",
                    "path": str(child),
                }
            )
        payload_json = {"path": str(target), "entries": entries}
        artifact_path = runtime.artifacts_dir / f"step_{runtime.step_index}_directory_listing.json"
        artifact_path.write_text(json.dumps(payload_json, ensure_ascii=False, indent=2), encoding="utf-8")
        return ToolExecutionResult(
            status="success",
            tool_name="list_directory",
            summary=f"Listed directory {path}",
            output_text=truncate_text(json.dumps(payload_json, ensure_ascii=False, indent=2), 4000),
            output_json=payload_json,
            artifacts=[
                {
                    "path": str(artifact_path),
                    "label": "directory_listing",
                    "scope": "derived",
                    "description": f"Directory listing for {path}",
                }
            ],
        )

    return handler
