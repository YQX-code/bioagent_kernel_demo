# bioagent_kernel Project Overview

## 1. 项目定位

`bioagent_kernel` 的目标不是先做一个“会做某几个生信任务”的脚本集合，而是先做一个可复用的 **bio-agent runtime / harness**。

它的定位可以概括成一句话：

**先把 agent 的共性机制做稳，再在这个骨架上不断补充领域生物能力。**

这意味着当前项目的主线一直都不是“某一个分析结果”，而是：

1. agent loop 是否稳定
2. 工具是否能被模型正确调用
3. 计划、任务、审查、进度、上下文、技能是否能形成一条可复用链路
4. 最终能不能逐步承载更复杂的生物问题

---

## 2. 项目演化过程

### 2.1 `qianwen_research_v0.x`

最早的 `qianwen_research` 系列更像是：

- 让 LLM 直接做研究循环
- 大量依赖模型现场写代码
- 代码执行结果再反馈给模型

它的优点是：

- 能较快验证“模型能不能自己做一点研究”

它的缺点也很明显：

- 研究逻辑和 runtime 混在一起
- 上下文管理不稳
- 规划、执行、审查没有被系统化抽象出来

所以后面我们才把方向切到了 `bioagent_kernel`。

### 2.2 `bioagent_kernel_v0.1`

`v0.1` 的重点是把 kernel 骨架先搭起来：

- 最小 agent loop
- tool registry
- roadmap / budget
- scope / artifact 管理
- review / progress hooks

这一版开始把系统重心从“模型写研究代码”转到“runtime 先组织工作，模型通过工具工作”。

### 2.3 `bioagent_kernel_v0.2`

`v0.2` 的重点是把运行稳定性补起来：

- task board 初版
- budget/continue 语义修正
- grounded finalization 初版
- path 类型判断
- 本地 evidence-seeking 初版

这一版解决了很多早期最容易出问题的地方，例如：

- budget 不该一到就硬停
- 最终总结不能随便胡编
- 读文件前要先判断 path 是 file 还是 directory

### 2.4 `bioagent_kernel_v0.3`

`v0.3` 的重点是三件事：

1. `Question Proposer`
2. `Skill Framework` 初版
3. `Context Compact 2.0` 初版

这一版的作用是把系统从：

- 直接把开放目标收缩成一个保守任务

推进到：

- 先提出候选问题
- 再选当前先做哪个
- 再让 skill 进入主流程

### 2.5 `bioagent_kernel_v0.4`

`v0.4` 的重点不是“再加 skill”，而是：

**让不同角色看到不同粒度的 skill 信息。**

也就是：

- Question / Goal / Roadmap 看全局粗粒度 skills
- Step planner 看当前 task 的 candidate skills
- Interpreter / Reviewer / Progress 看当前 step 实际选中的 skill 详情

这一版的关键思想是：

**skill 先影响各角色的认知和局部决策，而不是一上来就强硬接管执行链。**

---

## 3. 当前项目的核心逻辑

现在的 `bioagent_kernel_v0.4` 可以理解成一个分层系统。

### 3.1 Tool 层

Tool 是最原子的执行能力。当前内置工具主要有：

- `probe_h5ad`
- `read_text_file`
- `stat_path`
- `list_directory`
- `write_note_artifact`
- `run_python_snippet`

Tool 的职责很简单：

- 输入输出明确
- 不负责策略
- 不负责长期状态

### 3.2 Skill 层

Skill 不是单个工具，而是 **面向任务类型的 workflow 模板**。

当前内置了两个示范 skill：

- `h5ad_probe_skill`
- `scrna_qc_skill`

每个 skill 由两部分组成：

- `skill.json`
- `SKILL.md`

Skill 当前的作用是：

- 为不同角色提供领域任务模板
- 帮助任务和步骤缩小认知范围
- 给 planner / reviewer / progress 提供结构化参考

当前它还不是完整的强执行引擎，这一点是有意为之。

### 3.3 Task 层

Task 是当前阶段真正承载“要做什么”的单元。

现在 task board 会持久化：

- task id
- 标题
- 状态
- note
- 当前 task 的 `candidate_skill_ids`

这里的设计原则是：

- task 表示“做什么”
- skill 表示“这个任务可能适合哪些成熟 workflow”

所以 task 不应该被唯一 skill 锁死。

### 3.4 Step 层

Step 是当前 run 的实际执行步。

Step 会产生：

- `step_goal`
- `tool_calls`
- `selected_skill_ids`
- 执行结果
- interpretation
- review
- progress

这里的设计原则是：

- task 约束范围
- step 才做真正选择

### 3.5 Scope / Artifact 层

系统通过 scope 管理不同来源的对象：

- `original`
- `reference`
- `working`
- `derived`

通过 artifact 目录沉淀每一步的产物：

- 代码
- stdout / stderr
- JSON
- Markdown
- 图片

这层是当前系统比较稳的一块。

### 3.6 Context / Memory 层

