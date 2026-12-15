# `plugins/dev` 日常实操指南（V3）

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
   - `.agents/project-invariants.md`：只写 Mock 容易掩盖的项目真实运行时坑（DB 连接池、缓存/集群语义、协议细节）。
   - `.agents/verify-project.sh`（需 `chmod +x`）：项目专属门禁钩子（原生 CI 检查、架构依赖测试、真实基础设施校验）；启用 `--real-infra` 时必须提供该脚本。
   - `.agents/real-infra-paths`：按行声明必须 `--real-infra` 验证的路径前缀/正则（`#` 注释忽略），覆盖脚本内置默认基础设施路径。

## 二、3 权限正交角色 + 动态风险验证下限

- **`builder`**（`workspace-write`）：红绿 TDD 实现与减法优先修复（删合 → 调结构 → 增分支）；发现结构性矛盾或重复打补丁时上报 `ESCALATE`。
- **`critic`**（`read-only` + `--snapshot-check --expect no-changes`）：单次只执行一个聚焦任务——默认**盲审正确性**；当 diff 引入新抽象/配置/净增膨胀时并行再派一个实例做**奥卡姆消融**；跨子系统重构或 2 轮熔断时派一个独立实例出 `<= 45` 行边界备忘（**设计实例不得复用于审查同一实现**）。
- **`verifier`**（`test-write` + `--snapshot-check --expect test-only`）：仅在证据触发时调用（`critic` 指出需可执行验证的并发/性质/性能盲区，或用户明确要求独立 Fuzz/变异/基准证明）。
- **两个最低验证下限（非对称升级）**：
  - **默认下限**（局部 bug、纯机械重命名、内部纯函数）：`builder` → `verify-slice.sh`。
  - **风险触发下限**（并发/状态机、安全鉴权、账本计费、持久层/迁移、公开或序列化契约变更、跨模块耦合）：`builder` → 独立盲审 `critic` → `verify-slice.sh`（结构性修复最多 2 轮，不收敛即熔断）。
  - 随时可根据新发现升级，但**不得仅凭模型自我判断取消已触发的盲审**。

## 三、高频自然语言话术

1. **常规局部修复 / 机械重构（默认快道）**：
   > 「把 `[符号]` 在全仓重命名并修复 `[边界 bug]`。先补失败测试再改，跑完 `verify-slice.sh` 确认通过即可。」
2. **高危功能或契约演进（风险触发盲审 + 按需独立验证）**：
   > 「实现 `[高危需求]`。`builder` 落地后保存快照并派干净上下文 `critic` 盲审；若发现并发/状态不变量缺可执行覆盖，再派 `verifier` 补对抗测试并校验 `--expect test-only`。」
3. **需求模糊（意图锐化）**：
   > 「我对 `[某问题]` 说不清准确术语，喜欢 `[例子 A]`、不喜欢 `[例子 B]`。先用 `wishful-empirical` 帮我 reframe/sharpen 并给出 1 个满意例和 1 个差一点的反例，先别写代码。」
4. **模块瘦身与复杂度收敛（`delete half` + 独立消融）**：
   > 「尝试把 `[模块]` 的手写实现大幅精简且保持老数据与行为完全等价。改动后并行派两个 `critic`（一个审正确性等价，一个审奥卡姆消融），再由 `builder` 按删合优先收敛。」
5. **性能突破（隔离 worktree + 统计显著性门禁）**：
   > 「争取让 `[操作]` 快 10 倍且输出完全等价。先建 Fitness Harness（等价测试 + `-count=6` / `benchstat` 或 `hyperfine`），在独立 `git worktree` 中对比竞争假设，未显著达标直接删除实验 worktree。」
6. **历史 Bug 升维与 Harness 剪枝**：
   > 「把 `[模块]` 反复出现的并发/边界 bug 升维成虚拟时钟测试或 Fuzz/性质测试，并用 `verify-slice.sh --mutate` 检验断言强度。」  
   > 「按 `wishful-empirical` 的固定门禁分层 + 连续演进基准协议，评估并删除零收益的规则与指令。」

## 四、30 秒验货清单

- **风险下限**：高危/契约/跨模块改动是否经过了不看作者对话历史的独立 `critic` 盲审？若前置做过设计，设计与审查是否为不同实例？
- **三层权限完整性**：`critic` 返回后是否通过 `--snapshot-check --expect no-changes`？`verifier` 返回后是否通过 `--snapshot-check --expect test-only`？
- **复杂度与熔断**：结构性修复是否控制在 2 轮内？是否优先删除/统一而非堆砌特判 flag？
- **机械门禁放行**：`verify-slice.sh` 是否通过反作弊、项目原生检查（含项目自身覆盖率要求）与反向依赖测试？触及基础设施路径时是否通过 `.agents/verify-project.sh` 真实执行了 `--real-infra`？
