# bioagent_kernel Full System Flow Map

这份文档的目标不是只解释“代码结构”，而是把当前 `bioagent_kernel` 的：

- 总体架构
- 端到端执行顺序
- 各角色和各层的职责
- 上下文传递与压缩
- task / skill / tool 的关系
- 关键设计 trick
- 当前没做完的部分
- 下一阶段要接入的背景/文献层

全部放到一张总图里，方便我们自己复盘，也方便后面对别人完整复述。

---

## 1. 一张总图

```mermaid
flowchart TD
    subgraph L1["第1层：输入层 / User & Input Layer"]
        A[用户目标 + 输入路径 + 背景路径<br/>User Goal + Input Path + Context Path]
    end

    subgraph L2["第2层：Runtime / Harness 层"]
        B[初始化 Run<br/>Run Initialization]
        B2[注册 Scope 项<br/>Register Scope Items]
        B3[运行总结 + 报告 + 状态<br/>Run Summary + Reports + State]
    end

    subgraph L3["第3层：Tool 层"]
        T0[加载 Tools<br/>Load Tools]
        T1[工具执行<br/>Tool Execution]
        T2[工具结果<br/>Tool Result]
    end

    subgraph L4["第4层：Skill 层"]
        S0[加载 Skills<br/>Load Skills]
        S1[全局 Skill 视图<br/>Global Skill View]
        S2[任务候选 Skills<br/>Task Candidate Skills]
        S3[步骤已选 Skills<br/>Step Selected Skills]
    end

    subgraph L5["第5层：Task 层"]
        K1[构建任务板<br/>Task Board Builder]
        K2[任务板 + 候选 Skills<br/>Task Board + Candidate Skills]
        K3[当前激活任务<br/>Active Task]
    end

    subgraph L6["第6层：Step 层"]
        P1[上下文总结<br/>Context Summarizer]
        P2[问题提出器<br/>Question Proposer]
        P3[候选问题与推荐问题<br/>Question Proposal]
        P4[目标细化<br/>Goal Refiner]
        P5[目标规格 Goal Spec]
        P6[路线图规划<br/>Roadmap Planner]
        P7[路线图 Roadmap]
        P8[路线图审查<br/>Roadmap Reviewer]
        P9[步骤规划<br/>Step Planner]
        P10[步骤计划 + 已选 Skills<br/>Step Plan + Selected Skills]
        P11[步骤解释<br/>Step Interpreter]
        P12[步骤审查<br/>Step Reviewer]
        P13[进度评估<br/>Progress Assessor]
        P14{继续 / 暂停 / 修订 / 扩步<br/>Continue / Pause / Revise / Extend}
    end

    subgraph L7["第7层：Scope / Artifact 层"]
        A1[artifacts/step_x/*]
        A2[scope items<br/>original / reference / working / derived]
    end

    subgraph L8["第8层：Context / Memory 层"]
        H1[message_history]
        H2[transcripts/*.jsonl]
        H3[compact 摘要<br/>compact summaries]
        H4[回查到的 transcript 片段<br/>retrieved transcript snippets]
    end

    subgraph OX["输出产物 / Outputs"]
        O1[reports/*.json]
        O2[reports/run_summary.md]
        O3[state/kernel_state.json]
        O5[logs/llm_trace.json]
        O6[logs/progress.log]
    end

    A --> B
    B --> B2
    B --> T0
    B --> S0
    B2 --> A2

    B2 --> P1
    S0 --> S1
    P1 --> P2
    S1 --> P2
    P2 --> P3
    P3 --> P4
    S1 --> P4
    P4 --> P5
    P5 --> P6
    S1 --> P6
    P6 --> P7
    P7 --> P8
    P8 --> K1
    S0 --> K1
    K1 --> K2
    K2 --> K3
    K2 --> S2
    K3 --> P9
    T0 --> P9
    S2 --> P9
    P9 --> P10
    P10 --> S3
    P10 --> T1
    T1 --> T2
    T2 --> P11
    T2 --> P12
    S3 --> P11
    S3 --> P12
    P11 --> P13
    P12 --> P13
    S3 --> P13
    P13 --> P14
    P14 -->|继续 Continue| K3
    P14 -->|修订 Revise| P6
    P14 -->|暂停或完成 Pause / Complete| B3

    T1 --> A1
    B3 --> O1
    B3 --> O2
    B3 --> O3
    B3 --> O5
    B3 --> O6

    H1 --> P1
    H1 --> P2
    H1 --> P4
    H1 --> P6
    H1 --> P9
    H1 --> P11
    H1 --> P12
    H1 --> P13
    H2 --> H4
    H3 --> H1
    H4 --> H1
```



