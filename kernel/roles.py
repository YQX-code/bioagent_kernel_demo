from __future__ import annotations

import json

from .llm_client import QwenClient
from .schemas import (
    ContextSummary,
    GoalSpec,
    ProgressAssessment,
    QuestionProposal,
    ReviewReport,
    Roadmap,
    StepInterpretation,
    StepPlan,
)
from .utils import extract_json_block, truncate_text


class KernelLLM:
    def __init__(self, llm_client: QwenClient) -> None:
        self.llm = llm_client

    def _chat_with_history(
        self,
        system_prompt: str,
        user_prompt: str,
        history_messages: list[dict] | None = None,
    ) -> tuple[str, list[dict[str, str]]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for item in history_messages or []:
            role = str(item.get("role", "user"))
            if role not in {"user", "assistant"}:
                continue
            messages.append({"role": role, "content": str(item.get("content", ""))})
        messages.append({"role": "user", "content": user_prompt})
        raw = self.llm.chat(messages)
        return raw, messages

    def summarize_context(
        self,
        context_text: str,
        scope_summary: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[ContextSummary, str, str, str]:
        system_prompt = self._context_system_prompt()
        user_prompt = self._context_user_prompt(context_text, scope_summary)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return ContextSummary.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def refine_goal(
        self,
        user_goal: str,
        context_summary: dict,
        question_proposal: dict,
        visible_skills: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[GoalSpec, str, str, str]:
        system_prompt = self._goal_system_prompt()
        user_prompt = self._goal_user_prompt(user_goal, context_summary, question_proposal, visible_skills)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return GoalSpec.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def propose_questions(
        self,
        user_goal: str,
        context_summary: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[QuestionProposal, str, str, str]:
        system_prompt = self._question_proposer_system_prompt()
        user_prompt = self._question_proposer_user_prompt(user_goal, context_summary, scope_summary, tools, visible_skills)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return QuestionProposal.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def plan_roadmap(
        self,
        goal_spec: dict,
        context_summary: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
        hard_step_cap: int,
        history_messages: list[dict] | None = None,
    ) -> tuple[Roadmap, str, str, str]:
        system_prompt = self._roadmap_system_prompt()
        user_prompt = self._roadmap_user_prompt(goal_spec, context_summary, scope_summary, tools, visible_skills, hard_step_cap)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return Roadmap.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def review_roadmap(
        self,
        goal_spec: dict,
        roadmap: dict,
        scope_summary: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[ReviewReport, str, str, str]:
        system_prompt = self._review_roadmap_system_prompt()
        user_prompt = self._review_roadmap_user_prompt(goal_spec, roadmap, scope_summary)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return ReviewReport.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def plan_step(
        self,
        goal_spec: dict,
        roadmap: dict,
        task_board: dict,
        current_task: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
        history: list[dict],
        budget: dict,
        step_index: int,
        history_messages: list[dict] | None = None,
    ) -> tuple[StepPlan, str, str, str]:
        system_prompt = self._step_plan_system_prompt()
        user_prompt = self._step_plan_user_prompt(
            goal_spec,
            roadmap,
            task_board,
            current_task,
            scope_summary,
            tools,
            visible_skills,
            history,
            budget,
            step_index,
        )
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return StepPlan.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def interpret_step(
        self,
        goal_spec: dict,
        roadmap: dict,
        step_plan: dict,
        tool_result: dict,
        visible_skills: list[dict],
        history: list[dict],
        budget: dict,
        history_messages: list[dict] | None = None,
    ) -> tuple[StepInterpretation, str, str, str]:
        system_prompt = self._interpret_system_prompt()
        user_prompt = self._interpret_user_prompt(goal_spec, roadmap, step_plan, tool_result, visible_skills, history, budget)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return StepInterpretation.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def review_step(
        self,
        roadmap: dict,
        step_plan: dict,
        tool_result: dict,
        interpretation: dict,
        visible_skills: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[ReviewReport, str, str, str]:
        system_prompt = self._review_step_system_prompt()
        user_prompt = self._review_step_user_prompt(roadmap, step_plan, tool_result, interpretation, visible_skills)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return ReviewReport.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def assess_progress(
        self,
        goal_spec: dict,
        roadmap: dict,
        history: list[dict],
        latest_interpretation: dict,
        latest_review: dict,
        budget: dict,
        hard_step_cap: int,
        visible_skills: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[ProgressAssessment, str, str, str]:
        system_prompt = self._progress_system_prompt()
        user_prompt = self._progress_user_prompt(
            goal_spec,
            roadmap,
            history,
            latest_interpretation,
            latest_review,
            budget,
            hard_step_cap,
            visible_skills,
        )
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return ProgressAssessment.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def revise_roadmap(
        self,
        goal_spec: dict,
        roadmap: dict,
        history: list[dict],
        latest_interpretation: dict,
        latest_review: dict,
        progress: dict,
        hard_step_cap: int,
        history_messages: list[dict] | None = None,
    ) -> tuple[Roadmap, str, str, str]:
        system_prompt = self._revise_roadmap_system_prompt()
        user_prompt = self._revise_roadmap_user_prompt(
            goal_spec,
            roadmap,
            history,
            latest_interpretation,
            latest_review,
            progress,
            hard_step_cap,
        )
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        return Roadmap.from_dict(extract_json_block(raw)), raw, system_prompt, user_prompt

    def finalize_grounded_note(
        self,
        step_goal: str,
        title: str,
        filename: str,
        source_results: list[dict],
        history_messages: list[dict] | None = None,
    ) -> tuple[dict, str, str, str]:
        system_prompt = self._grounded_finalizer_system_prompt()
        user_prompt = self._grounded_finalizer_user_prompt(step_goal, title, filename, source_results)
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages)
        try:
            parsed = extract_json_block(raw)
        except Exception as exc:
            repair_system_prompt = self._json_repair_system_prompt()
            repair_user_prompt = self._json_repair_user_prompt(
                expected_schema='{"content":"string","confidence":0.0}',
                parse_error=str(exc),
                original_output=raw,
            )
            repaired_raw, _ = self._chat_with_history(repair_system_prompt, repair_user_prompt, history_messages=None)
            try:
                parsed = extract_json_block(repaired_raw)
                raw = raw + "\n\n[json_repair_retry]\n" + repaired_raw
            except Exception:
                parsed = {
                    "content": self._strip_code_fences(repaired_raw).strip() or self._strip_code_fences(raw).strip(),
                    "confidence": 0.0,
                    "parse_fallback": True,
                }
                raw = raw + "\n\n[json_repair_retry_failed]\n" + repaired_raw
        return parsed, raw, system_prompt, user_prompt

    def compact_history(
        self,
        history_messages: list[dict],
        transcript_path: str,
    ) -> tuple[dict, str, str, str]:
        system_prompt = (
            "你是 agent kernel 的 context compactor。\n"
            "请为后续连续工作提炼一份保真摘要：保留已经验证过的事实、关键未解决问题、重要 artifact 路径和最近决策。\n"
            "不要编造新事实。\n"
            "只输出 JSON。\n"
            'JSON schema: {"summary":"string","verified_facts":["string"],"open_threads":["string"],"artifact_refs":["string"],"next_focus":"string"}'
        )
        user_prompt = (
            f"full transcript has been saved to:\n{transcript_path}\n\n"
            f"history messages:\n{json.dumps(history_messages, ensure_ascii=False, indent=2)}\n\n"
            "请输出一份 continuity summary JSON，供后续轮次继续使用。"
        )
        raw, _ = self._chat_with_history(system_prompt, user_prompt, history_messages=None)
        return extract_json_block(raw), raw, system_prompt, user_prompt

    def _context_system_prompt(self) -> str:
        return (
            "你是 agent kernel 的 context summarizer。\n"
            "你的任务是提炼上下文，不要替用户脑补领域结论。\n"
            "scope summary 中 metadata.path_kind 是可靠输入事实；不要把 file 说成 directory，也不要把 directory 说成 file。\n"
            "只输出 JSON。\n"
            'JSON schema: {"summary":"string","assumptions":["string"],"open_questions":["string"],"confidence":0.0}'
        )

    def _goal_system_prompt(self) -> str:
        return (
            "你是 agent kernel 的 goal refiner。\n"
            "将用户目标收敛成一个可执行的 goal spec。\n"
            "你会收到一份 question proposal，其中包含候选研究问题和推荐问题。\n"
            "你还会收到当前可见的 skills 摘要，它们代表已经定义好的领域任务模板；在条件允许时，可以让本轮 goal 对齐一个合适的 skill，而不是完全从零开始。\n"
            "请优先围绕 recommended_question 形成本轮 run 的 goal，而不是重新把问题压回最保守的结构检查。\n"
            "如果当前证据不足，不要擅自假定本地存在 marker 文件、ontology 文件或其他参考资源；可以把“先搜索证据”本身写进 goal/constraints。\n"
            "只输出 JSON。\n"
            'JSON schema: {"core_goal":"string","success_definition":"string","constraints":["string"],"confidence":0.0}'
        )

    def _question_proposer_system_prompt(self) -> str:
        return (
            "你是 agent kernel 的 question proposer。\n"
            "你的任务是把开放目标先展开成 2-4 个候选研究问题，而不是立刻收缩成最保守、最容易执行的检查任务。\n"
            "请同时考虑：\n"
            "1. 哪些问题更有研究/分析价值；\n"
            "2. 哪些问题当前就可执行；\n"
            "3. 哪些问题值得保留但需要更多能力或证据。\n"
            "工具列表和可见 skills 列表只是当前能力提示，不是唯一价值判断标准。\n"
            "只输出 JSON。\n"
            'JSON schema: {"framing":"string","candidates":[{"question":"string","rationale":"string","executable_now":true,"required_capabilities":["string"],"missing_capabilities":["string"],"priority":"high | medium | low"}],"recommended_question":"string","recommended_reason":"string","confidence":0.0}'
        )

    def _roadmap_system_prompt(self) -> str:
        return (
            "你是 agent kernel 的 roadmap planner。\n"
            "先给出一份足够具体的初始执行路线图，再进入后续步骤。\n"
            "不要盲目展开；planned_steps 要具体、可执行、可验证。\n"
            "如果当前可见 skills 明确覆盖某类任务，请优先让 roadmap 与 skill workflow 对齐，而不是完全临场拼接。\n"
            "在未验证存在性前，不要假定具体文件名（例如 marker_genes.csv）。若需要本地证据，先使用 stat_path 或 list_directory 搜索证据，再决定读什么。\n"
            "estimated_total_steps 不能超过 hard_step_cap。\n"
            "只输出 JSON。\n"
            'JSON schema: {"core_question":"string","complexity":"simple | medium | hard","estimated_total_steps":3,"minimum_viable_steps":2,"planned_steps":["string"],"stop_conditions":["string"],"fallback_options":["string"],"confidence":0.0}'
        )

    def _review_roadmap_system_prompt(self) -> str:
        return (
            "你是 roadmap reviewer。\n"
            "检查这份 roadmap 是否太空泛、太发散、或忽略输入范围。\n"
            "只输出 JSON。\n"
            'JSON schema: {"verdict":"pass | revise | stop","summary":"string","strengths":["string"],"concerns":["string"],"recommendations":["string"],"confidence":0.0}'
        )

    def _step_plan_system_prompt(self) -> str:
        return (
            "你是 step planner。\n"
            "根据 goal、roadmap、task board、scope 和可用工具，规划当前一步。\n"
            "你收到的 available skills 默认应理解为“当前任务最相关的候选 skills”，不是唯一答案；如果它们明显不够，可以组合多个 skills，或退回到纯 tool-level 临场组合。\n"
            "要求：\n"
            "0. 当前一步应服务于当前处于 in_progress 的任务；如果没有 in_progress 任务，则推进第一个 todo 任务。\n"
            "1. 优先使用已有 scope item，不要混淆 original / working / derived。\n"
            "2. 只规划当前一步，不要一次做太多。\n"
            "2.5. 如果 available skills 中存在明显匹配当前任务的 skills，请在 selected_skill_ids 中显式引用本步实际使用的一个或多个 skills；如果没有合适 skill，可以留空。\n"
            "3. 当前一步可以组合多个工具，按顺序执行；当任务需要先读取事实再生成结果时，优先使用 tool_calls 组合完成，不要直接跳到写入。\n"
            "4. tool_input 必须是可执行的。\n"
            "5. 如果使用 write_note_artifact 生成基于已有数据的总结，通常应在同一步前面先安排 read_text_file 或其他读取工具，除非当前 prompt 已显式给出全部事实。\n"
            "6. 在读取目录下的某个具体文件前，先确认 scope metadata 中该路径确实是 directory，并优先使用 stat_path / list_directory 验证存在性；不要凭常见模板猜文件名。\n"
            "只输出 JSON。\n"
            'JSON schema: {"step_goal":"string","rationale":"string","tool_calls":[{"tool_name":"string","tool_input":{}}],"selected_skill_ids":["string"],"expected_outputs":["string"],"uses_scope_item_ids":["string"],"confidence":0.0}\n'
            "兼容旧格式：如果你只想调用一个工具，也可以只给一个 tool_calls 元素。"
        )

    def _interpret_system_prompt(self) -> str:
        return (
            "你是 step interpreter。\n"
            "提炼这一步产生的观察、问题和下一步建议。\n"
            "你会看到当前 step 实际选中的 skills 详情；请利用它们来理解 expected outputs、post_check 和 fallback 语义。\n"
            "不要夸大结论。\n"
            "只输出 JSON。\n"
            'JSON schema: {"observations":["string"],"issues":["string"],"summary":"string","next_decision":"continue | revise_roadmap | revise_goal | stop","next_step_goal":"string","confidence":0.0}'
        )

    def _review_step_system_prompt(self) -> str:
        return (
            "你是 step reviewer。\n"
            "优先检查：范围是否漂移、artifact 语义是否清楚、结论是否过度。\n"
            "你会看到当前 step 实际选中的 skills 详情；请利用其中的 expected outputs、post_check 和 fallbacks 进行审查。\n"
            "额外检查：当前 step 是否建立在已验证前提上；如果计划读取某个具体文件，是否先确认了路径类型与文件存在性。\n"
            "只输出 JSON。\n"
            'JSON schema: {"verdict":"pass | revise | stop","summary":"string","strengths":["string"],"concerns":["string"],"recommendations":["string"],"confidence":0.0}'
        )

    def _progress_system_prompt(self) -> str:
        return (
            "你是 progress assessor。\n"
            "判断当前研究/执行是否足够回答目标，以及是否应该继续、延长预算、或仅因本轮预算/硬上限而暂停。\n"
            "你会看到当前 step 实际选中的 skills 详情；请利用它们来判断当前工作是否真正满足 expected outputs，或是否仍需沿该 skill 的 workflow 继续推进。\n"
            "请明确区分：\n"
            "1. 目标是否已经整体完成；\n"
            "2. 当前这一轮是否应该暂停；\n"
            "3. 是否需要后续 run 继续完成剩余目标。\n"
            "如果目标尚未完成、下一步明确、且还未达到 hard_step_cap，请优先建议在当前 run 内继续：通常应设置 should_continue=true，并在需要时设置 should_extend_budget=true。\n"
            "只有在确实应该把剩余工作留给后续 run 时，才设置 run_should_pause=true。\n"
            "只输出 JSON。\n"
            'JSON schema: {"overall_progress":0.0,"goal_sufficiently_answered":false,"should_continue":true,"should_stop":false,"should_extend_budget":false,"recommended_total_steps":3,"next_priority":"string","summary":"string","run_should_pause":false,"pause_reason":"string","needs_followup_run":false,"confidence":0.0}'
        )

    def _revise_roadmap_system_prompt(self) -> str:
        return (
            "你是 roadmap reviser。\n"
            "在已有 history、review 和 progress 的基础上微调路线图。\n"
            "尽量保留已有有效工作，不要无理由推倒重来。\n"
            "estimated_total_steps 不能超过 hard_step_cap。\n"
            "只输出 JSON，schema 与 Roadmap 相同。"
        )

    def _grounded_finalizer_system_prompt(self) -> str:
        return (
            "你是 grounded finalizer。\n"
            "你的任务是基于已经读取到的 artifact 内容，生成最终 markdown 报告内容。\n"
            "严格要求：\n"
            "1. 只能使用 source_results 中明确出现的事实。\n"
            "2. 不要编造数字、键名、文件内容或额外结论。\n"
            "3. 如果某项事实未提供，就明确写“未提供”或不写。\n"
            "4. 输出适合 write_note_artifact 的 markdown 正文。\n"
            "只输出 JSON。\n"
            'JSON schema: {"content":"string","confidence":0.0}'
        )

    def _context_user_prompt(self, context_text: str, scope_summary: list[dict]) -> str:
        return (
            f"scope summary:\n{json.dumps(scope_summary, ensure_ascii=False, indent=2)}\n\n"
            f"context text:\n{truncate_text(context_text, 12000)}\n\n"
            "请输出 ContextSummary JSON。"
        )

    def _goal_user_prompt(self, user_goal: str, context_summary: dict, question_proposal: dict, visible_skills: list[dict]) -> str:
        return (
            f"user goal:\n{user_goal}\n\n"
            f"context summary:\n{json.dumps(context_summary, ensure_ascii=False, indent=2)}\n\n"
            f"question proposal:\n{json.dumps(question_proposal, ensure_ascii=False, indent=2)}\n\n"
            f"visible skills:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 GoalSpec JSON。"
        )

    def _question_proposer_user_prompt(
        self,
        user_goal: str,
        context_summary: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
    ) -> str:
        return (
            f"user goal:\n{user_goal}\n\n"
            f"context summary:\n{json.dumps(context_summary, ensure_ascii=False, indent=2)}\n\n"
            f"scope summary:\n{json.dumps(scope_summary, ensure_ascii=False, indent=2)}\n\n"
            f"available tools:\n{json.dumps(tools, ensure_ascii=False, indent=2)}\n\n"
            f"visible skills:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 QuestionProposal JSON。\n"
            "要求：\n"
            "- 给出 2-4 个候选问题\n"
            "- 至少保留一个更偏分析/研究价值的问题（如果输入允许）\n"
            "- 标记哪些当前可执行，哪些暂时不可执行\n"
            "- 推荐一个本轮先做的问题，并说明为什么\n"
        )

    def _roadmap_user_prompt(
        self,
        goal_spec: dict,
        context_summary: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
        hard_step_cap: int,
    ) -> str:
        return (
            f"hard_step_cap:\n{hard_step_cap}\n\n"
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"context summary:\n{json.dumps(context_summary, ensure_ascii=False, indent=2)}\n\n"
            f"scope summary:\n{json.dumps(scope_summary, ensure_ascii=False, indent=2)}\n\n"
            f"available tools:\n{json.dumps(tools, ensure_ascii=False, indent=2)}\n\n"
            f"visible skills:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 Roadmap JSON。"
        )

    def _review_roadmap_user_prompt(self, goal_spec: dict, roadmap: dict, scope_summary: list[dict]) -> str:
        return (
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"scope summary:\n{json.dumps(scope_summary, ensure_ascii=False, indent=2)}\n\n"
            "请输出 ReviewReport JSON。"
        )

    def _step_plan_user_prompt(
        self,
        goal_spec: dict,
        roadmap: dict,
        task_board: dict,
        current_task: dict,
        scope_summary: list[dict],
        tools: list[dict],
        visible_skills: list[dict],
        history: list[dict],
        budget: dict,
        step_index: int,
    ) -> str:
        return (
            f"step index:\n{step_index}\n\n"
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"task board:\n{json.dumps(task_board, ensure_ascii=False, indent=2)}\n\n"
            f"current task:\n{json.dumps(current_task, ensure_ascii=False, indent=2)}\n\n"
            f"budget:\n{json.dumps(budget, ensure_ascii=False, indent=2)}\n\n"
            f"scope summary:\n{json.dumps(scope_summary, ensure_ascii=False, indent=2)}\n\n"
            f"history:\n{json.dumps(history, ensure_ascii=False, indent=2)}\n\n"
            f"available tools:\n{json.dumps(tools, ensure_ascii=False, indent=2)}\n\n"
            f"candidate skills for the current task (you may use one, multiple, or none):\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 StepPlan JSON。"
        )

    def _interpret_user_prompt(
        self,
        goal_spec: dict,
        roadmap: dict,
        step_plan: dict,
        tool_result: dict,
        visible_skills: list[dict],
        history: list[dict],
        budget: dict,
    ) -> str:
        return (
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"step plan:\n{json.dumps(step_plan, ensure_ascii=False, indent=2)}\n\n"
            f"tool result:\n{json.dumps(tool_result, ensure_ascii=False, indent=2)}\n\n"
            f"selected skill details for this step:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            f"history:\n{json.dumps(history, ensure_ascii=False, indent=2)}\n\n"
            f"budget:\n{json.dumps(budget, ensure_ascii=False, indent=2)}\n\n"
            "请输出 StepInterpretation JSON。"
        )

    def _review_step_user_prompt(
        self,
        roadmap: dict,
        step_plan: dict,
        tool_result: dict,
        interpretation: dict,
        visible_skills: list[dict],
    ) -> str:
        return (
            f"roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"step plan:\n{json.dumps(step_plan, ensure_ascii=False, indent=2)}\n\n"
            f"tool result:\n{json.dumps(tool_result, ensure_ascii=False, indent=2)}\n\n"
            f"interpretation:\n{json.dumps(interpretation, ensure_ascii=False, indent=2)}\n\n"
            f"selected skill details for this step:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 ReviewReport JSON。"
        )

    def _progress_user_prompt(
        self,
        goal_spec: dict,
        roadmap: dict,
        history: list[dict],
        latest_interpretation: dict,
        latest_review: dict,
        budget: dict,
        hard_step_cap: int,
        visible_skills: list[dict],
    ) -> str:
        return (
            f"hard_step_cap:\n{hard_step_cap}\n\n"
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"history:\n{json.dumps(history, ensure_ascii=False, indent=2)}\n\n"
            f"latest interpretation:\n{json.dumps(latest_interpretation, ensure_ascii=False, indent=2)}\n\n"
            f"latest review:\n{json.dumps(latest_review, ensure_ascii=False, indent=2)}\n\n"
            f"budget:\n{json.dumps(budget, ensure_ascii=False, indent=2)}\n\n"
            f"selected skill details for the latest step:\n{json.dumps(visible_skills, ensure_ascii=False, indent=2)}\n\n"
            "请输出 ProgressAssessment JSON。"
        )

    def _revise_roadmap_user_prompt(
        self,
        goal_spec: dict,
        roadmap: dict,
        history: list[dict],
        latest_interpretation: dict,
        latest_review: dict,
        progress: dict,
        hard_step_cap: int,
    ) -> str:
        return (
            f"hard_step_cap:\n{hard_step_cap}\n\n"
            f"goal spec:\n{json.dumps(goal_spec, ensure_ascii=False, indent=2)}\n\n"
            f"current roadmap:\n{json.dumps(roadmap, ensure_ascii=False, indent=2)}\n\n"
            f"history:\n{json.dumps(history, ensure_ascii=False, indent=2)}\n\n"
            f"latest interpretation:\n{json.dumps(latest_interpretation, ensure_ascii=False, indent=2)}\n\n"
            f"latest review:\n{json.dumps(latest_review, ensure_ascii=False, indent=2)}\n\n"
            f"progress assessment:\n{json.dumps(progress, ensure_ascii=False, indent=2)}\n\n"
            "请输出修订后的 Roadmap JSON。"
        )

    def _grounded_finalizer_user_prompt(
        self,
        step_goal: str,
        title: str,
        filename: str,
        source_results: list[dict],
    ) -> str:
        return (
            f"step goal:\n{step_goal}\n\n"
            f"title:\n{title}\n\n"
            f"filename:\n{filename}\n\n"
            f"source_results:\n{json.dumps(source_results, ensure_ascii=False, indent=2)}\n\n"
            "请输出 grounded finalizer JSON。"
        )

    def _json_repair_system_prompt(self) -> str:
        return (
            "你是 JSON repair assistant。\n"
            "你的任务不是改写语义，而是把上一轮模型输出修正为合法 JSON。\n"
            "要求：\n"
            "1. 保持原意不变；\n"
            "2. 只输出合法 JSON；\n"
            "3. 不要添加解释、markdown、代码围栏。\n"
        )

    def _json_repair_user_prompt(self, expected_schema: str, parse_error: str, original_output: str) -> str:
        return (
            f"expected schema:\n{expected_schema}\n\n"
            f"parse error:\n{parse_error}\n\n"
            f"original output:\n{original_output}\n\n"
            "请只返回修正后的合法 JSON。"
        )

    def _strip_code_fences(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            return "\n".join(lines).strip()
        return text
