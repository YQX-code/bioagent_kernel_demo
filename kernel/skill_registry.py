from __future__ import annotations

import json
import re
from pathlib import Path

from .schemas import SkillSpec


class SkillRegistry:
    def __init__(self, skills_root: str | Path) -> None:
        self.skills_root = Path(skills_root)
        self.load_errors: list[dict[str, str]] = []

    def load_all(self) -> list[SkillSpec]:
        self.load_errors = []
        if not self.skills_root.exists():
            return []

        skills: list[SkillSpec] = []
        for skill_dir in sorted(path for path in self.skills_root.iterdir() if path.is_dir()):
            skill_json = skill_dir / "skill.json"
            skill_md = skill_dir / "SKILL.md"
            if not skill_json.exists():
                continue
            try:
                data = json.loads(skill_json.read_text(encoding="utf-8"))
                if skill_md.exists():
                    data["skill_path"] = str(skill_md)
                data.setdefault("metadata", {})
                data["metadata"] = dict(data.get("metadata", {}) or {})
                data["metadata"].setdefault("skill_dir", str(skill_dir))
                skills.append(SkillSpec.from_dict(data))
            except Exception as exc:
                self.load_errors.append(
                    {
                        "skill_dir": str(skill_dir),
                        "error": str(exc),
                    }
                )
        return skills

    def match_for_task(self, task_text: str, skills: list[SkillSpec], max_skills: int = 3) -> list[SkillSpec]:
        query_terms = self._normalize_terms(task_text)
        if not query_terms:
            return []

        scored: list[tuple[float, SkillSpec]] = []
        for skill in skills:
            haystack = " ".join(
                [
                    skill.skill_id,
                    skill.title,
                    skill.description,
                    *skill.applicability,
                    *skill.workflow_overview,
                    *skill.expected_outputs,
                    *skill.required_tools,
                ]
            )
            skill_terms = self._normalize_terms(haystack)
            if not skill_terms:
                continue
            overlap = len(query_terms & skill_terms)
            if overlap <= 0:
                continue
            score = overlap / max(1, len(query_terms))
            if score < 0.08 and overlap < 2:
                continue
            scored.append((score, skill))

        scored.sort(key=lambda item: (-item[0], item[1].skill_id))
        return [skill for _, skill in scored[:max_skills]]

    def _normalize_terms(self, text: str) -> set[str]:
        tokens = re.split(r"[^A-Za-z0-9_\.]+", text.lower())
        return {token for token in tokens if len(token) >= 3}