---

## 2. 当前系统最核心的 8 层

### 2.1 User / Input Layer

输入有三类：

- `goal`
- `input_path`
- `context_path`

其中：

- `goal` 是用户主目标
- `input_path` 是主数据
- `context_path` 是参考背景入口，不一定有内容，也不一定足够强

### 2.2 Runtime / Harness Layer

这是当前系统最核心的部分。

由这些模块组成：

- `app.py`
- `kernel/controller.py`
- `kernel/run_manager.py`
- `kernel/state.py`

它们负责：

- 创建 run
- 调 LLM
- 调工具
- 管 task / budget / progress
- 写日志和 artifact

### 2.3 Tool Layer

当前工具层负责原子能力：

- `stat_path`
- `list_directory`
- `read_text_file`
- `probe_h5ad`
- `write_note_artifact`
- `run_python_snippet`

特点：

- 输入输出明确
- 不负责长期策略
- 不负责研究判断

### 2.4 Skill Layer

当前 skill 是 workflow 模板层，不是单个动作。

内置示范：

- `h5ad_probe_skill`
- `scrna_qc_skill`

Skill 当前主要负责：

- 提供任务模板
- 提供适用场景
- 提供 expected outputs / post_check / fallbacks 等提示
- 影响各角色对当前任务的理解

### 2.5 Task Layer

Task 是当前 run 的工作单元。

task board 当前持久化：

- `task_id`
- `title`
- `status`
- `notes`
- `candidate_skill_ids`

当前的关键设计是：

- task 不绑定唯一 skill
- task 只关联“候选相关 skills”
- 当前 active task 决定当前 step 的工作范围

### 2.6 Step Layer

step 是实际执行步。

step plan 里当前会有：

- `step_goal`
- `tool_calls`
- `selected_skill_ids`
- `expected_outputs`
- `uses_scope_item_ids`

关键设计：

- task 给范围
- step 做真正选择
- step 可以多工具组合
- step 可以不选 skill，只靠 tools

### 2.7 Scope / Artifact Layer

scope 类型：

- `original`
- `reference`
- `working`
  - `derived`

artifact 用来沉淀：

- 代码
- 输出文件
- 报告
- JSON
- 图
- stdout/stderr

关键设计：

- 原始输入不应和派生产物混淆
- 每一步都要能回看产物

### 2.8 Context / Memory Layer

这一层当前已有初版：

- `message_history`
- `transcript_paths`
- `context_compactions`
- retrieved transcript snippets

关键设计：

- 短 run 不乱压缩
- 长 run 先完整存盘
- 再做结构化 compact
- 需要时回查 transcript

---

## 3. 当前端到端执行顺序

下面按真实运行顺序展开。

### 阶段 0：Run 初始化

入口：

- [app.py](/home/yangqx/LLM/bioagent_kernel_v0.4/app.py)

核心：

- [controller.py](/home/yangqx/LLM/bioagent_kernel_v0.4/kernel/controller.py)

执行内容：

1. 创建新的 run 目录
2. 记录 `run_manifest.json`
3. 读取 `context_path` 文本
4. 初始化 `KernelState`
5. 将输入文件和 context 文件注册到 scope

输出：

- `inputs/run_manifest.json`
- `inputs/context.txt`
- `state/kernel_state.json`

---

### 阶段 1：加载能力面

执行内容：

