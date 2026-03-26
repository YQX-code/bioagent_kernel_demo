from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class KernelState:
    run_id: str
    user_goal: str
    context_path: str = ""
    initial_input_path: str = ""
    context_summary: dict[str, Any] = field(default_factory=dict)
    question_proposal: dict[str, Any] = field(default_factory=dict)
    question_proposal_history: list[dict[str, Any]] = field(default_factory=list)
    available_skills: list[dict[str, Any]] = field(default_factory=list)
    goal_spec: dict[str, Any] = field(default_factory=dict)
    roadmap: dict[str, Any] = field(default_factory=dict)
    roadmap_history: list[dict[str, Any]] = field(default_factory=list)
    task_board: dict[str, Any] = field(default_factory=dict)
    task_board_history: list[dict[str, Any]] = field(default_factory=list)
    budget: dict[str, Any] = field(default_factory=dict)
    scope_items: list[dict[str, Any]] = field(default_factory=list)
    current_step: int = 0
    step_records: list[dict[str, Any]] = field(default_factory=list)
    latest_review: dict[str, Any] = field(default_factory=dict)
    latest_progress: dict[str, Any] = field(default_factory=dict)
    final_decision: str = ""
    final_summary: str = ""
    message_history: list[dict[str, Any]] = field(default_factory=list)
    transcript_paths: list[str] = field(default_factory=list)
    context_compactions: list[dict[str, Any]] = field(default_factory=list)
    llm_trace: list[dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def add_trace(self, role: str, raw: str, parsed: dict[str, Any]) -> None:
        self.llm_trace.append(
            {
                "role": role,
                "raw": raw,
                "parsed": parsed,
                "timestamp": time.time(),
            }
        )
        self.updated_at = time.time()

    def add_message(self, role: str, content: str, meta: dict[str, Any] | None = None) -> None:
        self.message_history.append(
            {
                "role": role,
                "content": content,
                "meta": meta or {},
                "timestamp": time.time(),
            }
        )
        self.updated_at = time.time()

    def add_transcript_path(self, path: str) -> None:
        self.transcript_paths.append(path)
        self.updated_at = time.time()

    def add_context_compaction(self, entry: dict[str, Any]) -> None:
        self.context_compactions.append(entry)
        self.updated_at = time.time()

    def add_step_record(self, record: dict[str, Any]) -> None:
        self.step_records.append(record)
        if record.get("type") == "execution_step" and record.get("counts_as_step", True):
            self.current_step += 1
        self.updated_at = time.time()

    def set_roadmap(self, roadmap: dict[str, Any]) -> None:
        self.roadmap = roadmap
        self.roadmap_history.append(
            {
                "version": len(self.roadmap_history) + 1,
                "roadmap": roadmap,
                "timestamp": time.time(),
            }
        )
        self.updated_at = time.time()

    def set_question_proposal(self, question_proposal: dict[str, Any]) -> None:
        self.question_proposal = question_proposal
        self.question_proposal_history.append(
            {
                "version": len(self.question_proposal_history) + 1,
                "question_proposal": question_proposal,
                "timestamp": time.time(),
            }
        )
        self.updated_at = time.time()

    def set_task_board(self, task_board: dict[str, Any]) -> None:
        self.task_board = task_board
        self.task_board_history.append(
            {
                "version": len(self.task_board_history) + 1,
                "task_board": task_board,
                "timestamp": time.time(),
            }
        )
        self.updated_at = time.time()

    def upsert_scope_item(self, item: dict[str, Any]) -> None:
        item_id = item.get("item_id")
        for idx, existing in enumerate(self.scope_items):
            if existing.get("item_id") == item_id:
                self.scope_items[idx] = item
                self.updated_at = time.time()
                return
        self.scope_items.append(item)
        self.updated_at = time.time()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def save(self, path: str | Path) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")
        return str(path)
