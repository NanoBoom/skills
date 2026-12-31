# NanoBoom Skills 仓库

统一维护的跨 Agent 插件与 Skills 仓库，全面适配 **Claude Code**、**Codex**、**Pi** 与 **Antigravity (AGY)**。

[English README](./README.md) · [多 Harness 适配说明](./docs/harnesses.md) · [日常实操指南](./docs/practical-guide.md) · [自然语言分场景实战指南](./docs/scenario-guidelines.md)

## 架构设计

所有插件均以 **Claude Code 插件格式**作为唯一事实源存放于 `plugins/<name>/` 下；`tools/adapters/` 中的适配器将其转换为 **Codex**、**Pi** 与 **AGY** 原生格式输出到 `build/<harness>/`（不入库），通过 `make install-<harness>` 一键安装到用户目录或目标项目。

## 已收录插件

### `plugins/dev` — V4 全生命周期动态风险下限 + 3 权限正交角色研发工作流

融合 `pstack` 与 `mattpocock/skills` 的 14 个生命周期 Skill，保留 V3 风险触发盲审、快照隔离与确定性机械门禁（Gate G），形成「澄清 → 规格/工单 → 垂直切片接缝 TDD + 真机实证 → 交接/降噪 → 架构治理与复盘自进化」完整闭环（共 **16 个自包含 Skill + 3 个权限正交洁净上下文 Agent**）。多智能体 L2（Tab）/ L3（Worktree）运行态与互通能力已解耦为独立伴生插件 `plugins/rodeo-mesh`（无 `rodeo` 时自动回退原生 subagent / `git worktree`）。

#### 16 个 Skills 分阶段一览

- **核心总控与实证引擎**
  - `dev-orchestrator`：V4 动态风险下限多 Agent 总控（三套实战路由、载体无关 L1/L2/L3 递进派发、按证据后置激活、设计/盲审实例隔离、2 轮结构熔断），内置通用门禁 `scripts/verify-slice.sh`（Gate G）。
  - `wishful-empirical`：正交的可执行许愿引擎与实证兵器库（Fitness Harness + 隔离 worktree 竞争假设、虚拟时钟并发/Fuzz/diff 变异/统计基准、Harness 剪枝）。
- **01 · 需求澄清与提示词打磨**
  - `in-your-own-words`：用大白话复述目标与假设，关键分歧配满意例与近失反例，先对齐再动手。
  - `reframe`：基于源码提炼 8–12 个领域术语并借用邻近领域类比，重写模糊需求。
  - `sharpen`：从原始材料、专业方法与独立可证伪校验出发，深化任务并重写提示词。
  - `grilling`：构建设计树沿决策前沿分轮反问，代码库事实自行查证、只把决策留给人。
- **02 · 规格沉淀与任务拆解**
  - `to-spec`：综合已有共识生成正式规格书（默认 `.agents/specs/`，兼容 Issue Tracker），前置锁定测试接缝。
  - `to-tickets`：按垂直切片（tracer bullet）拆分为独立可交付工单与阻塞依赖（宽重构自动改用 expand–contract）。
- **03 · 编码实现与实证验收**
  - `tdd`：垂直切片接缝 TDD（严格红→绿且与审后重构解耦、仅在系统边界 Mock、内联深模块接缝术语与反模式清单）。
  - `create-verification-skill`：按项目现状生成并跑通本地 `verify-<app>` 真机端到端验证技能（`.agents/skills/` 或 `.claude/skills/`）及功能地图。
- **04 · 协作交接与沟通降噪**
  - `handoff`：生成脱敏、带时间戳与产物引用的交接文档至系统临时目录，并列出推荐 `/dev:<skill>`。
  - `bro`：剥离黑话与废话，用大白话直击实质。
- **05 · 架构治理与复盘自进化**
  - `improve-codebase-architecture`：按 YAGNI 扫描近期热点模块并生成可视化 HTML 深模块报告，再联动 `/dev:grilling` 推进。
  - `retro`：按 7 类摩擦做会话复盘，区分机械约束（交 `/dev:correct`）与判断类规范（交 `dev:critic`）。
  - `correct`：将高频同类错误固化到最高生效层级（架构 → 类型/Lint/CI → 行为测试 → 文档兜底）。
  - `no-prose`：盘点 Agent 文档，把可强制规则代码化并删除废话，对留存散文执行盲化消融评估。

