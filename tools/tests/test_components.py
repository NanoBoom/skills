"""Every plugin component through every adapter (Codex, Pi, AGY), validator, and installer."""

from __future__ import annotations

import json
import shutil
import tomllib
from pathlib import Path

import pytest
from helpers import errors

from tools.adapters.base import load_plugins, parse_frontmatter
from tools.generate import generate
from tools.install import install, uninstall
from tools.validate import validate

CODEX_PLUGIN = Path("build/codex/plugins/kitchen-sink")


def test_fixture_repository_validates(kitchen_repo: Path):
    findings = validate(kitchen_repo)
    assert findings.errors == []


def test_fixture_loads_every_component(kitchen_repo: Path):
    (plugin,) = load_plugins(kitchen_repo)
    assert [s.name for s in plugin.skills] == ["kitchen-long", "kitchen-skill"]
    assert [a.name for a in plugin.agents] == ["kitchen-reviewer", "kitchen-writer"]
    assert [c.name for c in plugin.commands] == ["kitchen-run"]
    assert set(plugin.hooks["hooks"]) == {"Stop", "PreToolUse"}
    assert set(plugin.mcp_servers["mcpServers"]) == {"kitchen-echo"}
    assert {p.name for p in plugin.native_files("codex")} == {"hooks.json", "codex-stop.sh", ".mcp.json"}
    assert {p.name for p in plugin.native_files("agy")} == {"hooks.json", "AGENTS.md"}
    assert plugin.load_errors == []


def test_codex_emits_plugin_agents_and_overflow(kitchen_repo: Path):
    root = kitchen_repo / CODEX_PLUGIN
    manifest = json.loads((root / ".codex-plugin/plugin.json").read_text())
    assert manifest["skills"] == "./skills/"
    assert manifest["hooks"] == "./hooks/hooks.json"
    assert manifest["mcpServers"] == "./.mcp.json"
    assert len((root / "skills/kitchen-long/SKILL.md").read_bytes()) <= 8000
    assert (root / "skills/kitchen-long/references/codex-overflow.md").is_file()
    reviewer = tomllib.loads(
        (kitchen_repo / "build/codex/agents/kitchen-sink/kitchen-sink__kitchen-reviewer.toml").read_text()
    )
    assert reviewer["sandbox_mode"] == "read-only"


def test_pi_emits_prompts_agents_and_extensions(kitchen_repo: Path):
    fm, body = parse_frontmatter((kitchen_repo / "build/pi/kitchen-sink/prompts/kitchen-run.md").read_text())
    assert fm["description"].startswith("Fixture command") and "$ARGUMENTS" in body
    reviewer, _ = parse_frontmatter(
        (kitchen_repo / "build/pi/kitchen-sink/agents/kitchen-sink__kitchen-reviewer.md").read_text()
    )
    assert "write" not in reviewer["tools"]
    out = kitchen_repo / "build/pi/kitchen-sink/extensions"
    assert sorted(p.name for p in out.iterdir()) == ["kitchen-sink__kitchen-guard.ts", "kitchen-sink__kitchen-mcp"]


def test_agy_emits_skills_commands_agents_and_native_plugin(kitchen_repo: Path):
    root = kitchen_repo / "build/agy/kitchen-sink"
    cmd_fm, cmd_body = parse_frontmatter((root / "skills/kitchen-run/SKILL.md").read_text())
    assert cmd_fm["name"] == "kitchen-run"
    assert "kitchen-sink__kitchen-writer" in cmd_body and "kitchen-sink:" not in cmd_body

    reviewer, _ = parse_frontmatter((root / "agents/kitchen-sink__kitchen-reviewer.md").read_text())
    writer, _ = parse_frontmatter((root / "agents/kitchen-sink__kitchen-writer.md").read_text())
    assert reviewer["mode"] == "read-only" and reviewer["model"] == "pro"
    assert writer["mode"] == "workspace-write" and "model" not in writer

    # Native AGY bundle carries hooks.json + rules/AGENTS.md + plugin.json, without duplicating skills/
    bundle = root / "plugins/kitchen-sink"
    manifest = json.loads((bundle / "plugin.json").read_text())
    assert manifest["name"] == "kitchen-sink"
    assert (bundle / "hooks.json").is_file()
    assert (bundle / "rules/AGENTS.md").is_file()
    assert not (bundle / "skills").exists()


def test_install_agy_links_and_uninstalls_every_kind(kitchen_repo: Path, tmp_path: Path):
    home = tmp_path / "home"
    report = install("agy", repo_root=kitchen_repo, env={}, home=home)
    assert report.errors == []
    for rel in (
        ".gemini/config/skills/kitchen-run/SKILL.md",
        ".gemini/config/skills/kitchen-skill/SKILL.md",
        ".gemini/config/agents/kitchen-sink__kitchen-reviewer.md",
        ".gemini/config/plugins/kitchen-sink/plugin.json",
        ".gemini/config/plugins/kitchen-sink/hooks.json",
    ):
        assert (home / rel).is_file(), rel
    removed = uninstall("agy", repo_root=kitchen_repo, env={}, home=home)
    assert removed.removed == report.linked
    assert not (home / ".gemini/config/plugins").exists()


def test_agy_without_harness_dir_reports_claude_only_hooks(kitchen_repo: Path):
    shutil.rmtree(kitchen_repo / "plugins/kitchen-sink/harness/agy")
    result = generate("agy", output_root=kitchen_repo, repo_root=kitchen_repo)
    assert not (kitchen_repo / "build/agy/kitchen-sink/plugins").exists()
    assert any("Claude Code only" in s for s in result.notes)


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda h: (h / "cursor").mkdir(), "not a harness directory"),
        (lambda h: (h / "codex/skills").mkdir(), "the Codex adapter writes this path"),
        (lambda h: (h / "pi/hooks").mkdir(), "harness/pi/ holds only extensions/"),
        (lambda h: (h / "agy/skills").mkdir(), "the AGY adapter owns this path"),
        (lambda h: (h / "agy/hooks.json").write_text("{bad"), "cannot parse"),
    ],
)
def test_misplaced_harness_files_fail(kitchen_repo: Path, make, message: str):
    make(kitchen_repo / "plugins/kitchen-sink/harness")
    assert any(message in e for e in errors(kitchen_repo))


def test_install_codex_links_agents_and_installs_plugins(kitchen_repo: Path, tmp_path: Path, fake_codex):
    home = tmp_path / "home"
    codex = fake_codex()
    report = install("codex", repo_root=kitchen_repo, env={}, home=home, run=codex)
    assert report.errors == [] and report.plugins == 1
    assert (home / ".codex/agents/kitchen-sink__kitchen-writer.toml").is_symlink()
    build = str((kitchen_repo / "build/codex").resolve())
    assert codex.calls[:2] == [["plugin", "marketplace", "add", build], ["plugin", "add", "kitchen-sink@kitchen"]]
