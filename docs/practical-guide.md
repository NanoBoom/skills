# `plugins/dev` 日常实操指南

> 面向开发者的人类操作手册，不自动注入 Agent 上下文。适用于通过 Claude Code、Codex、Pi 或 Antigravity (AGY) 安装了 `plugins/dev` 的任意项目。

## 一、目标项目接入

1. **安装 `dev` 插件**（任选你正在使用的工具）：
   ```bash
   # Claude Code
   claude plugin marketplace add /abs/path/to/skills
   claude plugin install dev@nanoboom --scope user

   # Codex / Pi / AGY（用户级或指定 PROJECT=/abs/path/to/repo）
   make install-codex PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   make install-pi    PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   make install-agy   PLUGINS=dev [PROJECT=/abs/path/to/repo COPY=1]
   ```
2. **可选项目覆盖层（在目标项目中按需添加）**：
   - `.agents/project-invariants.md`：只写 Mock 容易掩盖的项目真实运行时坑（DB 连接池、缓存脚本引擎、协议细节）。
   - `.agents/verify-project.sh`（需 `chmod +x`）：项目专属门禁钩子（如架构依赖测试、零分配基准），`verify-slice.sh` 会自动执行它。

## 二、8 大高频自然语言话术（硬护栏 + 动态规划，无需记轨道或命令）

`dev-orchestrator` 不强制走固定流水线，主会话会守住 5 条硬护栏，根据现场事实动态组合能力原语（跳过不需要的步骤，或在发现新风险时中途动态插入规划/盲审）：

1. **开发新功能（垂直切片动态闭环）**：
   > 「帮我实现 `[需求名]`。先做意图锐化和垂直切片拆分，确认切片后再按规划 → 编码 → 双盲审消融 → 减法修复 → 独立 QA（覆盖率 >= 90%）推进。」
2. **需求模糊（意图锐化）**：
   > 「我对 `[某问题]` 说不清准确术语，喜欢 `[例子 A]`、不喜欢 `[例子 B]`。先帮我 reframe 区分底层问题、sharpen 成任务书，再复述并给一个满意例和一个差一点的反例，先别写代码。」
3. **小 Bug 修复（自动跳过重规划，遇耦合动态升级）**：
   > 「`[文件]` 里 `[边界 bug]` 需要修复。直接先写失败回归测试再修，跑完单盲审和 `verify-slice.sh`。」
4. **模块审查与减法收敛（Audit + 消融）**：
   > 「对 `[目录/模块]` 做双盲审：同时检查第一性原理不变量与奥卡姆消融，输出 P0/P1 反例和 `MUST-DELETE` 清单，确认后再按减法优先修复并复审。」
5. **性能突破（`10x / 100x faster`）**：
   > 「争取让 `[操作]` 快 10 倍，保持输出完全等价。先测冷/热基线并分解耗时，找出主瓶颈做原型并同条件复测；达不到就给实测速比与剩余物理上限。」
6. **激进瘦身（`delete half`）**：
   > 「尝试把 `[模块]` 的手写实现减半且不破坏任何可观察行为与老数据。先盘点调用方和重复职责，交一个可独立回退的减法补丁并用契约测试验证等价性。」
7. **历史 Bug 升级性质测试（PBT）+ 反测试剧场**：
   > 「查 `[模块]` 最近几次修复历史，把反复出现的 bug 类别升维成性质测试（PBT），保留最小反例和 seed，并对核心分支做变异抽检，确保真实覆盖率 >= 90%。」
8. **实证排查 / 规则消融**：
   > 「偶发 `[症状]`，先别改代码。列出竞争假设并运行最便宜且能区分假设的实验。」  
   > 「审计仓库的 `AGENTS.md` 和规则：能机械化的改成类型/架构测试/lint/单测并删文字，其余按 A/B/C 三组盲评做消融。」

## 三、总指挥 30 秒验货清单（按实际触发的能力节点核对）

- **意图锐化与切片**：满意例 vs 差一点反例是否精准？单切片是否 `<= 6–8` 生产文件？
- **架构规划（Micro-Spec）**：非法状态是否尽量靠类型/构造期阻断？有没有写复杂度预算与减法计划？
- **双盲审**：`invariant-hunter` 是否给了 `file:line` + 可重放反例？`ablation-critic` 的 `MUST-DELETE` 是否落实？
- **减法修复与熔断**：第 2 轮后若仍有结构性 P0/P1，**坚决执行熔断，交由 `architect-planner` 重设计**。
- **独立实证 QA**：`verify-slice.sh` 是否全绿（`>= 90%`）？是否有 PBT + 3–5 处变异抽检？看清 `OFFLINE-MOCK ONLY` vs `REAL-INFRA VERIFIED`！
