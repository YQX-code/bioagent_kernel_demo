from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Optional

from .utils import clamp_float

ReviewVerdict = Literal["pass", "revise", "stop"]
NextDecision = Literal["continue", "revise_roadmap", "revise_goal", "stop"]
StepStatus = Literal["success", "error"]
ComplexityLevel = Literal["simple", "medium", "hard"]
ScopeKind = Literal["original", "working", "derived", "reference"]
TaskStatus = Literal["todo", "in_progress", "done", "blocked", "skipped"]


@dataclass
class QuestionCandidate:
    question: str
    rationale: str = ""
    executable_now: bool = False
    required_capabilities: list[str] = field(default_factory=list)
    missing_capabilities: list[str] = field(default_factory=list)
    priority: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuestionCandidate":
        return cls(
            question=str(data.get("question", "")),
            rationale=str(data.get("rationale", "")),
            executable_now=bool(data.get("executable_now", False)),
            required_capabilities=[str(x) for x in data.get("required_capabilities", []) or []],
            missing_capabilities=[str(x) for x in data.get("missing_capabilities", []) or []],
            priority=str(data.get("priority", "medium")),
        )


@dataclass
class QuestionProposal:
    framing: str
    candidates: list[QuestionCandidate] = field(default_factory=list)
    recommended_question: str = ""
    recommended_reason: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "framing": self.framing,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "recommended_question": self.recommended_question,
            "recommended_reason": self.recommended_reason,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuestionProposal":
        return cls(
            framing=str(data.get("framing", "")),
            candidates=[QuestionCandidate.from_dict(item) for item in data.get("candidates", []) or []],
            recommended_question=str(data.get("recommended_question", "")),
            recommended_reason=str(data.get("recommended_reason", "")),
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class ContextSummary:
    summary: str
    assumptions: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ContextSummary":
        return cls(
            summary=str(data.get("summary", "")),
            assumptions=[str(x) for x in data.get("assumptions", []) or []],
            open_questions=[str(x) for x in data.get("open_questions", []) or []],
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class GoalSpec:
    core_goal: str
    success_definition: str
    constraints: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoalSpec":
        return cls(
            core_goal=str(data.get("core_goal", "")),
            success_definition=str(data.get("success_definition", "")),
            constraints=[str(x) for x in data.get("constraints", []) or []],
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class Roadmap:
    core_question: str
    complexity: ComplexityLevel
    estimated_total_steps: int
    minimum_viable_steps: int
    planned_steps: list[str] = field(default_factory=list)
    stop_conditions: list[str] = field(default_factory=list)
    fallback_options: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Roadmap":
        total = max(1, int(data.get("estimated_total_steps", 3) or 3))
        minimum = max(1, int(data.get("minimum_viable_steps", 2) or 2))
        if total < minimum:
            total = minimum
        return cls(
            core_question=str(data.get("core_question", "")),
            complexity=str(data.get("complexity", "medium")),
            estimated_total_steps=total,
            minimum_viable_steps=minimum,
            planned_steps=[str(x) for x in data.get("planned_steps", []) or []],
            stop_conditions=[str(x) for x in data.get("stop_conditions", []) or []],
            fallback_options=[str(x) for x in data.get("fallback_options", []) or []],
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class TaskItem:
    task_id: str
    title: str
    status: TaskStatus
    description: str = ""
    candidate_skill_ids: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    expected_outputs: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskItem":
        return cls(
            task_id=str(data.get("task_id", "")),
            title=str(data.get("title", "")),
            status=str(data.get("status", "todo")),
            description=str(data.get("description", "")),
            candidate_skill_ids=[
                str(x)
                for x in (
                    data.get("candidate_skill_ids", [])
                    or data.get("selected_skill_ids", [])
                    or []
                )
            ],
            depends_on=[str(x) for x in data.get("depends_on", []) or []],
            expected_outputs=[str(x) for x in data.get("expected_outputs", []) or []],
            notes=[str(x) for x in data.get("notes", []) or []],
        )


@dataclass
class TaskBoard:
    core_question: str
    tasks: list[TaskItem] = field(default_factory=list)
    selection_rationale: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "core_question": self.core_question,
            "tasks": [task.to_dict() for task in self.tasks],
            "selection_rationale": self.selection_rationale,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskBoard":
        return cls(
            core_question=str(data.get("core_question", "")),
            tasks=[TaskItem.from_dict(item) for item in data.get("tasks", []) or []],
            selection_rationale=str(data.get("selection_rationale", "")),
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class SkillSpec:
    skill_id: str
    title: str
    description: str
    applicability: list[str] = field(default_factory=list)
    not_for: list[str] = field(default_factory=list)
    workflow_overview: list[str] = field(default_factory=list)
    required_tools: list[str] = field(default_factory=list)
    expected_outputs: list[str] = field(default_factory=list)
    post_check: list[str] = field(default_factory=list)
    fallbacks: list[str] = field(default_factory=list)
    skill_path: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "title": self.title,
            "description": self.description,
            "applicability": self.applicability,
            "not_for": self.not_for,
            "workflow_overview": self.workflow_overview,
            "required_tools": self.required_tools,
            "expected_outputs": self.expected_outputs,
            "post_check": self.post_check,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkillSpec":
        return cls(
            skill_id=str(data.get("skill_id", "")),
            title=str(data.get("title", "")),
            description=str(data.get("description", "")),
            applicability=[str(x) for x in data.get("applicability", []) or []],
            not_for=[str(x) for x in data.get("not_for", []) or []],
            workflow_overview=[str(x) for x in data.get("workflow_overview", []) or []],
            required_tools=[str(x) for x in data.get("required_tools", []) or []],
            expected_outputs=[str(x) for x in data.get("expected_outputs", []) or []],
            post_check=[str(x) for x in data.get("post_check", []) or []],
            fallbacks=[str(x) for x in data.get("fallbacks", []) or []],
            skill_path=str(data.get("skill_path", "")),
            metadata=dict(data.get("metadata", {}) or {}),
        )


@dataclass
class Budget:
    hard_step_cap: int
    planned_step_budget: int
    remaining_budget: int
    extensions_used: int = 0
    max_extensions: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Budget":
        hard = max(1, int(data.get("hard_step_cap", 6) or 6))
        planned = max(1, int(data.get("planned_step_budget", 3) or 3))
        remain = max(0, int(data.get("remaining_budget", planned) or planned))
        max_ext = max(0, int(data.get("max_extensions", 1) or 1))
        used = max(0, int(data.get("extensions_used", 0) or 0))
        return cls(
            hard_step_cap=hard,
            planned_step_budget=min(planned, hard),
            remaining_budget=min(remain, hard),
            extensions_used=min(used, max_ext),
            max_extensions=max_ext,
        )


@dataclass
class ScopeItem:
    item_id: str
    scope: ScopeKind
    label: str
    path: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StepToolCall:
    tool_name: str
    tool_input: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StepToolCall":
        return cls(
            tool_name=str(data.get("tool_name", "")),
            tool_input=dict(data.get("tool_input", {}) or {}),
        )


@dataclass
class StepPlan:
    step_goal: str
    rationale: str
    tool_calls: list[StepToolCall] = field(default_factory=list)
    selected_skill_ids: list[str] = field(default_factory=list)
    expected_outputs: list[str] = field(default_factory=list)
    uses_scope_item_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tool_name"] = self.tool_name
        data["tool_input"] = self.tool_input
        return data

    @property
    def tool_name(self) -> str:
        if not self.tool_calls:
            return ""
        if len(self.tool_calls) == 1:
            return self.tool_calls[0].tool_name
        return " -> ".join(call.tool_name for call in self.tool_calls)

    @property
    def tool_input(self) -> dict[str, Any]:
        if not self.tool_calls:
            return {}
        if len(self.tool_calls) == 1:
            return self.tool_calls[0].tool_input
        return {"tool_calls": [call.to_dict() for call in self.tool_calls]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StepPlan":
        tool_calls_raw = data.get("tool_calls")
        if tool_calls_raw:
            tool_calls = [StepToolCall.from_dict(item) for item in tool_calls_raw or []]
        else:
            legacy_tool_name = str(data.get("tool_name", ""))
            legacy_tool_input = dict(data.get("tool_input", {}) or {})
            tool_calls = [StepToolCall(tool_name=legacy_tool_name, tool_input=legacy_tool_input)] if legacy_tool_name else []
        return cls(
            step_goal=str(data.get("step_goal", "")),
            rationale=str(data.get("rationale", "")),
            tool_calls=tool_calls,
            selected_skill_ids=[str(x) for x in data.get("selected_skill_ids", []) or []],
            expected_outputs=[str(x) for x in data.get("expected_outputs", []) or []],
            uses_scope_item_ids=[str(x) for x in data.get("uses_scope_item_ids", []) or []],
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class ToolExecutionResult:
    status: StepStatus
    tool_name: str
    summary: str
    output_text: str = ""
    output_json: Optional[dict[str, Any]] = None
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StepInterpretation:
    observations: list[str]
    issues: list[str]
    summary: str
    next_decision: NextDecision
    next_step_goal: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StepInterpretation":
        return cls(
            observations=[str(x) for x in data.get("observations", []) or []],
            issues=[str(x) for x in data.get("issues", []) or []],
            summary=str(data.get("summary", "")),
            next_decision=str(data.get("next_decision", "stop")),
            next_step_goal=str(data.get("next_step_goal", "")),
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class ReviewReport:
    verdict: ReviewVerdict
    summary: str
    strengths: list[str] = field(default_factory=list)
    concerns: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReviewReport":
        return cls(
            verdict=str(data.get("verdict", "revise")),
            summary=str(data.get("summary", "")),
            strengths=[str(x) for x in data.get("strengths", []) or []],
            concerns=[str(x) for x in data.get("concerns", []) or []],
            recommendations=[str(x) for x in data.get("recommendations", []) or []],
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


@dataclass
class ProgressAssessment:
    overall_progress: float
    goal_sufficiently_answered: bool
    should_continue: bool
    should_stop: bool
    should_extend_budget: bool
    recommended_total_steps: int
    next_priority: str
    summary: str
    run_should_pause: bool = False
    pause_reason: str = ""
    needs_followup_run: bool = False
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProgressAssessment":
        return cls(
            overall_progress=clamp_float(data.get("overall_progress", 0.0)),
            goal_sufficiently_answered=bool(data.get("goal_sufficiently_answered", False)),
            should_continue=bool(data.get("should_continue", True)),
            should_stop=bool(data.get("should_stop", False)),
            should_extend_budget=bool(data.get("should_extend_budget", False)),
            recommended_total_steps=max(1, int(data.get("recommended_total_steps", 3) or 3)),
            next_priority=str(data.get("next_priority", "")),
            summary=str(data.get("summary", "")),
            run_should_pause=bool(data.get("run_should_pause", False)),
            pause_reason=str(data.get("pause_reason", "")),
            needs_followup_run=bool(data.get("needs_followup_run", False)),
            confidence=clamp_float(data.get("confidence", 0.0)),
        )


def to_pretty_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)
