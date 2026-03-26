from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kernel.controller import KernelController
from kernel.llm_client import QwenClient
from kernel.roles import KernelLLM


def configure_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--goal", required=True)
    parser.add_argument("--input-path")
    parser.add_argument("--context-path")
    parser.add_argument(
        "--hard-max-steps",
        type=int,
        default=6,
        help="初始计划步数预算。若任务未完成，runtime 可在同一 run 内自动续步，直到 absolute hard cap。",
    )
    parser.add_argument(
        "--absolute-hard-cap",
        type=int,
        default=0,
        help="绝对保护上限。默认会高于初始计划步数，用于避免任务在初始预算耗尽时被过早截断。",
    )
    return parser.parse_args()


def main() -> None:
    configure_stdio()
    args = parse_args()

    input_path = args.input_path or ""
    context_path = args.context_path or ""
    if input_path and not Path(input_path).exists():
        raise FileNotFoundError(f"input 文件不存在: {input_path}")
    if context_path and not Path(context_path).exists():
        raise FileNotFoundError(f"context 文件不存在: {context_path}")

    llm = KernelLLM(QwenClient())
    initial_budget = max(1, int(args.hard_max_steps))
    absolute_hard_cap = max(initial_budget, int(args.absolute_hard_cap or 0))
    if absolute_hard_cap == initial_budget:
        absolute_hard_cap = max(initial_budget + 4, 10)
    controller = KernelController(
        project_root="/home/yangqx/LLM/bioagent_kernel_v0.4",
        llm=llm,
        hard_step_cap=absolute_hard_cap,
        initial_step_budget=initial_budget,
    )
    state, run_root = controller.run(
        goal=args.goal,
        input_path=input_path,
        context_path=context_path,
    )
    print(f"run_id: {state.run_id}")
    print(f"run_root: {run_root}")
    print("summary:")
    print(state.final_summary)


if __name__ == "__main__":
    main()
