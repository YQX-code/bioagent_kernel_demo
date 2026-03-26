# bioagent_kernel_v0.4

这是一个从 `qianwen_research` 系列中抽出来的通用 agent runtime / harness 骨架。

这一版的目标不是直接解决生信问题，而是先把后续所有领域 agent 都会依赖的共性机制稳定下来：

1. 最小 agent loop
2. tool registry
3. roadmap / budget
4. task board / todo 持久化
5. scope 管理
6. artifact 管理
7. review / replan hooks
8. initial skill framework
9. role-aware skill visibility

## 当前模块

`kernel/schemas.py`
- 通用数据模型：goal、roadmap、task board、budget、scope item、step plan、tool result、review、progress

`kernel/state.py`
- 持久化 kernel 状态，包括 roadmap history 和 task board history

`kernel/scope.py`
- 管理 `original / working / derived / reference` 四类 scope item

`kernel/artifacts.py`
- 每一步生成代码、artifact、计划文件的目录组织

`kernel/tool_registry.py`
- 工具注册与执行

`kernel/tools/`
- 当前只带一个很小的 demo tool set
- `probe_h5ad`
- `read_text_file`
- `stat_path`
- `list_directory`
- `write_note_artifact`
- `run_python_snippet`

`kernel/roles.py`
- 通用 LLM 角色
- context summarizer
- goal refiner
- roadmap planner
- roadmap reviewer
- step planner
- step interpreter
- step reviewer
- progress assessor
- roadmap reviser

`kernel/controller.py`
- 通用 loop
- 先 goal/roadmap/task board，再 step planning，再 tool execution，再 interpretation/review/progress

`kernel/skill_registry.py`
- 从 `skills/` 目录加载 skill 定义
- 当前先把 skill 作为 planner 可见的任务模板，而不是自动执行器

`kernel/controller.py` + `kernel/roles.py`
- 已接入 role-aware skill visibility
- Question / Goal / Roadmap 角色看全局粗粒度 skills
- Step planner 看当前 task 的候选 skills
- Interpreter / Reviewer / Progress 看当前 step 实际选中的 skill 详情

`skills/`
- skill 定义目录
- 当前内置：
  - `h5ad_probe_skill`
  - `scrna_qc_skill`
- 每个 skill 由：
  - `skill.json`
  - `SKILL.md`
 组成

## 当前边界

- 这是 kernel 骨架，不是完整生信 agent
- 当前没有多代理
- 当前没有后台任务
- 当前没有 worktree / 多工作目录协作
- 当前已有初版 skill loader 和 role-aware visibility，但 skill 还主要作为 planning/interpretation 提示，不是完整执行引擎

## 启动

```bash
cd /home/yangqx/LLM/bioagent_kernel_v0.4
python app.py \
  --goal "请基于给定输入，先规划一条合理执行路线，再按步推进并持续审查结果" \
  --input-path /path/to/input.txt \
  --context-path /path/to/context.txt \
  --hard-max-steps 6
```

`--input-path` 和 `--context-path` 都是可选的。

说明：
- `--hard-max-steps` 现在表示**初始计划步数预算**
- runtime 会在同一 run 内根据 progress 自动续步
- 真正的绝对保护上限可用 `--absolute-hard-cap` 指定；如果不指定，默认会高于初始预算

## 这版最适合验证什么

1. roadmap 和 task board 是否先于执行出现
2. 当前 step 是否围绕 active task 推进
3. tool result 是否会被稳妥地沉淀为 artifact
4. review / progress 是否真的在驱动后续行为
5. 作用域是否清楚，没有把 original input 和 derived artifact 混在一起
6. 在引用具体文件名前，是否会先检查 path 是 file 还是 directory，并先搜索本地证据
7. planner 是否会参考 `available_skills` 选择更合适的 workflow 模板
8. 不同角色是否看见不同粒度的 skill 信息，而不是统一暴露全量 skill

## 运行后新增可观察文件

- `reports/task_board.json`
- `reports/available_skills.json`
- `state/kernel_state.json` 中的 `task_board` 与 `task_board_history`
- `reports/run_summary.md` 中的 `Task Board` 小节

## 当前推荐的最小测试

如果你给 `--input-path` 一个 `.h5ad` 文件，最适合先观察模型会不会优先使用 `probe_h5ad`：

- 生成 `h5ad_probe.json`
- 生成 `h5ad_probe_summary.md`
- 把这些 artifact 作为 `derived` scope item 纳入后续步骤
