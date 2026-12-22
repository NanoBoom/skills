# `plugins/dev` 日常实操指南（V4）

> 面向开发者的人类操作手册，不自动注入 Agent 上下文。适用于通过 Claude Code、Codex、Pi 或 Antigravity (AGY) 安装了 `plugins/dev` 的任意项目。想用**纯自然语言**（无需背命令）按场景驱动全流程，请见 [自然语言分场景实战指南](./scenario-guidelines.md)。

## 一、目标项目接入

1. **安装 `dev` 插件**：
   ```bash
   # Claude Code
   claude plugin marketplace add /abs/path/to/skills
   claude plugin install dev@nanoboom --scope user

   # Codex / Pi / AGY（用户级或指定 PROJECT=/abs/path/to/repo）
   make install-codex PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   make install-pi    PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   make install-agy   PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   ```
2. **可选项目覆盖层（按需添加，插件自动读取）**：
   - `.agents/project-invariants.md`：Mock 容易掩盖的项目真实运行时坑及规则→强约束映射表。
   - `.agents/verify-project.sh`（需 `chmod +x`）：项目专属门禁钩子（原生 CI 检查、架构依赖测试、真实基础设施校验）；启用 `--real-infra` 时必须提供。
   - `.agents/real-infra-paths`：按行声明必须 `--real-infra` 验证的路径前缀/正则（`#` 注释忽略）。
   - `GLOSSARY.md`、`CODING_STANDARDS.md`、`docs/adr/`：存在时自动纳入规格、TDD 与 `critic` 审查语义。

## 二、3 权限正交角色与接缝锁定 TDD 分工

| 角色 / 门禁 | 权限 | 在 V4 全生命周期与 TDD 中的职责 |
|-------------|------|----------------------------------|
| **`builder`** | `workspace-write` | 按前置锁定接缝执行**垂直切片红→绿 TDD**（`/dev:tdd`），严禁水平切片/实现耦合/同义反复；缺干净接缝或遇补丁惯性时上报 `ESCALATE`；在审后绿灯保护下做减法优先重构。 |
| **`critic`** | `read-only`（`--expect no-changes`） | 单次聚焦一项任务：① **盲审正确性与测试质量**（同时揪出 TDD 反模式与判断类 `CODING_STANDARDS.md`）；② **奥卡姆消融**；③ **`<= 45` 行边界设计（含锁定接缝）**；④ 架构深模块或事实只读探索（设计实例不得复用于审查同一实现）。 |
| **`verifier`** | `test-write`（`--expect test-only`） | 与 `builder` 互补，不重复基础单测：补确定性虚拟时钟并发/Fuzz/性质测试、调用项目 `verify-<app>`（`/dev:create-verification-skill`）跑真机用户路径并保留证据，执行 `--mutate`。 |
| **`verify-slice.sh`** | Gate G | 快照完整性校验、反作弊扫描（拦截偷加 `skip`/`ignore`）、遵循项目默认覆盖率、Go 反向依赖 `-race`、诚实 `--real-infra` 及 diff 级 `--mutate`。 |

## 三、三条实战路由与高频话术

1. **快速小需求 / Bug 修补（默认快道）**
   - 组合：（`/dev:in-your-own-words`）→ `dev:builder`（`/dev:tdd`，沿用现有公开接缝）→ `verify-slice.sh` →（同类错复发则 `/dev:correct`）。
   - 自然语言话术：「修复 `[模块]` 的 `[边界 bug]`：先用大白话复述确认，再在现有公开入口补 1 个失败测试并做最小修复，跑通验证脚本。」
2. **复杂新功能 / 高危契约变更（风险触发盲审 + 按需独立实证）**
   - 组合：（`/dev:reframe` → `/dev:sharpen` → `/dev:grilling`）→ `/dev:to-spec`（锁定测试接缝）→ `/dev:to-tickets` → 逐单 `dev:builder`（`/dev:tdd`）→ 盲审 `dev:critic` → 按需 `dev:verifier`（`--mutate` 或 `verify-<app>`）→ `verify-slice.sh` →（换窗口 `/dev:handoff`）。
   - 自然语言话术：「先用设计树拷问我把决策对齐，再整理成正式规格并确认对外测试边界、拆成垂直切片工单；逐单按测试驱动实现后安排独立盲审，高危盲区再补对抗验证。」
3. **日常治理与复盘自进化**
   - 组合：`/dev:improve-codebase-architecture`（HTML 热点深模块报告）→ `/dev:retro` → `/dev:correct`（固化最高层级强约束）/ `/dev:no-prose`（清理废话并盲化消融）。
   - 自然语言辅助：需要真机端到端验证直接说「创建可复用的端到端真机验证技能」；回复太晦涩说「说人话，去掉黑话」；挑战 10x/100x 性能或砍半瘦身直接提目标和验证门槛。
   - 更多场景（从零写代码、Bug 双轨修复、架构重构/渐进迁移、接手陌生项目与交接、性能并发实证、真机验证搭建、复盘与文档瘦身）的自然语言流程图与对话剧本见 [自然语言分场景实战指南](./scenario-guidelines.md)。

## 四、30 秒验货清单

- **接缝与 TDD 纪律**：单独用 `/dev:tdd` 是否先确认接缝？编排模式是否由规格/工单/设计备忘锁定接缝并走垂直切片（红绿与审后重构分离）？
- **风险下限与实例隔离**：高危/契约/跨模块改动是否经过独立盲审 `critic`？设计实例与审查实例是否分开？
- **三层权限完整性**：`critic` 是否通过 `--snapshot-check --expect no-changes`？`verifier` 是否通过 `--snapshot-check --expect test-only`？
- **治理闭环**：同类错误是否升级到架构/类型/Lint/CI/测试（而非只往 `AGENTS.md` 加一句话）？真机验证证据是否在 cleanup 后完整保留？
