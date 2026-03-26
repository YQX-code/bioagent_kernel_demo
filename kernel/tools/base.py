from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class ToolRuntime:
    step_index: int
    generated_dir: Path
    artifacts_dir: Path
