from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kernel.controller import KernelController
from kernel.roles import KernelLLM
from kernel.scope import ScopeManager
from kernel.state import KernelState


class DummyLLMClient:
    def chat(self, messages, temperature: float = 0.1) -> str:  # pragma: no cover
        raise RuntimeError("Dummy client should not be used for chat() in prompt export.")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def to_fenced(title: str, content: str, lang: str = "text") -> str:
    return f"### {title}\n\n```{lang}\n{content.rstrip()}\n```\n"


def compact_history(records: list[dict]) -> list[dict]:
    history = []
    for record in records:
        if record.get("type") != "execution_step":
            continue
        history.append(
            {
                "step_index": record.get("step_index"),
                "step_goal": record.get("step_plan", {}).get("step_goal"),
                "tool_name": record.get("step_plan", {}).get("tool_name"),
                "status": record.get("tool_result", {}).get("status"),
                "summary": record.get("interpretation", {}).get("summary"),
                "review_verdict": record.get("review", {}).get("verdict"),
            }
        )
    return history


def build_initial_scope_summary(state: KernelState, scope_manager: ScopeManager) -> list[dict]:
    initial_items = []
    for item in state.scope_items:
        if item.get("scope") in {"original", "reference"}:
            initial_items.append(item)
    return scope_manager.summarize(initial_items)


def build_tools_for_prompt(controller: KernelController, step_index: int) -> list[dict]:
    artifacts = controller.run_manager.create_run  # type: ignore[attr-defined]
    raise RuntimeError("unreachable")