1. 加载工具注册表
2. 加载 skills 目录
3. 生成 `available_skills`

这里会读：

- `skills/*/skill.json`
- `skills/*/SKILL.md`

输出：

- `reports/available_skills.json`
- `state.available_skills`

关键 trick：

- tool 是原子能力
- skill 是 workflow 模板
- 此时还没有执行，只是在建立“当前系统会什么”

---

### 阶段 2：前置理解阶段

这是当前 run 最重要的“先理解，再动手”阶段。

#### 2.1 Context Summarizer

输入：

- `context_text`
- `scope_summary`
- `history_messages`

输出：

- `context_summary`

作用：

- 把 context 文件压成简明背景
- 注意 path kind（file/dir/missing）等事实不要误判

#### 2.2 Question Proposer

输入：

- 用户 goal
- context summary
- scope summary
- tool list
- 全局 skills 粗摘要

输出：

- 多个候选问题
- 推荐问题
- 推荐理由

作用：

- 不让开放目标一上来就缩成最保守的检查任务

#### 2.3 Goal Refiner

输入：

- 用户 goal
- context summary
- question proposal
- 全局 skills 粗摘要

输出：

- `goal_spec`

作用：

- 形成本轮 run 真正要达成的目标

#### 2.4 Roadmap Planner

输入：

- goal spec
- context summary
- scope summary
- tools
- 全局 skills 粗摘要
- hard cap

输出：

- `roadmap`

作用：

- 形成初始路线图

#### 2.5 Roadmap Reviewer

输入：

- goal spec
- roadmap
- scope summary

输出：

- review verdict

作用：

- 防止 roadmap 太空泛、太发散、太不 grounded

---

### 阶段 3：Task Board 构建

当前由 roadmap 长出 task board。

执行内容：

1. 从 roadmap 生成 task board
2. 对每个 task 做 skill 匹配
3. 写入 `candidate_skill_ids`
4. 选 active task

关键设计：

- task 只存候选 skill，不存唯一 skill
- 这一步的目标是“缩小污染范围”，不是“提前锁死”

输出：

- `reports/task_board.json`
- `state.task_board`

---

### 阶段 4：Step Loop

这是主循环。

每一轮逻辑都是：

1. 找 active task
2. plan step
3. execute tools
4. interpret
5. review
6. assess progress
7. 决定继续 / revise / pause / complete

下面拆细。

#### 4.1 Step Planner

输入：

- goal spec
- roadmap
- task board
- current task
- scope summary
- tools
- **当前 task 的 candidate skills**
- compact history
- budget
- history_messages

输出：

- `step_plan`

关键设计：

- Question / Goal / Roadmap 看全局 skills
- Step planner 只看 task-local skills

这是 `v0.4` 最关键的设计之一。

#### 4.2 Tool Execution

根据 `step_plan.tool_calls` 顺序执行。

支持：

- 单工具
- 多工具组合

如果当前 step 同时读 artifact 再写总结：

- controller 会尝试触发 grounded finalizer

#### 4.3 Step Interpreter

输入：

- step plan
- tool result
- **当前 step 选中的 skill 详情**

作用：

- 把执行结果变成下一轮可理解的中间结论

#### 4.4 Step Reviewer

输入：

- roadmap
- step plan
- tool result
- interpretation
- **selected skill details**

作用：

- 检查当前步骤是否合理

#### 4.5 Progress Assessor

输入：

- goal spec
- roadmap
- compact history
- latest interpretation
- latest review
- budget
- hard cap
- **selected skill details**

输出：

- `progress`

作用：

- 判断现在是继续、暂停、扩步长、还是结束

---

### 阶段 5：Roadmap / Task 动态调整

如果 interpretation / review / progress 表示需要调整：

- 可以 revise roadmap
- 可以扩展 task board
- 可以自动续 budget

关键 trick：

- 初始 budget 已和 absolute hard cap 分离
- 所以不会一到初始步数就机械停掉

---

### 阶段 6：Finalization / Reports

结束时会统一写：

