from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from helpers import REPO

CLI_SCRIPT = REPO / "plugins/rodeo-mesh/skills/rodeo-mesh/scripts/rodeo-mesh.py"

FAKE_RODEO_BODY = r"""#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

STATE_PATH = Path(os.environ["FAKE_MESH_STATE"])
LOCK_PATH = STATE_PATH.with_suffix(".lock")
LOG_PATH = Path(os.environ["FAKE_MESH_LOG"])


@contextlib.contextmanager
def state_lock():
    with LOCK_PATH.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def load_state() -> dict:
    with state_lock():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    with state_lock():
        tmp = STATE_PATH.with_name(f".state.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_PATH)


def log_call(argv: list[str]) -> None:
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"bin": "rodeo", "argv": argv, "cwd": os.getcwd()}) + "\n")


def ok(cmd_id: str, result: dict) -> int:
    print(json.dumps({"id": cmd_id, "result": result}))
    return 0


def err(cmd_id: str, code: str, message: str, exit_code: int = 1) -> int:
    print(json.dumps({"id": cmd_id, "error": {"code": code, "message": message}}), file=sys.stderr)
    return exit_code


def next_id(state: dict, prefix: str) -> str:
    n = state.setdefault("seq_ids", {}).get(prefix, 0) + 1
    state["seq_ids"][prefix] = n
    return f"{prefix}{n}"


def find_agent(state: dict, target: str) -> dict | None:
    for a in state["agents"].values():
        if a.get("pane_id") == target or a.get("name") == target:
            return a
    return None


def main() -> int:
    argv = sys.argv[1:]
    log_call(argv)
    state = load_state()

    if not argv:
        return err("cli", "invalid", "no command", 2)

    cmd = argv[0]
    sub = argv[1] if len(argv) > 1 else ""

    if cmd == "status":
        if not state.get("hc_running", True):
            return err("cli:status", "server_not_running", "hc daemon is stopped", 1)
        print(
            json.dumps(
                {
                    "client": {"version": "0.2.2", "session": "default", "tui_connected": True},
                    "server": {"status": "running", "running": True, "version": "0.1.23"},
                }
            )
        )
        return 0

    if not state.get("hc_running", True):
        return err(f"cli:{cmd}:{sub}", "server_not_running", "hc daemon is stopped", 1)

    if cmd == "workspace" and sub == "list":
        return ok("cli:workspace:list", {"type": "workspace_list", "workspaces": list(state["workspaces"].values())})

    if cmd == "workspace" and sub == "report-metadata":
        ws_id = argv[2]
        state.setdefault("metadata", []).append({"kind": "workspace", "id": ws_id, "argv": argv[3:]})
        save_state(state)
        return ok("cli:workspace:report-metadata", {"type": "ok"})

    if cmd == "pane" and sub == "current":
        if state.get("pane_current_empty"):
            return err("cli:pane:current", "not_in_rodeo", "no current pane", 1)
        cur_tid = os.environ.get("HC_TERMINAL_ID", "")
        for p in state["panes"].values():
            if p["terminal_id"] == cur_tid:
                return ok("cli:pane:current", {"type": "pane_current", "pane": p})
        return err("cli:pane:current", "not_in_rodeo", "no current pane", 1)

    if cmd == "pane" and sub == "get":
        pid = argv[2]
        p = state["panes"].get(pid)
        if not p:
            return err("cli:pane:get", "not_found", f"pane {pid} not found", 1)
        return ok("cli:pane:get", {"type": "pane_info", "pane": p})

    if cmd == "pane" and sub == "read":
        pid = argv[2]
        p = state["panes"].get(pid)
        if not p:
            return err("cli:pane:read", "not_found", f"pane {pid} not found", 1)
        screen = state["terminals"][p["terminal_id"]].get("screen", "")
        if "--raw" in argv:
            screen = f"\x1b[0;38;2;255;255;255m{screen}\x1b[0m"
        print(screen, end="")
        return 0

    if cmd == "pane" and sub == "list":
        ws_filter = None
        if "--workspace" in argv:
            ws_filter = argv[argv.index("--workspace") + 1]
        panes = [p for p in state["panes"].values() if ws_filter is None or p["workspace_id"] == ws_filter]
        return ok("cli:pane:list", {"type": "pane_list", "panes": panes})

    if cmd == "pane" and sub == "split":
        src_pane = argv[argv.index("--pane") + 1]
        cwd = argv[argv.index("--cwd") + 1] if "--cwd" in argv else os.getcwd()
        base = state["panes"][src_pane]
        pid = next_id(state, "p")
        tid = next_id(state, "t")
        pane = {
            "pane_id": pid,
            "terminal_id": tid,
            "workspace_id": base["workspace_id"],
            "tab_id": base["tab_id"],
            "focused": False,
            "cwd": cwd,
            "foreground_cwd": cwd,
            "agent_status": "unknown",
            "revision": 0,
        }
        state["panes"][pid] = pane
        state["terminals"][tid] = {
            "address": tid,
            "cwd": cwd,
            "labels": {},
            "state": "live",
            "status": {"state": "idle"},
            "turn": 0,
            "messages": [],
            "screen": "",
        }
        save_state(state)
        return ok("cli:pane:split", {"type": "pane_split", "pane": pane})

    if cmd == "pane" and sub == "run":
        state.setdefault("pane_runs", []).append(argv[2:])
        save_state(state)
        return ok("cli:pane:run", {"type": "ok"})

    if cmd == "pane" and sub == "report-metadata":
        pid = argv[2]
        state.setdefault("metadata", []).append({"kind": "pane", "id": pid, "argv": argv[3:]})
        save_state(state)
        return ok("cli:pane:report-metadata", {"type": "ok"})

    if cmd == "tab" and sub == "create":
        ws_id = argv[argv.index("--workspace") + 1]
        cwd = argv[argv.index("--cwd") + 1] if "--cwd" in argv else os.getcwd()
        label = argv[argv.index("--label") + 1] if "--label" in argv else "tab"
        tab_id = next_id(state, "tb")
        pid = next_id(state, "p")
        tid = next_id(state, "t")
        tab = {"tab_id": tab_id, "workspace_id": ws_id, "label": label, "focused": False, "pane_count": 1}
        pane = {
            "pane_id": pid,
            "terminal_id": tid,
            "workspace_id": ws_id,
            "tab_id": tab_id,
            "focused": False,
            "cwd": cwd,
            "foreground_cwd": cwd,
            "agent_status": "unknown",
            "revision": 0,
        }
        state["tabs"][tab_id] = tab
        state["panes"][pid] = pane
        state["terminals"][tid] = {
            "address": tid,
            "cwd": cwd,
            "labels": {},
            "state": "live",
            "status": {"state": "idle"},
            "turn": 0,
            "messages": [],
            "screen": "",
        }
        save_state(state)
        return ok("cli:tab:create", {"type": "tab_create", "tab": tab, "root_pane": pane})

    if cmd == "tab" and sub == "close":
        tab_id = argv[2]
        state["tabs"].pop(tab_id, None)
        for pid in [k for k, v in state["panes"].items() if v["tab_id"] == tab_id]:
            tid = state["panes"][pid]["terminal_id"]
            state["panes"].pop(pid, None)
            state["agents"].pop(pid, None)
            if tid in state["terminals"]:
                state["terminals"][tid]["state"] = "finished"
        save_state(state)
        return ok("cli:tab:close", {"type": "ok"})

    if cmd == "worktree" and sub in ("create", "open"):
        cwd = argv[argv.index("--cwd") + 1] if "--cwd" in argv else os.getcwd()
        branch = argv[argv.index("--branch") + 1]
        base = argv[argv.index("--base") + 1] if "--base" in argv else None
        wt_root = Path(state["worktree_root"])
        wt_path = wt_root / branch.replace("/", "-")
        if sub == "create":
            git_cmd = ["git", "worktree", "add", str(wt_path), "-b", branch]
            if base:
                git_cmd.append(base)
            subprocess.run(git_cmd, cwd=cwd, check=True, capture_output=True, text=True)
        ws_id = next_id(state, "sp")
        tab_id = next_id(state, "tb")
        pid = next_id(state, "p")
        tid = next_id(state, "t")
        omit_wt_path = state.get("omit_worktree_path", False)
        ws = {
            "workspace_id": ws_id,
            "label": branch,
            "focused": False,
            "worktree": {} if omit_wt_path else {"checkout_path": str(wt_path)},
        }
        tab = {"tab_id": tab_id, "workspace_id": ws_id, "label": "1", "focused": False, "pane_count": 1}
        pane = {
            "pane_id": pid,
            "terminal_id": tid,
            "workspace_id": ws_id,
            "tab_id": tab_id,
            "focused": False,
            "cwd": "" if omit_wt_path else str(wt_path),
            "foreground_cwd": "" if omit_wt_path else str(wt_path),
            "agent_status": "unknown",
            "revision": 0,
        }
        state["workspaces"][ws_id] = ws
        state["tabs"][tab_id] = tab
        state["panes"][pid] = pane
        state["terminals"][tid] = {
            "address": tid,
            "cwd": str(wt_path),
            "labels": {},
            "state": "live",
            "status": {"state": "idle"},
            "turn": 0,
            "messages": [],
            "screen": "",
        }
        save_state(state)
        wt_payload = {"branch": branch} if omit_wt_path else {"path": str(wt_path), "branch": branch}
        return ok(
            f"cli:worktree:{sub}",
            {"type": f"worktree_{sub}", "workspace": ws, "root_pane": pane, "worktree": wt_payload},
        )

    if cmd == "worktree" and sub == "remove":
        ws_id = argv[argv.index("--workspace") + 1]
        force = "--force" in argv
        ws = state["workspaces"].pop(ws_id, None)
        if not ws:
            return err("cli:worktree:remove", "not_found", f"workspace {ws_id} not found", 1)
        wt_path = ws.get("worktree", {}).get("checkout_path")
        if wt_path and Path(wt_path).exists():
            git_cmd = ["git", "worktree", "remove"]
            if force:
                git_cmd.append("--force")
            git_cmd.append(wt_path)
            subprocess.run(git_cmd, cwd=state["repo_root"], check=True, capture_output=True, text=True)
        for pid in [k for k, v in state["panes"].items() if v["workspace_id"] == ws_id]:
            tid = state["panes"][pid]["terminal_id"]
            state["panes"].pop(pid, None)
            state["agents"].pop(pid, None)
            if tid in state["terminals"]:
                state["terminals"][tid]["state"] = "finished"
        save_state(state)
        return ok("cli:worktree:remove", {"type": "ok"})

    if cmd == "agent" and sub == "start":
        name = argv[2]
        kind = argv[argv.index("--kind") + 1]
        pid = argv[argv.index("--pane") + 1]
        extra = argv[argv.index("--") + 1 :] if "--" in argv else []
        pane = state["panes"][pid]
        tid = pane["terminal_id"]
        if state.get("fail_start_name") == name:
            state["terminals"][tid]["screen"] = "Trust workspace dialog? [y/N]"
            state["terminals"][tid]["status"] = {"app": kind, "state": "blocked"}
            state["agents"][pid] = {
                "name": name,
                "agent": kind,
                "pane_id": pid,
                "terminal_id": tid,
                "workspace_id": pane["workspace_id"],
                "tab_id": pane["tab_id"],
                "agent_status": "blocked",
                "completion_seq": 0,
                "state_change_seq": 0,
                "interactive_ready": False,
                "start_args": extra,
            }
            save_state(state)
            return err("cli:agent:start", "agent_not_ready", "startup blocked on trust dialog", 1)
        pane["agent"] = kind
        pane["agent_status"] = "idle"
        state["terminals"][tid]["status"] = {"app": kind, "state": "idle"}
        state["agents"][pid] = {
            "name": name,
            "agent": kind,
            "pane_id": pid,
            "terminal_id": tid,
            "workspace_id": pane["workspace_id"],
            "tab_id": pane["tab_id"],
            "agent_status": "idle",
            "completion_seq": 1,
            "state_change_seq": 1,
            "interactive_ready": True,
            "start_args": extra,
        }
        save_state(state)
        return ok("cli:agent:start", {"type": "agent_start", "agent": state["agents"][pid]})

    if cmd == "agent" and sub == "list":
        return ok("cli:agent:list", {"type": "agent_list", "agents": list(state["agents"].values())})

    if cmd == "agent" and sub == "get":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:get", "agent_not_found", f"agent {argv[2]} not found", 1)
        return ok("cli:agent:get", {"type": "agent_info", "agent": a})

    if cmd == "agent" and sub == "read":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:read", "agent_not_found", f"agent {argv[2]} not found", 1)
        print(state["terminals"][a["terminal_id"]].get("screen", ""), end="")
        return 0

    if cmd == "agent" and sub == "send-keys":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:send-keys", "agent_not_found", f"agent {argv[2]} not found", 1)
        state.setdefault("keys", []).append({"target": argv[2], "name": a["name"], "keys": argv[3:]})
        save_state(state)
        return ok("cli:agent:send-keys", {"type": "ok"})

    if cmd == "agent" and sub == "explain":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:explain", "agent_not_found", f"agent {argv[2]} not found", 1)
        tid = a["terminal_id"]
        t = state["terminals"][tid]
        auth = state.get("source_authority_by_name", {}).get(a["name"], "osc7501")
        return ok(
            "cli:agent:explain",
            {"agent": a["agent"], "state": t["status"]["state"], "source_authority": auth, "turn": t["turn"]},
        )

    if cmd == "agent" and sub == "wait":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:wait", "agent_not_found", f"agent {argv[2]} not found", 1)
        if state.get("timeout_wait_by_name", {}).get(a["name"]):
            return err("cli:agent:wait", "timeout", "agent wait timed out", 1)
        delay_s = float(state.get("wait_delay_by_name", {}).get(a["name"], 0.0))
        if delay_s > 0:
            time.sleep(delay_s)
        with state_lock():
            state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            a = find_agent(state, argv[2])
            tid = a["terminal_id"]
            t = state["terminals"][tid]
            counts = state.setdefault("wait_call_counts", {})
            counts[a["name"]] = counts.get(a["name"], 0) + 1
            needed = int(state.get("wait_calls_before_advance", {}).get(a["name"], 1))
            if state.get("advance_on_wait", False) and counts[a["name"]] >= needed:
                t["turn"] += 1
                t["status"]["state"] = state.get("wait_final_state", "done")
                a["agent_status"] = t["status"]["state"]
                a["completion_seq"] += 1
            tmp = STATE_PATH.with_name(f".state.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
            os.replace(tmp, STATE_PATH)
        # Faithful to real `rodeo 0.2.2`: nested under `result.agent` with `type: "wait_matched"`
        return ok(
            "cli:agent:wait",
            {
                "type": "wait_matched",
                "agent": {
                    "name": a["name"],
                    "pane_id": a["pane_id"],
                    "terminal_id": tid,
                    "agent_status": t["status"]["state"],
                    "completion_seq": a["completion_seq"],
                },
            },
        )

    if cmd == "agent" and sub == "prompt":
        a = find_agent(state, argv[2])
        if not a:
            return err("cli:agent:prompt", "agent_not_found", f"agent {argv[2]} not found", 1)
        text = argv[argv.index("--") + 1] if "--" in argv else argv[-1]
        tid = a["terminal_id"]
        t = state["terminals"][tid]
        t["messages"].append({"via": "rodeo_prompt", "text": text})
        t["turn"] += 1
        a["completion_seq"] += 1
        if "--wait" in argv:
            t["status"]["state"] = "done"
            a["agent_status"] = "done"
        save_state(state)
        return ok("cli:agent:prompt", {"type": "agent_prompt", "status": t["status"]["state"], "turn": t["turn"]})

    if cmd == "notification" and sub == "show":
        state.setdefault("notifications", []).append(argv[2:])
        save_state(state)
        return ok("cli:notification:show", {"type": "ok"})

    return err("cli", "unknown", f"unsupported rodeo command: {argv}", 2)


if __name__ == "__main__":
    raise SystemExit(main())
"""

