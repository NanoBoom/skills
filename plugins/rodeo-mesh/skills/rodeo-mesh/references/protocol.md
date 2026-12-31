# `rodeo-mesh` Protocol & CLI Reference

Companion reference for `plugins/rodeo-mesh/skills/rodeo-mesh/SKILL.md`. All operations run locally via `scripts/rodeo-mesh.py` (Python 3.11+ stdlib only, JSON stdout).

## 1. `hc label` Live Roster Schema (Zero Repo Files)

Every live terminal in a run carries `mesh.*` labels inside `herdr-core`, queried via `hc ls --label mesh.run=<id> --json`:

| Label | Example | Semantics |
|-------|---------|-----------|
| `mesh.run` | `skills-1230-a1b2` | Run-scoping key (`[a-z0-9][a-z0-9_-]{0,31}`); enforces Scope Hygiene globally |
| `mesh.name` | `lead`, `w1-auth`, `critic-1` | Unique actor address in run (`[a-z][a-z0-9_-]{0,31}`); also `rodeo` `$AGENT_NAME` |
| `mesh.role` | `lead`, `builder`, `critic`, `verifier`, `worker` | Domain-agnostic role tag |
| `mesh.tier` | `lead`, `L2`, `L3` | `L2` = new `rodeo` tab in Lead workspace; `L3` = linked `rodeo` worktree workspace |
| `mesh.kind` | `agy`, `codex`, `claude`, `claude-code`, `pi` | Interactive CLI harness |
| `mesh.pane` / `mesh.ws` / `mesh.tab` | `p...` / `sp...` / `tb...` | Bridges `rodeo` layout objects with `hc` `address` (`terminal_id`) |
| `mesh.lead` | `t12x` | Lead's `$HC_TERMINAL_ID` for unconditional upward reporting |
| `mesh.acl` | `lead,w2-api` (or `*` on Lead) | Allowed outbound peer `mesh.name` list |
| `mesh.barrier` | `none` \| `blind` | When `blind`, only `lead` may send inbound messages (`BARRIER_DENIED` otherwise) |
| `mesh.write` | `read-only` \| `test-only` \| `write` | At most 1 live L2 `write` actor per `cwd` (`L2_WRITER_CONFLICT` otherwise) |
| `mesh.branch` / `mesh.wt` / `mesh.cwd` | `feat/auth` / `/abs/path` | L3 worktree branch & path; `mesh.cwd` records canonical L2 checkout scope for single-writer enforcement |
| `mesh.seq` / `mesh.dispatched_turn` / `mesh.dispatched_cseq` | `4` / `2` / `2` | Monotonic outbound sequence & pre-dispatch fencing watermarks (`turn` + `completion_seq`) |
| `mesh.max_hop` / `mesh.hop.<thread>` | `3` / `2` | Authoritative hop budget stored on Lead terminal (`thread` matches `[a-z0-9][a-z0-9_-]{0,23}`) |

## 2. Per-`--kind` Bypass Launch Matrix

`rodeo-mesh.py spawn` launches every worker without tool-approval prompts:

| `--kind` | Passed after `--` to `rodeo agent start` | Notes |
|----------|------------------------------------------|-------|
| `agy` | `--dangerously-skip-permissions --settings '{"trustedWorkspaces":["<CWD>"]}'` | Skips tool approvals + trusts only this target directory |
| `claude` / `claude-code` | `--dangerously-skip-permissions` | Skips all tool permission prompts |
| `codex` | `--dangerously-bypass-approvals-and-sandbox --no-daemon` | Skips approvals/sandbox; `--no-daemon` keeps commands inside `hc` |
| `pi` | `--approve` | Trusts project-local files for the run without prompting |

If startup still stalls on a login or external UI dialog (`agent_not_ready`), `spawn` keeps the `mesh.*` labels for scoped cleanup, reads 80 unwrapped lines, and exits `9` (`BLOCKED_STARTUP`) for human intervention.

## 3. Mailbox Performative Envelope

`rodeo-mesh.py send` delivers a compact envelope via `hc send` (never `--force` into `blocked` targets):

