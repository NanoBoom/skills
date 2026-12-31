# Spec: `rodeo-mesh` — Supervised Multi-Agent Collaboration Runtime & `plugins/dev` Decoupling

Status: Draft (awaiting operator confirmation before implementation)
Date: 2026-12-30

## Problem Statement

当前仓库中，多智能体编排能力被硬耦合在 [plugins/dev](../../plugins/dev/README.md) 内部且割裂为两套互不连通的机制：

1. [dev-orchestrator](../../plugins/dev/skills/dev-orchestrator/SKILL.md) 绑定在各宿主私有 subagent API（Claude subagent、AGY `invoke_subagent` 等）上，无法动态升格到跨底座常驻交互式 Agent（`agy`/`codex`/`claude`/`pi`）。
2. [plugins/dev/skills/worktree](../../plugins/dev/skills/worktree/SKILL.md) 仅做“孤岛式 worktree 波次派发”，被 `re-entry guard` 限制为纯中心化单向等待：各 worktree / Agent 之间无法互相沟通，不支持轻量不建 worktree 的独立 tab Agent，且运行态登记表只活在主控 Agent 的上下文窗口里（一旦 `/compact` 或中断就会丢失归属，破坏 `Scope Hygiene`）。
3. 工程角色与方法论（TDD、盲审、熔断、Gate G）和底层进程/通信载体耦合在一起，其他非研发场景无法复用这套基于 `rodeo` + `hc`（`herdr-core`）的多智能体协作运行时。

## Solution

将底层多智能体执行、路由与通信运行时抽离为独立插件 **`plugins/rodeo-mesh/`**（技能 `/rodeo-mesh:rodeo-mesh`，薄封装 Python 3 CLI `rodeo-mesh.py`），并将 `plugins/dev` 改造为载体无关的上层消费者：

1. **L1 → L2（Tab）→ L3（Worktree）三级自动递进路由**：编排 Agent（Lead）按任务特征选择最便宜的充分载体，而非固定写死在 plugin 中：
   - **L1（Subagent）**：宿主原生子智能体，用于轻量探索、单切片快速改动、同底座一次性盲审。
   - **L2（`rodeo` Tab Agent）**：在 Lead 所在 `rodeo` workspace 新建 **Tab**（不 pane 分屏、不建 worktree）启动独立交互式 harness Agent，用于异构模型混编、长驻专家、人工随时 `attach --takeover` 或长耗时验证；同目录至多 1 个写者。
   - **L3（`rodeo` Worktree + Agent）**：创建独立 linked git worktree 与分支并启动常驻 Agent，用于多写者并发切片、竞争假设实验或长周期隔离开发。
2. **零黑板文件、纯 Mailbox 统一通信**：不向仓库或 `.git/` 写入任何黑板文件。活体花名册与约束元数据直接存入 `herdr-core` 原生终端标签（`hc label` / `hc ls --label mesh.run=<id>`）；L2 Tab 与 L3 Worktree 间的所有协作统一通过薄封装 CLI 走 `hc send` Mailbox 投递（大体积代码上下文通过共享 Git 对象库 ref 传递，非 Git 临时文件通过 `hc put` 直传）。
3. **机械强制的安全与工程边界**：由 `rodeo-mesh.py` 机械校验成员归属（Scope Hygiene）、通信白名单（ACL）、盲审清洁室屏障（`mesh.barrier=blind`）、对话跳数上限（防 LLM ping-pong 死循环）、防竞态单调序号（Fencing `turn`/`seq`）、L2 单写者锁以及清理前脏工作区检查。
4. **`plugins/dev` 解耦迁移**：移除 `plugins/dev/skills/worktree/`，将 `rodeo` 编排能力整体迁入 `plugins/rodeo-mesh/`；`plugins/dev` 仅保留载体无关的 Dispatch Intent 路由指引（L1 原生 subagent，L2/L3 委派 `/rodeo-mesh:rodeo-mesh`，`rodeo` 不可用时保留极简原生 `git worktree` 回退说明）。

## User Stories

