# NanoBoom Skills 仓库

统一维护的跨 Agent 插件与 Skills 仓库，第一阶段全面适配 **Claude Code**、**Codex**、**Pi** 与 **Antigravity (AGY)**。

[English README](./README.md) · [多 Harness 适配说明](./docs/harnesses.md) · [日常实操指南](./docs/practical-guide.md)

## 架构设计

所有插件均以 **Claude Code 插件格式**作为唯一事实源存放于 `plugins/<name>/` 下；`tools/adapters/` 中的适配器将其转换为 **Codex**、**Pi** 与 **AGY** 原生格式输出到 `build/<harness>/`（不入库），通过 `make install-<harness>` 一键安装到用户目录或目标项目。

## 已收录插件

### `plugins/dev` — V2 强机械验证 + 3 角色可执行对抗研发工作流

融合客观风险分流（Tier 0/1/2）、Executable Spec、减法优先修复与 Wish Escalation（2 轮熔断回退架构）、双独立阻塞可执行对抗/逐项奥卡姆消融与可执行许愿引擎（Fitness Harness + 现代实证兵器库 + Ratchet-to-Harness）。

- **Skills**：
  - `dev-orchestrator`：V2 强护栏多 Agent 研发总控（Tier 0/1/2 快慢道、Wish Escalation、Tier 2 并行实现与对抗测试、多切片 worktree 并行），内置通用多语言门禁脚本 `scripts/verify-slice.sh`（反作弊、Go 反向依赖 `-race`、路径驱动 `--real-infra`、`--test-only`、`--strict`、`--mutate`）。
  - `wishful-empirical`：可执行许愿引擎与实证兵器库（Fitness Harness + 统计显著性门禁 + 双假设 worktree 自动回滚、虚拟时钟并发/Fuzz/差分变异测试、Ratchet-to-Harness 与轻量 Harness 剪枝）。
- **3 个正交洁净上下文子 Agent**：
  - `architect`（只读，Tier 2 / 熔断重设计）· `builder`（可写，红绿 TDD + 减法优先修复）· `adversary`（仅写测试，可执行反例 + 逐项奥卡姆消融 + 实证 QA）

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