当前已有：

- `message_history`
- transcript 持久化
- compact summary
- transcript snippet retrieval 初版

它的目标是：

- 短 run 不乱压缩
- 长 run 先完整存盘
- 再压缩活跃上下文
- 必要时再按 query 从 transcript 回查旧片段

---

## 4. 当前真实执行顺序

从代码结构和近期 run 看，当前标准执行顺序大致是下面这样。

### 4.1 初始化阶段

入口在 [app.py](/home/yangqx/LLM/bioagent_kernel_v0.4/app.py)，核心 loop 在 [controller.py](/home/yangqx/LLM/bioagent_kernel_v0.4/kernel/controller.py)。

Controller 会先做：

1. 初始化 run 目录
2. 注册输入文件与 context 文件到 scope
3. 加载 tools
4. 加载 skills

### 4.2 前置认知阶段

接着调用 roles：

1. `summarize_context`
2. `propose_questions`
3. `refine_goal`
4. `plan_roadmap`
5. `review_roadmap`

这一阶段的作用是：

- 先理解输入和背景
- 先提出候选问题
- 再选当前最可执行的问题
- 再落成当前 run 的目标与路线图

### 4.3 任务化阶段

roadmap 之后，controller 会：

1. 构建 task board
2. 为 task 匹配 `candidate_skill_ids`
3. 选当前 active task

这时 skill 主要是作为 task-local 的启发约束出现。

### 4.4 单步循环阶段

然后进入 step loop：

1. `plan_step`
2. 执行 tool calls
3. `interpret_step`
4. `review_step`
5. `assess_progress`
6. 更新 task board / budget / final decision

如果需要，还会：

- revise roadmap
- expand task board
- extend budget
- retry failed step

### 4.5 输出阶段

每轮 run 会沉淀：

- `reports/*.json`
- `reports/run_summary.md`
- `reports/task_board.json`
- `reports/available_skills.json`
- `state/kernel_state.json`
- `artifacts/step_x/*`
- `logs/progress.log`
- `logs/llm_trace.json`

这使得一次 run 的整个轨迹基本都能被回放。

---

## 5. 已经完成了什么

截至 `v0.4`，下面这些已经基本完成或已有初版可用实现。

### 5.1 Core loop

- 最小 agent loop
- tool execution
- interpretation / review / progress

### 5.2 Tool registry

- tool 注册
- tool 调用
- tool 异常兜底

### 5.3 Task board

- task 持久化
- task 状态推进
- task history
- task 可动态扩展

### 5.4 Scope / artifact 管理

- original / reference / working / derived
- artifact 目录稳定落盘

### 5.5 Budget / continue 语义

- 初始预算和绝对 hard cap 已拆开
- 同一 run 内可自动续步
- budget 不再一撞线就硬停

### 5.6 Grounded finalization 初版

- 最终输出开始基于上游 artifact 生成
- 比早期版本明显更稳

### 5.7 Question Proposer 初版

- 先提出多个候选问题
- 再推荐当前先做哪个

### 5.8 Skill Framework 初版

- skill registry
- skill specs
- 内置示范 skill
- planner 能看到 skill

### 5.9 Role-aware skill visibility

- 不同角色看不同粒度 skill
- task 上是 `candidate_skill_ids`
- step 上是 `selected_skill_ids`

### 5.10 Context Compact 2.0 初版

- 完整 transcript 存盘
- compact summary
- retrieval 初版

---

## 6. 还没有完成什么

下面这些是当前明确还没有完成，或者只有雏形但还没真正打实的部分。

### 6.1 完整的 skill-driven execution

现在 skill 已经：

- 影响规划
- 影响局部 step 选择
- 影响解释与审查

但它还没有完整做到：

- skill 自动展开子 workflow
- skill post-check 成为 controller 的硬执行契约
- skill fallback 成为结构化执行规则

### 6.2 literature / background loading

这是当前最缺的一层之一。

现在背景主要还是：

- 用户提供的 context file
- 少量本地文本读取

还没有真正的：

- 文献搜索
- 文献摘要
- 方法背景加载
- 本地知识库/项目知识检索

### 6.3 更成熟的 evidence-seeking

现在已经有：

- `stat_path`
- `list_directory`

但还没有完整做到：

- 本地全文搜索
- metadata / manifest 检索
- 找不到证据时系统性换策略
- 外部搜索能力

### 6.4 长 run 下的 Context Compact 2.0 实战验证

代码有了，但还缺一次真正长轨迹 run 去验证：

- 自动 compact
- transcript 存盘
- 再检索回查

### 6.5 retry 真实案例验证

retry 逻辑已经做了，但近期 run 没有充分打到复杂失败重试路径。

### 6.6 background jobs

当前仍然是同步阻塞执行，没有后台运行能力。

### 6.7 subagents

当前还没有多代理拆分、协作、隔离执行层。

---

## 7. 当前为什么很多 run 看起来还比较“简单”