- `reports/*.json`
- `reports/run_summary.md`
- `state/kernel_state.json`
- `logs/llm_trace.json`
- `logs/progress.log`

这使得每一次 run 都可回放。

---

## 4. 角色与 skill 的可见范围

这是 `v0.4` 的核心设计。

```mermaid
flowchart LR
    A[All Skills] --> B[Question Proposer]
    A --> C[Goal Refiner]
    A --> D[Roadmap Planner]
    D --> E[Task Board]
    E --> F[Current Task Candidate Skills]
    F --> G[Step Planner]
    G --> H[Selected Skills]
    H --> I[Interpreter]
    H --> J[Reviewer]
    H --> K[Progress]
```



### 当前分层

#### 全局粗粒度 skills

给：

- Question Proposer
- Goal Refiner
- Roadmap Planner

它们看的内容主要是：

- `skill_id`
- `title`
- `description`
- `applicability`
- `not_for`

#### task-local candidate skills

给：

- Step Planner

它看的内容会更多一些：

- workflow overview
- required tools
- expected outputs
- post_check
- fallbacks

#### selected skill details

给：

- Interpreter
- Reviewer
- Progress Assessor

目的：

- 让当前 step 的解释、审查、进度判断更贴近这一步实际在做的 workflow

---

## 5. 当前上下文传递逻辑

这是整个系统的根之一。

### 5.1 每次和 LLM 沟通的基本形态

现在仍然是：

- 一次次独立 `chat.completions`
- 每次重新拼 `messages`

并不是原生长会话。

### 5.2 当前的 `messages` 由什么组成

每次调用前，controller 会构造：

1. `system prompt`
2. `history_messages`
3. `user prompt`

其中 `history_messages` 来自：

- `message_history`
- compact summaries
- retrieved transcript snippets（如果有）

### 5.3 message_history 里有什么

现在会记录：

- 每次 role 调用的 system prompt
- user prompt
- assistant raw reply
- tool result 消息

### 5.4 transcript 如何存盘

如果历史太长：

1. 先把完整 history 写到 `transcripts/*.jsonl`
2. 再请求模型做 compact summary
3. 把 compact summary 放回 active history

### 5.5 compact summary 里有什么

当前结构大致包含：

- `summary`
- `verified_facts`
- `open_threads`
- `artifact_refs`
- `next_focus`

### 5.6 transcript 回查怎么做

当前回查是第一版，逻辑是：

1. 由当前 query 提取关键词
2. 在 transcript 文件中做关键词匹配
3. 找到命中 snippets
4. 把 snippets 再塞回本轮 history

关键判断：

- 方向是对的
- 但还只是很轻量的 retrieval

---

## 6. 当前几个关键设计 trick

这里把我们目前最重要的“不是表面功能，而是设计 trick”的东西收起来。

### 6.1 初始预算和 absolute cap 分离

现在：

- `initial_step_budget`
- `planned_step_budget`
- `absolute_hard_cap`

是分开的。

作用：

- 任务没做完时，LLM 可以建议继续
- runtime 可以续步
- 不会因为最初设了 `4` 步就机械停掉

### 6.2 retry 不吞 logical step

设计目标：

- 同一步失败重试，不该吃掉一个新的主 step

这层代码已接入，但复杂失败案例还需要继续验证。

### 6.3 grounded finalizer

当某一步前面读了 artifact，后面又要写 note 时：

- controller 会尝试走 grounded finalizer
- 防止模型直接胡写最终总结

### 6.4 path kind 显式化

scope metadata 会记录：

- file
- directory
- missing

作用：

- 减少“把文件当目录”“猜 marker_genes.csv”这类错误

### 6.5 task 上是 candidate skills，不是唯一 skill

这是为了：

- 不把探索性任务锁死
- 允许一个 task 对应多个相关 skill
- 允许 step 组合多个 skill 或不用 skill

### 6.6 role-aware skill visibility

skill 不再全量平铺给所有角色，而是按角色分层可见。

作用：

