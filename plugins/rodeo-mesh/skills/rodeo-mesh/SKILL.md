---
name: rodeo-mesh
description: >-
  Supervised multi-agent collaboration runtime over rodeo and herdr-core (hc).
  Automatically routes work across L1 (native subagent), L2 (rodeo tab, no pane
  split), and L3 (rodeo worktree), manages a zero-blackboard hc-label roster,
  enforces ACL/blind-barrier/hop-capped pure Mailbox peer messaging, and launches
  agy/codex/claude/pi workers in bypass mode. Activate for multi-agent teams,
  heterogeneous CLI collaboration, isolated worktree slices, or peer messaging.
---

# Rodeo Multi-Agent Mesh

> Domain-agnostic execution and peer-messaging substrate. Always drive `rodeo` and `hc` through `scripts/rodeo-mesh.py` (in this skill's directory) so Scope Hygiene, ACLs, blind barriers, hop limits, and fencing watermarks are enforced mechanically. Full CLI contract, label schema, and pitfall guards live in `references/protocol.md` (in this skill's directory).

## 1. Execution Ladder (L1 → L2 Tab → L3 Worktree)

Choose the cheapest sufficient substrate with `python3 <skill-dir>/scripts/rodeo-mesh.py route ...`:

| Tier | Substrate | When to choose | Hard rule |
|------|-----------|----------------|-----------|
| **L1** | Host-native subagent | Lightweight exploration, single-writer quick fix, same-harness one-shot blind review | Zero terminal overhead; do not spawn `rodeo` panes unnecessarily |
| **L2** | `rodeo` **Tab** (`--tier L2`) | Heterogeneous CLI (`agy`/`codex`/`claude`/`pi`), persistent/interactive specialist, human `attach --takeover`, or long verification **without** concurrent code writers | **Always a new Tab — never split panes.** At most 1 live `write` actor per `cwd` (CLI enforces `L2_WRITER_CONFLICT`) |
| **L3** | `rodeo` **Worktree** (`--tier L3`) | Parallel writers on disjoint paths, competing hypotheses, or isolated feature branch | Blocked inside linked worktrees (`REENTRY_GUARD`). Optional `--detach` (Vim left, agent right) is L3-only and explicit-opt-in |

- **Backend guard**: run `doctor` first. If `rodeo` is installed but `hc` is stopped (`hc_running: false`), ask the user whether to start `hc` or approve native fallback (`git worktree` / L1 subagent); never silently bypass `rodeo` or start/stop `hc` unprompted.

## 2. Core Invariants

1. **Zero Blackboard Files**: never create scratch/blackboard files in the repository or `.git/`. Roster, ACLs, hop counters, and fencing turns live strictly in `hc label` (`mesh.run=<id>`) and survive Lead `/compact` or restart (`init` is idempotent; `roster` recovers live members).
2. **Unified Pure Mailbox**: all L2 and L3 communication goes through `rodeo-mesh.py send` (`hc send` under the hood). Pass large code context by **Git ref** (`--ref <branch-or-commit>`) and ephemeral non-git logs/artifacts via `--attach <file>` (`hc put`).
3. **Uniform Bypass Launch**: `rodeo-mesh.py spawn` launches every `--kind` in autonomous bypass mode so background workers never stall on tool-approval prompts (`agy`: `--dangerously-skip-permissions` + single-dir `trustedWorkspaces`; `claude`/`claude-code`: `--dangerously-skip-permissions`; `codex`: `--dangerously-bypass-approvals-and-sandbox --no-daemon`; `pi`: `--approve`). External guards (worktree isolation, L2 single-writer lock, ACL/blind barrier, and caller snapshot checks) preserve safety.
4. **Clean-Room Information Barrier**: pass `--barrier blind` for independent reviewers/critics. The CLI hard-rejects (`BARRIER_DENIED`) any non-Lead peer attempting to message a blind actor.
5. **Bounded Peer Choreography**: workers may message only peers in `--acl` (default `lead` only). Peer-to-peer threads share a Lead-authoritative hop cap (`--max-hop 3`); exceeding it fails with `HOP_LIMIT_EXCEEDED` and forces `send lead --act ESCALATE`. `ACK`-only messages are rejected to prevent ping-pong loops.
6. **Scope Hygiene & Safe Cleanup**: every command operates strictly on terminals carrying `mesh.run=<id>`. `cleanup` refuses dirty L3 worktrees unless `--force` is explicit, preserves git branches, and on `--all` clears `mesh.*` labels from Lead.

## 3. Standard Orchestration Loop

```bash
CLI="python3 <skill-dir>/scripts/rodeo-mesh.py"

# 1. Probe environment & register/recover Lead run
$CLI doctor
$CLI init                       # idempotent; recovers mesh.run after /compact

# 2. Decide tier & spawn L2 (tab) or L3 (worktree) bypass workers
$CLI route --writers 2
$CLI spawn --tier L3 --name w1-auth --role builder --kind claude \
  --branch feat/auth --acl lead,w2-api --task "..."
$CLI spawn --tier L2 --name critic-1 --role critic --kind codex \
  --write read-only --barrier blind

# 3. Inspect, message, wait (fenced), or intervene
$CLI roster
$CLI send w1-auth --act TASK --thread t1 --ref main -- "Implement auth seam"
$CLI wait --all --timeout 300000
$CLI read w1-auth --lines 120
$CLI notify --kind request --title "Blocked" --body "w1-auth needs decision"

# 4. Scoped cleanup after integration (keeps branches; checks dirty trees)
$CLI cleanup --all
```

Workers spawned into the mesh must include in their brief: their `mesh.name`, allowed `--acl` peers, the exact `$CLI send` command for `READY | BLOCK | ESCALATE` upward reports and bounded peer `ASK_CONTRACT | INFORM | HANDOFF` messages, and the Re-entry Guard (never spawn nested L3 worktrees).
