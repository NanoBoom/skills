from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import REPO

VERIFY_SCRIPT = REPO / "plugins/dev/skills/dev-orchestrator/scripts/verify-slice.sh"


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Verify Test"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=root, check=True)


def _clean_path(tmp_path: Path, *, extras: dict[str, str] | None = None) -> str:
    """Build a deterministic PATH with core POSIX/git/go tools and without linters/mutators."""
    clean_bin = tmp_path / "clean-bin"
    clean_bin.mkdir(exist_ok=True)
    for tool in (
        "git",
        "go",
        "awk",
        "sed",
        "grep",
        "tee",
        "xargs",
        "dirname",
        "mktemp",
        "rm",
        "cat",
        "printf",
        "tr",
        "cut",
        "head",
        "tail",
        "bash",
        "sh",
        "env",
        "sort",
        "shasum",
        "sha256sum",
        "cksum",
        "mkdir",
        "paste",
        "readlink",
    ):
        found = shutil.which(tool)
        if found:
            link = clean_bin / tool
            if not link.exists():
                link.symlink_to(found)
    if extras:
        stub_bin = tmp_path / "stub-bin"
        stub_bin.mkdir(exist_ok=True)
        for name, body in extras.items():
            p = stub_bin / name
            p.write_text(body, encoding="utf-8")
            p.chmod(0o755)
        return f"{stub_bin}:{clean_bin}"
    return str(clean_bin)


