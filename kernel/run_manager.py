from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utils import now_run_id


@dataclass
class RunContext:
    run_id: str
    root: Path
    inputs_dir: Path
    state_dir: Path
    plans_dir: Path
    generated_dir: Path
    artifacts_dir: Path
    reports_dir: Path
    logs_dir: Path
    transcripts_dir: Path

    def write_text(self, path: Path, text: str) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def write_json(self, path: Path, payload: dict[str, Any]) -> str:
        return self.write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))

    def append_text(self, path: Path, text: str) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(text)
        return str(path)


class RunManager:
    def __init__(self, project_root: str) -> None:
        self.project_root = Path(project_root)
        self.runs_root = self.project_root / "runs"
        self.runs_root.mkdir(parents=True, exist_ok=True)

    def create_run(self) -> RunContext:
        run_id = now_run_id()
        root = self.runs_root / run_id
        inputs_dir = root / "inputs"
        state_dir = root / "state"
        plans_dir = root / "plans"
        generated_dir = root / "generated"
        artifacts_dir = root / "artifacts"
        reports_dir = root / "reports"
        logs_dir = root / "logs"
        transcripts_dir = root / "transcripts"
        for path in [inputs_dir, state_dir, plans_dir, generated_dir, artifacts_dir, reports_dir, logs_dir, transcripts_dir]:
            path.mkdir(parents=True, exist_ok=True)
        return RunContext(
            run_id=run_id,
            root=root,
            inputs_dir=inputs_dir,
            state_dir=state_dir,
            plans_dir=plans_dir,
            generated_dir=generated_dir,
            artifacts_dir=artifacts_dir,
            reports_dir=reports_dir,
            logs_dir=logs_dir,
            transcripts_dir=transcripts_dir,
        )
