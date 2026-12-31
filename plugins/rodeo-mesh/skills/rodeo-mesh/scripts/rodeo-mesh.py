#!/usr/bin/env python3
"""Thin CLI wrapper for rodeo + herdr-core (hc) supervised multi-agent mesh.

Zero external dependencies (Python 3.11+ stdlib only). Stores run roster and
coordination metadata strictly in `hc label` (zero repo or .git files) and
delivers all inter-agent communication over unified Mailbox (`hc send` / `hc put`).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RUN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
AGENT_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
THREAD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")

EXIT_INVALID = 2
EXIT_NOT_FOUND = 3
EXIT_HOP_LIMIT = 4
EXIT_BARRIER = 5
EXIT_ACL = 6
EXIT_DIRTY = 7
EXIT_BACKEND = 8
EXIT_BLOCKED = 9

MESH_LABEL_PREFIX = "mesh."
SUPPORTED_KINDS = ("agy", "codex", "claude", "claude-code", "pi")
WRITE_MODES = ("read-only", "test-only", "write")
BARRIER_MODES = ("none", "blind")
ALLOWED_ACTS = ("TASK", "ASK_CONTRACT", "INFORM", "HANDOFF", "READY", "BLOCK", "ESCALATE", "PASS", "VETO")
SUGGESTED_REPLY_ACT = {
    "TASK": "READY",
    "ASK_CONTRACT": "INFORM",
    "INFORM": "ESCALATE",
    "HANDOFF": "READY",
    "READY": "INFORM",
    "BLOCK": "INFORM",
    "ESCALATE": "TASK",
    "PASS": "INFORM",
    "VETO": "ESCALATE",
}


@dataclass
class MeshError(Exception):
    code: str
    message: str
    exit_code: int = EXIT_INVALID
    details: dict[str, Any] | None = None


def emit_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def emit_error(err: MeshError) -> int:
    body: dict[str, Any] = {"ok": False, "error": {"code": err.code, "message": err.message}}
    if err.details:
        body["error"]["details"] = err.details
    emit_json(body)
    print(f"error[{err.code}]: {err.message}", file=sys.stderr)
    return err.exit_code


def _parse_int(value: Any, *, field: str, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise MeshError("INVALID_STATE", f"corrupted integer metadata for {field}: {value!r}", EXIT_INVALID) from exc


def _resolve_cwd_arg(raw_cwd: str | None) -> Path:
    if not raw_cwd:
        return Path.cwd().resolve()
    path = Path(raw_cwd).expanduser()
    if not path.exists() or not path.is_dir():
        raise MeshError("INVALID_ARGS", f"--cwd directory does not exist: {raw_cwd}", EXIT_INVALID)
    return path.resolve()


@contextlib.contextmanager
def _run_lock(run_id: str) -> Iterator[None]:
    """Serialize read-modify-write label updates per run via OS temp lock (zero repo/.git files)."""
    lock_path = Path(tempfile.gettempdir()) / f"rodeo-mesh-{run_id}.lock"
    with lock_path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _run_cmd(
    argv: list[str],
    *,
    cwd: str | Path | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    if cwd is not None:
        cwd_path = Path(cwd)
        if not cwd_path.exists() or not cwd_path.is_dir():
            raise MeshError("INVALID_ARGS", f"working directory does not exist: {cwd}", EXIT_INVALID)
    try:
        proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise MeshError("BACKEND_UNAVAILABLE", f"required executable not found: {argv[0]}", EXIT_BACKEND) from exc
    except OSError as exc:
        raise MeshError(
            "COMMAND_FAILED", f"failed executing {argv[0]} in {cwd or os.getcwd()}: {exc}", EXIT_BACKEND
        ) from exc
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise MeshError("COMMAND_FAILED", f"{' '.join(argv)} failed ({proc.returncode}): {detail}", EXIT_BACKEND)
    return proc


def run_rodeo(args: list[str], *, cwd: str | Path | None = None, allow_fail: bool = False) -> tuple[int, Any, str]:
    proc = _run_cmd(["rodeo", *args], cwd=cwd)
    data: Any = {}
    if proc.stdout.strip():
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = {"raw": proc.stdout}
    if proc.returncode != 0 and not allow_fail:
        err_obj = data.get("error") if isinstance(data, dict) else None
        if not err_obj and proc.stderr.strip():
            try:
                err_obj = json.loads(proc.stderr).get("error")
            except json.JSONDecodeError:
                err_obj = None
        if isinstance(err_obj, dict):
            code = str(err_obj.get("code", "RODEO_ERROR"))
            msg = str(err_obj.get("message", proc.stderr.strip() or proc.stdout.strip()))
            raise MeshError(code, msg, EXIT_BACKEND)
        raise MeshError(
            "RODEO_ERROR",
            f"rodeo {' '.join(args)} failed ({proc.returncode}): {(proc.stderr or proc.stdout).strip()}",
            EXIT_BACKEND,
        )
    return proc.returncode, data, proc.stderr


def run_hc(args: list[str], *, cwd: str | Path | None = None, allow_fail: bool = False) -> tuple[int, Any, str]:
    proc = _run_cmd(["hc", *args], cwd=cwd)
    data: Any = {}
    if proc.stdout.strip():
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = {"raw": proc.stdout}
    if proc.returncode != 0 and not allow_fail:
        msg = (proc.stderr or proc.stdout).strip()
        if proc.returncode == 3:
            raise MeshError("NOT_FOUND", msg or "hc terminal not found", EXIT_NOT_FOUND)
        if proc.returncode == 9:
            raise MeshError("TARGET_BLOCKED", msg or "hc target terminal is blocked", EXIT_BLOCKED)
        if proc.returncode == 10:
            raise MeshError("STATUS_MISMATCH", msg or "hc target status mismatch", EXIT_BLOCKED)
        raise MeshError("HC_ERROR", f"hc {' '.join(args)} failed ({proc.returncode}): {msg}", EXIT_BACKEND)
    return proc.returncode, data, proc.stderr


def extract_terminal_state(term: dict[str, Any], fallback: str = "unknown") -> str:
    status = term.get("status")
    if isinstance(status, dict):
        st = status.get("state")
        if st:
            return str(st)
    elif isinstance(status, str) and status:
        return status
    return fallback


def git_worktree_info(cwd: Path) -> dict[str, Any]:
    top = _run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
    if top.returncode != 0:
        return {"in_git_repo": False, "repo_root": str(cwd.resolve()), "in_linked_worktree": False}
    repo_root = Path(top.stdout.strip()).resolve()
    git_dir_p = _run_cmd(["git", "rev-parse", "--git-dir"], cwd=repo_root)
    common_dir_p = _run_cmd(["git", "rev-parse", "--git-common-dir"], cwd=repo_root)
    git_dir = (repo_root / git_dir_p.stdout.strip()).resolve()
    common_dir = (repo_root / common_dir_p.stdout.strip()).resolve()
    return {
        "in_git_repo": True,
        "repo_root": str(repo_root),
        "in_linked_worktree": git_dir != common_dir,
    }


def _canonical_write_scope(path_str: str) -> Path:
    path = Path(path_str).resolve()
    if path.is_dir():
        top = _run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=path)
        if top.returncode == 0 and top.stdout.strip():
            return Path(top.stdout.strip()).resolve()
    return path


def _paths_overlap(a: Path, b: Path) -> bool:
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def probe_doctor(cwd: Path) -> dict[str, Any]:
    rodeo_bin = shutil.which("rodeo")
    hc_bin = shutil.which("hc")
    rodeo_available = bool(rodeo_bin and hc_bin)
    hc_running = False
    inside_rodeo = False
    self_tid = os.environ.get("HC_TERMINAL_ID", "")
    self_pane_id = ""
    self_ws_id = ""
    self_tab_id = ""

    if rodeo_available:
        rc, status_data, _ = run_rodeo(["status", "--json"], allow_fail=True)
        if rc == 0 and isinstance(status_data, dict):
            server = status_data.get("server", {})
            hc_running = bool(server.get("running", False) or server.get("status") == "running")

    if rodeo_available and hc_running:
        rc, pane_data, _ = run_rodeo(["pane", "current"], allow_fail=True)
        if rc == 0 and isinstance(pane_data, dict):
            pane = pane_data.get("result", {}).get("pane", {})
            if isinstance(pane, dict) and pane.get("pane_id"):
                pane_tid = str(pane.get("terminal_id", ""))
                # Prefer exact match when HC_TERMINAL_ID is set (avoid unfocused background panes reading focused pane)
                if not self_tid or pane_tid == self_tid:
                    inside_rodeo = True
                    self_pane_id = str(pane.get("pane_id", ""))
                    self_ws_id = str(pane.get("workspace_id", ""))
                    self_tab_id = str(pane.get("tab_id", ""))
                    if not self_tid:
                        self_tid = pane_tid

    git_info = git_worktree_info(cwd)
    tiers = ["L1"]
    if rodeo_available and hc_running:
        tiers.extend(["L2", "L3"])

    return {
        "ok": True,
        "rodeo_available": rodeo_available,
        "hc_running": hc_running,
        "inside_rodeo": inside_rodeo,
        "in_git_repo": git_info["in_git_repo"],
        "repo_root": git_info["repo_root"],
        "in_linked_worktree": git_info["in_linked_worktree"],
        "self_terminal_id": self_tid,
        "self_workspace_id": self_ws_id,
        "self_tab_id": self_tab_id,
        "self_pane_id": self_pane_id,
        "available_tiers": tiers,
    }


def require_backend(cwd: Path) -> dict[str, Any]:
    info = probe_doctor(cwd)
    if not info["rodeo_available"]:
        raise MeshError("BACKEND_UNAVAILABLE", "rodeo and/or hc CLI not found on PATH", EXIT_BACKEND)
    if not info["hc_running"]:
        raise MeshError(
            "BACKEND_UNAVAILABLE",
            "rodeo is installed but herdr-core (hc) is not running; ask user to start hc or approve fallback",
            EXIT_BACKEND,
        )
    return info


def self_terminal(info: dict[str, Any]) -> dict[str, Any]:
    tid = info.get("self_terminal_id") or os.environ.get("HC_TERMINAL_ID", "")
    if not tid:
        raise MeshError(
            "NOT_IN_RUN",
            "HC_TERMINAL_ID is not set and current rodeo pane could not be resolved",
            EXIT_NOT_FOUND,
        )
    _, data, _ = run_hc(["get", tid, "--json"])
    if not isinstance(data, dict):
        raise MeshError("NOT_FOUND", f"unexpected hc get response for {tid}", EXIT_NOT_FOUND)
    return data


def resolve_run_context(explicit_run: str | None, info: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Resolve run_id and caller terminal, preventing cross-run --run spoofing."""
    me = self_terminal(info)
    me_run = str((me.get("labels") or {}).get("mesh.run", ""))
    if explicit_run:
        if not RUN_ID_RE.match(explicit_run):
            raise MeshError("INVALID_ARGS", f"invalid run id: {explicit_run!r}", EXIT_INVALID)
        if not me_run:
            raise MeshError(
                "NOT_IN_RUN",
                f"caller terminal {me.get('address')!r} is not registered in run {explicit_run!r}",
                EXIT_NOT_FOUND,
            )
        if explicit_run != me_run:
            raise MeshError(
                "NOT_IN_RUN",
                f"--run {explicit_run!r} conflicts with caller's active mesh.run {me_run!r}",
                EXIT_NOT_FOUND,
            )
        return explicit_run, me
    if not me_run:
        raise MeshError(
            "NOT_IN_RUN",
            "no active mesh.run label on current terminal; run `init` first",
            EXIT_NOT_FOUND,
        )
    return me_run, me


