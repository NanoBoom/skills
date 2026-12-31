from __future__ import annotations

import json
from pathlib import Path

from helpers import REPO, errors

from tools.adapters.base import parse_frontmatter


def test_repository_passes():
    assert errors(REPO) == []


def test_copy_passes(repo_copy: Path):
    assert errors(repo_copy) == []


def test_version_drift_fails(repo_copy: Path):
    path = repo_copy / ".claude-plugin/marketplace.json"
    data = json.loads(path.read_text())
    data["plugins"][0]["version"] = "9.9.9"
    path.write_text(json.dumps(data))
    assert any("version drift" in e for e in errors(repo_copy))


def test_skill_name_must_match_directory(repo_copy: Path):
    skill = repo_copy / "plugins/dev/skills/wishful-empirical/SKILL.md"
    skill.write_text(skill.read_text().replace("name: wishful-empirical", "name: wrong-name", 1))
    assert any("directory is `wishful-empirical`" in e for e in errors(repo_copy))


def test_dispatch_to_a_missing_agent_fails(repo_copy: Path):
    skill = repo_copy / "plugins/dev/skills/dev-orchestrator/SKILL.md"
    skill.write_text(skill.read_text() + "\nUse `dev:ghost-agent`.\n")
    assert any("dev:ghost-agent" in e for e in errors(repo_copy))


def test_plugin_root_path_in_a_skill_fails(repo_copy: Path):
    skill = repo_copy / "plugins/dev/skills/dev-orchestrator/SKILL.md"
    skill.write_text(skill.read_text() + "\nRun ${CLAUDE_PLUGIN_ROOT}/x.\n")
    assert any("CLAUDE_PLUGIN_ROOT" in e for e in errors(repo_copy))


def test_unpromoted_skill_fails(repo_copy: Path):
    new = repo_copy / "plugins/dev/skills/dev-new"
    new.mkdir()
    (new / "SKILL.md").write_text("---\nname: dev-new\ndescription: New. Use when testing.\n---\n\n# New\n")
    found = errors(repo_copy)
    assert any("dev-new: not linked" in e for e in found)
    assert any("dev-new: not in any grouping" in e for e in found)


def test_top_readme_row_must_name_the_skill_exactly(repo_copy: Path):
    readme = repo_copy / "README.md"
    lines = [ln for ln in readme.read_text().splitlines() if not ln.startswith("| `/dev:wishful-empirical` |")]
    readme.write_text("\n".join(lines) + "\n")
    found = errors(repo_copy)
    assert any("skills/wishful-empirical: not listed in the top-level README.md" in e for e in found)


def test_dev_plugin_v4_harness_hygiene():
    dev = REPO / "plugins/dev"
    agents = sorted(p.stem for p in (dev / "agents").glob("*.md"))
    assert agents == ["builder", "critic", "verifier"]

    expected_skills = {
        "dev-orchestrator",
        "wishful-empirical",
        "in-your-own-words",
        "reframe",
        "sharpen",
        "grilling",
        "to-spec",
        "to-tickets",
        "tdd",
        "create-verification-skill",
        "handoff",
        "bro",
        "improve-codebase-architecture",
        "retro",
        "correct",
        "no-prose",
    }
    actual_skills = {p.name for p in (dev / "skills").iterdir() if p.is_dir() and not p.name.startswith(".")}
    assert actual_skills == expected_skills

    forbidden = (
        "Real Redis C Lua",
        "Lua 5.1",
        "testing/quick",
        "architect-planner",
        "vertical-implementer",
        "invariant-hunter",
        "ablation-critic",
        "surgical-fixer",
        "empirical-qa",
        "dev:architect",
        "dev:adversary",
        ".cursor/",
        "/setup-matt-pocock-skills",
        "principle-encode-lessons-in-structure",
        "poteto-mode",
        "maintain-verification-skill",
        "domain-modeling",
    )
    for md in list((dev / "agents").glob("*.md")) + list((dev / "skills").rglob("*.md")):
        lower = md.read_text(encoding="utf-8").lower()
        for phrase in forbidden:
            assert phrase.lower() not in lower, f"{md.relative_to(REPO)} contains forbidden phrase {phrase!r}"

    # Soft default-loaded context byte budgets (well below Codex 8000-byte native cap)
    orch_bytes = len((dev / "skills/dev-orchestrator/SKILL.md").read_bytes())
    wish_bytes = len((dev / "skills/wishful-empirical/SKILL.md").read_bytes())
    assert orch_bytes <= 6000, f"dev-orchestrator/SKILL.md is {orch_bytes} bytes (> 6000)"
    assert wish_bytes <= 6000, f"wishful-empirical/SKILL.md is {wish_bytes} bytes (> 6000)"
    for skill_name in sorted(expected_skills):
        text = (dev / "skills" / skill_name / "SKILL.md").read_text(encoding="utf-8")
        fm, _ = parse_frontmatter(text)
        assert fm.get("disable-model-invocation") is not True, (
            f"{skill_name}/SKILL.md disables natural-language model invocation"
        )
        size = len(text.encode("utf-8"))
        assert size <= 7600, f"{skill_name}/SKILL.md is {size} bytes (> 7600)"


def test_rodeo_mesh_plugin_hygiene():
    mesh = REPO / "plugins/rodeo-mesh"
    skill_md = mesh / "skills/rodeo-mesh/SKILL.md"
    cli = mesh / "skills/rodeo-mesh/scripts/rodeo-mesh.py"
    assert skill_md.is_file()
    assert cli.is_file() and (cli.stat().st_mode & 0o111), "rodeo-mesh.py must be executable"
    text = skill_md.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(text)
    assert fm.get("disable-model-invocation") is not True
    size = len(text.encode("utf-8"))
    assert size <= 6000, f"rodeo-mesh/SKILL.md is {size} bytes (> 6000)"