这个问题不是单一原因，而是多个客观约束叠加。

### 7.1 任务本身太简单

当前大量测试任务还是：

- probe
- summary
- 简单 QC

这种任务天然很难充分暴露更复杂的 kernel 设计价值。

### 7.2 背景太空

很多 `context-path` 的内容基本只有：

- 没有额外背景
- 没有论文摘要
- 没有更具体的科学问题

这会直接导致：

- Question Proposer 提不出很强的研究问题
- Goal Refiner 更容易保守
- Skill 选择也会偏通用

### 7.3 skill 太少

现在只有两个示范 skill，远不足以支持真正复杂的多-skill 任务。

### 7.4 模型能力有限

当前模型在这些方面仍然会受到限制：

- 能力边界判断
- 开放探索
- 多阶段规划
- 稳定 grounded 输出

所以很多现象更像当前阶段约束，而不一定是 kernel 主逻辑出了错。

---

## 8. 和 `learn-claude-code` 的对照

`learn-claude-code` 是我们构建这个 kernel 时最重要的参考之一。  
它提供的启发主要不是“某个具体 prompt”，而是 **agent harness 的分层路线**。

大致对照如下：

### 已经基本对上的

- 最小 agent loop
- tool registry
- structured planning / task board
- skill 机制初版
- context compact 初版

### 部分对上的

- context compact 的完整实战验证
- subtask / clean-context 细分
- skills 的真正执行化

### 还没对上的

- subagents
- background jobs
- 更成熟的上下文回查与长期记忆

所以可以说：

**我们已经把 tutorial 里的前半段骨架做出来了，后半段“更强、更完整的 agent 能力”还没有完全补齐。**

---

## 9. 和 SpatialAgent 的对照

SpatialAgent 更像一个 **面向空间生物学的领域成品 agent**，而不是通用 kernel。

从公开 README 看，它的特点包括：

- 面向 spatial biology
- 有较大的 tool 面
- 有明确的 plan / tool / resource 组织
- 有较成熟的 skill / workflow 模板

它对我们的启发主要有三点。

### 9.1 skill 应该面向任务类型

skill 不该是一个小动作，而应该是一类问题的 workflow 模板。

### 9.2 skill 应该有适用边界

skill 不只是“怎么做”，还要说明：

- 什么时候适用
- 什么时候不适用
- 不适用时应该切到什么别的技能

### 9.3 skill 应该绑定 outputs / considerations / workflow

skill 最有价值的地方之一不是“名字”，而是：

- workflow skeleton
- key considerations
- expected outputs
- post-check

### 当前和 SpatialAgent 的差距

我们现在和它的差距主要在：

- 领域工具数量
- 领域资源/数据库
- skill taxonomy 丰富度
- 真正成熟的领域 workflow 覆盖度

但我们的路线也有自己的特点：

- 我们先做通用 kernel
- 我们希望保持比 SpatialAgent 更宽松的探索空间
- 我们不会一开始把 task 硬锁成唯一 skill

所以我们的目标不是“照抄 SpatialAgent”，而是：

**借鉴它成熟的 skill 组织方式，但保持更适合探索型任务的宽松性。**

---

## 10. 当前最合理的下一阶段方向

现在其实已经到了一个比较清楚的阶段边界。

当前不再最值得继续死抠的，是：

- 单纯 probe / summary 级别的小逻辑
- skill 语义上的过度微调

更值得做的是：

### 10.1 开始补领域生物内容

这是现在最重要的一条。

原因很简单：

- 现在 kernel 主通路已经基本通了
- 很多设计在简单问题上很难被充分体现
- 只有进入更真实的领域问题，才会暴露出下一批真正重要的缺口

### 10.2 优先补背景输入和文献能力

建议优先做：

- literature / background loading
- 本地背景知识读取
- 后续再加更强的文献搜索/摘要

这会直接提升：

- Question Proposer
- Goal Refiner
- Skill 选择
- 更像研究问题的路线图

### 10.3 逐步扩 skill

不是一下子补很多，而是：

- 先把少量高频 skill 补实
- 然后再逐步扩展

例如：

- `h5ad_probe_skill`
- `scrna_qc_skill`
- `literature_context_skill`
- 后续更细的 annotation / clustering / interpretation skills

---

## 11. 一句话总总结

`bioagent_kernel` 到目前为止，已经从一个“让模型临场写代码做研究”的原型，演化成了一个：

**具备 task、skill、scope、artifact、review、progress、compact memory 等核心机制的通用 bio-agent runtime 骨架。**

它现在还不是完整的成熟领域 agent，但已经有足够稳定的主通路，足以支撑我们把重点逐步转向：

**更真实的生物问题、更丰富的背景输入、更成熟的技能体系。**

这也是当前阶段最值得做的事。

---

## 补充阅读

- 系统总图与详细流程：[system_flow_map.md](/home/yangqx/LLM/bioagent_kernel_v0.4/docs/system_flow_map.md)
