from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import REPO

from tools.install import RECEIPT, install, uninstall


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "app"
    path.mkdir()
    return path


def test_codex_install_links_agents(generated: Path, tmp_path: Path):
    home = tmp_path / "home"
    report = install("codex", repo_root=generated, env={}, home=home, only="agents")
    assert not report.errors
    agent = home / ".codex/agents/dev__invariant-hunter.toml"
    assert agent.is_symlink()
    assert agent.resolve() == (generated / "build/codex/agents/dev" / agent.name).resolve()

    again = install("codex", repo_root=generated, env={}, home=home, only="agents")
    assert again.linked == 0 and again.unchanged == report.linked


def test_pi_user_and_project_install(generated: Path, tmp_path: Path, project: Path):
    home = tmp_path / "home"
    report = install("pi", repo_root=generated, env={}, home=home)
    assert report.errors == []
    assert (home / ".pi/agent/skills/dev-orchestrator/SKILL.md").is_file()
    assert (home / ".pi/agent/agents/dev__ablation-critic.md").is_symlink()

    proj_report = install("pi", repo_root=generated, env={}, home=home, project=project, copy=True)
    assert proj_report.errors == [] and proj_report.copied > 0
    assert (project / ".pi/skills/dev-orchestrator/scripts/verify-slice.sh").stat().st_mode & 0o111
    receipt = json.loads((project / ".pi" / RECEIPT).read_text())
    assert {"path": "skills/dev-orchestrator", "plugin": "dev", "kind": "skills"} in receipt["entries"]

    uninstalled = uninstall("pi", repo_root=generated, env={}, home=home, project=project)
    assert uninstalled.errors == []
    assert not (project / ".pi/skills").exists()
    assert not (project / ".pi" / RECEIPT).exists()


def test_agy_user_and_project_install(generated: Path, tmp_path: Path, project: Path):
    home = tmp_path / "home"
    env = {"AGY_CONFIG_DIR": str(home / "agy")}
    report = install("agy", repo_root=generated, env=env, home=home)
    assert report.errors == []
    assert (home / "agy/skills/dev-orchestrator/SKILL.md").is_file()
    assert (home / "agy/skills/wishful-empirical/SKILL.md").is_file()
    assert (home / "agy/agents/dev__architect-planner.md").is_symlink()

    # Project install lands in <project>/.agents/
    proj_report = install("agy", repo_root=generated, env=env, home=home, project=project, copy=True)
    assert proj_report.errors == [] and proj_report.copied > 0
    assert (project / ".agents/skills/dev-orchestrator/SKILL.md").is_file()
    assert (project / ".agents/agents/dev__empirical-qa.md").is_file()
    assert not (project / ".agents/agents/dev__empirical-qa.md").is_symlink()

    removed = uninstall("agy", repo_root=generated, env=env, home=home, project=project)
    assert removed.errors == [] and removed.removed == proj_report.copied
    assert not (project / ".agents/skills").exists() and not (project / ".agents/agents").exists()


def test_codex_project_install_links_skills_and_agents_without_cli(generated: Path, tmp_path: Path, project: Path):
    report = install("codex", repo_root=generated, env={}, home=tmp_path, project=project)
    assert report.errors == []
    assert (project / ".codex/skills/dev-orchestrator").is_symlink()
    assert (project / ".codex/agents/dev__invariant-hunter.toml").is_symlink()
    assert uninstall("codex", repo_root=generated, env={}, home=tmp_path, project=project).removed


def test_unknown_plugin_and_invalid_project_error(generated: Path, tmp_path: Path):
    assert install("agy", repo_root=generated, env={}, home=tmp_path, plugins=["nope"]).errors
    assert install("agy", repo_root=generated, env={}, home=tmp_path, project=tmp_path / "missing").errors
    assert install("agy", repo_root=generated, env={}, home=tmp_path, project=generated / "build").errors


def test_copy_prunes_removed_source(fresh_generated: Path, tmp_path: Path, project: Path):
    install("agy", repo_root=fresh_generated, env={}, home=tmp_path, project=project, copy=True)
    shutil.rmtree(fresh_generated / "build/agy/dev/skills/wishful-empirical")
    report = install("agy", repo_root=fresh_generated, env={}, home=tmp_path, project=project, copy=True)
    assert report.errors == [] and report.removed == 1
    assert not (project / ".agents/skills/wishful-empirical").exists()


@pytest.mark.skipif(shutil.which("make") is None, reason="needs make")
@pytest.mark.parametrize(
    ("target", "variables", "expected"),
    [
        (
            "install-codex",
            ["PLUGINS=dev", "PROJECT=/p", "ONLY=agents", "COPY=1", "FORCE=1"],
            "install.py install codex --plugin dev --project /p --only agents --copy --force",
        ),
        ("install-pi", ["COPY=0", "FORCE=no"], "install.py install pi"),
        (
            "install-agy",
            ["PLUGINS=dev", "PROJECT=/p", "COPY=1"],
            "install.py install agy --plugin dev --project /p --copy",
        ),
        ("uninstall-agy", ["PLUGINS=dev", "PROJECT=/p"], "install.py uninstall agy --plugin dev --project /p"),
        ("validate", ["STRICT=1"], "validate.py --strict"),
    ],
)
def test_make_passes_variables_through(target: str, variables: list[str], expected: str):
    out = subprocess.run(
        ["make", "-n", "-C", str(REPO), target, *variables], capture_output=True, text=True, check=True
    )
    lines = [
        " ".join(line.split()) for line in out.stdout.splitlines() if "install.py" in line or "validate.py" in line
    ]
    assert lines[-1].endswith(expected), lines
