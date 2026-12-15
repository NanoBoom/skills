# `plugins/dev` 日常实操指南（V2）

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
   - `.agents/verify-project.sh`（需 `chmod +x`）：项目专属门禁钩子（架构依赖测试、零分配基准），`verify-slice.sh` 会自动执行。
   - `.agents/real-infra-paths`：按行声明必须 `--real-infra` 验证的路径前缀/正则（`#` 注释忽略），覆盖脚本内置默认基础设施路径。

## 二、3 角色 + 客观分流快慢道（Tier 0 / Tier 1 / Tier 2）

- **`architect`**（只读）：仅 Tier 2 高危/跨子系统或 2 轮熔断重设计，产出 Executable Spec（`<= 45` 行边界备忘 + 可编译窄接口 + 失败探针骨架）。
- **`builder`**（写生产）：合并红绿 TDD 初写与减法优先修复（删合 → 调结构 → 增分支）；发现重复老症状/双套实现/被迫加特判 flag 时强制上报 `WISH_ESCALATION`，结构不收敛时报 `RECOMMEND_CIRCUIT_BREAKER`。
- **`adversary`**（仅写测试，强制 `verify-slice.sh --test-only`）：必须同时交付**两个独立硬阻塞项**——① 可运行反例与实证 QA（虚拟时钟并发 / Fuzz / 性质测试 / `--mutate`）+ ② 逐项奥卡姆消融台账（缺消融表禁止 `PASS`）。
- **分流规则**：
  - **Tier 0**：`<= 2` 生产文件、不改公开签名、不触高危区域 → `builder` → `verify-slice.sh`。
  - **Tier 1**：`3–6` 生产文件或改公开签名、不触高危区域 → `builder` → `adversary` 盲审（`<= 2` 轮）。
  - **Tier 2**：`> 6` 生产文件（必拆垂直切片）、触及高危区域（并发/安全/账本/持久层/迁移/部署）或熔断 → `architect` → **并行** `builder` + `adversary`（高危/`delete half` 可再并行一个纯减法 `adversary`；多独立切片用 `git worktree` / `herdr` 并行）。

## 三、8 大高频自然语言话术

1. **高危/跨模块新功能（Tier 2 并行闭环）**：
   > 「帮我实现 `[需求名]`。先做意图锐化和垂直切片拆分，确认后走 Tier 2：`architect` 出 Executable Spec，并行 `builder` 和 `adversary` 落地与对抗测试，最后过 `verify-slice.sh`。」
2. **需求模糊（意图锐化）**：
   > 「我对 `[某问题]` 说不清准确术语，喜欢 `[例子 A]`、不喜欢 `[例子 B]`。先帮我 reframe 区分底层问题、sharpen 成任务书，再复述并给一个满意例和一个差一点的反例，先别写代码。」
3. **小 Bug 修复（Tier 0 快道 + Wish Escalation 保护）**：
   > 「`[文件]` 里 `[边界 bug]` 需要修复。走 Tier 0：先写失败回归测试再修，跑完 `verify-slice.sh`；若发现结构性重复问题请直接上报升级。」
4. **模块审查与减法收敛（可执行对抗 + 消融）**：
   > 「对 `[目录/模块]` 派 `adversary` 盲审：同时交出可运行反例和逐项奥卡姆消融 `MUST-DELETE` 清单，确认后再派 `builder` 按删合优先修复并复验。」
5. **性能突破（Executable Wish Loop + 统计显著性门禁）**：
   > 「争取让 `[操作]` 快 10 倍，保持输出完全等价。先建单命令 Fitness Harness（等价校验 + `-count=6` / `benchstat` 或 `hyperfine`），在并行 worktree 验证双假设原型，未显著达标自动 `git checkout` 回滚；达不到就交付实测分布与物理上限。」
6. **激进瘦身（`delete half`）**：
   > 「尝试把 `[模块]` 的手写实现减半且不破坏任何可观察行为与老数据。盘点调用方和重复职责，交一个可独立回退的减法补丁，并用纯减法视角的 `adversary` 并行校验等价性与净删行数。」
7. **历史 Bug 升维（现代实证兵器库 + 差分变异）**：
   > 「查 `[模块]` 最近修复历史，把反复出现的并发/边界 bug 升维成虚拟时钟并发测试（如 Go 1.26 `testing/synctest`）或 Fuzz/性质测试，并用 `verify-slice.sh --mutate` 击杀弱断言。」
8. **实证排查 / Ratchet-to-Harness 与 Harness 剪枝**：
   > 「偶发 `[症状]`，先别改代码。列出竞争假设并运行最便宜且能区分假设的实验。」  
   > 「把近期 P0/P1 逃逸机械化沉淀为类型/架构测试/`verify-slice.sh` 规则并删冗余文字；对其余规则按 `wishful-empirical` 微基准做 A/B/C 剪枝消融。」

## 四、总指挥 30 秒验货清单

- **分级与切片**：Tier 0/1/2 分流是否客观？单切片是否 `<= 6–8` 生产文件？满意例 vs 差一点反例是否准确？
- **Executable Spec（Tier 2）**：边界备忘是否 `<= 45` 行且附带可编译窄接口与失败探针？复杂度/减法预算是否清晰？
- **`adversary` 双阻塞裁决**：① 可运行反例 + `verify-slice.sh --test-only` 原始输出；② **逐项**奥卡姆消融表（缺消融表直接打回）。
- **`builder` 修复与熔断**：净增行数受控吗？第 2 轮仍爆结构性 P0/P1 或 `VETO-REDESIGN` 时，**坚决熔断交 `architect` 重设计**，绝不修第 3 轮！
- **机械门禁放行**：确认 `verify-slice.sh` 通过反作弊、反向依赖测试与 `>= 90%` 覆盖；触及基础设施路径时必须看到 `REAL-INFRA VERIFIED`（`OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)` 严禁合并）。