1. As a **Lead orchestrator agent**, I want to query my runtime environment (`doctor`) and evaluate task constraints (`route`) so that I automatically choose L1 (subagent), L2 (`rodeo` tab), or L3 (`rodeo` worktree) instead of hardcoding one execution mode.
2. As a **Lead orchestrator agent**, I want to spawn an L2 specialist agent in a new `rodeo` tab (never splitting my current pane) using any supported CLI (`agy`, `codex`, `claude`, `pi`) so that I can mix heterogeneous models or run long-lived interactive tasks without worktree overhead.
3. As a **Lead orchestrator agent**, I want to spawn parallel L3 worktree agents with disjoint branches and file ownership so that multiple builders or competing hypotheses execute concurrently without stepping on each other.
4. As a **Lead orchestrator agent**, I want my run roster to survive context compaction (`/compact`) and session reconnects via `hc` terminal labels (`mesh.run=<id>`) without creating extra blackboard files in the repo or `.git/`.
5. As a **worker agent in an L2 tab or L3 worktree**, I want to send typed mailbox messages (`ASK_CONTRACT`, `INFORM`, `HANDOFF`, `READY`, `BLOCK`, `ESCALATE`) to allowed peers or Lead via one unified CLI so that I can coordinate contracts and unblock dependencies directly.
6. As a **quality-conscious operator using `plugins/dev`**, I want the CLI to mechanically block any `builder` from messaging a `blind`-barrier `dev:critic` and cap peer-to-peer threads at a fixed hop budget so that peer communication never corrupts blind review or triggers infinite polite loops.
7. As a **human operator**, I want L2/L3 agents to surface status via `rodeo` sidebar badges (`report-metadata`), alert me via `rodeo notification --sound request` when blocked on approvals/decisions, and allow seamless `attach --takeover` without agent messages stomping on my typing (`draft_wait`).
8. As a **maintainer of the `nanoboom` skills marketplace**, I want `plugins/rodeo-mesh` and the updated `plugins/dev` to pass `make generate` and `make check` cleanly across Claude Code, Codex, Pi, and Antigravity (AGY).

## Implementation Decisions

### 1. Repository & Plugin Structure

- **新增独立插件 `plugins/rodeo-mesh/`**：
  - `.claude-plugin/plugin.json`：`name: "rodeo-mesh"`，`version: "0.1.0"`，不含 `skills` 数组。
  - `README.md`：介绍插件并链接 `(./skills/rodeo-mesh/SKILL.md)`。
  - `skills/rodeo-mesh/SKILL.md`：严格控制在 `<= 6000` 字节（满足 Codex 8000 字节原生上限与仓库上下文预算），不出现 `${CLAUDE_PLUGIN_ROOT}/`，通过“this skill's directory”引用 `scripts/rodeo-mesh.py` 与 `references/protocol.md`。
  - `skills/rodeo-mesh/references/protocol.md`：完整命令参考、标签 schema、信封格式、排障与 `rodeo`/`hc` 防坑手册。
  - `skills/rodeo-mesh/scripts/rodeo-mesh.py`：可执行（`0755`）、纯 Python 3 标准库实现（零第三方依赖），输出结构化 JSON（标准输出）与清晰诊断信息（标准错误）。
- **市场与索引更新**：
  - `.claude-plugin/marketplace.json`：新增 `rodeo-mesh`（`0.1.0`），更新 `dev` 描述（16 skills，移除 `worktree`）。
  - `skills.sh.json`：移除 `worktree`，加入 `rodeo-mesh` 分组。
  - 顶层 `README.md`、`README.zh-CN.md`、`docs/scenario-guidelines.md`：补充 `plugins/rodeo-mesh` 及 `/rodeo-mesh:rodeo-mesh`，更新 `plugins/dev` 技能列表与路由说明。
- **`plugins/dev` 解耦迁移**：
  - 删除 `plugins/dev/skills/worktree/`（含 `SKILL.md` 与 `references/rodeo-orchestration.md`）。
  - 更新 `plugins/dev/skills/dev-orchestrator/SKILL.md`、`plugins/dev/skills/to-tickets/SKILL.md`、`plugins/dev/skills/wishful-empirical/references/playbook.md`、`plugins/dev/README.md`、`plugins/dev/.claude-plugin/plugin.json`：
    - `dev-orchestrator` 定义载体无关的 **Dispatch Intent**（`role`、`write_scope`、`blind_barrier`、`peer_acl`、`harness_hint`）并按 L1 → L2 → L3 递进路由；L2/L3 委派 `/rodeo-mesh:rodeo-mesh`。
    - 当 `rodeo`/`hc` 不可用（或用户批准回退）时，保留极简原生 `git worktree add/remove` 回退说明。
  - 更新 `tools/tests/test_validate.py` 中对 `plugins/dev` 技能集合及 `plugins/rodeo-mesh` 字节预算/规范的校验。

