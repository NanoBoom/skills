# NanoBoom Skills 仓库

统一维护的跨 Agent 插件与 Skills 仓库，全面适配 **Claude Code**、**Codex**、**Pi** 与 **Antigravity (AGY)**。

[English README](./README.md) · [多 Harness 适配说明](./docs/harnesses.md) · [日常实操指南](./docs/practical-guide.md)

## 架构设计

所有插件均以 **Claude Code 插件格式**作为唯一事实源存放于 `plugins/<name>/` 下；`tools/adapters/` 中的适配器将其转换为 **Codex**、**Pi** 与 **AGY** 原生格式输出到 `build/<harness>/`（不入库），通过 `make install-<harness>` 一键安装到用户目录或目标项目。

## 已收录插件

### `plugins/dev` — V3 动态风险下限 + 3 权限正交角色研发工作流

经分层基准与 7 步连续演进实证定型：让模型拥有充分的工程判断自由，同时对高风险决策施加最少且不可绕过的验证约束（风险触发盲审 + 三层权限完整性校验 + 减法优先 2 轮结构熔断 + 确定性机械门禁 Gate G）。

- **Skills**：
  - `dev-orchestrator`：V3 动态风险下限多 Agent 研发总控（按证据后置激活消融与对抗测试、设计实例与盲审实例严格隔离、2 轮结构性修复熔断），内置通用门禁脚本 `scripts/verify-slice.sh`（工作区快照完整性校验、反作弊扫描、项目优先校验与原生覆盖率遵循、Go 反向依赖 `-race`、诚实 `--real-infra`、diff 级 `--mutate`）。
  - `wishful-empirical`：正交的可执行许愿引擎与实证兵器库（Fitness Harness + 隔离 worktree 竞争假设、虚拟时钟并发/Fuzz/diff 变异/统计基准、Ratchet-to-Harness 与分层+连续演进 Harness 剪枝）。
- **3 个权限正交洁净上下文子 Agent**：
  - `builder`（`workspace-write`，红绿 TDD + 减法优先修复）· `critic`（`read-only` + `--expect no-changes`，盲审正确性 / 聚焦奥卡姆消融 / 按需 `<= 45` 行边界设计）· `verifier`（`test-write` + `--expect test-only`，按需独立对抗/性质测试与 diff 级变异校验）

### `dev` Skills 用法示例

#### 1. 日常研发与高危交付（`dev-orchestrator`）

- **局部 Bug 修复 / 机械重构（默认快道）**：
  > 「把全仓的 `fmt_money` 重命名为 `format_currency`，并修复负半美分舍入 bug。先补失败回归测试再最小改动实现，最后跑通 `verify-slice.sh`。」
- **高危状态机 / 并发 / 契约变更（风险触发盲审 + 按需对抗验证）**：
  > 「实现带时间戳的 v2 Webhook 签名并兼容 v1。`builder` 落地后保存快照，派干净上下文只读 `critic` 盲审 `git diff`；若并发或防重放不变量缺可执行覆盖，再派 `verifier` 补对抗测试并校验 `--expect test-only`。」

#### 2. 激进许愿编程与实证收敛（`wishful-empirical`）

核心理念：**把目标抬高到逼出更优解（而不是局部打补丁），并把验收写成独立观察者可证伪的可执行检查**；证明物理上限或交出第一个可复现反例，同样是一等交付物。

- **性能极限突破（`10x / 100x faster` + Fitness Harness + 隔离 worktree）**：
  > 「争取把 `[热点模块/接口]` 的性能提升 10 倍甚至 100 倍，同时保持输出 100% 等价。先锁探索预算（最多几轮、最多改几个文件、样本数 `>= 6`）并建立单命令 Fitness Harness（等价校验 + `benchstat -count=6` / `hyperfine`），在独立 `git worktree` 中对比两个竞争假设，未达统计显著直接删掉实验 worktree；达不到目标就交付实测分布、复现命令与剩余物理下限。」
- **激进瘦身（`delete half without breaking anything`）**：
  > 「尝试把 `[目录/模块]` 的手写生产代码删掉一半，且不破坏任何可观察行为、历史兼容数据与错误语义。先盘点调用方、老数据格式与重复分支，给出可独立回退的减法补丁，用相同契约夹具跑新旧等价对比，并派独立 `critic` 做奥卡姆消融审查，最后汇报净删行数与未覆盖边界。」
- **历史 Bug 升维为性质测试 / 虚拟时钟测试（`turn every bug into a property test`）**：
  > 「排查 `[模块]` 的历史修复记录，把反复出现的并发、超时或边界 bug 升维成确定性虚拟时钟测试（如 Go 1.26 `testing/synctest`、Vitest fake timers、`freezegun`、`tokio::time::pause`）或 Fuzz/性质测试，再用 `verify-slice.sh --mutate` 击杀存活变异体。」
- **需求模糊时先意图锐化（`i lack the vocabulary`）**：
  > 「我对 `[某问题]` 说不清准确术语，只知道喜欢 `[例子 A]`、不喜欢 `[例子 B]`。先别写代码：帮我 `Reframe` 提炼 8–12 个有区分度的领域术语，`Sharpen` 成可证伪任务书，再按 `In-Your-Own-Words` 复述目标并给出 1 个满意例和 1 个表面像但实际错的近失反例。」
- **五大高杠杆工程许愿与实证排障（`be empirical` / `prove empirically`）**：
  - *非法状态不可表示*：「枚举状态机所有合法迁移，把非法组合拦在类型/构造期，并专门攻击老 JSON/DB 反序列化入口寻找反例。」
  - *崩溃恢复可演示 / 历史迁移幂等*：「在每个持久化与副作用边界注入故障验证重启收敛；或对所有历史版本连续跑两遍迁移，证明幂等或交出第一个有损反例。」
  - *未知根因排查*：「偶发 `[症状]`，先别改代码。列出至少 2 个竞争假设并运行最便宜且能 cleanly 区分它们的观测实验。」
  - *工作流自我剪枝*：「按固定门禁分层任务 + 连续演进协议对规则/Skill 做实证消融，删除零收益指令。」

更多话术与 30 秒验货清单见 [日常实操指南](./docs/practical-guide.md)。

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
