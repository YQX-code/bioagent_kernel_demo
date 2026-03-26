from __future__ import annotations

from pathlib import Path

from .run_manager import RunContext


class ArtifactStore:
    def __init__(self, run: RunContext) -> None:
        self.run = run

    def step_generated_dir(self, step_index: int) -> Path:
        path = self.run.generated_dir / f"step_{step_index}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def step_artifacts_dir(self, step_index: int) -> Path:
        path = self.run.artifacts_dir / f"step_{step_index}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_plan(self, step_index: int, filename: str, text: str) -> str:
        path = self.run.plans_dir / f"step_{step_index}_{filename}"
        return self.run.write_text(path, text)