def list_run_terminals(run_id: str) -> list[dict[str, Any]]:
    """Query `hc ls --label mesh.run=<id> --json` and hydrate full terminal details via `hc get`.

    Real `hc 0.1.23` returns `{"hidden_finished", "machines", "terminals": [...]}` where each
    entry omits `labels` and uses a string `status`; hydrating via `hc get <addr> --json`
    gives the authoritative `labels` dict and structured `status`.
    """
    _, data, _ = run_hc(["ls", "--label", f"mesh.run={run_id}", "--json"])
    if isinstance(data, dict):
        raw_items = data.get("terminals", [])
    elif isinstance(data, list):
        raw_items = data
    else:
        raw_items = []

    hydrated: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        addr = str(item.get("address", ""))
        if not addr:
            continue
        if isinstance(item.get("labels"), dict):
            term = item
        else:
            rc, full, _ = run_hc(["get", addr, "--json"], allow_fail=True)
            if rc != 0 or not isinstance(full, dict):
                continue
            term = full
        if term.get("state", "live") != "live":
            continue
        if (term.get("labels") or {}).get("mesh.run") != run_id:
            continue
        hydrated.append(term)
    return hydrated


def _rodeo_target(term: dict[str, Any]) -> str:
    lb = term.get("labels") or {}
    pane = str(lb.get("mesh.pane", ""))
    if pane:
        return pane
    return str(lb.get("mesh.name", ""))


