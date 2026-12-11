# NanoBoom Skills 仓库

统一维护的跨 Agent 插件与 Skills 仓库，第一阶段全面适配 **Claude Code**、**Codex**、**Pi** 与 **Antigravity (AGY)**。

[English README](./README.md) · [多 Harness 适配说明](./docs/harnesses.md) · [日常实操指南](./docs/practical-guide.md)

## 架构设计

所有插件均以 **Claude Code 插件格式**作为唯一事实源存放于 `plugins/<name>/` 下；`tools/adapters/` 中的适配器将其转换为 **Codex**、**Pi** 与 **AGY** 原生格式输出到 `build/<harness>/`（不入库），通过 `make install-<harness>` 一键安装到用户目录或目标项目。

## 已收录插件

### `plugins/dev` — 自调度洁净上下文研发工作流

融合第一性原理、奥卡姆剃刀消融审查、减法优先修复（2 轮熔断回退架构）、`>= 90%` 独立实证测试（性质测试 + 变异抽检）与《许愿式编程与实证验证》（`@poteto`）方法论。

- **Skills**：
  - `dev-orchestrator`：硬护栏 + 动态规划的研发总控（按现场事实动态组合锐化、实证探索、规划、TDD、双盲审消融、减法修复与独立 QA，而非死板固定流水线），内置通用多语言门禁脚本 `scripts/verify-slice.sh`。
  - `wishful-empirical`：许愿式编程与实证验证专项工具箱（意图锐化三板斧、六大高杠杆原语、五大工程许愿、A/B/C 规则盲评消融）。
- **6 个洁净上下文子 Agent**：
  - `architect-planner`（只读）· `vertical-implementer`（可写）· `invariant-hunter`（只读盲审）· `ablation-critic`（只读消融）· `surgical-fixer`（减法修复）· `empirical-qa`（独立测试验收）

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