### 2. L1 / L2 / L3 Routing Contract

`rodeo-mesh.py route` 与 `SKILL.md` 共享同一确定性路由规则（按最低充分层级选择）：

| 决策输入 | 选定层级 | 说明 |
| :--- | :--- | :--- |
| `writers > 1` 或 `isolated_branch=true` 或 `competing_hypotheses=true` | **L3** (`rodeo worktree` + Agent) | 若 `rodeo`/`hc` 不可用，显式返回 `fallback: "native-git-worktree"`（不静默绕过已安装但未启动的 `hc`） |
| 否则，若 `heterogeneous=true` 或 `interactive=true` 或 `persistent=true` 或 `peer_comm=true` | **L2** (`rodeo tab` + Agent) | 仅在同 `cwd` 无其他存活 L2 `write` 成员时允许 `--write write`；否则强制报错并建议升格 L3 |
| 否则 | **L1** (Native Subagent) | 留在宿主原生子智能体，不启动外部终端 |

### 3. `hc label` Live Roster Schema（零黑板文件）

所有运行态元数据通过 `hc label <terminal_id> k=v` 存储在 `herdr-core` 守护进程中，并通过 `hc ls --label mesh.run=<run_id> --json` 实时还原：

```text
mesh.run          = <run_id>                # 必填，格式 [a-z0-9][a-z0-9_-]{0,31}；严格限定 Scope Hygiene
mesh.name         = <actor_name>            # 必填，run 内唯一，格式 [a-z][a-z0-9_-]{0,31}（Lead 固定为 lead）
mesh.role         = lead|builder|critic|verifier|worker|<custom>
mesh.tier         = lead|L2|L3
mesh.kind         = agy|codex|claude|pi
mesh.pane         = <rodeo_pane_id>
mesh.ws           = <rodeo_workspace_id>    # L2 复用 Lead workspace；L3 独占 worktree workspace
mesh.tab          = <rodeo_tab_id>          # L2 为新建 tab ID；L3 为 worktree 根 tab ID
mesh.lead         = <lead_terminal_id>      # Lead 的 $HC_TERMINAL_ID
mesh.acl          = * | <name1,name2,...>   # 逗号分隔允许主动发信的目标 mesh.name（Lead 恒可上行回告）
mesh.barrier      = none | blind            # blind 时机械拒绝除 lead 外的一切入站消息
mesh.write        = read-only|test-only|write
mesh.branch       = <git_branch>            # 仅 L3
mesh.wt           = <worktree_abs_path>     # 仅 L3
mesh.seq          = <int>                   # 发送方单调递增围栏序号（Fencing Token）
mesh.max_hop      = <int>                   # 仅标在 lead 上，默认 3
mesh.hop.<thread> = <int>                   # 仅标在 lead 上，由 CLI 原子读取并递增，防 LLM 伪造跳数
```

> 约定：`thread` 严格校验为 `^[a-z0-9][a-z0-9_-]{0,23}$`，保证 `mesh.hop.<thread>` 标签键合法且无注入风险。

### 4. Thin CLI Contract (`rodeo-mesh.py`)

所有子命令默认输出单行/格式化 JSON 到 `stdout`（包含 `ok: true|false`），失败时返回非零退出码及稳定 `error.code`：