FAKE_HC_BODY = r"""#!/usr/bin/env python3
from __future__ import annotations

import fcntl
import json
import os
import shutil
import sys
from pathlib import Path

STATE_PATH = Path(os.environ["FAKE_MESH_STATE"])
LOCK_PATH = STATE_PATH.with_suffix(".lock")
LOG_PATH = Path(os.environ["FAKE_MESH_LOG"])


def load_state() -> dict:
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    tmp = STATE_PATH.with_name(f".state.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def log_call(argv: list[str]) -> None:
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"bin": "hc", "argv": argv, "cwd": os.getcwd()}) + "\n")


def main() -> int:
    with LOCK_PATH.open("a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            return _main_locked()
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def _main_locked() -> int:
    argv = sys.argv[1:]
    log_call(argv)
    state = load_state()
    if not state.get("hc_running", True):
        print(json.dumps({"error": {"kind": "unavailable", "message": "hc stopped"}}), file=sys.stderr)
        return 1

    cmd = argv[0] if argv else ""

    if cmd == "ls":
        # Faithful to real `hc 0.1.23`: object with `terminals` list, NO `labels` key, string `status`!
        labels_req: list[tuple[str, str]] = []
        include_all = "--all" in argv
        i = 1
        while i < len(argv):
            if argv[i] == "--label":
                k, v = argv[i + 1].split("=", 1)
                labels_req.append((k, v))
                i += 2
            else:
                i += 1
        out = []
        hidden = 0
        for t in state["terminals"].values():
            if not include_all and t.get("state") != "live":
                hidden += 1
                continue
            if all(t.get("labels", {}).get(k) == v for k, v in labels_req):
                st = t.get("status", {})
                status_word = st.get("state") if isinstance(st, dict) else st
                out.append(
                    {
                        "address": t["address"],
                        "agent": (st.get("app") if isinstance(st, dict) else "zsh") or "zsh",
                        "cwd": t.get("cwd", ""),
                        "state": t.get("state", "live"),
                        "status": status_word,
                        "turn": t.get("turn", 0),
                        "where": t.get("labels", {}).get("where", ""),
                    }
                )
        print(json.dumps({"hidden_finished": hidden, "machines": [], "terminals": out}))
        return 0

    if cmd == "get":
        target = next((a for a in argv[1:] if not a.startswith("-")), os.environ.get("HC_TERMINAL_ID", ""))
        t = state["terminals"].get(target)
        if not t:
            print(json.dumps({"error": {"kind": "not_found", "message": f"{target} not found"}}), file=sys.stderr)
            return 3
        print(json.dumps(t))
        return 0

    if cmd == "label":
        target = argv[1]
        t = state["terminals"].get(target)
        if not t:
            print(json.dumps({"error": {"kind": "not_found", "message": f"{target} not found"}}), file=sys.stderr)
            return 3
        for item in argv[2:]:
            if item.startswith("-"):
                continue
            k, v = item.split("=", 1)
            if v == "":
                t["labels"].pop(k, None)
            else:
                t["labels"][k] = v
        save_state(state)
        print(json.dumps(t))
        return 0

    if cmd == "send":
        args = argv[1:]
        force = "--force" in args
        wait_flag = "--wait" in args
        if_status = None
        positional: list[str] = []
        i = 0
        while i < len(args):
            if args[i] in ("--force", "--json", "--wait"):
                i += 1
            elif args[i] in ("--if", "--timeout"):
                if args[i] == "--if":
                    if_status = args[i + 1]
                i += 2
            else:
                positional.append(args[i])
                i += 1
        target, text = positional[0], positional[1]
        t = state["terminals"].get(target)
        if not t:
            return 3
        if state.get("fail_hc_send_once"):
            state["fail_hc_send_once"] = False
            save_state(state)
            print(json.dumps({"error": {"kind": "blocked", "message": "transient delivery failure"}}), file=sys.stderr)
            return 9
        st = t.get("status", {}).get("state", "idle")
        if st == "blocked" and not force:
            print(json.dumps({"error": {"kind": "blocked", "message": "terminal is blocked"}}), file=sys.stderr)
            return 9
        if if_status and st != if_status:
            print(json.dumps({"error": {"kind": "status_mismatch", "message": f"status is {st}"}}), file=sys.stderr)
            return 10
        t["messages"].append({"via": "hc_send", "from": os.environ.get("HC_TERMINAL_ID", ""), "text": text})
        t["turn"] += 1
        # Simulate peer replying mid-flight while sender blocks in `send --wait` (tests F3 anti-clobber!)
        if wait_flag and state.get("bump_hop_during_wait"):
            bump = state.pop("bump_hop_during_wait")
            lead = state["terminals"]["t_lead"]
            lead["labels"][bump["key"]] = str(bump["value"])
        if wait_flag:
            t["status"]["state"] = "done"
        save_state(state)
        print(json.dumps({"started": True, "turn": t["turn"], "status": t["status"]["state"], "wait": None}))
        return 0

    if cmd == "put":
        args = [a for a in argv[1:] if a != "--json"]
        target, src = args[0], Path(args[1])
        landing_dir = Path(state["put_root"]) / target
        landing_dir.mkdir(parents=True, exist_ok=True)
        dest = landing_dir / src.name
        shutil.copy2(src, dest)
        print(json.dumps({"path": str(dest), "bytes": dest.stat().st_size}))
        return 0

    if cmd == "read":
        target = next(a for a in argv[1:] if not a.startswith("-"))
        t = state["terminals"].get(target)
        if not t:
            return 3
        print(t.get("screen", ""), end="")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
"""


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "mesh@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Mesh Test"], cwd=root, check=True)
    (root / "README.md").write_text("# test repo\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src/app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)


class MeshHarness:
    def __init__(self, tmp_path: Path, *, hc_running: bool = True, include_rodeo: bool = True) -> None:
        self.tmp_path = tmp_path
        self.repo = tmp_path / "repo"
        self.repo.mkdir(parents=True, exist_ok=True)
        _init_git_repo(self.repo)
        self.wt_root = tmp_path / "worktrees"
        self.wt_root.mkdir(parents=True, exist_ok=True)
        self.put_root = tmp_path / "hc-put"
        self.put_root.mkdir(parents=True, exist_ok=True)
        self.state_path = tmp_path / "state.json"
        self.log_path = tmp_path / "calls.jsonl"
        self.log_path.write_text("", encoding="utf-8")

        lead_ws = "sp_lead"
        lead_tab = "tb_lead"
        lead_pane = "p_lead"
        lead_tid = "t_lead"
        other_tid = "t_other_repo"
        unreg_tid = "t_unregistered"
        initial = {
            "hc_running": hc_running,
            "repo_root": str(self.repo),
            "worktree_root": str(self.wt_root),
            "put_root": str(self.put_root),
            "seq_ids": {},
            "workspaces": {lead_ws: {"workspace_id": lead_ws, "label": "skills", "focused": True}},
            "tabs": {lead_tab: {"tab_id": lead_tab, "workspace_id": lead_ws, "label": "1", "focused": True}},
            "panes": {
                lead_pane: {
                    "pane_id": lead_pane,
                    "terminal_id": lead_tid,
                    "workspace_id": lead_ws,
                    "tab_id": lead_tab,
                    "focused": True,
                    "cwd": str(self.repo),
                    "foreground_cwd": str(self.repo),
                    "agent": "agy",
                    "agent_status": "working",
                    "revision": 1,
                }
            },
            "agents": {},
            "terminals": {
                lead_tid: {
                    "address": lead_tid,
                    "cwd": str(self.repo),
                    "labels": {"where": "repo / 1"},
                    "state": "live",
                    "status": {"app": "antigravity", "state": "working"},
                    "turn": 1,
                    "messages": [],
                    "screen": "",
                },
                other_tid: {
                    "address": other_tid,
                    "cwd": "/tmp/unrelated-repo",
                    "labels": {"mesh.run": "other-run", "mesh.name": "stranger", "mesh.role": "builder"},
                    "state": "live",
                    "status": {"app": "codex", "state": "idle"},
                    "turn": 5,
                    "messages": [],
                    "screen": "",
                },
                unreg_tid: {
                    "address": unreg_tid,
                    "cwd": str(self.repo),
                    "labels": {},
                    "state": "live",
                    "status": {"app": "zsh", "state": "idle"},
                    "turn": 0,
                    "messages": [],
                    "screen": "",
                },
            },
        }
        self.state_path.write_text(json.dumps(initial, indent=2), encoding="utf-8")

        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        for tool in ("git", "python3", "env"):
            found = shutil.which(tool)
            if found:
                link = bin_dir / tool
                if not link.exists():
                    link.symlink_to(found)
        if include_rodeo:
            rodeo_bin = bin_dir / "rodeo"
            rodeo_bin.write_text(FAKE_RODEO_BODY, encoding="utf-8")
            rodeo_bin.chmod(0o755)
            hc_bin = bin_dir / "hc"
            hc_bin.write_text(FAKE_HC_BODY, encoding="utf-8")
            hc_bin.chmod(0o755)
        self.path_env = str(bin_dir)

    def read_state(self) -> dict:
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def write_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def calls(self) -> list[dict]:
        return [json.loads(ln) for ln in self.log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def run(
        self,
        args: list[str],
        *,
        cwd: Path | None = None,
        terminal_id: str = "t_lead",
    ) -> tuple[subprocess.CompletedProcess[str], dict]:
        env = {
            **os.environ,
            "PATH": self.path_env,
            "FAKE_MESH_STATE": str(self.state_path),
            "FAKE_MESH_LOG": str(self.log_path),
            "HC_TERMINAL_ID": terminal_id,
        }
        proc = subprocess.run(
            [sys.executable, str(CLI_SCRIPT), *args],
            cwd=cwd or self.repo,
            env=env,
            capture_output=True,
            text=True,
        )
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
        return proc, payload


def test_cli_script_is_executable():
    assert CLI_SCRIPT.is_file(), "rodeo-mesh.py must exist"
    assert CLI_SCRIPT.stat().st_mode & stat.S_IXUSR, "rodeo-mesh.py must be executable"


def test_doctor_and_route_tiers_and_fallbacks(tmp_path: Path):
    h = MeshHarness(tmp_path)
    proc, data = h.run(["doctor"])
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert data["rodeo_available"] is True
    assert data["hc_running"] is True
    assert data["inside_rodeo"] is True
    assert data["in_linked_worktree"] is False
    assert data["available_tiers"] == ["L1", "L2", "L3"]

    # Nonexistent --cwd fails cleanly with INVALID_ARGS (exit 2), never exit 8
    proc, bad_cwd = h.run(["doctor", "--cwd", str(tmp_path / "does-not-exist")])
    assert proc.returncode == 2
    assert bad_cwd["error"]["code"] == "INVALID_ARGS"

    # L1 / L2 / L3 routing ladder
    assert h.run(["route", "--writers", "1"])[1]["tier"] == "L1"
    assert h.run(["route", "--writers", "1", "--heterogeneous"])[1]["tier"] == "L2"
    assert h.run(["route", "--writers", "2"])[1]["tier"] == "L3"
    assert h.run(["route", "--writers", "1", "--competing-hypotheses"])[1]["tier"] == "L3"

    # Stopped hc never silently bypasses rodeo
    h_down = MeshHarness(tmp_path / "down", hc_running=False)
    proc, d_down = h_down.run(["doctor"])
    assert proc.returncode == 0
    assert d_down["rodeo_available"] is True and d_down["hc_running"] is False
    assert h_down.run(["route", "--writers", "2"])[1]["fallback"] == "prompt-start-hc-or-native-git-worktree"

    # Missing rodeo binary falls back to native git worktree
    h_no = MeshHarness(tmp_path / "no-rodeo", include_rodeo=False)
    assert h_no.run(["route", "--writers", "2"])[1]["fallback"] == "native-git-worktree"


def test_init_preserves_max_hop_clears_stale_hops_and_hydrates_real_hc_ls(tmp_path: Path):
    h = MeshHarness(tmp_path)
    proc, init1 = h.run(["init", "--run", "run-alpha", "--max-hop", "5"])
    assert proc.returncode == 0, proc.stderr
    assert init1["max_hop"] == 5

    # Idempotent init after /compact MUST preserve max_hop=5 (F7a) and existing ws/pane even if pane current fails
    state = h.read_state()
    state["pane_current_empty"] = True
    state["terminals"]["t_lead"]["labels"]["mesh.hop.old"] = "5"
    h.write_state(state)

    proc, init2 = h.run(["init"])
    assert proc.returncode == 0, proc.stderr
    assert init2["run"] == "run-alpha"
    assert init2["reused"] is True
    assert init2["max_hop"] == 5
    lead_lb = h.read_state()["terminals"]["t_lead"]["labels"]
    assert lead_lb["mesh.max_hop"] == "5"
    assert lead_lb["mesh.ws"] == "sp_lead"

    # Roster hydrates real `hc ls --json` object schema (no `labels` in ls output!) and enforces Scope Hygiene (F1)
    proc, ros = h.run(["roster"])
    assert proc.returncode == 0, proc.stderr
    assert [m["name"] for m in ros["members"]] == ["lead"]

    # Starting a fresh run (--force-new) clears stale mesh.hop.* labels from Lead (F7b)
    proc, init3 = h.run(["init", "--run", "run-beta", "--force-new"])
    assert proc.returncode == 0, proc.stderr
    assert init3["reused"] is False
    lead_lb = h.read_state()["terminals"]["t_lead"]["labels"]
    assert "mesh.hop.old" not in lead_lb
    assert lead_lb["mesh.max_hop"] == "3"

    # Zero repo or .git files created
    status = subprocess.run(["git", "status", "--porcelain"], cwd=h.repo, capture_output=True, text=True, check=True)
    assert status.stdout == ""
    assert not list((h.repo / ".git").glob("*mesh*"))


def test_spawn_l2_tab_single_writer_overlap_bypass_flags_and_prevalidation(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-l2"])[0].returncode == 0

    # Missing --task-file must fail BEFORE creating any tab (F9); reserved/empty --role rejected (R2-5)
    proc, bad_tf = h.run(["spawn", "--tier", "L2", "--name", "ghost", "--task-file", str(tmp_path / "missing.txt")])
    assert proc.returncode == 2
    assert bad_tf["error"]["code"] == "INVALID_ARGS"
    assert h.run(["spawn", "--tier", "L2", "--name", "helper", "--role", "lead"])[0].returncode == 2
    assert h.run(["spawn", "--tier", "L2", "--name", "helper", "--role", ""])[0].returncode == 2
    assert not any(c["bin"] == "rodeo" and c["argv"][:2] == ["tab", "create"] for c in h.calls())

    # L2 read-only critic on codex -> tab create (no split) + codex bypass flags
    proc, c1 = h.run(
        [
            "spawn",
            "--tier",
            "L2",
            "--name",
            "critic-1",
            "--role",
            "critic",
            "--kind",
            "codex",
            "--write",
            "read-only",
            "--barrier",
            "blind",
        ]
    )
    assert proc.returncode == 0, proc.stderr
    assert c1["member"]["tier"] == "L2" and c1["member"]["barrier"] == "blind"
    assert any(c["bin"] == "rodeo" and c["argv"][:2] == ["tab", "create"] for c in h.calls())
    assert not any(c["bin"] == "rodeo" and c["argv"][:2] == ["pane", "split"] for c in h.calls())

    state = h.read_state()
    critic_agent = next(a for a in state["agents"].values() if a["name"] == "critic-1")
    assert "--dangerously-bypass-approvals-and-sandbox" in critic_agent["start_args"]
    assert "--no-daemon" in critic_agent["start_args"]

    # First L2 writer on agy in repo root
    proc, _ = h.run(
        ["spawn", "--tier", "L2", "--name", "dev-1", "--role", "builder", "--kind", "agy", "--write", "write"]
    )
    assert proc.returncode == 0, proc.stderr
    agy_agent = next(a for a in h.read_state()["agents"].values() if a["name"] == "dev-1")
    assert "--dangerously-skip-permissions" in agy_agent["start_args"]
    settings_json = json.loads(agy_agent["start_args"][agy_agent["start_args"].index("--settings") + 1])
    assert settings_json == {"trustedWorkspaces": [str(h.repo.resolve())]}

    # Second L2 writer even in subdirectory (/repo/src) MUST fail with L2_WRITER_CONFLICT (F9a)
    proc, w2 = h.run(
        [
            "spawn",
            "--tier",
            "L2",
            "--name",
            "dev-2",
            "--cwd",
            str(h.repo / "src"),
            "--kind",
            "pi",
            "--write",
            "write",
        ]
    )
    assert proc.returncode == 2
    assert w2["error"]["code"] == "L2_WRITER_CONFLICT"

    # Second L2 with test-only on pi IS allowed + pi gets --approve
    proc, _ = h.run(
        ["spawn", "--tier", "L2", "--name", "ver-1", "--role", "verifier", "--kind", "pi", "--write", "test-only"]
    )
    assert proc.returncode == 0, proc.stderr
    pi_agent = next(a for a in h.read_state()["agents"].values() if a["name"] == "ver-1")
    assert "--approve" in pi_agent["start_args"]


def test_spawn_l3_worktree_detach_reentry_bypass_guard_and_missing_wt_path(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-l3"])[0].returncode == 0

    task_file = tmp_path / "brief.md"
    task_file.write_text("Implement auth slice\n", encoding="utf-8")

    # Spawn L3 worktree with claude + --task-file
    proc, w1 = h.run(
        [
            "spawn",
            "--tier",
            "L3",
            "--name",
            "w1-auth",
            "--role",
            "builder",
            "--kind",
            "claude",
            "--branch",
            "feat/auth",
            "--acl",
            "lead,w2-api",
            "--task-file",
            str(task_file),
        ]
    )
    assert proc.returncode == 0, proc.stderr
    wt_path = Path(w1["member"]["cwd"])
    assert wt_path.is_dir()
    claude_agent = next(a for a in h.read_state()["agents"].values() if a["name"] == "w1-auth")
    assert "--dangerously-skip-permissions" in claude_agent["start_args"]

    # Re-entry guard EVEN when worker passes --cwd <main_repo> from inside linked worktree (F5)
    proc, nested = h.run(
        ["spawn", "--tier", "L3", "--name", "w-nested", "--branch", "feat/nested", "--cwd", str(h.repo)],
        cwd=wt_path,
        terminal_id=w1["member"]["terminal_id"],
    )
    assert proc.returncode == 2
    assert nested["error"]["code"] == "REENTRY_GUARD"

    # L3 --detach opens vim left + agent right split
    proc, det = h.run(
        ["spawn", "--tier", "L3", "--name", "w-det", "--branch", "feat/det", "--detach", "--task", "Fire and forget"]
    )
    assert proc.returncode == 0, proc.stderr
    assert det["detach"] is True
    assert any(r[1:] == ["vim"] for r in h.read_state().get("pane_runs", []))

    # Missing worktree path in rodeo JSON MUST raise RODEO_ERROR rather than silently resolving Path.cwd() (F8a)
    state = h.read_state()
    state["omit_worktree_path"] = True
    h.write_state(state)
    proc, bad_wt = h.run(["spawn", "--tier", "L3", "--name", "w-nopath", "--branch", "feat/nopath"])
    assert proc.returncode == 8
    assert bad_wt["error"]["code"] == "RODEO_ERROR"

    # Startup blocked returns exit 9 BLOCKED_STARTUP with screen text read via pane_id
    state = h.read_state()
    state["omit_worktree_path"] = False
    state["fail_start_name"] = "w2-blocked"
    h.write_state(state)
    proc, blk = h.run(["spawn", "--tier", "L3", "--name", "w2-blocked", "--branch", "feat/blk"])
    assert proc.returncode == 9
    assert blk["error"]["code"] == "BLOCKED_STARTUP"
    assert "Trust workspace dialog" in blk["error"]["details"]["screen"]


def test_send_mailbox_security_boundaries_hop_anti_clobber_and_role_guards(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-msg", "--max-hop", "2"])[0].returncode == 0

    _, w1 = h.run(
        [
            "spawn",
            "--tier",
            "L3",
            "--name",
            "w1-auth",
            "--role",
            "builder",
            "--branch",
            "feat/w1",
            "--acl",
            "lead,w2-api",
        ]
    )
    _, w2 = h.run(
        [
            "spawn",
            "--tier",
            "L3",
            "--name",
            "w2-api",
            "--role",
            "builder",
            "--branch",
            "feat/w2",
            "--acl",
            "lead,w1-auth",
        ]
    )
    _, critic = h.run(
        [
            "spawn",
            "--tier",
            "L2",
            "--name",
            "critic-1",
            "--role",
            "critic",
            "--write",
            "read-only",
            "--barrier",
            "blind",
        ]
    )
    w1_tid = w1["member"]["terminal_id"]
    w2_tid = w2["member"]["terminal_id"]
    critic_tid = critic["member"]["terminal_id"]

    # Role boundaries (F4, R2-3, R2-7): non-lead cannot spawn, hijack active run via init, read lead, abort, or cleanup
    assert h.run(["spawn", "--tier", "L2", "--name", "rogue"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["init"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["init", "--run", "run-msg", "--force-new"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["init", "--run", "run-msg"], terminal_id="t_unregistered")[0].returncode == 6
    assert h.run(["read", "lead"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["abort", "w2-api"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["cleanup", "--all"], terminal_id=w1_tid)[0].returncode == 6
    assert h.run(["abort", "lead"], terminal_id="t_lead")[0].returncode == 2
    assert h.run(["roster", "--run", "other-run"], terminal_id=w1_tid)[0].returncode == 3
    assert h.run(["roster", "--run", "run-msg"], terminal_id="t_unregistered")[0].returncode == 3

    # Blind-barrier critic CANNOT read builder transcript (F4a)
    proc, blind_rd = h.run(["read", "w1-auth"], terminal_id=critic_tid)
    assert proc.returncode == 5
    assert blind_rd["error"]["code"] == "BARRIER_DENIED"

    # Peer-to-peer send with --attach (`hc put`) and --wait anti-clobber (F3):
    # Even if peer bumps mesh.hop.t-auth to 2 while sender blocks in --wait, sender MUST NOT overwrite it back to 1!
    log_file = tmp_path / "trace.log"
    log_file.write_text("failure trace\n", encoding="utf-8")
    state = h.read_state()
    state["bump_hop_during_wait"] = {"key": "mesh.hop.t-auth", "value": 2}
    h.write_state(state)
    proc, s1 = h.run(
        [
            "send",
            "w2-api",
            "--act",
            "ASK_CONTRACT",
            "--thread",
            "t-auth",
            "--ref",
            "feat/w1",
            "--attach",
            str(log_file),
            "--wait",
            "--",
            "Confirm JWT exp field type",
        ],
        terminal_id=w1_tid,
    )
    assert proc.returncode == 0, proc.stderr
    assert s1["hop"] == "1/2"
    assert s1["attached_path"]
    assert h.read_state()["terminals"]["t_lead"]["labels"]["mesh.hop.t-auth"] == "2"

    # Next peer send on t-auth now sees authoritative hop=2/2 and fails with HOP_LIMIT_EXCEEDED (exit 4)!
    proc, s3 = h.run(
        ["send", "w1-auth", "--act", "INFORM", "--thread", "t-auth", "--", "overflow"],
        terminal_id=w2_tid,
    )
    assert proc.returncode == 4
    assert s3["error"]["code"] == "HOP_LIMIT_EXCEEDED"

    # Pre-delivery hc send failure rolls back reserved hop cleanly (F3)
    state = h.read_state()
    state["fail_hc_send_once"] = True
    h.write_state(state)
    proc, fail_s = h.run(
        ["send", "w2-api", "--act", "ASK_CONTRACT", "--thread", "t-rollback", "--", "test rollback"],
        terminal_id=w1_tid,
    )
    assert proc.returncode == 9
    assert "mesh.hop.t-rollback" not in h.read_state()["terminals"]["t_lead"]["labels"]

    # Blind barrier, ACL, Scope Hygiene, ACK/empty, invalid thread, blocked target
    assert h.run(["send", "critic-1", "--act", "INFORM", "--", "rationale"], terminal_id=w1_tid)[0].returncode == 5
    assert h.run(["send", "critic-1", "--act", "TASK", "--", "blind diff"], terminal_id="t_lead")[0].returncode == 0
    assert h.run(["send", "w1-auth", "--act", "INFORM", "--", "bypass"], terminal_id=critic_tid)[0].returncode == 6
    assert h.run(["send", "stranger", "--act", "INFORM", "--", "hi"], terminal_id="t_lead")[0].returncode == 3
    assert h.run(["send", "lead", "--act", "ACK", "--", "thanks"], terminal_id=w1_tid)[0].returncode == 2
    assert h.run(["send", "lead", "--act", "READY", "--", "   "], terminal_id=w1_tid)[0].returncode == 2
    assert (
        h.run(["send", "w2-api", "--act", "INFORM", "--thread", "BAD.KEY!", "--", "x"], terminal_id=w1_tid)[
            0
        ].returncode
        == 2
    )

    # Corrupted integer metadata yields structured JSON error INVALID_STATE instead of raw traceback (F9c)
    state = h.read_state()
    state["terminals"]["t_lead"]["labels"]["mesh.max_hop"] = "corrupted"
    h.write_state(state)
    proc, corrupt = h.run(["send", "w2-api", "--act", "INFORM", "--thread", "t2", "--", "hi"], terminal_id=w1_tid)
    assert proc.returncode == 2
    assert corrupt["error"]["code"] == "INVALID_STATE"

    # Lead missing -> NO worker self-promotion (F2)
    state = h.read_state()
    state["terminals"]["t_lead"]["labels"]["mesh.role"] = "dead"
    h.write_state(state)
    proc, no_lead = h.run(["send", "w2-api", "--act", "INFORM", "--thread", "t3", "--", "hi"], terminal_id=w1_tid)
    assert proc.returncode == 3
    assert no_lead["error"]["code"] == "NOT_IN_RUN"


def test_wait_stale_retry_timeout_concurrent_any_json_read_and_fail_closed_cleanup(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-ops"])[0].returncode == 0

    _, l2 = h.run(["spawn", "--tier", "L2", "--name", "critic-1", "--role", "critic", "--kind", "codex"])
    _, l3 = h.run(["spawn", "--tier", "L3", "--name", "w1-auth", "--role", "builder", "--branch", "feat/clean"])
    l2_tid = l2["member"]["terminal_id"]
    l3_tid = l3["member"]["terminal_id"]
    l3_pane = l3["member"]["pane_id"]
    l3_wt = Path(l3["member"]["cwd"])

    # Stale turn retries until turn actually advances on 2nd wait call (F6a)
    state = h.read_state()
    state["terminals"][l3_tid]["turn"] = 2
    state["terminals"][l3_tid]["screen"] = '{"status": "READY", "tests": 12}'
    state["advance_on_wait"] = True
    state["wait_calls_before_advance"] = {"w1-auth": 2}
    state["wait_final_state"] = "done"
    h.write_state(state)

    proc, w_res = h.run(["wait", "w1-auth", "--since-turn", "2", "--timeout", "5000"])
    assert proc.returncode == 0, proc.stderr
    assert w_res["stale_retries"] >= 1
    assert w_res["turn"] == 3
    # Pane-ID targeting (F4d) and omitted --until verified
    assert any(
        c["bin"] == "rodeo" and c["argv"][:3] == ["agent", "wait", l3_pane] and "--until" not in c["argv"]
        for c in h.calls()
    )

    # Explicit --since-turn MUST NOT be bypassed by stale mesh.dispatched_cseq from an earlier send (R2-2)
    assert h.run(["send", "w1-auth", "--act", "TASK", "--", "earlier task"])[0].returncode == 0
    state = h.read_state()
    state["advance_on_wait"] = False
    h.write_state(state)
    proc, w_to = h.run(["wait", "w1-auth", "--since-turn", "99", "--timeout", "400"])
    assert proc.returncode == 8
    assert w_to["error"]["code"] == "WAIT_TIMEOUT"

    # Real `rodeo 0.2.2` `agent wait` timeout error (`error.code == "timeout"`) maps to WAIT_TIMEOUT (R2-4)
    state = h.read_state()
    state["timeout_wait_by_name"] = {"w1-auth": True}
    h.write_state(state)
    proc, w_rt = h.run(["wait", "w1-auth", "--timeout", "400"])
    assert proc.returncode == 8
    assert w_rt["error"]["code"] == "WAIT_TIMEOUT"

    # Concurrent `wait --any` terminates slow waiter immediately and exits well under slow delay (R2-1)
    state = h.read_state()
    state["timeout_wait_by_name"] = {}
    state["terminals"][l2_tid]["status"]["state"] = "working"
    state["terminals"][l3_tid]["status"]["state"] = "working"
    state["advance_on_wait"] = True
    state["wait_calls_before_advance"] = {"w1-auth": 1, "critic-1": 1}
    state["wait_delay_by_name"] = {"critic-1": 3.0, "w1-auth": 0.05}
    state["wait_final_state"] = "idle"
    h.write_state(state)
    t0 = time.monotonic()
    proc, w_any = h.run(["wait", "--any", "--timeout", "5000"])
    elapsed = time.monotonic() - t0
    assert proc.returncode == 0, proc.stderr
    assert "w1-auth" in w_any["workers"]
    assert elapsed < 1.5, f"wait --any blocked on losing slow waiter ({elapsed:.2f}s >= 1.5s)"

    # Read preserves verbatim JSON terminal output WITHOUT ANSI SGR escape sequences (F8b, R2-6)
    proc, rd = h.run(["read", "w1-auth", "--lines", "40"])
    assert proc.returncode == 0, proc.stderr
    assert '{"status": "READY", "tests": 12}' in rd["output"]
    assert "\x1b[" not in rd["output"]

    # Abort (pane-ID targeted) & notify
    proc, _ = h.run(["abort", "w1-auth"])
    assert proc.returncode == 0
    assert any(k["target"] == l3_pane and k["keys"] == ["ctrl+c"] for k in h.read_state().get("keys", []))
    proc, _ = h.run(["notify", "--kind", "request", "--title", "Blocked", "--body", "check w1"])
    assert proc.returncode == 0

    # Dirty worktree + broken git metadata BOTH fail closed without --force (F9b)
    (l3_wt / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    proc, dirty_cl = h.run(["cleanup", "w1-auth"])
    assert proc.returncode == 7 and dirty_cl["error"]["code"] == "DIRTY_WORKTREE"
    assert l3_wt.exists()

    # Force cleanup removes checkout while preserving branch
    proc, _ = h.run(["cleanup", "w1-auth", "--force"])
    assert proc.returncode == 0
    assert not l3_wt.exists()
    branches = subprocess.run(["git", "branch", "--list", "feat/clean"], cwd=h.repo, capture_output=True, text=True)
    assert "feat/clean" in branches.stdout

    # Cleanup --all closes remaining L2 tab, clears Lead mesh.* labels, and spares other-run terminal
    proc, _ = h.run(["cleanup", "--all"])
    assert proc.returncode == 0
    state = h.read_state()
    assert state["terminals"][l2_tid]["state"] == "finished"
    assert state["terminals"]["t_other_repo"]["state"] == "live"
    lead_labels = state["terminals"]["t_lead"]["labels"]
    assert not any(k.startswith("mesh.") for k in lead_labels)
    assert lead_labels.get("where") == "repo / 1"


def test_concurrent_peer_send_enforces_exact_hop_cap(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-hop-race", "--max-hop", "2"])[0].returncode == 0
    _, w1 = h.run(
        [
            "spawn",
            "--tier",
            "L3",
            "--name",
            "w1-auth",
            "--role",
            "builder",
            "--branch",
            "feat/w1",
            "--acl",
            "lead,w2-api",
        ]
    )
    _, w2 = h.run(
        [
            "spawn",
            "--tier",
            "L3",
            "--name",
            "w2-api",
            "--role",
            "builder",
            "--branch",
            "feat/w2",
            "--acl",
            "lead,w1-auth",
        ]
    )
    w1_tid = w1["member"]["terminal_id"]
    w2_tid = w2["member"]["terminal_id"]

    barrier = threading.Barrier(4)
    jobs = [
        (["send", "w2-api", "--act", "ASK_CONTRACT", "--thread", "t-race", "--", "msg-1"], w1_tid),
        (["send", "w1-auth", "--act", "INFORM", "--thread", "t-race", "--", "msg-2"], w2_tid),
        (["send", "w2-api", "--act", "ASK_CONTRACT", "--thread", "t-race", "--", "msg-3"], w1_tid),
        (["send", "w1-auth", "--act", "INFORM", "--thread", "t-race", "--", "msg-4"], w2_tid),
    ]

    def run_synced(argv: list[str], tid: str) -> tuple[subprocess.CompletedProcess[str], dict]:
        barrier.wait()
        return h.run(argv, terminal_id=tid)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = [fut.result() for fut in [pool.submit(run_synced, argv, tid) for argv, tid in jobs]]

    ok_res = [(p, d) for p, d in results if p.returncode == 0]
    rejected_res = [(p, d) for p, d in results if p.returncode != 0]

    assert len(ok_res) == 2, f"expected exactly 2 successes, got {[(p.returncode, d) for p, d in results]}"
    assert {d["hop"] for _, d in ok_res} == {"1/2", "2/2"}
    assert len(rejected_res) == 2
    assert all(p.returncode == 4 and d["error"]["code"] == "HOP_LIMIT_EXCEEDED" for p, d in rejected_res)

    state = h.read_state()
    assert state["terminals"]["t_lead"]["labels"]["mesh.hop.t-race"] == "2"
    total_delivered = len(state["terminals"][w1_tid]["messages"]) + len(state["terminals"][w2_tid]["messages"])
    assert total_delivered == 2

    # Per-sender seq tokens remain strictly unique (no clobber under concurrent sends)
    seqs_by_sender: dict[str, list[int]] = {}
    for _, d in ok_res:
        seqs_by_sender.setdefault(d["from"], []).append(d["seq"])
    for sender_name, seqs in seqs_by_sender.items():
        assert len(seqs) == len(set(seqs)), f"duplicate seq for {sender_name}: {seqs}"


def test_wait_all_cancels_slow_worker_on_early_failure(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-wait-cancel"])[0].returncode == 0

    _, l2 = h.run(["spawn", "--tier", "L2", "--name", "critic-1", "--role", "critic", "--kind", "codex"])
    _, l3 = h.run(["spawn", "--tier", "L3", "--name", "w1-auth", "--role", "builder", "--branch", "feat/wait-cancel"])
    l2_tid = l2["member"]["terminal_id"]
    l3_tid = l3["member"]["terminal_id"]

    state = h.read_state()
    state["terminals"][l2_tid]["status"]["state"] = "working"
    state["terminals"][l3_tid]["status"]["state"] = "working"
    state["timeout_wait_by_name"] = {"w1-auth": True}
    state["wait_delay_by_name"] = {"critic-1": 3.0}
    h.write_state(state)

    t0 = time.monotonic()
    proc, data = h.run(["wait", "--all", "--timeout", "10000"])
    elapsed = time.monotonic() - t0

    assert proc.returncode == 8, proc.stderr
    assert data["error"]["code"] == "WAIT_TIMEOUT"
    assert elapsed < 1.5, f"wait --all did not cancel slow worker promptly ({elapsed:.2f}s >= 1.5s)"


def test_cleanup_fail_closed_on_corrupted_git_worktree_metadata(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-corrupt-git"])[0].returncode == 0

    _, l2 = h.run(["spawn", "--tier", "L2", "--name", "critic-1", "--role", "critic", "--kind", "codex"])
    _, l3 = h.run(["spawn", "--tier", "L3", "--name", "w1-auth", "--role", "builder", "--branch", "feat/corrupt-git"])
    l2_tid = l2["member"]["terminal_id"]
    l3_wt = Path(l3["member"]["cwd"])

    # Corrupt .git pointer without adding any dirty files
    (l3_wt / ".git").write_text("gitdir: /nonexistent/corrupted/gitdir\n", encoding="utf-8")

    proc, data = h.run(["cleanup", "--all"])
    assert proc.returncode == 7, proc.stderr
    assert data["error"]["code"] == "DIRTY_WORKTREE"
    assert any("git status failed" in item for item in data["error"]["details"]["dirty_files"])
    assert l3_wt.exists()
    # Atomic preflight must NOT close sibling L2 tab before refusing cleanup
    assert h.read_state()["terminals"][l2_tid]["state"] == "live"


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory mode 000")
def test_cleanup_fail_closed_on_unreadable_worktree_dir(tmp_path: Path):
    h = MeshHarness(tmp_path)
    assert h.run(["init", "--run", "run-unreadable-wt"])[0].returncode == 0

    _, l3 = h.run(["spawn", "--tier", "L3", "--name", "w1-auth", "--role", "builder", "--branch", "feat/unreadable"])
    l3_wt = Path(l3["member"]["cwd"])

    os.chmod(l3_wt, 0o000)
    try:
        proc, data = h.run(["cleanup", "w1-auth"])
    finally:
        os.chmod(l3_wt, 0o755)

    assert proc.returncode == 7, f"expected exit 7 DIRTY_WORKTREE, got {proc.returncode}; stderr={proc.stderr!r}"
    assert data.get("ok") is False, f"expected structured JSON error on stdout, got {proc.stdout!r}"
    assert data["error"]["code"] == "DIRTY_WORKTREE"
    assert l3_wt.exists()
