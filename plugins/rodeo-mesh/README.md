# rodeo-mesh

Standalone, domain-agnostic **Supervised Multi-Agent Collaboration Runtime** built on `rodeo` and `herdr-core` (`hc`) for **Claude Code**, **Codex**, **Pi**, and **Antigravity (AGY)**.

## Skills (1)

- **[rodeo-mesh](./skills/rodeo-mesh/SKILL.md)**: dynamic L1 (subagent) → L2 (`rodeo` tab, no pane split) → L3 (`rodeo` worktree) routing, zero-blackboard `hc label` live roster, unified pure-Mailbox peer messaging (`hc send` / `hc put`), mechanical ACL / `blind` information barrier / `hop` budget enforcement, and uniform bypass launch across `agy`, `codex`, `claude`, and `pi` via bundled `scripts/rodeo-mesh.py`.

## Design Highlights

- **Zero repo / `.git` blackboard files**: run roster and coordination state live exclusively in `hc` terminal labels (`hc ls --label mesh.run=<id> --json`), surviving Lead context compaction without polluting `git status` or workspace snapshots.
- **L1 → L2 (Tab) → L3 (Worktree) execution ladder**: stay in host-native subagents for lightweight work; escalate to a dedicated `rodeo` tab for heterogeneous or persistent interactive specialists (single writer per directory); escalate to linked `rodeo` worktrees for parallel writers or competing hypotheses.
- **Unified Mailbox protocol**: all L2 and L3 agents communicate through `rodeo-mesh.py send`, which mechanically enforces Scope Hygiene, outbound ACLs, clean-room `blind` review barriers, Lead-side hop budgets, anti-`ACK` rules, and `blocked`-target guards.
- **Uniform bypass execution**: every spawned CLI runs non-interactively without tool-approval prompts (`agy` `--dangerously-skip-permissions` + single-dir `trustedWorkspaces`, `claude` `--dangerously-skip-permissions`, `codex` `--dangerously-bypass-approvals-and-sandbox --no-daemon`, `pi` `--approve`).