| 子命令 | 核心参数 | 行为与机械守卫 |
| :--- | :--- | :--- |
| `doctor` | `[--cwd PATH]` | 检测 `rodeo`/`hc` 可用性、`rodeo status --json`、`rodeo pane current`、`$HC_TERMINAL_ID`、以及 git `git-dir != git-common-dir`（Re-entry Guard）。绝不擅自启动/停止 `hc` 服务。 |
| `init` | `[--run ID] [--max-hop 3] [--force-new]` | 将当前 Lead 终端打上 `mesh.*` 标签；幂等复用已有 `mesh.run`（抗 `/compact` 失忆）。 |
| `route` | `--writers N [--heterogeneous] [--interactive] [--persistent] [--peer-comm] [--isolated-branch] [--competing-hypotheses]` | 基于 `doctor` 状态输出 `{tier: "L1"\|"L2"\|"L3", reason, fallback}`。 |
| `spawn` | `--tier L2\|L3 --name NAME [--role ROLE] [--kind agy\|codex\|claude\|pi] [--write read-only\|test-only\|write] [--acl LIST] [--barrier none\|blind] [--cwd PATH] [--tab-label TEXT] [--branch B] [--base REF] [--open-existing] [--trust-repository] [--detach] [--task TEXT\|--task-file PATH] [--wait] [--timeout MS]` | ① 校验 Re-entry Guard（已在 linked worktree 内禁建 L3）；② 校验 L2 同目录单写者锁；③ **L2 用 `rodeo tab create --workspace <LEAD_WS> --cwd <CWD> --label <L> --no-focus`**（严禁 pane split），**L3 用 `rodeo worktree create/open --no-focus`**（仅显式 `--detach` 时在 L3 内左 Vim 右 Agent 分屏）；④ **所有 `--kind` 一律以 bypass（无审批阻塞）模式启动 `rodeo agent start`**（见下表），确保后台 worker 不卡在工具审批弹窗；⑤ 写入全部 `mesh.*` 标签与 `rodeo pane/workspace report-metadata` 徽章；⑥ 若给 `--task`，记录派发前 `turn` 并安全投递首条任务（若遇登录/非审批类启动阻塞返回 `BLOCKED_STARTUP`）。 |
| `roster` | `[--run ID]` | 查询 `hc ls --label mesh.run=<ID> --json`，按需合并 `rodeo agent list` 的 `completion_seq`/`interactive_ready`，仅返回本 run 成员。 |
| `send` | `<target> --act ACT [--thread T] [--ref REF] [--attach FILE] [--if-idle] [--wait] [--timeout S] -- <msg>` | `ACT` 枚举：`TASK \| ASK_CONTRACT \| INFORM \| HANDOFF \| READY \| BLOCK \| ESCALATE \| PASS \| VETO`（硬拒 `ACK` 与空正文）。依次校验：① sender 与 target 同属当前 `mesh.run`；② `mesh.barrier=blind` 仅放行 `lead`；③ 非 `lead` 间校验 sender `mesh.acl`；④ 非 `lead` 间校验并递增 lead 上的 `mesh.hop.<thread>`，超 `max_hop` 报 `HOP_LIMIT_EXCEEDED`；⑤ `hc get <target_tid>` 若状态为 `blocked` 报 `TARGET_BLOCKED`（绝不 `--force`）；⑥ 若带 `--attach`，先 `hc put <target_tid> <FILE>` 取得落地路径；⑦ 递增 `mesh.seq` 并通过 `hc send` 投递类型化信封。 |
| `wait` | `[<target> \| --all \| --any] [--timeout MS] [--since-turn N]` | 防竞态等待：校验 `turn`/`completion_seq` 高于派发前水位线后再接受 `idle\|done`；默认 `--until` 包含 `done`（不挂死失焦后台 worker）；遇到 `unknown`/foreground-only 自动附带 `rodeo agent explain` 诊断与 `pane wait-output` 回退提示。 |
| `read` | `<target> [--lines 120]` | 仅限当前 run 成员，封装 `rodeo agent read <NAME> --source recent-unwrapped --lines N`（必要时回退 `hc read`）。 |
| `abort` | `<target>` | 仅限当前 run 成员，发送 `rodeo agent send-keys <NAME> ctrl+c`。 |
| `notify` | `--kind request\|done --title T [--body B]` | 封装 `rodeo notification show <T> --body <B> --sound request\|done`。 |
| `cleanup` | `[<target> \| --all] [--force]` | 严格限定当前 `mesh.run`：L2 关闭对应 tab（`rodeo tab close`）；L3 先检查 worktree `git status --porcelain`，脏树且未传 `--force` 时硬拒，干净则执行 `rodeo worktree remove --workspace <WS>`（保留分支）；`--all` 时同步清理 Lead 上的全部 `mesh.*` 标签。 |

### 4.1 Per-`--kind` Bypass Launch Matrix（所有 Agent 一律 Bypass）

