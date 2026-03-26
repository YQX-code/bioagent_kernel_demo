from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any


KEEP_RECENT_MESSAGES = 8
AUTO_COMPACT_TOKEN_THRESHOLD = 50000
MICRO_COMPACT_CHAR_LIMIT = 500
PATH_PATTERN = re.compile(r"(/home/[^\s'\"\\]+|/tmp/[^\s'\"\\]+)")


def estimate_message_tokens(messages: list[dict[str, Any]]) -> int:
    total_chars = 0
    for msg in messages:
        total_chars += len(str(msg.get("content", "")))
    return total_chars // 4


def micro_compact(messages: list[dict[str, Any]], keep_recent: int = KEEP_RECENT_MESSAGES) -> list[dict[str, Any]]:
    if len(messages) <= keep_recent:
        return deepcopy(messages)

    compacted = deepcopy(messages)
    cutoff = len(compacted) - keep_recent
    for idx in range(cutoff):
        msg = compacted[idx]
        content = str(msg.get("content", ""))
        if len(content) <= MICRO_COMPACT_CHAR_LIMIT:
            continue
        role_name = ((msg.get("meta") or {}).get("role_name")) or msg.get("role", "message")
        msg["content"] = f"[Compacted previous {role_name} {msg.get('role', 'message')}; full content saved in transcripts.]"
    return compacted


def save_transcript(path: Path, messages: list[dict[str, Any]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for message in messages:
            handle.write(json.dumps(message, ensure_ascii=False) + "\n")
    return str(path)


def collect_path_references(messages: list[dict[str, Any]], max_refs: int = 20) -> list[str]:
    refs: list[str] = []
    seen: set[str] = set()
    for message in messages:
        content = str(message.get("content", ""))
        for match in PATH_PATTERN.findall(content):
            if match in seen:
                continue
            refs.append(match)
            seen.add(match)
            if len(refs) >= max_refs:
                return refs
    return refs


def build_compact_context_message(
    transcript_path: str,
    compact_summary: dict[str, Any],
    recent_messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    summary = str(compact_summary.get("summary", "")).strip()
    verified_facts = [str(x) for x in compact_summary.get("verified_facts", []) or []]
    open_threads = [str(x) for x in compact_summary.get("open_threads", []) or []]
    artifact_refs = [str(x) for x in compact_summary.get("artifact_refs", []) or []]
    next_focus = str(compact_summary.get("next_focus", "")).strip()

    content_lines = [
        "[Compacted context available]",
        f"full_transcript: {transcript_path}",
        "",
        "summary:",
        summary or "(empty)",
    ]
    if verified_facts:
        content_lines.extend(["", "verified_facts:"])
        content_lines.extend(f"- {item}" for item in verified_facts)
    if open_threads:
        content_lines.extend(["", "open_threads:"])
        content_lines.extend(f"- {item}" for item in open_threads)
    if artifact_refs:
        content_lines.extend(["", "artifact_refs:"])
        content_lines.extend(f"- {item}" for item in artifact_refs)
    if next_focus:
        content_lines.extend(["", f"next_focus: {next_focus}"])

    compact_message = {
        "role": "user",
        "content": "\n".join(content_lines).strip(),
        "meta": {
            "role_name": "context_compactor",
            "kind": "compact_summary",
            "compressed": True,
            "transcript_path": transcript_path,
            "artifact_refs": artifact_refs,
        },
    }
    return [compact_message, *deepcopy(recent_messages[-KEEP_RECENT_MESSAGES:])]


def retrieve_transcript_snippets(
    transcript_paths: list[str],
    query_terms: list[str],
    max_matches: int = 6,
) -> list[dict[str, str]]:
    lowered_terms = [term.lower() for term in query_terms if term.strip()]
    matches: list[dict[str, str]] = []
    if not lowered_terms:
        return matches

    for path_str in reversed(transcript_paths):
        path = Path(path_str)
        if not path.exists():
            continue
        try:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    raw = line.strip()
                    if not raw:
                        continue
                    message = json.loads(raw)
                    content = str(message.get("content", ""))
                    lowered = content.lower()
                    if not any(term in lowered for term in lowered_terms):
                        continue
                    matches.append(
                        {
                            "transcript_path": path_str,
                            "role": str(message.get("role", "")),
                            "content": content[:1200],
                        }
                    )
                    if len(matches) >= max_matches:
                        return matches
        except Exception:
            continue
    return matches