def _find_member_by_name(terms: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    for t in terms:
        if (t.get("labels") or {}).get("mesh.name") == name:
            return t
    return None


def _find_member_by_tid(terms: list[dict[str, Any]], tid: str) -> dict[str, Any] | None:
    for t in terms:
        if str(t.get("address", "")) == tid:
            return t
    return None


def _find_lead_terminal(terms: list[dict[str, Any]]) -> dict[str, Any]:
    for t in terms:
        if (t.get("labels") or {}).get("mesh.role") == "lead":
            return t
    raise MeshError("NOT_IN_RUN", "no live lead terminal registered in this run; run `init` first", EXIT_NOT_FOUND)


def _require_caller_member(terms: list[dict[str, Any]], caller_tid: str, run_id: str) -> dict[str, Any]:
    caller = _find_member_by_tid(terms, caller_tid)
    if caller is None:
        raise MeshError(
            "NOT_IN_RUN",
            f"caller terminal {caller_tid!r} is not a live member of run {run_id}",
            EXIT_NOT_FOUND,
        )
    return caller


def _require_lead_caller(terms: list[dict[str, Any]], caller_tid: str, run_id: str, action: str) -> dict[str, Any]:
    caller = _require_caller_member(terms, caller_tid, run_id)
    lb = caller.get("labels") or {}
    if lb.get("mesh.role") != "lead":
        raise MeshError(
            "ACL_DENIED",
            f"only lead may execute `{action}` (caller is {lb.get('mesh.name')!r}, role={lb.get('mesh.role')!r})",
            EXIT_ACL,
        )
    return caller


def format_member(term: dict[str, Any], agents_by_tid: dict[str, dict[str, Any]]) -> dict[str, Any]:
    labels = term.get("labels", {}) or {}
    tid = str(term.get("address", ""))
    agent_info = agents_by_tid.get(tid, {})
    acl_raw = str(labels.get("mesh.acl", "lead"))
    acl = ["*"] if acl_raw == "*" else [x for x in acl_raw.split(",") if x]
    fallback_state = str(agent_info.get("agent_status") or "unknown")
    return {
        "name": str(labels.get("mesh.name", "")),
        "role": str(labels.get("mesh.role", "worker")),
        "tier": str(labels.get("mesh.tier", "")),
        "kind": str(labels.get("mesh.kind", "")),
        "terminal_id": tid,
        "pane_id": str(labels.get("mesh.pane", agent_info.get("pane_id", ""))),
        "workspace_id": str(labels.get("mesh.ws", agent_info.get("workspace_id", ""))),
        "tab_id": str(labels.get("mesh.tab", agent_info.get("tab_id", ""))),
        "lead_terminal_id": str(labels.get("mesh.lead", "")),
        "cwd": str(labels.get("mesh.wt") or labels.get("mesh.cwd") or term.get("cwd", "")),
        "branch": str(labels.get("mesh.branch", "")),
        "write": str(labels.get("mesh.write", "")),
        "barrier": str(labels.get("mesh.barrier", "none")),
        "acl": acl,
        "state": extract_terminal_state(term, fallback=fallback_state),
        "turn": _parse_int(term.get("turn"), field="turn", default=0),
        "completion_seq": _parse_int(agent_info.get("completion_seq"), field="completion_seq", default=0),
        "interactive_ready": bool(agent_info.get("interactive_ready", False)),
        "seq": _parse_int(labels.get("mesh.seq"), field="mesh.seq", default=0),
    }


def _fetch_agent_completion_seq(rodeo_target: str) -> int:
    rc, data, _ = run_rodeo(["agent", "get", rodeo_target], allow_fail=True)
    if rc == 0 and isinstance(data, dict):
        ag = (data.get("result") or {}).get("agent")
        if isinstance(ag, dict):
            return _parse_int(ag.get("completion_seq"), field="completion_seq", default=0)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    emit_json(probe_doctor(cwd))
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = probe_doctor(cwd)
    if args.writers < 0:
        raise MeshError("INVALID_ARGS", "--writers must be >= 0", EXIT_INVALID)

    need_l3 = args.writers > 1 or args.isolated_branch or args.competing_hypotheses
    need_l2 = args.heterogeneous or args.interactive or args.persistent or args.peer_comm

    fallback: str | None = None
    if need_l3:
        tier = "L3"
        reason = "parallel writers, competing hypotheses, or isolated branch requires linked worktree isolation"
        if not info["rodeo_available"]:
            fallback = "native-git-worktree"
        elif not info["hc_running"]:
            fallback = "prompt-start-hc-or-native-git-worktree"
    elif need_l2:
        tier = "L2"
        reason = "heterogeneous CLI, interactive steering, persistence, or peer messaging fits an isolated rodeo tab"
        if not info["rodeo_available"]:
            fallback = "native-subagent"
        elif not info["hc_running"]:
            fallback = "prompt-start-hc-or-native-subagent"
    else:
        tier = "L1"
        reason = "single-writer lightweight task fits host-native subagent with minimal overhead"

    emit_json(
        {
            "ok": True,
            "tier": tier,
            "reason": reason,
            "fallback": fallback,
            "rodeo_ready": info["rodeo_available"] and info["hc_running"],
        }
    )
    return 0


def _generate_run_id(repo_root: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", Path(repo_root).name.lower()).strip("-") or "mesh"
    slug = slug[:12].rstrip("-") or "mesh"
    stamp = dt.datetime.now(dt.UTC).strftime("%m%d")
    suffix = secrets.token_hex(2)
    return f"{slug}-{stamp}-{suffix}"


def cmd_init(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    me = self_terminal(info)
    tid = str(me["address"])
    me_labels = me.get("labels") or {}
    existing_run = str(me_labels.get("mesh.run", ""))
    existing_role = str(me_labels.get("mesh.role", ""))

    if args.max_hop is not None and args.max_hop < 1:
        raise MeshError("INVALID_ARGS", "--max-hop must be >= 1", EXIT_INVALID)

    if existing_run and existing_role and existing_role != "lead" and not args.force_new:
        raise MeshError(
            "ACL_DENIED",
            f"non-lead member {me_labels.get('mesh.name')!r} cannot re-initialize active run {existing_run!r}; "
            "pass --force-new to start an independent run",
            EXIT_ACL,
        )

    if existing_run and not args.force_new and not args.run:
        run_id = existing_run
        reused = True
    else:
        run_id = args.run or _generate_run_id(info["repo_root"])
        if not RUN_ID_RE.match(run_id):
            raise MeshError("INVALID_ARGS", f"invalid run id: {run_id!r}", EXIT_INVALID)
        if existing_role and existing_role != "lead" and run_id == existing_run:
            raise MeshError(
                "ACL_DENIED",
                f"non-lead member {me_labels.get('mesh.name')!r} cannot target its own active run {run_id!r}",
                EXIT_ACL,
            )
        reused = bool(existing_run and run_id == existing_run and not args.force_new)

    with _run_lock(run_id):
        existing_members = list_run_terminals(run_id)
        others = [t for t in existing_members if str(t.get("address", "")) != tid]
        if others and not reused:
            raise MeshError(
                "ACL_DENIED",
                f"run {run_id!r} already has active member(s); cannot hijack or re-initialize as lead",
                EXIT_ACL,
            )

        if args.max_hop is not None:
            max_hop = args.max_hop
        elif reused:
            max_hop = _parse_int(me_labels.get("mesh.max_hop"), field="mesh.max_hop", default=3)
        else:
            max_hop = 3

        labels = [
            f"mesh.run={run_id}",
            "mesh.name=lead",
            "mesh.role=lead",
            "mesh.tier=lead",
            f"mesh.lead={tid}",
            "mesh.acl=*",
            "mesh.barrier=none",
            "mesh.write=write",
            f"mesh.max_hop={max_hop}",
        ]
        # Only set rodeo IDs when non-empty (an empty `key=` in `hc label` deletes existing labels!)
        if info["self_pane_id"]:
            labels.append(f"mesh.pane={info['self_pane_id']}")
        if info["self_workspace_id"]:
            labels.append(f"mesh.ws={info['self_workspace_id']}")
        if info["self_tab_id"]:
            labels.append(f"mesh.tab={info['self_tab_id']}")
        if not reused:
            labels.append("mesh.seq=0")
            for key in me_labels:
                if key.startswith("mesh.hop.") or key in ("mesh.dispatched_turn", "mesh.dispatched_cseq"):
                    labels.append(f"{key}=")

        run_hc(["label", tid, *labels])

    emit_json(
        {
            "ok": True,
            "run": run_id,
            "reused": reused,
            "lead_terminal_id": tid,
            "lead_pane_id": info["self_pane_id"] or str(me_labels.get("mesh.pane", "")),
            "lead_workspace_id": info["self_workspace_id"] or str(me_labels.get("mesh.ws", "")),
            "max_hop": max_hop,
        }
    )
    return 0


def cmd_roster(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, _ = resolve_run_context(args.run, info)
    terms = list_run_terminals(run_id)

    agents_by_tid: dict[str, dict[str, Any]] = {}
    rc, agent_data, _ = run_rodeo(["agent", "list"], allow_fail=True)
    if rc == 0 and isinstance(agent_data, dict):
        for a in agent_data.get("result", {}).get("agents", []):
            if isinstance(a, dict) and a.get("terminal_id"):
                agents_by_tid[str(a["terminal_id"])] = a

    members = [format_member(t, agents_by_tid) for t in terms]
    members.sort(key=lambda m: (0 if m["role"] == "lead" else 1, m["name"]))
    emit_json({"ok": True, "run": run_id, "count": len(members), "members": members})
    return 0


def bypass_args_for_kind(kind: str, target_cwd: str) -> list[str]:
    if kind == "agy":
        settings = json.dumps({"trustedWorkspaces": [target_cwd]}, separators=(",", ":"))
        return ["--dangerously-skip-permissions", "--settings", settings]
    if kind in ("claude", "claude-code"):
        return ["--dangerously-skip-permissions"]
    if kind == "codex":
        return ["--dangerously-bypass-approvals-and-sandbox", "--no-daemon"]
    if kind == "pi":
        return ["--approve"]
    raise MeshError("INVALID_ARGS", f"unsupported agent kind: {kind!r}", EXIT_INVALID)


def _extract_pane_from_workspace(ws_id: str, tab_id: str | None = None) -> dict[str, Any]:
    _, data, _ = run_rodeo(["pane", "list", "--workspace", ws_id])
    panes = data.get("result", {}).get("panes", []) if isinstance(data, dict) else []
    for pane in panes:
        if not isinstance(pane, dict):
            continue
        if tab_id is None or pane.get("tab_id") == tab_id:
            return pane
    raise MeshError("NOT_FOUND", f"could not resolve pane for workspace={ws_id} tab={tab_id}", EXIT_NOT_FOUND)


def _resolve_terminal_id(pane: dict[str, Any]) -> str:
    tid = str(pane.get("terminal_id", ""))
    if tid:
        return tid
    pid = str(pane.get("pane_id", ""))
    if not pid:
        raise MeshError("NOT_FOUND", "missing pane_id when resolving terminal_id", EXIT_NOT_FOUND)
    _, data, _ = run_rodeo(["pane", "get", pid])
    fetched = data.get("result", {}).get("pane", {}) if isinstance(data, dict) else {}
    tid = str(fetched.get("terminal_id", ""))
    if not tid:
        raise MeshError("NOT_FOUND", f"rodeo pane {pid} has no terminal_id", EXIT_NOT_FOUND)
    return tid


def _extract_worktree_path(res: dict[str, Any], root_pane: dict[str, Any]) -> str:
    wt_obj = res.get("worktree") or {}
    ws_wt = (res.get("workspace") or {}).get("worktree") or {}
    for candidate in (
        wt_obj.get("path"),
        wt_obj.get("checkout_path"),
        ws_wt.get("checkout_path"),
        root_pane.get("cwd"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return str(Path(candidate).resolve())
    raise MeshError("RODEO_ERROR", "rodeo worktree response missing checkout path", EXIT_BACKEND)


def _normalize_acl(raw_acl: str | None) -> str:
    if not raw_acl:
        return "lead"
    parts = [p.strip() for p in raw_acl.split(",") if p.strip()]
    ordered: list[str] = []
    if "lead" not in parts:
        ordered.append("lead")
    for p in parts:
        if p != "*" and not AGENT_NAME_RE.match(p):
            raise MeshError("INVALID_ARGS", f"invalid peer name in --acl: {p!r}", EXIT_INVALID)
        if p not in ordered:
            ordered.append(p)
    return ",".join(ordered)


def _read_plain_screen(pane_id: str, tid: str, *, lines: int) -> str:
    """Read terminal screen verbatim as plain text (without ANSI SGR codes or JSON-parsing)."""
    if pane_id:
        proc = _run_cmd(
            [
                "rodeo",
                "pane",
                "read",
                pane_id,
                "--source",
                "recent-unwrapped",
                "--lines",
                str(lines),
                "--format",
                "text",
            ]
        )
        if proc.returncode == 0:
            return proc.stdout
        proc2 = _run_cmd(
            [
                "rodeo",
                "agent",
                "read",
                pane_id,
                "--source",
                "recent-unwrapped",
                "--lines",
                str(lines),
                "--format",
                "text",
            ]
        )
        if proc2.returncode == 0:
            return proc2.stdout
    proc_hc = _run_cmd(["hc", "read", "--lines", str(lines), tid], check=True)
    return proc_hc.stdout


def cmd_spawn(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    if args.task and args.task_file:
        raise MeshError("INVALID_ARGS", "specify at most one of --task or --task-file", EXIT_INVALID)
    task_text: str | None = args.task
    if args.task_file:
        tf = Path(args.task_file).expanduser()
        if not tf.is_file():
            raise MeshError("INVALID_ARGS", f"--task-file does not exist: {args.task_file}", EXIT_INVALID)
        task_text = tf.read_text(encoding="utf-8")

    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    caller_tid = str(caller_term["address"])
    caller_labels = caller_term.get("labels") or {}

    if not AGENT_NAME_RE.match(args.name):
        raise MeshError("INVALID_ARGS", f"invalid agent name: {args.name!r}", EXIT_INVALID)
    if args.name == "lead":
        raise MeshError("INVALID_ARGS", "agent name 'lead' is reserved for the orchestrator", EXIT_INVALID)
    if not AGENT_NAME_RE.match(args.role or ""):
        raise MeshError("INVALID_ARGS", f"invalid --role: {args.role!r}", EXIT_INVALID)
    if args.role == "lead":
        raise MeshError("INVALID_ARGS", "role 'lead' is reserved for the orchestrator", EXIT_INVALID)
    if args.tier == "L2" and args.detach:
        raise MeshError(
            "INVALID_ARGS",
            "--detach is only supported for --tier L3 (L2 uses tabs, never pane splits)",
            EXIT_INVALID,
        )

    # Re-entry guard checks BOTH caller's actual process CWD, --cwd, and caller's L3 label
    actual_cwd_git = git_worktree_info(Path.cwd().resolve())
    if args.tier == "L3" and (
        actual_cwd_git["in_linked_worktree"] or info["in_linked_worktree"] or caller_labels.get("mesh.tier") == "L3"
    ):
        raise MeshError(
            "REENTRY_GUARD",
            "already inside a linked git worktree; run locally instead of spawning nested L3 worktrees",
            EXIT_INVALID,
        )
    if args.tier == "L3" and not args.branch:
        raise MeshError("INVALID_ARGS", "--branch is required when --tier L3", EXIT_INVALID)

    write_mode = args.write or ("write" if args.tier == "L3" else "read-only")
    acl_value = _normalize_acl(args.acl)
    target_cwd = str(Path(args.cwd or info["repo_root"]).resolve())

    with _run_lock(run_id):
        terms = list_run_terminals(run_id)
        lead_term = _require_lead_caller(terms, caller_tid, run_id, "spawn")
        lead_labels = lead_term.get("labels") or {}
        lead_tid = str(lead_term["address"])
        lead_ws = str(lead_labels.get("mesh.ws") or info["self_workspace_id"])

        for t in terms:
            if (t.get("labels") or {}).get("mesh.name") == args.name:
                raise MeshError(
                    "INVALID_ARGS", f"agent name {args.name!r} already exists in run {run_id}", EXIT_INVALID
                )

        if args.tier == "L2":
            if not lead_ws:
                raise MeshError(
                    "NOT_IN_RUN", "lead workspace_id is unknown; run inside rodeo or run `init`", EXIT_NOT_FOUND
                )
            if write_mode == "write":
                target_scope = _canonical_write_scope(target_cwd)
                for t in terms:
                    lb = t.get("labels") or {}
                    if lb.get("mesh.tier") == "L2" and lb.get("mesh.write") == "write":
                        other_raw = str(lb.get("mesh.cwd") or t.get("cwd") or "")
                        if other_raw and _paths_overlap(_canonical_write_scope(other_raw), target_scope):
                            raise MeshError(
                                "L2_WRITER_CONFLICT",
                                f"live L2 writer {lb.get('mesh.name')!r} already owns {target_scope}; "
                                "escalate to --tier L3",
                                EXIT_INVALID,
                            )
            tab_label = args.tab_label or f"{args.name} ({args.role})"
            _, tab_data, _ = run_rodeo(
                ["tab", "create", "--workspace", lead_ws, "--cwd", target_cwd, "--label", tab_label, "--no-focus"]
            )
            res = tab_data.get("result", {}) if isinstance(tab_data, dict) else {}
            tab_id = str((res.get("tab") or {}).get("tab_id", ""))
            pane = res.get("root_pane") or res.get("pane") or _extract_pane_from_workspace(lead_ws, tab_id or None)
            ws_id = lead_ws
            tab_id = tab_id or str(pane.get("tab_id", ""))
            agent_pane_id = str(pane["pane_id"])
            agent_tid = _resolve_terminal_id(pane)
            wt_path = ""
            branch = ""
        else:
            subcmd = "open" if args.open_existing else "create"
            wt_cmd = ["worktree", subcmd, "--cwd", info["repo_root"], "--branch", args.branch, "--no-focus"]
            if args.base and subcmd == "create":
                wt_cmd.extend(["--base", args.base])
            if args.trust_repository:
                wt_cmd.append("--trust-repository")
            _, wt_data, _ = run_rodeo(wt_cmd)
            res = wt_data.get("result", {}) if isinstance(wt_data, dict) else {}
            ws_id = str((res.get("workspace") or {}).get("workspace_id", ""))
            if not ws_id:
                raise MeshError("RODEO_ERROR", "rodeo worktree response missing workspace_id", EXIT_BACKEND)
            root_pane = res.get("root_pane") or _extract_pane_from_workspace(ws_id)
            wt_path = _extract_worktree_path(res, root_pane)
            target_cwd = wt_path
            branch = args.branch
            if args.detach:
                left_pane_id = str(root_pane["pane_id"])
                _, split_data, _ = run_rodeo(
                    ["pane", "split", "--pane", left_pane_id, "--direction", "right", "--cwd", wt_path, "--no-focus"]
                )
                split_pane = (split_data.get("result") or {}).get("pane", {}) if isinstance(split_data, dict) else {}
                run_rodeo(["pane", "run", left_pane_id, "vim"])
                pane = split_pane
            else:
                pane = root_pane
            tab_id = str(pane.get("tab_id", ""))
            agent_pane_id = str(pane["pane_id"])
            agent_tid = _resolve_terminal_id(pane)

        # Tag terminal immediately so Scope Hygiene and cleanup work even if agent start blocks
        labels = [
            f"mesh.run={run_id}",
            f"mesh.name={args.name}",
            f"mesh.role={args.role}",
            f"mesh.tier={args.tier}",
            f"mesh.kind={args.kind}",
            f"mesh.pane={agent_pane_id}",
            f"mesh.ws={ws_id}",
            f"mesh.lead={lead_tid}",
            f"mesh.acl={acl_value}",
            f"mesh.barrier={args.barrier}",
            f"mesh.write={write_mode}",
            f"mesh.cwd={target_cwd}",
            "mesh.seq=0",
        ]
        if tab_id:
            labels.append(f"mesh.tab={tab_id}")
        if branch:
            labels.append(f"mesh.branch={branch}")
        if wt_path:
            labels.append(f"mesh.wt={wt_path}")
        run_hc(["label", agent_tid, *labels])

    # Launch agent in bypass mode for all kinds
    extra_args = bypass_args_for_kind(args.kind, target_cwd)
    start_rc, start_data, start_err = run_rodeo(
        ["agent", "start", args.name, "--kind", args.kind, "--pane", agent_pane_id, "--", *extra_args],
        allow_fail=True,
    )
    if start_rc != 0:
        screen = _read_plain_screen(agent_pane_id, agent_tid, lines=80)
        err_msg = start_err.strip()
        if isinstance(start_data, dict) and isinstance(start_data.get("error"), dict):
            err_msg = str(start_data["error"].get("message", err_msg))
        raise MeshError(
            "BLOCKED_STARTUP",
            f"agent {args.name!r} did not become ready: {err_msg}",
            EXIT_BLOCKED,
            details={"name": args.name, "terminal_id": agent_tid, "pane_id": agent_pane_id, "screen": screen},
        )

    # Best-effort sidebar badges
    run_rodeo(
        [
            "pane",
            "report-metadata",
            agent_pane_id,
            "--source",
            "rodeo-mesh",
            "--token",
            f"role={args.role}",
            "--token",
            f"tier={args.tier}",
            "--token",
            "state=idle",
        ],
        allow_fail=True,
    )
    if args.tier == "L3":
        run_rodeo(
            [
                "workspace",
                "report-metadata",
                ws_id,
                "--source",
                "rodeo-mesh",
                "--token",
                f"run={run_id}",
                "--token",
                f"agent={args.name}",
            ],
            allow_fail=True,
        )

    dispatch_info: dict[str, Any] | None = None
    if task_text:
        _, pre_term, _ = run_hc(["get", agent_tid, "--json"])
        pre_turn = _parse_int((pre_term or {}).get("turn"), field="turn", default=0)
        pre_cseq = _fetch_agent_completion_seq(agent_pane_id)
        run_hc(["label", agent_tid, f"mesh.dispatched_turn={pre_turn}", f"mesh.dispatched_cseq={pre_cseq}"])
        prompt_cmd = ["agent", "prompt", agent_pane_id]
        if args.wait and not args.detach:
            prompt_cmd.extend(["--wait", "--timeout", str(args.timeout)])
        prompt_cmd.extend(["--", task_text])
        _, p_data, _ = run_rodeo(prompt_cmd)
        dispatch_info = {
            "dispatched": True,
            "pre_turn": pre_turn,
            "pre_completion_seq": pre_cseq,
            "waited": bool(args.wait and not args.detach),
            "raw": p_data,
        }

    _, final_term, _ = run_hc(["get", agent_tid, "--json"])
    agents_by_tid: dict[str, dict[str, Any]] = {}
    rc, a_data, _ = run_rodeo(["agent", "get", agent_pane_id], allow_fail=True)
    if rc == 0 and isinstance(a_data, dict):
        ag = (a_data.get("result") or {}).get("agent")
        if isinstance(ag, dict):
            agents_by_tid[agent_tid] = ag

    emit_json(
        {
            "ok": True,
            "run": run_id,
            "detach": bool(args.detach),
            "member": format_member(final_term, agents_by_tid),
            "dispatch": dispatch_info,
        }
    )
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    sender_tid = str(caller_term["address"])

    act = (args.act or "").strip().upper()
    if act == "ACK":
        raise MeshError(
            "INVALID_ARGS",
            "ACK-only messages are forbidden to prevent LLM ping-pong loops; "
            "reply only with actionable info or blockers",
            EXIT_INVALID,
        )
    if act not in ALLOWED_ACTS:
        raise MeshError("INVALID_ARGS", f"unsupported --act {act!r}; allowed: {', '.join(ALLOWED_ACTS)}", EXIT_INVALID)

    thread = args.thread or "main"
    if not THREAD_ID_RE.match(thread):
        raise MeshError("INVALID_ARGS", f"invalid --thread {thread!r} (expected {THREAD_ID_RE.pattern})", EXIT_INVALID)

    body = " ".join(args.message).strip()
    if not body:
        raise MeshError("INVALID_ARGS", "message body must not be empty", EXIT_INVALID)

    attach_src: Path | None = None
    if args.attach:
        attach_src = Path(args.attach).expanduser().resolve()
        if not attach_src.is_file():
            raise MeshError("INVALID_ARGS", f"--attach file not found: {attach_src}", EXIT_INVALID)

    hop_key = f"mesh.hop.{thread}"
    next_hop: int | None = None
    prev_hop = 0

    # Serialize guard evaluation + atomic label reservation under per-run lock (release before blocking hc send!)
    with _run_lock(run_id):
        terms = list_run_terminals(run_id)
        sender = _require_caller_member(terms, sender_tid, run_id)
        target = _find_member_by_name(terms, args.target)
        if target is None:
            raise MeshError(
                "NOT_IN_RUN", f"target {args.target!r} is not a live member of run {run_id}", EXIT_NOT_FOUND
            )

        sender_labels = sender.get("labels") or {}
        target_labels = target.get("labels") or {}
        sender_name = str(sender_labels.get("mesh.name", ""))
        target_name = str(target_labels.get("mesh.name", ""))
        sender_is_lead = sender_labels.get("mesh.role") == "lead" or sender_name == "lead"
        target_is_lead = target_labels.get("mesh.role") == "lead" or target_name == "lead"

        if target_name == sender_name:
            raise MeshError("INVALID_ARGS", "cannot send a mailbox message to yourself", EXIT_INVALID)

        # Guard 1: Clean-room blind information barrier
        if target_labels.get("mesh.barrier") == "blind" and not sender_is_lead:
            raise MeshError(
                "BARRIER_DENIED",
                f"target {target_name!r} has mesh.barrier=blind; only lead may deliver inputs to preserve blind review",
                EXIT_BARRIER,
            )

        # Guard 2: Outbound ACL (Lead is unrestricted; upward reporting to Lead is always allowed)
        if not sender_is_lead and not target_is_lead:
            raw_acl = str(sender_labels.get("mesh.acl", "lead"))
            allowed = [x.strip() for x in raw_acl.split(",") if x.strip()]
            if "*" not in allowed and target_name not in allowed:
                raise MeshError(
                    "ACL_DENIED",
                    f"sender {sender_name!r} is not allowed to message {target_name!r} (acl={raw_acl}); route via lead",
                    EXIT_ACL,
                )

        # Guard 3: Authoritative lead-side hop budget for peer-to-peer threads
        lead_term = _find_lead_terminal(terms)
        lead_tid = str(lead_term["address"])
        lead_labels = lead_term.get("labels") or {}
        max_hop = _parse_int(lead_labels.get("mesh.max_hop"), field="mesh.max_hop", default=3)
        is_peer_exchange = (not sender_is_lead) and (not target_is_lead)
        if is_peer_exchange:
            prev_hop = _parse_int(lead_labels.get(hop_key), field=hop_key, default=0)
            next_hop = prev_hop + 1
            if next_hop > max_hop:
                raise MeshError(
                    "HOP_LIMIT_EXCEEDED",
                    f"peer thread {thread!r} reached max hop budget ({prev_hop}/{max_hop}); "
                    "escalate to lead with --act ESCALATE",
                    EXIT_HOP_LIMIT,
                    details={"thread": thread, "current_hop": prev_hop, "max_hop": max_hop},
                )
            hop_display = f"{next_hop}/{max_hop}"
        else:
            hop_display = "lead"

        # Guard 4: Never stomp on a human-blocked terminal
        target_tid = str(target["address"])
        target_rodeo = _rodeo_target(target)
        _, fresh_target, _ = run_hc(["get", target_tid, "--json"])
        target_state = extract_terminal_state(fresh_target or {}, fallback="idle")
        if target_state == "blocked":
            raise MeshError(
                "TARGET_BLOCKED",
                f"target {target_name!r} ({target_tid}) is blocked; "
                "inspect with `read` and escalate to human instead of forcing input",
                EXIT_BLOCKED,
            )

        next_seq = _parse_int(sender_labels.get("mesh.seq"), field="mesh.seq", default=0) + 1
        pre_turn = _parse_int((fresh_target or {}).get("turn"), field="turn", default=0)
        pre_cseq = _fetch_agent_completion_seq(target_rodeo)

        # Commit monotonic seq, fencing watermark, and hop budget BEFORE hc send (prevents --wait backwards clobber!)
        run_hc(["label", sender_tid, f"mesh.seq={next_seq}"])
        run_hc(["label", target_tid, f"mesh.dispatched_turn={pre_turn}", f"mesh.dispatched_cseq={pre_cseq}"])
        if next_hop is not None:
            run_hc(["label", lead_tid, f"{hop_key}={next_hop}"])

    # Optional native file handoff via `hc put` (zero repo blackboard files)
    attached_path = ""
    try:
        if attach_src is not None:
            _, put_data, _ = run_hc(["put", target_tid, str(attach_src), "--json"])
            if isinstance(put_data, dict):
                attached_path = str(put_data.get("path") or put_data.get("raw", "")).strip()

        cli_self = str(Path(__file__).resolve())
        reply_act = SUGGESTED_REPLY_ACT.get(act, "INFORM")
        header = (
            f"[MESH v1 | run={run_id} | thread={thread} | seq={next_seq} "
            f"| from={sender_name}({sender_tid}) | act={act} | hop={hop_display}]"
        )
        lines = [header]
        if args.ref:
            lines.append(f"ref: {args.ref}")
        if attached_path:
            lines.append(f"attach: {attached_path}")
        lines.append(body)
        lines.append(
            f'[reply: python3 {cli_self} send {sender_name} --act {reply_act} --thread {thread} -- "..." | NO ack-only]'
        )
        envelope = "\n".join(lines)

        send_cmd = ["send"]
        if args.if_idle:
            send_cmd.extend(["--if", "idle"])
        if args.wait:
            send_cmd.extend(["--wait", "--timeout", str(args.timeout)])
        send_cmd.extend(["--json", target_tid, envelope])
        _, send_res, _ = run_hc(send_cmd)
    except MeshError as exc:
        # Roll back hop only on clear pre-delivery failure (never roll back after delivery on `--wait` timeout)
        pre_delivery_fail = (not args.wait) or exc.exit_code in (EXIT_BLOCKED, EXIT_NOT_FOUND)
        if next_hop is not None and pre_delivery_fail:
            with _run_lock(run_id):
                rc, cur_lead, _ = run_hc(["get", lead_tid, "--json"], allow_fail=True)
                if rc == 0 and isinstance(cur_lead, dict):
                    cur_val = _parse_int((cur_lead.get("labels") or {}).get(hop_key), field=hop_key, default=0)
                    if cur_val == next_hop:
                        rollback_val = "" if prev_hop == 0 else str(prev_hop)
                        run_hc(["label", lead_tid, f"{hop_key}={rollback_val}"], allow_fail=True)
        raise

    emit_json(
        {
            "ok": True,
            "run": run_id,
            "from": sender_name,
            "to": target_name,
            "target_terminal_id": target_tid,
            "act": act,
            "thread": thread,
            "seq": next_seq,
            "hop": hop_display,
            "pre_turn": pre_turn,
            "ref": args.ref or "",
            "attached_path": attached_path,
            "delivery": send_res,
        }
    )
    return 0


class _WaitCancelGroup:
    """Tracks child `rodeo agent wait` subprocesses so losing waiters terminate immediately."""

    def __init__(self) -> None:
        self.event = threading.Event()
        self._lock = threading.Lock()
        self._procs: set[subprocess.Popen[str]] = set()

    def register(self, proc: subprocess.Popen[str]) -> bool:
        with self._lock:
            if self.event.is_set():
                return False
            self._procs.add(proc)
            return True

    def unregister(self, proc: subprocess.Popen[str]) -> None:
        with self._lock:
            self._procs.discard(proc)

    def cancel_all(self) -> None:
        self.event.set()
        with self._lock:
            procs = list(self._procs)
        for p in procs:
            with contextlib.suppress(OSError):
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(OSError):
                    p.kill()


def _run_rodeo_wait_cancellable(
    rodeo_ref: str,
    timeout_ms: int,
    cancel_group: _WaitCancelGroup | None,
) -> tuple[bool, Any]:
    """Run `rodeo agent wait` cancellably; returns (cancelled, parsed_json)."""
    if cancel_group is not None and cancel_group.event.is_set():
        return True, {}
    argv = ["rodeo", "agent", "wait", rodeo_ref, "--timeout", str(timeout_ms)]
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError as exc:
        raise MeshError("BACKEND_UNAVAILABLE", "required executable not found: rodeo", EXIT_BACKEND) from exc

    if cancel_group is not None and not cancel_group.register(proc):
        with contextlib.suppress(OSError):
            proc.terminate()
            proc.wait(timeout=0.2)
        return True, {}
    try:
        stdout, stderr = proc.communicate()
    finally:
        if cancel_group is not None:
            cancel_group.unregister(proc)

    if cancel_group is not None and cancel_group.event.is_set():
        return True, {}

    data: Any = {}
    if stdout.strip():
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            data = {"raw": stdout}

    if proc.returncode != 0:
        err_obj = data.get("error") if isinstance(data, dict) else None
        if not err_obj and stderr.strip():
            try:
                err_obj = json.loads(stderr).get("error")
            except json.JSONDecodeError:
                err_obj = None
        if isinstance(err_obj, dict):
            code = str(err_obj.get("code", "RODEO_ERROR"))
            msg = str(err_obj.get("message", stderr.strip() or stdout.strip()))
            if code == "timeout":
                raise MeshError("WAIT_TIMEOUT", msg, EXIT_BACKEND)
            raise MeshError(code, msg, EXIT_BACKEND)
        raise MeshError(
            "RODEO_ERROR",
            f"rodeo agent wait failed ({proc.returncode}): {(stderr or stdout).strip()}",
            EXIT_BACKEND,
        )
    return False, data


def _wait_one_worker(
    target: dict[str, Any],
    *,
    deadline: float,
    since_turn: int | None,
    cancel_group: _WaitCancelGroup | None = None,
) -> dict[str, Any] | None:
    labels = target.get("labels") or {}
    name = str(labels.get("mesh.name", ""))
    tid = str(target["address"])
    pane_id = str(labels.get("mesh.pane", ""))
    rodeo_ref = _rodeo_target(target)

    if since_turn is not None:
        watermark: int | None = since_turn
        cseq_watermark: int | None = None
    else:
        watermark = (
            _parse_int(labels.get("mesh.dispatched_turn"), field="mesh.dispatched_turn", default=0)
            if labels.get("mesh.dispatched_turn")
            else None
        )
        cseq_watermark = (
            _parse_int(labels.get("mesh.dispatched_cseq"), field="mesh.dispatched_cseq", default=0)
            if labels.get("mesh.dispatched_cseq")
            else None
        )

    # Check source_authority when worker reports unknown/foreground-only
    _, explain_data, _ = run_rodeo(["agent", "explain", rodeo_ref, "--json"], allow_fail=True)
    explain_res = explain_data.get("result", {}) if isinstance(explain_data, dict) else {}
    authority = str(explain_res.get("source_authority", "unknown"))
    cur_state = extract_terminal_state(target, fallback=str(explain_res.get("state") or "unknown"))
    if authority == "foreground" or (cur_state == "unknown" and authority not in ("osc7501", "hook", "combined")):
        rem_ms = max(1000, int((deadline - time.monotonic()) * 1000))
        return {
            "name": name,
            "terminal_id": tid,
            "pane_id": pane_id,
            "status": cur_state,
            "turn": _parse_int(target.get("turn"), field="turn", default=0),
            "source_authority": authority,
            "fallback_hint": f'rodeo pane wait-output {pane_id} --regex "READY|ESCALATE" --timeout {rem_ms}',
        }

    stale_retries = 0
    backoff = 0.25
    while True:
        if cancel_group is not None and cancel_group.event.is_set():
            return None
        remaining_ms = int((deadline - time.monotonic()) * 1000)
        if remaining_ms <= 0:
            raise MeshError(
                "WAIT_TIMEOUT",
                f"timed out waiting for {name!r} to advance past watermark (turn>{watermark})",
                EXIT_BACKEND,
                details={"name": name, "watermark": watermark, "stale_retries": stale_retries},
            )

        # Omit --until so rodeo keeps its default [idle, done, blocked] (prevents hangs on unfocused `done` workers)
        cancelled, wait_data = _run_rodeo_wait_cancellable(rodeo_ref, remaining_ms, cancel_group)
        if cancelled:
            return None
        _, fresh, _ = run_hc(["get", tid, "--json"])
        wait_res = wait_data.get("result", {}) if isinstance(wait_data, dict) else {}
        # Real `rodeo 0.2.2` nests agent details under `result.agent` (`type: "wait_matched"`)
        wait_agent = wait_res.get("agent") if isinstance(wait_res.get("agent"), dict) else {}
        fresh_turn = _parse_int((fresh or {}).get("turn"), field="turn", default=0)
        raw_cseq = wait_agent.get("completion_seq")
        if raw_cseq is None:
            raw_cseq = wait_res.get("completion_seq")
        fresh_cseq = _parse_int(raw_cseq, field="completion_seq", default=0)
        if fresh_cseq == 0:
            fresh_cseq = _fetch_agent_completion_seq(rodeo_ref)
        fresh_state = str(
            wait_agent.get("agent_status")
            or wait_res.get("status")
            or extract_terminal_state(fresh or {}, fallback="unknown")
        )

        # Attention states always return immediately regardless of turn watermark
        if fresh_state in ("blocked", "error"):
            break

        advanced_turn = watermark is None or fresh_turn > watermark
        advanced_cseq = cseq_watermark is not None and fresh_cseq > cseq_watermark
        if advanced_turn or advanced_cseq:
            break

        # Anti-race guard for rodeo's ~300ms Enter delay: wait briefly and retry until turn/cseq advances or deadline
        sleep_s = min(backoff, max(0.0, deadline - time.monotonic()))
        if sleep_s <= 0:
            raise MeshError(
                "WAIT_TIMEOUT",
                f"worker {name!r} remained at stale turn {fresh_turn} (<= {watermark}) until timeout",
                EXIT_BACKEND,
                details={"name": name, "turn": fresh_turn, "watermark": watermark, "stale_retries": stale_retries},
            )
        stale_retries += 1
        if cancel_group is not None:
            if cancel_group.event.wait(timeout=sleep_s):
                return None
        else:
            time.sleep(sleep_s)
        backoff = min(1.0, backoff * 1.5)

    return {
        "name": name,
        "terminal_id": tid,
        "pane_id": pane_id,
        "status": fresh_state,
        "turn": fresh_turn,
        "completion_seq": fresh_cseq,
        "source_authority": authority,
        "stale_retries": stale_retries,
    }


def cmd_wait(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    caller_tid = str(caller_term["address"])

    modes = int(bool(args.target)) + int(bool(args.all)) + int(bool(args.any))
    if modes != 1:
        raise MeshError("INVALID_ARGS", "specify exactly one of <target>, --all, or --any", EXIT_INVALID)
    if args.timeout <= 0:
        raise MeshError("INVALID_ARGS", "--timeout must be > 0", EXIT_INVALID)

    terms = list_run_terminals(run_id)
    _require_caller_member(terms, caller_tid, run_id)
    deadline = time.monotonic() + (args.timeout / 1000.0)

    if args.target:
        target = _find_member_by_name(terms, args.target)
        if target is None:
            raise MeshError(
                "NOT_IN_RUN", f"target {args.target!r} is not a live member of run {run_id}", EXIT_NOT_FOUND
            )
        res = _wait_one_worker(target, deadline=deadline, since_turn=args.since_turn)
        assert res is not None
        emit_json({"ok": True, "run": run_id, **res})
        return 0

    workers = [t for t in terms if (t.get("labels") or {}).get("mesh.role") != "lead"]
    if not workers:
        emit_json({"ok": True, "run": run_id, "mode": "all" if args.all else "any", "workers": {}})
        return 0

    if args.any:
        # Fast-path: return any worker already in a completed/attention state past its watermark (including `idle`)
        for w in workers:
            lb = w.get("labels") or {}
            st = extract_terminal_state(w, fallback="unknown")
            w_turn = _parse_int(w.get("turn"), field="turn", default=0)
            wm = (
                args.since_turn
                if args.since_turn is not None
                else (
                    _parse_int(lb.get("mesh.dispatched_turn"), field="mesh.dispatched_turn", default=-1)
                    if lb.get("mesh.dispatched_turn")
                    else -1
                )
            )
            if st in ("blocked", "error") or (st in ("done", "idle") and w_turn > wm):
                name = str(lb.get("mesh.name", ""))
                emit_json(
                    {
                        "ok": True,
                        "run": run_id,
                        "mode": "any",
                        "workers": {
                            name: {
                                "name": name,
                                "terminal_id": str(w["address"]),
                                "pane_id": str(lb.get("mesh.pane", "")),
                                "status": st,
                                "turn": w_turn,
                            }
                        },
                    }
                )
                return 0

        # Concurrent wait with immediate child cancellation so losing waiters never block process exit
        cancel_group = _WaitCancelGroup()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(workers)) as pool:
            futures = {
                pool.submit(
                    _wait_one_worker, w, deadline=deadline, since_turn=args.since_turn, cancel_group=cancel_group
                ): w
                for w in workers
            }
            try:
                done_set, _ = concurrent.futures.wait(
                    futures,
                    timeout=max(0.0, deadline - time.monotonic()),
                    return_when=concurrent.futures.FIRST_COMPLETED,
                )
                cancel_group.cancel_all()
                if not done_set:
                    raise MeshError("WAIT_TIMEOUT", "timed out waiting for any worker to complete", EXIT_BACKEND)
                first_fut = next(iter(done_set))
                r = first_fut.result()
                assert r is not None
                emit_json({"ok": True, "run": run_id, "mode": "any", "workers": {r["name"]: r}})
                return 0
            finally:
                cancel_group.cancel_all()

    # `--all`: wait concurrently with shared deadline and early error cancellation
    cancel_group = _WaitCancelGroup()
    results: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(workers)) as pool:
        future_map = {
            pool.submit(
                _wait_one_worker, w, deadline=deadline, since_turn=args.since_turn, cancel_group=cancel_group
            ): w
            for w in workers
        }
        try:
            for fut in concurrent.futures.as_completed(future_map):
                r = fut.result()
                if r is not None:
                    results[r["name"]] = r
        except Exception:
            cancel_group.cancel_all()
            raise
        finally:
            cancel_group.cancel_all()
    emit_json({"ok": True, "run": run_id, "mode": "all", "workers": results})
    return 0


def cmd_read(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    caller_tid = str(caller_term["address"])
    terms = list_run_terminals(run_id)
    caller = _require_caller_member(terms, caller_tid, run_id)
    target = _find_member_by_name(terms, args.target)
    if target is None:
        raise MeshError("NOT_IN_RUN", f"target {args.target!r} is not a live member of run {run_id}", EXIT_NOT_FOUND)

    caller_lb = caller.get("labels") or {}
    target_lb = target.get("labels") or {}
    caller_is_lead = caller_lb.get("mesh.role") == "lead"
    target_name = str(target_lb.get("mesh.name", ""))

    # Enforce blind information barrier & ACL on transcript reads (non-lead may NEVER read Lead's transcript!)
    if not caller_is_lead:
        if target_lb.get("mesh.role") == "lead" or target_name == "lead":
            raise MeshError(
                "ACL_DENIED",
                "non-lead workers cannot read lead's transcript (prevents leaking blind reviews and sibling reports)",
                EXIT_ACL,
            )
        if caller_lb.get("mesh.barrier") == "blind":
            raise MeshError(
                "BARRIER_DENIED",
                "blind-barrier actor cannot read peer transcripts; use only inputs delivered by lead",
                EXIT_BARRIER,
            )
        if target_lb.get("mesh.barrier") == "blind":
            raise MeshError(
                "BARRIER_DENIED",
                f"cannot read blind-barrier actor {target_name!r}; only lead may inspect it",
                EXIT_BARRIER,
            )
        raw_acl = str(caller_lb.get("mesh.acl", "lead"))
        allowed = [x.strip() for x in raw_acl.split(",") if x.strip()]
        if "*" not in allowed and target_name not in allowed:
            raise MeshError(
                "ACL_DENIED",
                f"caller {caller_lb.get('mesh.name')!r} cannot read {target_name!r} (acl={raw_acl})",
                EXIT_ACL,
            )

    tid = str(target["address"])
    pane_id = str(target_lb.get("mesh.pane", ""))
    output = _read_plain_screen(pane_id, tid, lines=args.lines)
    emit_json({"ok": True, "run": run_id, "target": args.target, "terminal_id": tid, "output": output})
    return 0


def cmd_abort(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    caller_tid = str(caller_term["address"])
    terms = list_run_terminals(run_id)
    _require_lead_caller(terms, caller_tid, run_id, "abort")
    target = _find_member_by_name(terms, args.target)
    if target is None:
        raise MeshError("NOT_IN_RUN", f"target {args.target!r} is not a live member of run {run_id}", EXIT_NOT_FOUND)
    if (target.get("labels") or {}).get("mesh.role") == "lead":
        raise MeshError("INVALID_ARGS", "cannot abort lead", EXIT_INVALID)
    run_rodeo(["agent", "send-keys", _rodeo_target(target), "ctrl+c"])
    emit_json({"ok": True, "run": run_id, "target": args.target, "sent": "ctrl+c"})
    return 0


def cmd_notify(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    require_backend(cwd)
    cmd = ["notification", "show", args.title, "--sound", args.kind]
    if args.body:
        cmd.extend(["--body", args.body])
    run_rodeo(cmd)
    emit_json({"ok": True, "kind": args.kind, "title": args.title, "body": args.body or ""})
    return 0


def _dirty_files(wt_path: Path) -> list[str]:
    if not wt_path.exists():
        return []
    if not wt_path.is_dir():
        return [f"<worktree path is not a directory: {wt_path}>"]
    try:
        proc = _run_cmd(["git", "status", "--porcelain"], cwd=wt_path)
    except (MeshError, OSError) as exc:
        return [f"<worktree unreadable: {exc}>"]
    if proc.returncode != 0:
        # Fail closed: never allow silent removal of an unverifiable directory without --force
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        return [f"<git status failed: {detail}>"]
    return [ln for ln in proc.stdout.splitlines() if ln.strip()]


def cmd_cleanup(args: argparse.Namespace) -> int:
    cwd = _resolve_cwd_arg(args.cwd)
    info = require_backend(cwd)
    run_id, caller_term = resolve_run_context(args.run, info)
    caller_tid = str(caller_term["address"])

    if bool(args.target) == bool(args.all):
        raise MeshError("INVALID_ARGS", "specify either <target> or --all", EXIT_INVALID)

    with _run_lock(run_id):
        terms = list_run_terminals(run_id)
        lead_term = _require_lead_caller(terms, caller_tid, run_id, "cleanup")

        if args.target:
            target = _find_member_by_name(terms, args.target)
            if target is None:
                raise MeshError(
                    "NOT_IN_RUN", f"target {args.target!r} is not a live member of run {run_id}", EXIT_NOT_FOUND
                )
            if (target.get("labels") or {}).get("mesh.role") == "lead":
                raise MeshError(
                    "INVALID_ARGS", "cannot cleanup lead individually; use --all to end the run", EXIT_INVALID
                )
            targets = [target]
        else:
            targets = [t for t in terms if (t.get("labels") or {}).get("mesh.role") != "lead"]

        # Atomic preflight: inspect every L3 worktree before removing anything
        if not args.force:
            for t in targets:
                lb = t.get("labels") or {}
                if lb.get("mesh.tier") == "L3":
                    wt_str = str(lb.get("mesh.wt") or t.get("cwd") or "")
                    dirty = _dirty_files(Path(wt_str)) if wt_str else []
                    if dirty:
                        raise MeshError(
                            "DIRTY_WORKTREE",
                            f"worktree for {lb.get('mesh.name')!r} has uncommitted changes; inspect or pass --force",
                            EXIT_DIRTY,
                            details={"name": lb.get("mesh.name"), "worktree": wt_str, "dirty_files": dirty},
                        )

        cleaned: list[dict[str, Any]] = []
        for t in targets:
            lb = t.get("labels") or {}
            name = str(lb.get("mesh.name", ""))
            tier = str(lb.get("mesh.tier", ""))
            if tier == "L2":
                tab_id = str(lb.get("mesh.tab", ""))
                if tab_id:
                    run_rodeo(["tab", "close", tab_id])
                cleaned.append({"name": name, "tier": "L2", "tab_id": tab_id})
            elif tier == "L3":
                ws_id = str(lb.get("mesh.ws", ""))
                rm_cmd = ["worktree", "remove", "--workspace", ws_id]
                if args.force:
                    rm_cmd.append("--force")
                if args.trust_repository:
                    rm_cmd.append("--trust-repository")
                if ws_id:
                    run_rodeo(rm_cmd)
                cleaned.append(
                    {"name": name, "tier": "L3", "workspace_id": ws_id, "branch_preserved": lb.get("mesh.branch", "")}
                )

        lead_cleared = False
        if args.all:
            lead_tid = str(lead_term["address"])
            mesh_keys = [f"{k}=" for k in (lead_term.get("labels") or {}) if k.startswith(MESH_LABEL_PREFIX)]
            if mesh_keys:
                run_hc(["label", lead_tid, *mesh_keys])
                lead_cleared = True

    emit_json({"ok": True, "run": run_id, "cleaned": cleaned, "lead_labels_cleared": lead_cleared})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rodeo-mesh.py", description="Supervised multi-agent mesh CLI over rodeo+hc")
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check rodeo/hc readiness and worktree re-entry state")
    p_doc.add_argument("--cwd", default=None)
    p_doc.set_defaults(func=cmd_doctor)

    p_route = sub.add_parser("route", help="Choose cheapest sufficient tier (L1/L2/L3)")
    p_route.add_argument("--cwd", default=None)
    p_route.add_argument("--writers", type=int, default=1)
    p_route.add_argument("--heterogeneous", action="store_true")
    p_route.add_argument("--interactive", action="store_true")
    p_route.add_argument("--persistent", action="store_true")
    p_route.add_argument("--peer-comm", action="store_true")
    p_route.add_argument("--isolated-branch", action="store_true")
    p_route.add_argument("--competing-hypotheses", action="store_true")
    p_route.set_defaults(func=cmd_route)

    p_init = sub.add_parser("init", help="Register current terminal as mesh lead")
    p_init.add_argument("--cwd", default=None)
    p_init.add_argument("--run", default=None)
    p_init.add_argument("--max-hop", type=int, default=None)
    p_init.add_argument("--force-new", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_ros = sub.add_parser("roster", help="List live members strictly inside current mesh.run")
    p_ros.add_argument("--cwd", default=None)
    p_ros.add_argument("--run", default=None)
    p_ros.set_defaults(func=cmd_roster)

    p_spawn = sub.add_parser("spawn", help="Spawn an L2 (tab) or L3 (worktree) bypass agent into the mesh")
    p_spawn.add_argument("--cwd", default=None)
    p_spawn.add_argument("--run", default=None)
    p_spawn.add_argument("--tier", choices=("L2", "L3"), required=True)
    p_spawn.add_argument("--name", required=True)
    p_spawn.add_argument("--role", default="worker")
    p_spawn.add_argument("--kind", choices=SUPPORTED_KINDS, default="agy")
    p_spawn.add_argument("--write", choices=WRITE_MODES, default=None)
    p_spawn.add_argument("--acl", default=None)
    p_spawn.add_argument("--barrier", choices=BARRIER_MODES, default="none")
    p_spawn.add_argument("--tab-label", default=None)
    p_spawn.add_argument("--branch", default=None)
    p_spawn.add_argument("--base", default=None)
    p_spawn.add_argument("--open-existing", action="store_true")
    p_spawn.add_argument("--trust-repository", action="store_true")
    p_spawn.add_argument("--detach", action="store_true")
    p_spawn.add_argument("--task", default=None)
    p_spawn.add_argument("--task-file", default=None)
    p_spawn.add_argument("--wait", action="store_true")
    p_spawn.add_argument("--timeout", type=int, default=300000)
    p_spawn.set_defaults(func=cmd_spawn)

    p_send = sub.add_parser("send", help="Deliver a typed mailbox message with ACL, barrier, and hop enforcement")
    p_send.add_argument("target", help="Target member mesh.name within current run")
    p_send.add_argument("--cwd", default=None)
    p_send.add_argument("--run", default=None)
    p_send.add_argument("--act", required=True, help="Performative act (ACK forbidden)")
    p_send.add_argument("--thread", default="main")
    p_send.add_argument("--ref", default=None, help="Optional git ref or repo path reference")
    p_send.add_argument("--attach", default=None, help="Optional local file transferred via `hc put`")
    p_send.add_argument("--if-idle", action="store_true")
    p_send.add_argument("--wait", action="store_true")
    p_send.add_argument("--timeout", type=int, default=180)
    p_send.add_argument("message", nargs="+", help="Concise message body")
    p_send.set_defaults(func=cmd_send)

    p_wait = sub.add_parser("wait", help="Fenced wait for one worker or all/any workers in current run")
    p_wait.add_argument("target", nargs="?", default=None)
    p_wait.add_argument("--cwd", default=None)
    p_wait.add_argument("--run", default=None)
    p_wait.add_argument("--all", action="store_true")
    p_wait.add_argument("--any", action="store_true")
    p_wait.add_argument("--timeout", type=int, default=300000)
    p_wait.add_argument("--since-turn", type=int, default=None)
    p_wait.set_defaults(func=cmd_wait)

    p_read = sub.add_parser("read", help="Read unwrapped recent output from a run member")
    p_read.add_argument("target")
    p_read.add_argument("--cwd", default=None)
    p_read.add_argument("--run", default=None)
    p_read.add_argument("--lines", type=int, default=120)
    p_read.set_defaults(func=cmd_read)

    p_abort = sub.add_parser("abort", help="Send ctrl+c to a wedged run member")
    p_abort.add_argument("target")
    p_abort.add_argument("--cwd", default=None)
    p_abort.add_argument("--run", default=None)
    p_abort.set_defaults(func=cmd_abort)

    p_notify = sub.add_parser("notify", help="Alert human operator via rodeo notification")
    p_notify.add_argument("--cwd", default=None)
    p_notify.add_argument("--kind", choices=("request", "done"), required=True)
    p_notify.add_argument("--title", required=True)
    p_notify.add_argument("--body", default=None)
    p_notify.set_defaults(func=cmd_notify)

    p_cleanup = sub.add_parser("cleanup", help="Clean up scoped L2 tab(s) and L3 worktree(s) preserving branches")
    p_cleanup.add_argument("target", nargs="?", default=None)
    p_cleanup.add_argument("--cwd", default=None)
    p_cleanup.add_argument("--run", default=None)
    p_cleanup.add_argument("--all", action="store_true")
    p_cleanup.add_argument("--force", action="store_true")
    p_cleanup.add_argument("--trust-repository", action="store_true")
    p_cleanup.set_defaults(func=cmd_cleanup)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except MeshError as err:
        return emit_error(err)


if __name__ == "__main__":
    raise SystemExit(main())