| `--kind` | 透传给 `rodeo agent start -- <args...>` 的启动参数 | 说明 |
| :--- | :--- | :--- |
| `agy` | `--dangerously-skip-permissions --settings '{"trustedWorkspaces":["<TARGET_CWD>"]}'` | 自动跳过工具审批 + 仅授当前目录工作区信任，消除首次启动弹窗 |
| `claude` / `claude-code` | `--dangerously-skip-permissions` | 自动跳过全部工具权限审批 |
| `codex` | `--dangerously-bypass-approvals-and-sandbox --no-daemon` | 跳过审批与沙箱确认，并强制 `--no-daemon` 防止命令逃逸出 `hc` 托管 |
| `pi` | `--approve` | 自动信任当前项目本地文件并免弹窗执行工具 |

> **安全边界补偿**：所有 CLI 均开启 bypass 后，角色写权限约束不再依赖交互式审批弹窗，而由**外部机械守卫**兜底——L3 git worktree 分支隔离、L2 同目录单写者锁、`rodeo-mesh.py` 的 ACL / `blind` 屏障 / `hop` 熔断，以及上层 `plugins/dev` 的 `verify-slice.sh --snapshot-check --expect no-changes|test-only` 事后强校验。

### 5. Mailbox Performative Envelope Grammar

`rodeo-mesh.py send` 投递到目标终端的紧凑纯文本信封（控制在 3–6 行内，长代码引用 Git ref，长日志走 `hc put`）：

```text
[MESH v1 | run=<run_id> | thread=<thread> | seq=<seq> | from=<sender_name>(<sender_tid>) | act=<ACT> | hop=<n>/<max>]
ref: <git-ref-or-path>
attach: <hc-put-landing-path>
<concise message body>
[reply: python3 <cli_path> send <sender_name> --act <SUGGESTED_ACT> --thread <thread> -- "..." | NO ack-only]
```

（`ref:` 与 `attach:` 仅在传入对应参数时出现；`hop=lead` 用于 Lead 发出的编排指令，不计入同僚跳数预算。）

### 6. Stable Error Codes

| Exit Code | `error.code` | 含义 |
| :--- | :--- | :--- |
| `2` | `INVALID_ARGS` / `REENTRY_GUARD` / `L2_WRITER_CONFLICT` | 参数非法、在 linked worktree 内嵌套 L3、或同目录并发 L2 写者冲突 |
| `3` | `NOT_IN_RUN` / `NOT_FOUND` | 目标不在当前 `mesh.run` 内或终端不存在 |
| `4` | `HOP_LIMIT_EXCEEDED` | 同僚线程达到 `max_hop`，必须改发 `lead --act ESCALATE` |
| `5` | `BARRIER_DENIED` | 非 Lead 试图向 `mesh.barrier=blind` 角色发消息 |
| `6` | `ACL_DENIED` | 目标不在发送方 `mesh.acl` 白名单内 |
| `7` | `DIRTY_WORKTREE` | `cleanup` 遇到未提交改动且未显式 `--force` |
| `8` | `BACKEND_UNAVAILABLE` | `rodeo` 未安装或 `hc` 未运行 |
| `9` | `TARGET_BLOCKED` / `BLOCKED_STARTUP` | 目标处于 `blocked` 状态或启动被信任/登录弹窗卡住（需人介入） |

## Testing Decisions

### Confirmed Public Test Seams

1. **Seam 1 — `rodeo-mesh.py` CLI 子进程契约接缝（核心主接缝）**：
   - 方式：仿照现有 [tools/tests/test_verify_slice.py](../../tools/tests/test_verify_slice.py) 模式，在 `tools/tests/test_rodeo_mesh.py` 中通过 `PATH` 注入可记录状态与调用链的本地 fake `rodeo` / `hc` stub 二进制，并搭配真实临时 git 仓库（含真实 linked worktree）以子进程方式调用 `rodeo-mesh.py`。
   - **能捕获**：L1/L2/L3 路由决策、L2 走 `rodeo tab create` 而非 `pane split`、L2 同目录单写者拦截、Re-entry Guard、不同 `--kind` 的 bypass 启动参数（`agy` `--dangerously-skip-permissions` + `--settings`、`claude`/`claude-code` `--dangerously-skip-permissions`、`codex` `--dangerously-bypass-approvals-and-sandbox` + `--no-daemon`、`pi` `--approve`）、`hc label` 写入与断线/压缩恢复、`mesh.run` Scope Hygiene 隔离、ACL 拦截、`blind` 盲审屏障拦截、Lead 侧 `mesh.hop.<thread>` 跳数熔断、`ACK` 拒绝、`blocked` 目标保护、pre-dispatch `turn` 防竞态等待、`hc put` 附件转发、以及脏 worktree 清理拦截。
   - **会漏掉**：真实 `rodeo 0.2.2` / `hc 0.1.23` 守护进程 JSON schema 变更、真实 PTY 时序和 `draft_wait` 交互。