```text
[MESH v1 | run=<run> | thread=<thread> | seq=<seq> | from=<name>(<tid>) | act=<ACT> | hop=<n>/<max>|lead]
ref: <git-ref-or-path>
attach: <hc-put-landing-path>
<concise message body>
[reply: python3 <cli> send <name> --act <SUGGESTED_ACT> --thread <thread> -- "..." | NO ack-only]
```

- **Allowed `--act` values**: `TASK`, `ASK_CONTRACT`, `INFORM`, `HANDOFF`, `READY`, `BLOCK`, `ESCALATE`, `PASS`, `VETO`.
- **Rejected**: `ACK` and empty bodies (exit `2`, `INVALID_ARGS`) to stop infinite LLM courtesy loops.
- **Large payloads**: commit/stage or reference a git ref with `--ref <ref>` (local worktrees share the git object store) or attach a non-git file with `--attach <file>` (`hc put`).

## 4. Subcommand Quick Reference

```bash
CLI="python3 <skill-dir>/scripts/rodeo-mesh.py"

$CLI doctor [--cwd PATH]
$CLI init [--run ID] [--max-hop 3] [--force-new]
$CLI route --writers N [--heterogeneous] [--interactive] [--persistent] [--peer-comm] [--isolated-branch] [--competing-hypotheses]
$CLI roster [--run ID]
$CLI spawn --tier L2|L3 --name NAME [--role ROLE] [--kind agy|codex|claude|claude-code|pi] \
  [--write read-only|test-only|write] [--acl LIST] [--barrier none|blind] \
  [--cwd PATH] [--tab-label TEXT] [--branch B] [--base REF] [--open-existing] \
  [--trust-repository] [--detach] [--task TEXT | --task-file PATH] [--wait] [--timeout MS]
$CLI send <target> --act ACT [--thread T] [--ref REF] [--attach FILE] [--if-idle] [--wait] [--timeout SEC] -- "<msg>"
$CLI wait [<target> | --all | --any] [--timeout MS] [--since-turn N]
$CLI read <target> [--lines 120]
$CLI abort <target>
$CLI notify --kind request|done --title TITLE [--body BODY]
$CLI cleanup [<target> | --all] [--force] [--trust-repository]
```

## 5. Exit Codes & Pitfall Guards

| Exit | `error.code` | Action |
|------|--------------|--------|
| `2` | `INVALID_ARGS` / `INVALID_STATE` / `REENTRY_GUARD` / `L2_WRITER_CONFLICT` | Fix args/corrupted labels; never nest L3 inside a linked worktree; escalate overlapping L2 writer to L3 |
| `3` | `NOT_IN_RUN` / `NOT_FOUND` | Check `$CLI roster`; never operate on panes or `--run` scopes outside caller's `mesh.run` |
| `4` | `HOP_LIMIT_EXCEEDED` | Stop peer back-and-forth and `send lead --act ESCALATE` |
| `5` | `BARRIER_DENIED` | `mesh.barrier=blind` blocks non-Lead `send` and blocks `blind` peers from `read`ing peer transcripts |
| `6` | `ACL_DENIED` | Target outside `mesh.acl`, or non-Lead attempting Lead-only ops (`spawn`, `abort`, `cleanup`, active `init`) |
| `7` | `DIRTY_WORKTREE` | Inspect uncommitted/unverifiable files before retrying `cleanup --force` |
| `8` | `BACKEND_UNAVAILABLE` / `WAIT_TIMEOUT` | Ask user to start `hc` / approve fallback, or inspect stalled worker with `$CLI read` |
| `9` | `TARGET_BLOCKED` / `BLOCKED_STARTUP` | Run `$CLI read <target>` and alert user via `$CLI notify --kind request` |

- **Unfocused `done` workers**: `wait` intentionally omits `--until` on `rodeo agent wait` so `done` is included; when `source_authority` is `foreground`-only (`unknown`), `wait` returns a `rodeo pane wait-output` fallback hint.
- **Detach mode (`--detach`, L3 only)**: opens `vim` on the left pane and the worker on the right split, sends async prompt, reports coordinates, and stops without waiting or polling.
- **Human-in-the-loop takeover**: `hc send` honors `draft_wait` while a human types; humans can attach anytime with `rodeo agent attach <name> --takeover`.