- 减少无关 skill 干扰
- 让不同角色在自己职责范围内“看见足够的 skill”

### 6.7 artifact-first run logging

每一步的：

- plan
- tool outputs
- notes
- summaries
- review/progress

都会落盘。

这让系统非常适合后续调试和对外复述。

---

## 7. 当前和参考项目的结构差异

### 7.1 和 `learn-claude-code`

我们当前已经比较接近它的前半段：

- loop
- tools
- planning
- task board
- context compact 初版
- skill 初版

但后半段还没完全到位：

- subagents
- background jobs
- 更成熟的 compact/retrieval

### 7.2 和 SpatialAgent

SpatialAgent 更像：

- 领域工具栈厚
- skill taxonomy 完整
- resource/data 层厚

它的强项是：

- 垂直领域成熟 workflow

### 7.3 和 ARIS

ARIS 更像：

- 开放式研究工作台
- 工作流文件和 checkpoint 很强
- 文献/知识背景引入很强
- 跨模型 reviewer 很强

它的强项是：

- 问题探索
- 文献接入
- 多轮研究推进

---

## 8. 当前已经完成的部分

### 已完成或初版完成

- core loop
- tool registry
- task board
- scope / artifact
- budget / continue 语义
- question proposer
- skill framework 初版
- role-aware skill visibility
- grounded finalization 初版
- context compact 2.0 初版

---

## 9. 当前没有完成的部分

### 9.1 literature / background layer

这是现在最缺的。

### 9.2 更成熟的 evidence-seeking

包括：

- 本地文本检索
- metadata / manifest 搜索
- 在线搜索链路

### 9.3 更完整的 skill-driven execution

现在是 skill-aware / role-aware，还不是完整 skill-enforced workflow。

### 9.4 长 run compact 实战验证

还没被真正长任务充分打到。

### 9.5 background jobs

还没有。

### 9.6 subagents

还没有。

---

## 10. 下一阶段准备接入的层：Background / Literature

这是下面最值得做的部分。

```mermaid
flowchart TD
    A[User Goal + Input Data] --> B[Background Loader]
    B --> C[Local Context Files]
    B --> D[Local PDF / Notes]
    B --> E[Online Search]
    E --> F[Paper Search Results]
    F --> G[Paper Reading / Extraction]
    G --> H[Background Context Artifacts]
    H --> I[Question Proposer]
    H --> J[Goal Refiner]
    H --> K[Skill Selection]
    H --> L[Roadmap Planner]
```



### 这层准备解决什么问题

当前限制我们的，不是 loop 不通，而是：

- 背景太空
- 任务太简单
- 模型只能在弱背景下保守行事

所以这层的目标是：

1. 让系统获得更多背景知识
2. 让问题提出更有研究味
3. 让后续任务更不像“只会 probe / summary”

### 这层的最小落地建议

#### 第一阶段：本地背景加载

- 多个 context 文件
- 本地 markdown / text 背景
- 本地 PDF 抽取结果

#### 第二阶段：在线文献搜索

- search API
- 打开结果
- 抽取摘要/正文
- 写成本地 artifact

#### 第三阶段：背景工作文件

比如：

- `BACKGROUND_CONTEXT.md`
- `PAPER_NOTES.md`
- `QUESTION_BOARD.md`
- `FINDINGS.md`

让它们成为长期上下文，不只是临时 prompt 材料

---

## 11. 我们现在应该怎么理解整个项目

一句话版本：

`**bioagent_kernel` 现在已经不是一个简单 demo，而是一个具备 task、skill、scope、artifact、review、progress、memory 等核心机制的 bio-agent runtime 骨架。**

再具体一点：

- 它已经足够稳定，可以支撑更复杂的生物问题
- 现在很多设计在简单任务上还没有被充分体现
- 下一阶段真正值得做的，不是继续微调简单 probe 流程
- 而是开始补：
  - 背景知识层
  - 文献获取层
  - 更真实的生物问题
  - 更丰富的 skill 与资源层

这也是当前最合适的发力点。