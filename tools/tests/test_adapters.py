from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from tools.adapters.base import FrontmatterError, load_plugins, parse_frontmatter, render_frontmatter, rewrite_dispatch
from tools.adapters.codex import split_skill
from tools.generate import generate

PLUGINS = load_plugins()


def test_parse_frontmatter_reads_scalars_lists_and_folded_values():
    fm, body = parse_frontmatter(
        "---\nname: x\ntools: [Read, Grep]\ndisallowedTools: Write, Edit\ndescription: >-\n  one\n  two\n---\n\nBody\n"
    )
    assert fm == {"name": "x", "tools": ["Read", "Grep"], "disallowedTools": "Write, Edit", "description": "one two"}
    assert body == "Body\n"


def test_rendered_frontmatter_reads_back_unchanged():
    fields = {
        "name": "x",
        "description": 'key: value, "quoted", # not a comment',
        "argument-hint": "[--flag] <target>",
        "flag": "yes",
        "version": "1.0",
        "tools": ["read", "- dash"],
        "metadata": {"argument-hint": "<a>"},
        "dropped": None,
    }
    fm, body = parse_frontmatter(render_frontmatter(fields) + "\nBody\n")
    assert fm == {k: v for k, v in fields.items() if v is not None}
    assert body == "Body\n"


def test_invalid_frontmatter_names_the_line():
    with pytest.raises(FrontmatterError, match="not valid YAML at line 3"):
        parse_frontmatter("---\ndescription: one\n  Example: two\n---\nBody\n")


def test_rewrite_dispatch_touches_known_agents_only():
    text = "Use `dev:adversary`, then /dev:dev-orchestrator, dev:<agent>, dev:nope."
    assert rewrite_dispatch(text, PLUGINS) == (
        "Use `dev__adversary`, then /dev:dev-orchestrator, dev__<agent>, dev:nope."
    )


def test_split_skill_keeps_every_section_in_order():
    body = "# T\n\nintro\n" + "".join(f"## S{i}\n\n" + "x" * 900 + "\n" for i in range(12))
    head, overflow = split_skill("---\nname: t\n---\n\n", body, 4000, "o.md")
    assert len(head.encode()) <= 4000
    assert overflow is not None
    kept = head.split("> The rest of this skill")[0]
    assert (kept.rstrip("\n") + "\n" + overflow).count("## S") == 12
    assert overflow.startswith("## S")


def test_split_skill_leaves_small_skills_alone():
    head, overflow = split_skill("---\nname: t\n---\n\n", "# T\n", 4000, "o.md")
    assert overflow is None and head.endswith("# T\n")


def test_codex_agents_are_valid_toml_with_mapped_settings(tmp_path: Path):
    generate("codex", output_root=tmp_path)
    architect = tomllib.loads((tmp_path / "build/codex/agents/dev/dev__architect.toml").read_text())
    assert architect["name"] == "dev__architect"
    assert architect["model_reasoning_effort"] == "high"
    assert architect["sandbox_mode"] == "read-only"
    assert "model" not in architect  # model: inherit omits field

    builder = tomllib.loads((tmp_path / "build/codex/agents/dev/dev__builder.toml").read_text())
    assert builder["model_reasoning_effort"] == "medium"
    assert "sandbox_mode" not in builder

    adversary = tomllib.loads((tmp_path / "build/codex/agents/dev/dev__adversary.toml").read_text())
    assert adversary["model_reasoning_effort"] == "high"
    assert "sandbox_mode" not in adversary  # writable for test files & verify-slice.sh --test-only


def test_codex_skills_fit_the_cap_and_lose_nothing(tmp_path: Path):
    generate("codex", output_root=tmp_path)
    for plugin in PLUGINS:
        for skill in plugin.skills:
            out = tmp_path / "build/codex/plugins" / plugin.name / "skills" / skill.name
            assert len((out / "SKILL.md").read_bytes()) <= 8000
            overflow = out / "references/codex-overflow.md"
            generated = (out / "SKILL.md").read_text() + (overflow.read_text() if overflow.exists() else "")
            for line in skill.body.splitlines():
                if line.startswith("## "):
                    assert line in generated, f"{skill.name} lost heading {line}"


def test_generated_copies_keep_scripts_executable(tmp_path: Path):
    src = next(s for p in PLUGINS for s in p.skills if s.name == "dev-orchestrator").dir / "scripts/verify-slice.sh"
    for harness, rel in (
        ("codex", "build/codex/plugins/dev/skills/dev-orchestrator/scripts/verify-slice.sh"),
        ("pi", "build/pi/dev/skills/dev-orchestrator/scripts/verify-slice.sh"),
        ("agy", "build/agy/dev/skills/dev-orchestrator/scripts/verify-slice.sh"),
    ):
        generate(harness, output_root=tmp_path)
        out = tmp_path / rel
        assert out.read_bytes() == src.read_bytes()
        assert out.stat().st_mode == src.stat().st_mode


def test_codex_marketplace_lists_dev_plugin(tmp_path: Path):
    generate("codex", output_root=tmp_path)
    marketplace = json.loads((tmp_path / "build/codex/.agents/plugins/marketplace.json").read_text())
    assert marketplace["name"] == "nanoboom"
    assert [p["name"] for p in marketplace["plugins"]] == ["dev"]


def test_pi_and_agy_agents_preserve_read_only_and_writable_modes(tmp_path: Path):
    generate("pi", output_root=tmp_path)
    generate("agy", output_root=tmp_path)

    pi_ro, _ = parse_frontmatter((tmp_path / "build/pi/dev/agents/dev__architect.md").read_text())
    assert pi_ro["name"] == "dev__architect"
    assert "write" not in pi_ro["tools"] and "edit" not in pi_ro["tools"]

    pi_adv, _ = parse_frontmatter((tmp_path / "build/pi/dev/agents/dev__adversary.md").read_text())
    assert pi_adv["name"] == "dev__adversary"
    assert "tools" not in pi_adv  # unrestricted so adversary can write tests and run bash

    agy_ro, _ = parse_frontmatter((tmp_path / "build/agy/dev/agents/dev__architect.md").read_text())
    agy_rw, _ = parse_frontmatter((tmp_path / "build/agy/dev/agents/dev__builder.md").read_text())
    agy_adv, _ = parse_frontmatter((tmp_path / "build/agy/dev/agents/dev__adversary.md").read_text())
    assert agy_ro["name"] == "dev__architect" and agy_ro["mode"] == "read-only"
    assert agy_rw["name"] == "dev__builder" and agy_rw["mode"] == "workspace-write"
    assert agy_adv["name"] == "dev__adversary" and agy_adv["mode"] == "workspace-write"
    assert "dev__architect" in (tmp_path / "build/agy/dev/agents/dev__builder.md").read_text()
    assert "dev__architect" in (tmp_path / "build/agy/dev/agents/dev__adversary.md").read_text()


def test_generation_removes_artifacts_of_deleted_sources(tmp_path: Path):
    stale = tmp_path / "build/agy/dev/agents/dev__removed.md"
    stale.parent.mkdir(parents=True)
    stale.write_text("old")
    generate("agy", output_root=tmp_path)
    assert not stale.exists()