def _run_gate(cwd: Path, args: list[str], *, path_env: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": path_env}
    return subprocess.run(
        ["bash", str(VERIFY_SCRIPT), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def test_verify_slice_bash_syntax_and_executable():
    assert VERIFY_SCRIPT.stat().st_mode & 0o111, "verify-slice.sh must be executable"
    res = subprocess.run(["bash", "-n", str(VERIFY_SCRIPT)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_verify_slice_snapshot_no_changes_and_test_only_with_uncommitted_prod(tmp_path: Path):
    """Layer-3 workspace integrity works even when builder has uncommitted prod edits."""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests/unit").mkdir(parents=True)
    (repo / "src/app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests/unit/test_app.py").write_text("def test_add():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    _init_git_repo(repo)
    path_env = _clean_path(tmp_path)

    # Builder makes uncommitted production edit before critic/verifier runs
    (repo / "src/app.py").write_text("def add(a, b):\n    return a + b + 0\n", encoding="utf-8")
    snap = tmp_path / "snap.sha256"
    saved = _run_gate(repo, ["--snapshot-save", str(snap)], path_env=path_env)
    assert saved.returncode == 0, saved.stdout + saved.stderr

    # 1. Read-only critic makes zero changes -> --expect no-changes passes
    ok_ro = _run_gate(repo, ["--snapshot-check", str(snap), "--expect", "no-changes"], path_env=path_env)
    assert ok_ro.returncode == 0, ok_ro.stdout + ok_ro.stderr

    # 2. Verifier edits nested test file (tests/unit/test_app.py) and adds untracked nested test ->
    #    fails no-changes, passes test-only despite builder's uncommitted prod edit!
    (repo / "tests/unit/test_app.py").write_text("def test_add():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    (repo / "tests/unit/test_edge.py").write_text("def test_edge():\n    assert True\n", encoding="utf-8")

    fail_ro = _run_gate(repo, ["--snapshot-check", str(snap), "--expect", "no-changes"], path_env=path_env)
    assert fail_ro.returncode != 0
    assert "tests/unit/test_app.py" in fail_ro.stderr

    ok_to = _run_gate(repo, ["--snapshot-check", str(snap), "--expect", "test-only"], path_env=path_env)
    assert ok_to.returncode == 0, ok_to.stdout + ok_to.stderr

    # 3. Verifier touches a production file -> --expect test-only catches it immediately
    (repo / "src/app.py").write_text("def add(a, b):\n    return a + b + 1\n", encoding="utf-8")
    fail_to = _run_gate(repo, ["--snapshot-check", str(snap), "--expect", "test-only"], path_env=path_env)
    assert fail_to.returncode != 0
    assert "src/app.py" in fail_to.stderr


def test_verify_slice_anti_reward_hacking_and_nested_test_filter(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests/unit").mkdir(parents=True)
    (repo / "src/app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests/unit/test_app.py").write_text("def test_add():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    _init_git_repo(repo)
    path_env = _clean_path(tmp_path)

    # 1. Nested tests/unit/test_app.py is recognized as non-prod under --test-only
    (repo / "tests/unit/test_app.py").write_text("def test_add():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    ok = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert ok.returncode == 0, ok.stdout + ok.stderr

    # 2. Unapproved Python skip is blocked
    (repo / "tests/unit/test_app.py").write_text(
        "import pytest\n@pytest.mark.skip(reason='flaky')\ndef test_add():\n    pass\n",
        encoding="utf-8",
    )
    bad_skip = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert bad_skip.returncode != 0
    assert "unapproved Python test skip" in bad_skip.stderr

    # 3. Approved Python skip with # skip-approved: <reason> passes
    (repo / "tests/unit/test_app.py").write_text(
        "import pytest\n"
        "@pytest.mark.skip(reason='ext')  # skip-approved: requires live DB\n"
        "def test_add():\n"
        "    pass\n",
        encoding="utf-8",
    )
    ok_skip = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert ok_skip.returncode == 0, ok_skip.stdout + ok_skip.stderr

    # 4. Bare # noqa is blocked
    (repo / "tests/unit/test_app.py").write_text("x = 1  # noqa\n", encoding="utf-8")
    bad_noqa = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert bad_noqa.returncode != 0
    assert "bare # noqa" in bad_noqa.stderr

    # 5. JS/TS unapproved test.skip is blocked in untracked file
    (repo / "tests/unit/test_app.py").write_text("def test_add():\n    assert 1 == 1\n", encoding="utf-8")
    (repo / "src/foo.test.ts").write_text("test.skip('flaky', () => {});\n", encoding="utf-8")
    bad_js = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert bad_js.returncode != 0
    assert "unapproved JS/TS test skip" in bad_js.stderr
    (repo / "src/foo.test.ts").unlink()

    # 6. --test-only fails when production file changes
    (repo / "src/app.py").write_text("def add(a, b):\n    return a + b + 1\n", encoding="utf-8")
    bad_prod = _run_gate(repo, ["--stack", "none", "--test-only"], path_env=path_env)
    assert bad_prod.returncode != 0
    assert "--test-only violation" in bad_prod.stderr


def test_verify_slice_honest_real_infra_gate_and_overlay(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "migrations").mkdir(parents=True)
    (repo / "custom_db").mkdir(parents=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _init_git_repo(repo)
    path_env = _clean_path(tmp_path)

    # Default infra path blocks without --real-infra
    (repo / "migrations/0001_init.sql").write_text("CREATE TABLE t (id INT);\n", encoding="utf-8")
    blocked = _run_gate(repo, ["--stack", "none"], path_env=path_env)
    assert blocked.returncode != 0
    assert "BLOCKED_NEEDS_REAL_INFRA" in blocked.stderr

    # Honor-system --real-infra WITHOUT .agents/verify-project.sh is rejected!
    fake_real = _run_gate(repo, ["--stack", "none", "--real-infra"], path_env=path_env)
    assert fake_real.returncode != 0
    assert "honor-system stamps are forbidden" in fake_real.stderr

    # --allow-offline-mock passes with prominent NOT MERGEABLE label
    wip = _run_gate(repo, ["--stack", "none", "--allow-offline-mock"], path_env=path_env)
    assert wip.returncode == 0
    assert "OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)" in wip.stdout

    # With .agents/verify-project.sh present, --real-infra executes it and passes honestly
    (repo / ".agents").mkdir()
    hook = repo / ".agents/verify-project.sh"
    hook.write_text('#!/usr/bin/env bash\necho "HOOK_REAL_INFRA=$REAL_INFRA"\n', encoding="utf-8")
    hook.chmod(0o755)
    real = _run_gate(repo, ["--stack", "none", "--real-infra"], path_env=path_env)
    assert real.returncode == 0, real.stdout + real.stderr
    assert "REAL-INFRA VERIFIED (via .agents/verify-project.sh)" in real.stdout
    assert "HOOK_REAL_INFRA=1" in real.stdout

    # Custom .agents/real-infra-paths overlay
    (repo / "migrations/0001_init.sql").unlink()
    (repo / ".agents/real-infra-paths").write_text("# custom infra\n^custom_db/\n", encoding="utf-8")
    (repo / "custom_db/conn.txt").write_text("pg\n", encoding="utf-8")
    overlay_blocked = _run_gate(repo, ["--stack", "none"], path_env=path_env)
    assert overlay_blocked.returncode != 0
    assert "BLOCKED_NEEDS_REAL_INFRA" in overlay_blocked.stderr


def test_verify_slice_python_respects_project_default_coverage_and_diff_mutate(tmp_path: Path):
    repo = tmp_path / "pyrepo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (repo / "src/calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests/test_calc.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _init_git_repo(repo)
    (repo / "src/calc.py").write_text("def add(a, b):\n    return a + b + 0\n", encoding="utf-8")

    stub_path = _clean_path(
        tmp_path,
        extras={
            "pytest": '#!/usr/bin/env bash\necho "PYTEST_ARGS: $*"\n',
            "mutmut": '#!/usr/bin/env bash\necho "MUTMUT_ARGS: $*"\n',
        },
    )

    # Default run does NOT inject --cov --cov-fail-under=90
    res_default = _run_gate(repo, [], path_env=stub_path)
    assert res_default.returncode == 0, res_default.stdout + res_default.stderr
    assert "PYTEST_ARGS:" in res_default.stdout
    assert "--cov" not in res_default.stdout

    # Explicit --min-cover passes --cov-fail-under; --mutate scopes to changed prod .py file
    res_cov_mut = _run_gate(repo, ["--min-cover", "85", "--mutate"], path_env=stub_path)
    assert res_cov_mut.returncode == 0, res_cov_mut.stdout + res_cov_mut.stderr
    assert "PYTEST_ARGS: --cov --cov-fail-under=85" in res_cov_mut.stdout
    assert "MUTMUT_ARGS: run --paths-to-mutate src/calc.py" in res_cov_mut.stdout


@pytest.mark.skipif(shutil.which("go") is None, reason="needs go toolchain")
def test_verify_slice_go_reverse_deps_coverage_opt_in_strict_and_mutate(tmp_path: Path):
    repo = tmp_path / "gorepo"
    (repo / "pkg/lib").mkdir(parents=True)
    (repo / "pkg/consumer").mkdir(parents=True)
    (repo / "pkg/onlytest").mkdir(parents=True)
    (repo / "go.mod").write_text("module example.com/v2test\n\ngo 1.26.0\n", encoding="utf-8")
    (repo / "pkg/lib/lib.go").write_text(
        "package lib\n\nfunc Add(a, b int) int { return a + b }\n"
        "func Unused(a int) int {\n\tif a > 0 {\n\t\treturn a\n\t}\n\treturn 0\n}\n",
        encoding="utf-8",
    )
    (repo / "pkg/lib/lib_test.go").write_text(
        'package lib\n\nimport "testing"\n\nfunc TestAdd(t *testing.T) { if Add(2, 3) != 5 { t.Fatal("bad") } }\n',
        encoding="utf-8",
    )
    (repo / "pkg/consumer/c.go").write_text(
        'package consumer\n\nimport "example.com/v2test/pkg/lib"\n\n'
        "func Double(a, b int) int { return lib.Add(a, b) * 2 }\n",
        encoding="utf-8",
    )
    (repo / "pkg/consumer/c_test.go").write_text(
        'package consumer\n\nimport "testing"\n\n'
        'func TestDouble(t *testing.T) { if Double(2, 3) != 10 { t.Fatal("bad") } }\n',
        encoding="utf-8",
    )
    (repo / "pkg/onlytest/guard_test.go").write_text(
        'package onlytest_test\n\nimport "testing"\n\nfunc TestGuard(t *testing.T) {}\n',
        encoding="utf-8",
    )
    _init_git_repo(repo)
    path_env = _clean_path(tmp_path)

    # 1. Breaking change in pkg/lib fails via auto-included reverse-dep pkg/consumer
    (repo / "pkg/lib/lib.go").write_text(
        "package lib\n\nfunc Add(a, b int) int { return a + b + 1 }\n"
        "func Unused(a int) int {\n\tif a > 0 {\n\t\treturn a\n\t}\n\treturn 0\n}\n",
        encoding="utf-8",
    )
    (repo / "pkg/lib/lib_test.go").write_text(
        'package lib\n\nimport "testing"\n\nfunc TestAdd(t *testing.T) { if Add(2, 3) != 6 { t.Fatal("bad") } }\n',
        encoding="utf-8",
    )
    rev_fail = _run_gate(repo, [], path_env=path_env)
    assert rev_fail.returncode != 0
    assert "Reverse-dep consumer pkgs : ./pkg/consumer" in rev_fail.stdout

    # 2. Compatible change with <90% coverage passes by default (telemetry only), fails with --min-cover 90
    (repo / "pkg/lib/lib.go").write_text(
        "package lib\n\n// Add sums a and b.\nfunc Add(a, b int) int { return a + b }\n"
        "func Unused(a int) int {\n\tif a > 0 {\n\t\treturn a\n\t}\n\treturn 0\n}\n",
        encoding="utf-8",
    )
    (repo / "pkg/lib/lib_test.go").write_text(
        'package lib\n\nimport "testing"\n\nfunc TestAdd(t *testing.T) { if Add(2, 3) != 5 { t.Fatal("bad") } }\n',
        encoding="utf-8",
    )
    rev_ok = _run_gate(repo, [], path_env=path_env)
    assert rev_ok.returncode == 0, rev_ok.stdout + rev_ok.stderr
    assert "telemetry only" in rev_ok.stdout
    assert "Running reverse-dependent consumer tests (-race): ./pkg/consumer" in rev_ok.stdout

    cov_fail = _run_gate(repo, ["--min-cover", "90"], path_env=path_env)
    assert cov_fail.returncode != 0
    assert "[FAIL]" in cov_fail.stdout

    # 3. --strict fails when golangci-lint is missing
    strict_fail = _run_gate(repo, ["--strict", "./pkg/lib/..."], path_env=path_env)
    assert strict_fail.returncode != 0
    assert "--strict requires golangci-lint" in strict_fail.stderr

    # 4. --mutate fails with install hint when gremlins missing; invokes stub when installed
    mut_fail = _run_gate(repo, ["--mutate", "./pkg/lib/..."], path_env=path_env)
    assert mut_fail.returncode != 0
    assert "go install github.com/go-gremlins/gremlins/cmd/gremlins@latest" in mut_fail.stderr

    stub_path = _clean_path(tmp_path, extras={"gremlins": '#!/usr/bin/env bash\necho "GREMLINS_OK: $*"\n'})
    mut_ok = _run_gate(repo, ["--mutate", "--diff-base", "HEAD", "./pkg/lib/..."], path_env=stub_path)
    assert mut_ok.returncode == 0, mut_ok.stdout + mut_ok.stderr
    assert "GREMLINS_OK: unleash --diff HEAD ./pkg/lib/..." in mut_ok.stdout

    # 5. Test-only Go package passes without false 0% failure
    nostmt_ok = _run_gate(repo, ["./pkg/onlytest/..."], path_env=path_env)
    assert nostmt_ok.returncode == 0, nostmt_ok.stdout + nostmt_ok.stderr
    assert "ALL SLICE GATES PASSED" in nostmt_ok.stdout