#### 3 个权限正交洁净上下文子 Agent

- `builder`（`workspace-write`）：垂直切片接缝 TDD（`/dev:tdd`）实现与减法优先修复；缺干净接缝或陷入补丁惯性时上报 `ESCALATE`。
- `critic`（`read-only` + `--expect no-changes`）：盲审正确性与测试质量（抓实现耦合/同义反复/Mock 漂移及判断类规范）、奥卡姆消融、`<= 45` 行边界设计（含锁定接缝）、或架构/事实只读探索。
- `verifier`（`test-write` + `--expect test-only`）：与 `builder` 互补的对抗/虚拟时钟/Fuzz 测试、调用 `verify-<app>` 真机端到端验证及 diff 级 `--mutate`。

### `plugins/rodeo-mesh` — 基于 `rodeo` + `herdr-core` 的受监督多智能体协作运行时

独立于具体研发流程的通用多智能体执行与通信运行时插件，内置纯 Python 标准库薄封装 CLI `scripts/rodeo-mesh.py`：
- `rodeo-mesh`：按 L1（宿主原生 subagent）→ L2（`rodeo` 新建 Tab，不分屏）→ L3（`rodeo` 独立 linked worktree）自动递进路由；活体花名册零黑板文件直存 `hc label`（抗 `/compact` 恢复）；全部 L2/L3 成员通过统一纯 Mailbox（`hc send` + `hc put`）互通，由 CLI 机械强制 Scope Hygiene、ACL 白名单、盲审清洁室屏障（`--barrier blind`）、防死循环跳数上限与单调防竞态序号，并一律以 bypass 模式启动 `agy`/`codex`/`claude`/`pi`。

#### 推荐实战组合

- **快速小需求 / Bug 修补**：（`/dev:in-your-own-words`）→ `dev:builder`（`/dev:tdd`）→ `verify-slice.sh` →（复发则 `/dev:correct`）
- **复杂新功能 / 高危变更**：（`/dev:reframe` → `/dev:sharpen` → `/dev:grilling`）→ `/dev:to-spec` → `/dev:to-tickets` →（按需经 `/rodeo-mesh:rodeo-mesh` 升格 L2 Tab / L3 并行 Worktree）→ 逐单 `dev:builder`（`/dev:tdd`）→ 盲审 `dev:critic` → 按需 `dev:verifier`（`--mutate` / `verify-<app>`）→ `verify-slice.sh` →（跨窗口 `/dev:handoff`）
- **团队日常治理与自进化**：`/dev:improve-codebase-architecture` → `/dev:retro` → `/dev:correct` / `/dev:no-prose`
- **激进许愿与极限验证**：`/dev:wishful-empirical`（10x/100x 性能 Fitness Harness、`delete half`、隔离 worktree 对比）

更多话术与 30 秒验货清单见 [日常实操指南](./docs/practical-guide.md)；以自然语言为主要触发方式的用户视角 8 大场景流程图与对话剧本见 [自然语言分场景实战指南](./docs/scenario-guidelines.md)。

## 快速安装

```bash
# Claude Code
claude plugin marketplace add /abs/path/to/skills
claude plugin install dev@nanoboom --scope user

# Codex / Pi / Antigravity (AGY) —— 用户级安装
make install-codex PLUGINS=dev
make install-pi    PLUGINS=dev
make install-agy   PLUGINS=dev

# 安装到指定项目（加 COPY=1 复制真实文件便于随目标项目提交）
make install-codex PROJECT=/abs/path/to/app PLUGINS=dev COPY=1
make install-pi    PROJECT=/abs/path/to/app PLUGINS=dev COPY=1
make install-agy   PROJECT=/abs/path/to/app PLUGINS=dev COPY=1
```

## 维护校验

```bash
make generate   # 生成 build/{codex,pi,agy}
make check      # 运行 validate + pytest + ruff
```
