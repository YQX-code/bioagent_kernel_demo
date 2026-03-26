from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

JSON_RE = re.compile(r"\{[\s\S]*\}")


def now_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def clamp_float(value: Any, default: float = 0.0, minimum: float = 0.0, maximum: float = 1.0) -> float:
    try:
        x = float(value)
    except Exception:
        return default
    return max(minimum, min(maximum, x))


def extract_json_block(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    match = JSON_RE.search(text)
    if not match:
        raise ValueError(f"无法从模型输出中解析 JSON: {text}")
    block = match.group(0)
    try:
        return json.loads(block)
    except json.JSONDecodeError:
        repaired = _repair_invalid_json_escapes(block)
        return json.loads(repaired)


def _repair_invalid_json_escapes(text: str) -> str:
    valid_escapes = {'"', "\\", "/", "b", "f", "n", "r", "t", "u"}
    chars: list[str] = []
    in_string = False
    escaped = False

    for idx, ch in enumerate(text):
        if escaped:
            if in_string and ch not in valid_escapes:
                chars.append("\\")
            chars.append(ch)
            escaped = False
            continue

        if ch == "\\":
            chars.append(ch)
            escaped = True
            continue

        if ch == '"':
            in_string = not in_string
        chars.append(ch)

    return "".join(chars)


def read_text(path: str | Path, max_chars: int | None = None) -> str:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    if max_chars is not None:
        return text[:max_chars]
    return text


def truncate_text(text: str, limit: int = 4000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]..."