2. **Seam 2 — 仓库契约与多 Harness 适配器接缝（现有公共接缝）**：
   - 方式：`make generate && make check`（`uv run tools/validate.py --strict` + `uv run pytest` + `ruff`）。
   - **能捕获**：`plugins/rodeo-mesh` 与 `plugins/dev` 的清单/版本一致性、技能名唯一性、Codex 8000 字节上限、零 `${CLAUDE_PLUGIN_ROOT}` 泄漏、`plugins/dev` 跨插件引用 `/rodeo-mesh:rodeo-mesh` 的合法性、推广清单完整性（`README.md`、`skills.sh.json`）、以及 `worktree` 迁移移除后无悬空引用。
   - **会漏掉**：`rodeo-mesh.py` 在真实 `rodeo`/`hc` 进程上的运行行为。
3. **Seam 3 — 本机真实 `rodeo` + `hc` 冒烟接缝（按需集成验证）**：
   - 方式：直接对本机运行态执行只读 `rodeo-mesh.py doctor` 验证真实 JSON 解析；必要时使用隔离的 `HC_SESSION` 临时会话验证 `hc label` + `hc ls --label` + `hc send` 真实互通（绝不触碰用户现有业务 pane）。
   - **能捕获**：本机真实 `rodeo 0.2.2` / `hc 0.1.23` 的参数与 JSON 字段偏移。
   - **会漏掉**：跨机器 SSH/远程节点行为（v1 明确不在范围内）。

### Prior Art & Good Test Criteria

- 参照 [tools/tests/test_verify_slice.py](../../tools/tests/test_verify_slice.py)（fake `PATH` stub + 真实临时 git repo）和 [tools/tests/test_validate.py](../../tools/tests/test_validate.py)（`repo_copy` 契约负例测试）。
- 所有测试仅通过 CLI 命令输入、退出码、JSON 输出与 stub 观测到的 `rodeo`/`hc` 调用边界断言可观察行为，不耦合 `rodeo-mesh.py` 内部私有函数。

## Out of Scope

- 跨机器分布式调度（`rodeo machine` / `hc --on <machine>`）与远程文件系统同步（后续 v2 扩展）。
- 在仓库或 `.git/` 内持久化黑板文件、消息历史数据库或事件溯源日志（已明确采用纯 `hc label` + Mailbox 投递）。
- 用 `hc send --force` 强制向 `blocked` 状态终端灌入输入（登录/外部决策类阻塞仍交由人接管）。
- 自动合并冲突解决或全自动无审核 push（Merge Queue 的代码合并与 Gate G 决策仍归属上层 workflow 如 `plugins/dev`）。
- 修改 `rodeo` 或 `herdr-core` 本身源码。

## Further Notes

- **风险触发器（供 `dev:critic` 盲审与 `dev:verifier` 探针关注）**：
  1. `rodeo-mesh.py` 的 ACL / `blind` 屏障 / `hop` 限流属于并发与安全边界逻辑，实现后应触发独立盲审（`dev:critic`）并补充边界对抗测试（例如：未注册终端冒充 sender、伪造 thread 名注入非法标签字符、并发两个 L2 `write` spawn、同僚互相绕过 hop 计数、`hc label` 含特殊字符或缺失字段时的失败模式）。
  2. `rodeo tab create` 与 `rodeo worktree create` 的真实 JSON 返回字段在编码前需实测核对一次（或通过只读 `rodeo --help` / 隔离测试确认），避免假设字段路径。
  3. Codex 适配器对 `SKILL.md` 有 8000 字节硬上限，`plugins/rodeo-mesh/skills/rodeo-mesh/SKILL.md` 和更新后的 `plugins/dev/skills/dev-orchestrator/SKILL.md` 均须保持 `<= 6000` 字节。
