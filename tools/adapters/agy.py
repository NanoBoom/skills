"""Antigravity (AGY) adapter.

Generated and gitignored, installed by `make install-agy`. Every artifact sits
under its plugin, `build/agy/<plugin>/`, so the installer can take some plugins
and leave others:

- `skills/<skill>/`: skill copies with `<plugin>:<agent>` rewritten to
  `<plugin>__<agent>`. Antigravity has no separate slash-command directory, so
  each `commands/<name>.md` also becomes a skill here.
- `agents/<plugin>__<agent>.md`: clean-context agent role specs (`name`,
  `description`, `mode`, optional `model`) consumed by orchestrator skills when
  defining/invoking subagents in Antigravity (`define_subagent` /
  `invoke_subagent`).
- `plugins/<plugin>/`: emitted ONLY when `harness/agy/` exists (holding native
  AGY `hooks.json`, `mcp_config.json`, or `rules/AGENTS.md`). A minimal
  `plugin.json` manifest is generated alongside the copied native files.
  Skills are NOT duplicated inside `plugins/<plugin>/` so AGY never discovers
  the same skill twice.

The source's Claude Code `hooks/hooks.json` and `.mcp.json` are never translated.
"""

from __future__ import annotations

from pathlib import Path

from tools.adapters.base import (
    AgentSource,
    CommandSource,
    EmitResult,
    HarnessAdapter,
    InstallKind,
    PluginSource,
    namespaced,
    read_json_object,
    render_frontmatter,
    rewrite_dispatch,
)
from tools.adapters.capabilities import MODEL_ALIASES

# Paths inside `harness/agy/` that the adapter generates or owns.
RESERVED = ("skills", "plugin.json")
JSON_FILES = ("hooks.json", "mcp_config.json")


class AgyAdapter(HarnessAdapter):
    harness_id = "agy"
    display_name = "Antigravity (AGY)"
    user_env = "AGY_CONFIG_DIR"
    user_default = ".gemini/config"
    project_dir = ".agents"

    @classmethod
    def plugin_root(cls, plugin: str) -> Path:
        return cls.build() / plugin

    @classmethod
    def install_kinds(cls, project: bool) -> tuple[InstallKind, ...]:
        root = cls.plugin_root("{plugin}")
        return (
            InstallKind("skills", f"{root}/skills", "*", "skills"),
            InstallKind("agents", f"{root}/agents", "*.md", "agents"),
            InstallKind("plugins", f"{root}/plugins", "*", "plugins"),
        )

    @classmethod
    def check_native(cls, plugin: PluginSource) -> list[tuple[Path, str]]:
        """Validate `harness/agy/` layout and JSON syntax for native AGY hooks/MCP."""
        problems: list[tuple[Path, str]] = []
        agy = plugin.native_dir(cls.harness_id)
        if not agy.is_dir():
            return problems
        for name in RESERVED:
            if (agy / name).exists():
                problems.append((agy / name, "the AGY adapter owns this path; remove it"))
        for name in JSON_FILES:
            path = agy / name
            if path.is_file():
                _, error = read_json_object(path)
                if error:
                    problems.append((path, error))
        return problems

    def emit(self, plugins: list[PluginSource]) -> EmitResult:
        result = EmitResult()
        for plugin in plugins:
            for path, problem in self.check_native(plugin):
                raise ValueError(f"{path}: {problem}")
            root = self.plugin_root(plugin.name)
            for skill in plugin.skills:
                self.emit_skill_copy(skill, root / "skills" / skill.name, plugins, result)
            for command in plugin.commands:
                self._emit_command(command, root, plugins, result)
            for agent in plugin.agents:
                self._emit_agent(agent, plugins, result)
            self._emit_native_plugin(plugin, root, result)
            self.note_claude_only(plugin, result)
        return result

    def _emit_command(
        self, command: CommandSource, root: Path, plugins: list[PluginSource], result: EmitResult
    ) -> None:
        dest = root / "skills" / command.name
        fields: dict = {"name": command.name, "description": command.description}
        if command.argument_hint:
            fields["metadata"] = {"argument-hint": command.argument_hint}
        body = rewrite_dispatch(command.body, plugins).strip() + "\n"
        result.written.append(self.write(dest / "SKILL.md", render_frontmatter(fields) + "\n" + body))

    def _emit_agent(self, agent: AgentSource, plugins: list[PluginSource], result: EmitResult) -> None:
        name = namespaced(agent.plugin, agent.name)
        model = MODEL_ALIASES[self.harness_id].get(agent.model)
        fields = {
            "name": name,
            "description": agent.description,
            "mode": "read-only" if agent.read_only else "workspace-write",
            "model": model,
        }
        body = rewrite_dispatch(agent.body, plugins).strip() + "\n"
        result.written.append(
            self.write(
                self.plugin_root(agent.plugin) / "agents" / f"{name}.md",
                render_frontmatter(fields) + "\n" + body,
            )
        )

    def _emit_native_plugin(self, plugin: PluginSource, root: Path, result: EmitResult) -> None:
        native = plugin.native_dir(self.harness_id)
        if not plugin.native_files(self.harness_id):
            return
        dest = root / "plugins" / plugin.name
        self.copy_tree(native, dest, result)
        m = plugin.manifest
        manifest = {
            "name": plugin.name,
            "author": m.get("author"),
            "homepage": m.get("homepage"),
            "repository": m.get("repository"),
        }
        result.written.append(self.write_json(dest / "plugin.json", {k: v for k, v in manifest.items() if v}))