def render_trace(run_root: Path) -> str:
    state_path = run_root / "state" / "kernel_state.json"
    trace_path = run_root / "logs" / "llm_trace.json"
    manifest_path = run_root / "inputs" / "run_manifest.json"
    context_path = run_root / "inputs" / "context.txt"

    state = KernelState(**read_json(state_path))
    llm_trace = read_json(trace_path).get("llm_trace", [])
    manifest = read_json(manifest_path)
    context_text = context_path.read_text(encoding="utf-8") if context_path.exists() else ""

    llm = KernelLLM(DummyLLMClient())
    controller = KernelController(project_root=str(ROOT), llm=llm, hard_step_cap=int(manifest.get("hard_step_cap", 6)))
    scope_manager = ScopeManager()

    # Re-sync scope counter by replaying items so future summarize order matches stored state.
    # We only need summarize(), but keeping a fresh manager avoids accidental mutation coupling.
    initial_scope_summary = build_initial_scope_summary(state, scope_manager)

    sections: list[str] = []
    sections.append(f"# Prompt Trace for Run {state.run_id}\n")
    sections.append("This file reconstructs the `system` and `user` messages from the saved run state and current kernel code, then pairs them with the saved raw model replies from `llm_trace.json`.\n")
    sections.append(f"- Run root: `{run_root}`")
    sections.append(f"- User goal: `{state.user_goal}`")
    sections.append(f"- Initial input: `{state.initial_input_path}`")
    sections.append(f"- Context path: `{state.context_path}`\n")

    raw_by_role = {}
    for item in llm_trace:
        raw_by_role.setdefault(item["role"], []).append(item)

    def add_section(title: str, role: str, system_prompt: str, user_prompt: str, raw_reply: str, parsed: dict) -> None:
        sections.append(f"## {title}\n")
        sections.append(f"- role: `{role}`\n")
        sections.append(to_fenced("System Prompt", system_prompt))
        sections.append(to_fenced("User Prompt", user_prompt))
        sections.append(to_fenced("Model Raw Reply", raw_reply))
        sections.append(to_fenced("Parsed JSON", json.dumps(parsed, ensure_ascii=False, indent=2), "json"))

    # Bootstrap tools are the same shape each step; only handlers differ and are irrelevant for prompts.
    bootstrap_tools = [
        {
            "name": "probe_h5ad",
            "description": "Read a local .h5ad file in the qianwen_LLM environment and generate a structured probe report with matrix/location/obs/obsm/uns information.",
            "safe_mode": "read_only_domain_tool",
            "schema_hint": {"path": "str"},
        },
        {
            "name": "read_text_file",
            "description": "Read a local text-like file and store a preview artifact.",
            "safe_mode": "read_only",
            "schema_hint": {"path": "str", "max_chars": "int"},
        },
        {
            "name": "write_note_artifact",
            "description": "Write a markdown/text artifact for notes, plans, or summaries.",
            "safe_mode": "write_artifact",
            "schema_hint": {"title": "str", "content": "str", "filename": "str"},
        },
        {
            "name": "run_python_snippet",
            "description": "Run a Python snippet in the qianwen_LLM environment. If you want outputs promoted into scope, write tool_result.json with a top-level key scope_items: [{path,label,scope,description,metadata}].",
            "safe_mode": "sandboxed_execution",
            "schema_hint": {"code": "str", "filename": "str"},
        },
    ]

    # 1 context
    item = raw_by_role["context_summarizer"][0]
    add_section(
        "1. Context Summarizer",
        "context_summarizer",
        llm._context_system_prompt(),
        llm._context_user_prompt(context_text, initial_scope_summary),
        item["raw"],
        item["parsed"],
    )

    # 2 goal
    item = raw_by_role["goal_refiner"][0]
    add_section(
        "2. Goal Refiner",
        "goal_refiner",
        llm._goal_system_prompt(),
        llm._goal_user_prompt(state.user_goal, state.context_summary),
        item["raw"],
        item["parsed"],
    )

    # 3 roadmap
    item = raw_by_role["roadmap_planner"][0]
    add_section(
        "3. Roadmap Planner",
        "roadmap_planner",
        llm._roadmap_system_prompt(),
        llm._roadmap_user_prompt(
            state.goal_spec,
            state.context_summary,
            initial_scope_summary,
            bootstrap_tools,
            int(manifest.get("hard_step_cap", 6)),
        ),
        item["raw"],
        item["parsed"],
    )

    # 4 roadmap review
    item = raw_by_role["roadmap_reviewer"][0]
    add_section(
        "4. Roadmap Reviewer",
        "roadmap_reviewer",
        llm._review_roadmap_system_prompt(),
        llm._review_roadmap_user_prompt(state.goal_spec, state.roadmap, initial_scope_summary),
        item["raw"],
        item["parsed"],
    )

    step_planners = raw_by_role.get("step_planner", [])
    step_interpreters = raw_by_role.get("step_interpreter", [])
    step_reviewers = raw_by_role.get("step_reviewer", [])
    progress_assessors = raw_by_role.get("progress_assessor", [])

    for idx, record in enumerate(state.step_records, start=1):
        step_plan = record["step_plan"]
        tool_result = record["tool_result"]
        interpretation = record["interpretation"]
        review = record["review"]

        pre_scope_items = initial_scope_summary
        if idx > 1:
            pre_items = [item for item in state.scope_items if item.get("item_id")]
            promoted_ids = {artifact.get("path") for prev in state.step_records[: idx - 1] for artifact in prev.get("tool_result", {}).get("artifacts", [])}
            # Build scope summary based on file paths promoted up to previous step.
            built = []
            for item_payload in state.scope_items:
                item_path = item_payload.get("path", "")
                if item_payload.get("scope") in {"original", "reference"} or item_path in promoted_ids:
                    built.append(item_payload)
            pre_scope_items = ScopeManager().summarize(built)

        history_before = compact_history(state.step_records[: idx - 1])
        budget_before = dict(state.budget)
        budget_before["remaining_budget"] = budget_before.get("planned_step_budget", 0) - (idx - 1)

        item = step_planners[idx - 1]
        add_section(
            f"{4 + (idx - 1) * 4 + 1}. Step {idx} Planner",
            "step_planner",
            llm._step_plan_system_prompt(),
            llm._step_plan_user_prompt(
                state.goal_spec,
                state.roadmap,
                pre_scope_items,
                bootstrap_tools,
                history_before,
                budget_before,
                idx,
            ),
            item["raw"],
            item["parsed"],
        )

        item = step_interpreters[idx - 1]
        add_section(
            f"{4 + (idx - 1) * 4 + 2}. Step {idx} Interpreter",
            "step_interpreter",
            llm._interpret_system_prompt(),
            llm._interpret_user_prompt(
                state.goal_spec,
                state.roadmap,
                step_plan,
                tool_result,
                history_before,
                budget_before,
            ),
            item["raw"],
            item["parsed"],
        )

        item = step_reviewers[idx - 1]
        add_section(
            f"{4 + (idx - 1) * 4 + 3}. Step {idx} Reviewer",
            "step_reviewer",
            llm._review_step_system_prompt(),
            llm._review_step_user_prompt(state.roadmap, step_plan, tool_result, interpretation),
            item["raw"],
            item["parsed"],
        )

        history_after = compact_history(state.step_records[:idx])
        budget_after = dict(state.budget)
        budget_after["remaining_budget"] = budget_after.get("planned_step_budget", 0) - idx

        item = progress_assessors[idx - 1]
        add_section(
            f"{4 + (idx - 1) * 4 + 4}. Step {idx} Progress Assessor",
            "progress_assessor",
            llm._progress_system_prompt(),
            llm._progress_user_prompt(
                state.goal_spec,
                state.roadmap,
                history_after,
                interpretation,
                review,
                budget_after,
                int(manifest.get("hard_step_cap", 6)),
            ),
            item["raw"],
            item["parsed"],
        )

    return "\n".join(sections).strip() + "\n"


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/export_prompt_trace_md.py <run_root>", file=sys.stderr)
        return 1

    run_root = Path(sys.argv[1]).resolve()
    output_path = run_root / "reports" / "prompt_trace_reconstructed.md"
    content = render_trace(run_root)
    output_path.write_text(content, encoding="utf-8")
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
