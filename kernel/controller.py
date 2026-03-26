from __future__ import annotations

from pathlib import Path

from .artifacts import ArtifactStore
from .context_memory import (
    AUTO_COMPACT_TOKEN_THRESHOLD,
    KEEP_RECENT_MESSAGES,
    build_compact_context_message,
    collect_path_references,
    estimate_message_tokens,
    micro_compact,
    retrieve_transcript_snippets,
    save_transcript,
)
from .roles import KernelLLM
from .run_manager import RunContext, RunManager
from .schemas import Budget, TaskBoard, TaskItem, ToolExecutionResult, to_pretty_json
from .skill_registry import SkillRegistry
from .scope import ScopeManager
from .state import KernelState
from .tool_registry import ToolRegistry, ToolSpec
from .tools.base import ToolRuntime
from .tools.file_tools import (
    make_list_directory_tool,
    make_read_text_tool,
    make_stat_path_tool,
    make_write_note_tool,
)
from .tools.h5ad_probe import make_h5ad_probe_tool
from .tools.python_tool import make_python_snippet_tool
from .utils import read_text, truncate_text


class KernelController:
    def __init__(
        self,
        project_root: str,
        llm: KernelLLM,
        hard_step_cap: int = 8,
        initial_step_budget: int | None = None,
    ) -> None:
        self.project_root = str(project_root)
        self.run_manager = RunManager(project_root=project_root)
        self.llm = llm
        self.hard_step_cap = max(1, hard_step_cap)
        self.initial_step_budget = max(1, initial_step_budget or min(6, self.hard_step_cap))
        self.max_budget_extensions = 2
        self.max_retry_attempts_per_step = 3
        self.scope_manager = ScopeManager()

    def run(self, goal: str, input_path: str = "", context_path: str = "") -> tuple[KernelState, str]:
        run = self.run_manager.create_run()
        artifacts = ArtifactStore(run)
        context_text = read_text(context_path) if context_path else ""
        state = KernelState(
            run_id=run.run_id,
            user_goal=goal,
            initial_input_path=input_path,
            context_path=context_path,
        )

        run.write_json(
            run.inputs_dir / "run_manifest.json",
            {
                "run_id": run.run_id,
                "goal": goal,
                "input_path": input_path,
                "context_path": context_path,
                "hard_step_cap": self.hard_step_cap,
                "initial_step_budget": self.initial_step_budget,
            },
        )
        if context_path:
            run.write_text(run.inputs_dir / "context.txt", context_text)
        self._emit(run, "run", f"initialized run {run.run_id}")
        self._emit(run, "goal", goal)

        self._register_initial_scope(state, input_path, context_path)
        self._save_state(run, state)

        skill_registry = SkillRegistry(Path(self.project_root) / "skills")
        available_skills = skill_registry.load_all()
        state.available_skills = [skill.to_dict() for skill in available_skills]
        self._save_state(run, state)
        self._emit(run, "skills", f"loaded {len(available_skills)} skills")
        global_skill_view = self._global_skill_view(available_skills)

        self._emit(run, "context", "summarizing context")
        history_messages = self._prepare_history_for_query(run, state, f"context summary for goal: {goal}")
        context_summary, raw, system_prompt, user_prompt = self.llm.summarize_context(
            context_text=context_text,
            scope_summary=self.scope_manager.summarize(state.scope_items),
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "context_summarizer", system_prompt, user_prompt, raw)
        state.context_summary = context_summary.to_dict()
        state.add_trace("context_summarizer", raw, context_summary.to_dict())

        bootstrap_tools = self._build_tool_specs(artifacts, step_index=0)
        self._emit(run, "question", "proposing candidate research questions")
        history_messages = self._prepare_history_for_query(run, state, f"candidate research questions for goal: {goal}")
        question_proposal, raw, system_prompt, user_prompt = self.llm.propose_questions(
            user_goal=goal,
            context_summary=state.context_summary,
            scope_summary=self.scope_manager.summarize(state.scope_items),
            tools=[spec.to_prompt_dict() for spec in bootstrap_tools],
            visible_skills=global_skill_view,
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "question_proposer", system_prompt, user_prompt, raw)
        state.set_question_proposal(question_proposal.to_dict())
        state.add_trace("question_proposer", raw, question_proposal.to_dict())
        self._save_state(run, state)
        if state.question_proposal.get("recommended_question"):
            self._emit(run, "question", f"recommended: {state.question_proposal.get('recommended_question')}")

        self._emit(run, "goal", "refining goal")
        history_messages = self._prepare_history_for_query(
            run,
            state,
            f"refine goal from question proposal: {state.question_proposal.get('recommended_question', goal)}",
        )
        goal_spec, raw, system_prompt, user_prompt = self.llm.refine_goal(
            goal,
            state.context_summary,
            state.question_proposal,
            global_skill_view,
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "goal_refiner", system_prompt, user_prompt, raw)
        state.goal_spec = goal_spec.to_dict()
        state.add_trace("goal_refiner", raw, goal_spec.to_dict())

        self._emit(run, "roadmap", "planning initial roadmap")
        history_messages = self._prepare_history_for_query(
            run,
            state,
            f"plan roadmap for core goal: {state.goal_spec.get('core_goal', goal)}",
        )
        roadmap, raw, system_prompt, user_prompt = self.llm.plan_roadmap(
            goal_spec=state.goal_spec,
            context_summary=state.context_summary,
            scope_summary=self.scope_manager.summarize(state.scope_items),
            tools=[spec.to_prompt_dict() for spec in bootstrap_tools],
            visible_skills=global_skill_view,
            hard_step_cap=self.hard_step_cap,
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "roadmap_planner", system_prompt, user_prompt, raw)
        state.set_roadmap(roadmap.to_dict())
        state.add_trace("roadmap_planner", raw, roadmap.to_dict())
        state.set_task_board(self._build_task_board_from_roadmap(roadmap, available_skills, skill_registry).to_dict())

        self._emit(run, "review", "reviewing roadmap")
        history_messages = self._prepare_history_for_query(
            run,
            state,
            f"review roadmap for core question: {state.roadmap.get('core_question', '')}",
        )
        roadmap_review, raw, system_prompt, user_prompt = self.llm.review_roadmap(
            goal_spec=state.goal_spec,
            roadmap=state.roadmap,
            scope_summary=self.scope_manager.summarize(state.scope_items),
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "roadmap_reviewer", system_prompt, user_prompt, raw)
        state.latest_review = roadmap_review.to_dict()
        state.add_trace("roadmap_reviewer", raw, roadmap_review.to_dict())

        budget = Budget(
            hard_step_cap=self.hard_step_cap,
            planned_step_budget=min(roadmap.estimated_total_steps, self.initial_step_budget, self.hard_step_cap),
            remaining_budget=min(roadmap.estimated_total_steps, self.initial_step_budget, self.hard_step_cap),
            extensions_used=0,
            max_extensions=self.max_budget_extensions,
        )
        state.budget = budget.to_dict()
        self._save_state(run, state)
        self._emit(run, "roadmap", f"planned budget={budget.planned_step_budget} absolute_cap={budget.hard_step_cap} complexity={roadmap.complexity}")
        self._emit(run, "roadmap", f"core question: {state.roadmap.get('core_question', '')}")
        active_task = self._ensure_active_task(state)
        if active_task:
            self._emit(run, "tasks", f"active task: {active_task.get('task_id')} | {active_task.get('title')}")

        if roadmap_review.verdict == "stop":
            state.final_decision = "stop"
            state.final_summary = self._build_final_report(state)
            self._finalize_run(run, state)
            return state, str(run.root)

        while state.current_step < int(state.budget.get("planned_step_budget", 0)):
            logical_step_index = state.current_step + 1
            attempt_number = self._attempt_number_for_logical_step(state, logical_step_index)
            execution_slot = self._next_execution_slot(state)
            tool_specs = self._build_tool_specs(artifacts, execution_slot)
            registry = ToolRegistry()
            for spec in tool_specs:
                registry.register(spec)

            history = self._compact_history(state.step_records)
            active_task = self._ensure_active_task(state)
            plan_label = f"planning step {logical_step_index}"
            if attempt_number > 1:
                plan_label += f" (retry {attempt_number - 1})"
            self._emit(run, "plan", plan_label)
            history_messages = self._prepare_history_for_query(
                run,
                state,
                f"plan step {logical_step_index}: {active_task.get('title', '') if active_task else ''}",
            )
            step_plan, raw, system_prompt, user_prompt = self.llm.plan_step(
                goal_spec=state.goal_spec,
                roadmap=state.roadmap,
                task_board=state.task_board,
                current_task=active_task or {},
                scope_summary=self.scope_manager.summarize(state.scope_items),
                tools=registry.list_for_prompt(),
                visible_skills=self._task_skill_view(active_task or {}, available_skills),
                history=history,
                budget=state.budget,
                step_index=logical_step_index,
                history_messages=history_messages,
            )
            self._record_message_exchange(state, "step_planner", system_prompt, user_prompt, raw)
            state.add_trace("step_planner", raw, step_plan.to_dict())
            artifacts.save_plan(execution_slot, "plan.json", to_pretty_json(step_plan.to_dict()))
            self._save_state(run, state)
            self._emit(run, "plan", f"step {logical_step_index} goal: {step_plan.step_goal}")
            if step_plan.selected_skill_ids:
                self._emit(run, "plan", f"step {logical_step_index} skills: {', '.join(step_plan.selected_skill_ids)}")

            tool_names = [call.tool_name for call in step_plan.tool_calls]
            exec_label = f"step {logical_step_index}"
            if attempt_number > 1:
                exec_label += f" (retry {attempt_number - 1})"
            self._emit(run, "execute", f"{exec_label}: tools={', '.join(tool_names) if tool_names else 'none'}")
            tool_result = self._execute_step_plan(state, registry, step_plan)
            self._record_tool_result_message(state, logical_step_index, tool_result.to_dict(), attempt_number)

            history_messages = self._prepare_history_for_query(
                run,
                state,
                f"interpret step {logical_step_index}: {step_plan.step_goal}",
            )
            interpretation, raw, system_prompt, user_prompt = self.llm.interpret_step(
                goal_spec=state.goal_spec,
                roadmap=state.roadmap,
                step_plan=step_plan.to_dict(),
                tool_result=tool_result.to_dict(),
                visible_skills=self._selected_skill_view(step_plan.to_dict(), available_skills),
                history=history,
                budget=state.budget,
                history_messages=history_messages,
            )
            self._record_message_exchange(state, "step_interpreter", system_prompt, user_prompt, raw)
            state.add_trace("step_interpreter", raw, interpretation.to_dict())

            history_messages = self._prepare_history_for_query(
                run,
                state,
                f"review step {logical_step_index}: {step_plan.step_goal}",
            )
            review, raw, system_prompt, user_prompt = self.llm.review_step(
                roadmap=state.roadmap,
                step_plan=step_plan.to_dict(),
                tool_result=tool_result.to_dict(),
                interpretation=interpretation.to_dict(),
                visible_skills=self._selected_skill_view(step_plan.to_dict(), available_skills),
                history_messages=history_messages,
            )
            self._record_message_exchange(state, "step_reviewer", system_prompt, user_prompt, raw)
            state.latest_review = review.to_dict()
            state.add_trace("step_reviewer", raw, review.to_dict())

            state.add_step_record(
                {
                    "type": "execution_step",
                    "step_index": logical_step_index,
                    "attempt_index": attempt_number,
                    "execution_slot": execution_slot,
                    "step_plan": step_plan.to_dict(),
                    "tool_result": tool_result.to_dict(),
                    "interpretation": interpretation.to_dict(),
                    "review": review.to_dict(),
                    "counts_as_step": tool_result.status == "success",
                }
            )
            self._update_task_board_after_step(state, step_plan.to_dict(), tool_result.to_dict(), review.to_dict())
            self._update_budget_after_step(state)

            history_messages = self._prepare_history_for_query(
                run,
                state,
                f"assess progress after step {logical_step_index}: {step_plan.step_goal}",
            )
            progress, raw, system_prompt, user_prompt = self.llm.assess_progress(
                goal_spec=state.goal_spec,
                roadmap=state.roadmap,
                history=self._compact_history(state.step_records),
                latest_interpretation=interpretation.to_dict(),
                latest_review=review.to_dict(),
                budget=state.budget,
                hard_step_cap=self.hard_step_cap,
                visible_skills=self._selected_skill_view(step_plan.to_dict(), available_skills),
                history_messages=history_messages,
            )
            self._record_message_exchange(state, "progress_assessor", system_prompt, user_prompt, raw)
            state.latest_progress = progress.to_dict()
            state.add_trace("progress_assessor", raw, progress.to_dict())
            expanded_titles = self._maybe_expand_task_board_from_progress(state, progress)
            self._save_state(run, state)
            self._emit(run, "progress", f"step {logical_step_index}: progress={progress.overall_progress:.2f} continue={progress.should_continue}")
            if progress.next_priority:
                self._emit(run, "progress", f"next priority: {progress.next_priority}")
            if expanded_titles:
                self._emit(run, "tasks", f"expanded task board with: {' | '.join(expanded_titles)}")
            if tool_result.status != "success":
                self._emit(run, "retry", f"logical step {logical_step_index} failed; retry remains within the same step budget")
            retry_exhausted = tool_result.status != "success" and attempt_number >= self.max_retry_attempts_per_step
            if retry_exhausted:
                self._emit(run, "retry", f"logical step {logical_step_index} reached retry cap {self.max_retry_attempts_per_step}; pausing for replanning")

            extension_applied = False
            if progress.should_extend_budget:
                extension_applied = self._maybe_extend_budget(run, state, progress.recommended_total_steps)
            elif self._should_auto_extend_after_progress(state, progress):
                target = max(
                    int(progress.recommended_total_steps or 0),
                    int(state.budget.get("planned_step_budget", 0)) + 1,
                )
                extension_applied = self._maybe_extend_budget(run, state, target)

            if interpretation.next_decision == "revise_roadmap" or review.verdict == "revise":
                self._emit(run, "roadmap", f"step {logical_step_index}: revising roadmap")
                history_messages = self._prepare_history_for_query(
                    run,
                    state,
                    f"revise roadmap after step {logical_step_index}: {progress.next_priority}",
                )
                revised, raw, system_prompt, user_prompt = self.llm.revise_roadmap(
                    goal_spec=state.goal_spec,
                    roadmap=state.roadmap,
                    history=self._compact_history(state.step_records),
                    latest_interpretation=interpretation.to_dict(),
                    latest_review=review.to_dict(),
                    progress=progress.to_dict(),
                    hard_step_cap=self.hard_step_cap,
                    history_messages=history_messages,
                )
                self._record_message_exchange(state, "roadmap_reviser", system_prompt, user_prompt, raw)
                state.set_roadmap(revised.to_dict())
                state.set_task_board(
                    self._revise_task_board_from_roadmap(state.task_board, revised, available_skills, skill_registry).to_dict()
                )
                state.add_trace("roadmap_reviser", raw, revised.to_dict())
                self._save_state(run, state)
                self._emit(run, "roadmap", f"revised core question: {state.roadmap.get('core_question', '')}")
                active_task = self._ensure_active_task(state)
                if active_task:
                    self._emit(run, "tasks", f"active task: {active_task.get('task_id')} | {active_task.get('title')}")

            if interpretation.next_decision == "revise_goal":
                state.final_decision = "stop"
                break
            if interpretation.next_decision == "stop" or review.verdict == "stop" or progress.should_stop or progress.goal_sufficiently_answered:
                state.final_decision = self._derive_final_decision(state, progress)
                break
            if retry_exhausted:
                state.final_decision = "pause_for_followup"
                break
            if progress.run_should_pause:
                state.final_decision = self._derive_final_decision(state, progress)
                break
            if not progress.should_continue and not extension_applied:
                state.final_decision = self._derive_final_decision(state, progress)
                break
            if state.budget.get("remaining_budget", 0) <= 0:
                state.final_decision = self._derive_final_decision(state, progress)
                break

        if not state.final_decision:
            state.final_decision = "stop"
        state.final_summary = self._build_final_report(state)
        self._finalize_run(run, state)
        return state, str(run.root)

    def _register_initial_scope(self, state: KernelState, input_path: str, context_path: str) -> None:
        if input_path:
            item = self.scope_manager.new_item(
                scope="original",
                path=input_path,
                label="original_input",
                description="Original immutable input path",
                metadata={"path_kind": self._detect_path_kind(input_path)},
            )
            state.upsert_scope_item(item.to_dict())
        if context_path:
            item = self.scope_manager.new_item(
                scope="reference",
                path=context_path,
                label="context_reference",
                description="Reference context file",
                metadata={"path_kind": self._detect_path_kind(context_path)},
            )
            state.upsert_scope_item(item.to_dict())

    def _build_tool_specs(self, artifacts: ArtifactStore, step_index: int) -> list[ToolSpec]:
        generated_dir = artifacts.step_generated_dir(step_index)
        artifacts_dir = artifacts.step_artifacts_dir(step_index)
        runtime = ToolRuntime(step_index=step_index, generated_dir=generated_dir, artifacts_dir=artifacts_dir)
        return [
            ToolSpec(
                name="probe_h5ad",
                description=(
                    "Read a local .h5ad file in the qianwen_LLM environment and generate a structured probe "
                    "report with matrix/location/obs/obsm/uns information."
                ),
                safe_mode="read_only_domain_tool",
                schema_hint={"path": "str"},
                handler=make_h5ad_probe_tool(runtime),
            ),
            ToolSpec(
                name="read_text_file",
                description="Read a local text-like file and store a preview artifact.",
                safe_mode="read_only",
                schema_hint={"path": "str", "max_chars": "int"},
                handler=make_read_text_tool(runtime),
            ),
            ToolSpec(
                name="stat_path",
                description=(
                    "Inspect whether a local path exists and whether it is a file or directory. "
                    "Use this before assuming a path contains specific files."
                ),
                safe_mode="read_only",
                schema_hint={"path": "str"},
                handler=make_stat_path_tool(runtime),
            ),
            ToolSpec(
                name="list_directory",
                description=(
                    "List entries in a local directory. Use this before naming a concrete file inside a directory."
                ),
                safe_mode="read_only",
                schema_hint={"path": "str", "max_entries": "int"},
                handler=make_list_directory_tool(runtime),
            ),
            ToolSpec(
                name="write_note_artifact",
                description="Write a markdown/text artifact for notes, plans, or summaries.",
                safe_mode="write_artifact",
                schema_hint={"title": "str", "content": "str", "filename": "str"},
                handler=make_write_note_tool(runtime),
            ),
            ToolSpec(
                name="run_python_snippet",
                description=(
                    "Run a Python snippet in the qianwen_LLM environment. "
                    "If you want outputs promoted into scope, write tool_result.json with "
                    "a top-level key scope_items: [{path,label,scope,description,metadata}]."
                ),
                safe_mode="sandboxed_execution",
                schema_hint={"code": "str", "filename": "str"},
                handler=make_python_snippet_tool(runtime),
            ),
        ]

    def _detect_path_kind(self, path: str) -> str:
        target = Path(path)
        if target.is_file():
            return "file"
        if target.is_dir():
            return "directory"
        return "missing"

    def _execute_step_plan(self, state: KernelState, registry: ToolRegistry, step_plan) -> ToolExecutionResult:
        results: list[dict] = []
        merged_artifacts: list[dict] = []
        output_texts: list[str] = []
        overall_status = "success"
        overall_error = ""

        if not step_plan.tool_calls:
            return ToolExecutionResult(
                status="error",
                tool_name="",
                summary="No tool calls provided by step plan.",
                output_text="",
                output_json={"tool_results": []},
                artifacts=[],
                error="step plan did not provide any tool_calls",
            )

        for call in step_plan.tool_calls:
            payload = dict(call.tool_input)
            if call.tool_name == "write_note_artifact":
                payload = self._maybe_ground_write_payload(state, step_plan.step_goal, payload, results)
            result = registry.execute(call.tool_name, payload)
            result_dict = result.to_dict()
            results.append(result_dict)
            self._promote_artifacts_to_scope(state, result_dict)
            merged_artifacts.extend(result_dict.get("artifacts", []) or [])
            if result.output_text:
                output_texts.append(f"[{call.tool_name}]\n{result.output_text}")
            if result.status != "success":
                overall_status = "error"
                overall_error = result.error or f"tool {call.tool_name} failed"
                break

        if len(results) == 1:
            return ToolExecutionResult(
                status=results[0].get("status", "success"),
                tool_name=results[0].get("tool_name", ""),
                summary=results[0].get("summary", ""),
                output_text=results[0].get("output_text", ""),
                output_json=results[0].get("output_json"),
                artifacts=results[0].get("artifacts", []) or [],
                error=results[0].get("error", ""),
            )

        combined_summary = " -> ".join(
            f"{result.get('tool_name', '')}: {result.get('summary', '')}".strip(": ")
            for result in results
        )
        return ToolExecutionResult(
            status=overall_status,
            tool_name=" -> ".join(result.get("tool_name", "") for result in results),
            summary=combined_summary,
            output_text="\n\n".join(text for text in output_texts if text),
            output_json={"tool_results": results},
            artifacts=merged_artifacts,
            error=overall_error,
        )

    def _maybe_ground_write_payload(
        self,
        state: KernelState,
        step_goal: str,
        payload: dict[str, object],
        previous_results: list[dict],
    ) -> dict[str, object]:
        if not previous_results:
            return payload

        source_results: list[dict] = []
        for result in previous_results:
            source_results.append(
                {
                    "tool_name": result.get("tool_name", ""),
                    "summary": result.get("summary", ""),
                    "output_text": truncate_text(str(result.get("output_text", "")), 8000),
                    "output_json": result.get("output_json"),
                }
            )

        title = str(payload.get("title", "note"))
        filename = str(payload.get("filename", f"{title}.md"))
        history_messages = micro_compact((state.message_history or [])[-12:])
        grounded, raw, system_prompt, user_prompt = self.llm.finalize_grounded_note(
            step_goal=step_goal,
            title=title,
            filename=filename,
            source_results=source_results,
            history_messages=history_messages,
        )
        self._record_message_exchange(state, "grounded_finalizer", system_prompt, user_prompt, raw)
        state.add_trace("grounded_finalizer", raw, grounded)

        content = str(grounded.get("content", "")).strip()
        if not content:
            return payload

        grounded_payload = dict(payload)
        grounded_payload["content"] = content
        return grounded_payload

    def _promote_artifacts_to_scope(self, state: KernelState, tool_result: dict) -> None:
        for artifact in tool_result.get("artifacts", []) or []:
            item = self.scope_manager.new_item(
                scope=str(artifact.get("scope", "derived")),
                path=str(artifact.get("path", "")),
                label=str(artifact.get("label", "artifact")),
                description=str(artifact.get("description", "")),
                metadata={"source_tool": tool_result.get("tool_name", "")},
            )
            state.upsert_scope_item(item.to_dict())

        nested = (tool_result.get("output_json") or {}).get("result_json") or {}
        for item_payload in nested.get("scope_items", []) or []:
            item = self.scope_manager.new_item(
                scope=str(item_payload.get("scope", "derived")),
                path=str(item_payload.get("path", "")),
                label=str(item_payload.get("label", "generated_item")),
                description=str(item_payload.get("description", "")),
                metadata=dict(item_payload.get("metadata", {}) or {}),
            )
            state.upsert_scope_item(item.to_dict())

    def _compact_history(self, records: list[dict]) -> list[dict]:
        history = []
        for record in records:
            if record.get("type") != "execution_step":
                continue
            history.append(
                {
                    "step_index": record.get("step_index"),
                    "attempt_index": record.get("attempt_index", 1),
                    "step_goal": record.get("step_plan", {}).get("step_goal"),
                    "tool_name": record.get("step_plan", {}).get("tool_name"),
                    "selected_skill_ids": record.get("step_plan", {}).get("selected_skill_ids", []) or [],
                    "status": record.get("tool_result", {}).get("status"),
                    "summary": record.get("interpretation", {}).get("summary"),
                    "review_verdict": record.get("review", {}).get("verdict"),
                }
            )
        return history

    def _build_task_board_from_roadmap(
        self,
        roadmap: TaskBoard | dict,
        available_skills,
        skill_registry: SkillRegistry,
    ) -> TaskBoard:
        if isinstance(roadmap, dict):
            core_question = str(roadmap.get("core_question", ""))
            planned_steps = [str(x) for x in roadmap.get("planned_steps", []) or []]
            confidence = float(roadmap.get("confidence", 0.0) or 0.0)
        else:
            core_question = roadmap.core_question
            planned_steps = list(roadmap.planned_steps)
            confidence = roadmap.confidence

        tasks: list[TaskItem] = []
        for idx, title in enumerate(planned_steps, start=1):
            depends_on = [f"task_{idx - 1:04d}"] if idx > 1 else []
            tasks.append(
                TaskItem(
                    task_id=f"task_{idx:04d}",
                    title=title,
                    status="in_progress" if idx == 1 else "todo",
                    description=title,
                    candidate_skill_ids=[skill.skill_id for skill in skill_registry.match_for_task(title, available_skills)],
                    depends_on=depends_on,
                )
            )
        return TaskBoard(
            core_question=core_question,
            tasks=tasks,
            selection_rationale="Derived from roadmap.planned_steps",
            confidence=confidence,
        )

    def _revise_task_board_from_roadmap(
        self,
        current_task_board: dict,
        revised_roadmap,
        available_skills,
        skill_registry: SkillRegistry,
    ) -> TaskBoard:
        existing = TaskBoard.from_dict(current_task_board or {})
        completed_titles = {task.title for task in existing.tasks if task.status == "done"}
        blocked_titles = {task.title for task in existing.tasks if task.status == "blocked"}

        revised_board = self._build_task_board_from_roadmap(revised_roadmap, available_skills, skill_registry)
        active_assigned = False
        for task in revised_board.tasks:
            if task.title in completed_titles:
                task.status = "done"
            elif task.title in blocked_titles:
                task.status = "blocked"
            elif not active_assigned:
                task.status = "in_progress"
                active_assigned = True
            else:
                task.status = "todo"
        return revised_board

    def _skills_for_current_task(self, current_task: dict, available_skills) -> list:
        candidate_ids = [
            str(x)
            for x in (
                current_task.get("candidate_skill_ids", [])
                or current_task.get("selected_skill_ids", [])
                or []
            )
        ]
        if not candidate_ids:
            return list(available_skills)
        selected = [skill for skill in available_skills if skill.skill_id in candidate_ids]
        return selected or list(available_skills)

    def _global_skill_view(self, available_skills) -> list[dict]:
        return [
            {
                "skill_id": skill.skill_id,
                "title": skill.title,
                "description": skill.description,
                "applicability": skill.applicability,
                "not_for": skill.not_for,
            }
            for skill in available_skills
        ]

    def _task_skill_view(self, current_task: dict, available_skills) -> list[dict]:
        scoped = self._skills_for_current_task(current_task, available_skills)
        return [
            {
                "skill_id": skill.skill_id,
                "title": skill.title,
                "description": skill.description,
                "workflow_overview": skill.workflow_overview,
                "required_tools": skill.required_tools,
                "expected_outputs": skill.expected_outputs,
                "post_check": skill.post_check,
            }
            for skill in scoped
        ]

    def _selected_skill_view(self, step_plan: dict, available_skills) -> list[dict]:
        selected_ids = [str(x) for x in step_plan.get("selected_skill_ids", []) or []]
        if not selected_ids:
            return []
        scoped = [skill for skill in available_skills if skill.skill_id in selected_ids]
        return [
            {
                "skill_id": skill.skill_id,
                "title": skill.title,
                "description": skill.description,
                "expected_outputs": skill.expected_outputs,
                "post_check": skill.post_check,
                "fallbacks": skill.fallbacks,
            }
            for skill in scoped
        ]

    def _ensure_active_task(self, state: KernelState) -> dict | None:
        board = TaskBoard.from_dict(state.task_board or {})
        if not board.tasks:
            return None
        active_index = next((idx for idx, task in enumerate(board.tasks) if task.status == "in_progress"), None)
        if active_index is None:
            next_index = next((idx for idx, task in enumerate(board.tasks) if task.status == "todo"), None)
            if next_index is None:
                state.set_task_board(board.to_dict())
                return None
            board.tasks[next_index].status = "in_progress"
            state.set_task_board(board.to_dict())
            return board.tasks[next_index].to_dict()
        state.set_task_board(board.to_dict())
        return board.tasks[active_index].to_dict()

    def _update_task_board_after_step(self, state: KernelState, step_plan: dict, tool_result: dict, review: dict) -> None:
        board = TaskBoard.from_dict(state.task_board or {})
        if not board.tasks:
            return

        active_index = next((idx for idx, task in enumerate(board.tasks) if task.status == "in_progress"), None)
        if active_index is None:
            active_index = next((idx for idx, task in enumerate(board.tasks) if task.status == "todo"), None)
            if active_index is None:
                return
            board.tasks[active_index].status = "in_progress"

        active_task = board.tasks[active_index]
        active_task.notes.append(
            f"step_goal={step_plan.get('step_goal', '')}; tool={tool_result.get('tool_name', '')}; skills={','.join(step_plan.get('selected_skill_ids', []) or [])}; review={review.get('verdict', '')}"
        )
        if tool_result.get("status") == "success":
            active_task.status = "done"
        else:
            active_task.status = "in_progress"

        if tool_result.get("status") == "success":
            for idx, task in enumerate(board.tasks):
                if idx <= active_index:
                    continue
                if task.status == "todo":
                    task.status = "in_progress"
                    break

        state.set_task_board(board.to_dict())

    def _maybe_expand_task_board_from_progress(self, state: KernelState, progress) -> list[str]:
        board = TaskBoard.from_dict(state.task_board or {})
        if not board.tasks:
            return []
        if progress.goal_sufficiently_answered:
            return []
        if any(task.status in {"todo", "in_progress", "blocked"} for task in board.tasks):
            return []

        seed = (progress.next_priority or "").strip()
        if not seed:
            return []

        existing_titles = {task.title for task in board.tasks}
        followups = self._derive_followup_tasks(seed)
        new_titles = [title for title in followups if title and title not in existing_titles]
        if not new_titles:
            return []

        next_index = len(board.tasks) + 1
        previous_task_id = board.tasks[-1].task_id if board.tasks else ""
        for offset, title in enumerate(new_titles):
            task = TaskItem(
                task_id=f"task_{next_index + offset:04d}",
                title=title,
                status="in_progress" if offset == 0 else "todo",
                description=title,
                depends_on=[previous_task_id] if previous_task_id else [],
                notes=["Auto-expanded from progress.next_priority"],
            )
            board.tasks.append(task)
            previous_task_id = task.task_id

        state.set_task_board(board.to_dict())
        return new_titles

    def _derive_followup_tasks(self, next_priority: str) -> list[str]:
        seed = next_priority.strip()
        lowered = seed.lower()
        tasks = [seed]
        if "normalization" in lowered or "normalize" in lowered:
            tasks.extend(
                [
                    "Compute highly variable genes, PCA, neighborhood graph, and UMAP on the QC-filtered AnnData.",
                    "Cluster cells and inspect marker genes for each cluster.",
                    "Draft a report summarizing QC, normalization, dimensionality reduction, clustering, and open annotation questions.",
                ]
            )
        elif "clustering" in lowered or "cluster" in lowered:
            tasks.extend(
                [
                    "Inspect marker genes and candidate annotations for each cluster.",
                    "Draft a report summarizing clustering results and annotation confidence.",
                ]
            )
        elif "annotation" in lowered:
            tasks.append("Draft a report summarizing annotation evidence, uncertainties, and next validation steps.")
        else:
            tasks.append("Draft a follow-up report that summarizes completed work and the next experimental step.")
        return tasks

    def _derive_final_decision(self, state: KernelState, progress) -> str:
        budget = Budget.from_dict(state.budget or {})
        if progress.goal_sufficiently_answered:
            return "completed"
        if progress.run_should_pause or progress.needs_followup_run:
            return "pause_for_followup"
        if budget.remaining_budget <= 0 and budget.planned_step_budget >= budget.hard_step_cap:
            return "pause_budget_exhausted"
        if budget.remaining_budget <= 0:
            return "pause_budget_exhausted"
        return "stop"

    def _update_budget_after_step(self, state: KernelState) -> None:
        budget = Budget.from_dict(state.budget or {})
        budget.remaining_budget = max(0, budget.planned_step_budget - state.current_step)
        state.budget = budget.to_dict()

    def _attempt_number_for_logical_step(self, state: KernelState, logical_step_index: int) -> int:
        return (
            sum(
                1
                for record in state.step_records
                if record.get("type") == "execution_step" and int(record.get("step_index", 0) or 0) == logical_step_index
            )
            + 1
        )

    def _next_execution_slot(self, state: KernelState) -> int:
        return (
            sum(1 for record in state.step_records if record.get("type") == "execution_step")
            + 1
        )

    def _prepare_active_history(self, run: RunContext, state: KernelState) -> list[dict]:
        history = state.message_history or []
        compacted = micro_compact(history)
        if estimate_message_tokens(compacted) <= AUTO_COMPACT_TOKEN_THRESHOLD:
            return compacted

        transcript_path = run.transcripts_dir / f"transcript_{len(state.transcript_paths) + 1:04d}.jsonl"
        saved_path = save_transcript(transcript_path, history)
        state.add_transcript_path(saved_path)
        compact_summary, raw, system_prompt, user_prompt = self.llm.compact_history(compacted, saved_path)
        self._record_message_exchange(state, "context_compactor", system_prompt, user_prompt, raw)
        artifact_refs = collect_path_references(history)
        compact_summary["artifact_refs"] = list(
            dict.fromkeys([*(compact_summary.get("artifact_refs", []) or []), *artifact_refs])
        )[:20]
        recent_messages = history[-KEEP_RECENT_MESSAGES:]
        state.add_trace("context_compactor", raw, {"transcript_path": saved_path, "compact_summary": compact_summary})
        state.add_context_compaction(
            {
                "transcript_path": saved_path,
                "compact_summary": compact_summary,
                "timestamp": state.updated_at,
            }
        )
        state.message_history = build_compact_context_message(saved_path, compact_summary, recent_messages)
        self._save_state(run, state)
        return list(state.message_history)

    def _prepare_history_for_query(self, run: RunContext, state: KernelState, query_text: str) -> list[dict]:
        active_history = self._prepare_active_history(run, state)
        retrieved = self._retrieve_context_for_query(state, query_text)
        if not retrieved:
            return active_history
        return [*retrieved, *active_history]

    def _retrieve_context_for_query(self, state: KernelState, query_text: str) -> list[dict]:
        terms = [chunk.strip() for chunk in query_text.replace("\n", " ").split(" ") if len(chunk.strip()) >= 4]
        snippets = retrieve_transcript_snippets(state.transcript_paths, terms[:8])
        if not snippets:
            return []
        return [
            {
                "role": "user",
                "content": (
                    "[retrieved_transcript_snippets]\n"
                    + "\n\n".join(
                        f"path: {item['transcript_path']}\nrole: {item['role']}\ncontent:\n{item['content']}"
                        for item in snippets
                    )
                ),
                "meta": {"role_name": "context_retriever", "kind": "retrieved_transcript_snippets"},
            }
        ]

    def _record_message_exchange(self, state: KernelState, role_name: str, system_prompt: str, user_prompt: str, raw_reply: str) -> None:
        state.add_message("user", f"[{role_name}][system]\n{system_prompt}", meta={"role_name": role_name, "kind": "system"})
        state.add_message("user", f"[{role_name}][user]\n{user_prompt}", meta={"role_name": role_name, "kind": "user"})
        state.add_message("assistant", raw_reply, meta={"role_name": role_name, "kind": "assistant"})

    def _record_tool_result_message(self, state: KernelState, step_index: int, tool_result: dict, attempt_index: int = 1) -> None:
        serialized = to_pretty_json(tool_result)
        content = (
            f"[tool_result][step {step_index}][attempt {attempt_index}]\n"
            f"{truncate_text(serialized, 20000)}"
        )
        state.add_message(
            "user",
            content,
            meta={
                "role_name": "tool_result",
                "kind": "tool_result",
                "step_index": step_index,
                "attempt_index": attempt_index,
                "tool_name": tool_result.get("tool_name", ""),
            },
        )

    def _maybe_extend_budget(self, run: RunContext, state: KernelState, recommended_total_steps: int) -> bool:
        budget = Budget.from_dict(state.budget or {})
        if budget.extensions_used >= budget.max_extensions:
            return False
        target = min(self.hard_step_cap, max(budget.planned_step_budget, int(recommended_total_steps or budget.planned_step_budget)))
        if target <= budget.planned_step_budget:
            return False
        budget.planned_step_budget = target
        budget.remaining_budget = max(0, budget.planned_step_budget - state.current_step)
        budget.extensions_used += 1
        state.budget = budget.to_dict()
        self._save_state(run, state)
        self._emit(run, "budget", f"extended planned budget to {budget.planned_step_budget}")
        return True

    def _should_auto_extend_after_progress(self, state: KernelState, progress) -> bool:
        budget = Budget.from_dict(state.budget or {})
        if budget.remaining_budget > 0:
            return False
        if budget.planned_step_budget >= budget.hard_step_cap:
            return False
        if progress.goal_sufficiently_answered or progress.should_stop:
            return False
        if progress.run_should_pause:
            return False
        recommended = int(progress.recommended_total_steps or 0)
        if progress.should_continue and recommended > budget.planned_step_budget:
            return True
        if progress.should_continue and budget.planned_step_budget < budget.hard_step_cap:
            return True
        if progress.needs_followup_run and progress.next_priority:
            return True
        return False

    def _build_final_report(self, state: KernelState) -> str:
        executed_steps = len(self._compact_history(state.step_records))
        lines = [
            f"# Kernel Run {state.run_id}",
            "",
            "## Goal",
            state.user_goal,
            "",
            "## Goal Spec",
            state.goal_spec.get("success_definition", ""),
            "",
            "## Question Proposal",
            state.question_proposal.get("recommended_question", ""),
            state.question_proposal.get("recommended_reason", ""),
            "",
            "## Terminology Note",
            "The goal spec may describe checklist items or deliverable sections. "
            "Those are not the same as agent execution steps. "
            "Actual execution steps are listed in `Step Trajectory` below.",
            "",
            "## Current Roadmap Question",
            state.roadmap.get("core_question", ""),
            "",
            "## Task Board",
        ]
        task_board = TaskBoard.from_dict(state.task_board or {})
        if not task_board.tasks:
            lines.append("- 尚无任务条目。")
        else:
            for task in task_board.tasks:
                skill_text = ", ".join(task.candidate_skill_ids or []) or "none"
                lines.append(f"- {task.task_id} | {task.status} | {task.title} | candidate_skills={skill_text}")
                for note in task.notes[-2:]:
                    lines.append(f"  note: {note}")

        lines.extend([
            "",
            "## Execution Summary",
            f"- executed_steps: {executed_steps}",
            f"- current_step_index: {state.current_step}",
            "",
            "## Available Skills",
        ])
        if not state.available_skills:
            lines.append("- no skills loaded")
        else:
            for skill in state.available_skills:
                lines.append(
                    f"- {skill.get('skill_id', '')}: {skill.get('title', '')} | tools={', '.join(skill.get('required_tools', []) or [])}"
                )

        lines.extend([
            "",
            "## Context Compactions",
            f"- transcript_count: {len(state.transcript_paths)}",
            f"- compaction_count: {len(state.context_compactions)}",
        ])
        if state.context_compactions:
            latest_compaction = state.context_compactions[-1]
            lines.append(f"- latest_transcript: {latest_compaction.get('transcript_path', '')}")
            compact_summary = latest_compaction.get("compact_summary", {}) or {}
            if compact_summary.get("next_focus"):
                lines.append(f"- latest_next_focus: {compact_summary.get('next_focus', '')}")

        lines.extend([
            "",
            "## Budget",
            f"- initial_step_budget: {self.initial_step_budget}",
            f"- planned_step_budget: {state.budget.get('planned_step_budget', 0)}",
            f"- absolute_hard_cap: {state.budget.get('hard_step_cap', 0)}",
            f"- remaining_budget: {state.budget.get('remaining_budget', 0)}",
            f"- extensions_used: {state.budget.get('extensions_used', 0)}",
            "",
            "## Final Decision",
            state.final_decision,
            "",
            "## Latest Progress",
            state.latest_progress.get("summary", ""),
            f"- next_priority: {state.latest_progress.get('next_priority', '')}",
            f"- run_should_pause: {state.latest_progress.get('run_should_pause', False)}",
            f"- needs_followup_run: {state.latest_progress.get('needs_followup_run', False)}",
            f"- pause_reason: {state.latest_progress.get('pause_reason', '')}",
            "",
            "## Step Trajectory",
        ])
        history = self._compact_history(state.step_records)
        if not history:
            lines.append("- 尚无执行步骤。")
        else:
            for item in history:
                lines.append(
                    f"- step {item.get('step_index')}: {item.get('step_goal')} | "
                    f"tool={item.get('tool_name')} | status={item.get('status')} | review={item.get('review_verdict')}"
                )
                skill_ids = item.get("selected_skill_ids", []) or []
                if skill_ids:
                    lines.append(f"  skills: {', '.join(skill_ids)}")
                if item.get("attempt_index", 1) and int(item.get("attempt_index", 1) or 1) > 1:
                    lines.append(f"  retry_attempt: {item.get('attempt_index')}")
                if item.get("summary"):
                    lines.append(f"  summary: {item.get('summary')}")

        lines.extend(["", "## Scope Items"])
        for item in state.scope_items:
            lines.append(f"- [{item.get('scope')}] {item.get('label')}: {item.get('path')}")
        return "\n".join(lines).strip() + "\n"

    def _finalize_run(self, run: RunContext, state: KernelState) -> None:
        run.write_json(run.state_dir / "kernel_state.json", state.to_dict())
        run.write_json(run.reports_dir / "goal_spec.json", state.goal_spec)
        run.write_json(run.reports_dir / "context_summary.json", state.context_summary)
        run.write_json(run.reports_dir / "question_proposal.json", state.question_proposal)
        run.write_json(run.reports_dir / "available_skills.json", {"skills": state.available_skills})
        run.write_json(run.reports_dir / "roadmap.json", state.roadmap)
        run.write_json(run.reports_dir / "task_board.json", state.task_board)
        run.write_json(run.reports_dir / "budget.json", state.budget)
        run.write_json(run.reports_dir / "progress.json", state.latest_progress)
        run.write_json(run.reports_dir / "context_compactions.json", {"compactions": state.context_compactions})
        run.write_text(run.reports_dir / "run_summary.md", state.final_summary)
        run.write_text(run.logs_dir / "llm_trace.json", to_pretty_json({"llm_trace": state.llm_trace}))
        self._emit(run, "run", "completed")

    def _emit(self, run: RunContext, stage: str, message: str) -> None:
        line = f"[{stage}] {message}"
        print(line, flush=True)
        run.append_text(run.logs_dir / "progress.log", line + "\n")

    def _save_state(self, run: RunContext, state: KernelState) -> None:
        run.write_json(run.state_dir / "kernel_state.json", state.to_dict())
