"""The readme's console section names the commands and their --json support."""

from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_the_readme_json_claim_matches_the_command_modules():
    text = read("README.md")
    sentence = text[text.find("Every command prints named status codes"):]
    sentence = sentence[:sentence.find("\n\n")]
    for name in ("run", "settings", "catalog", "tool", "tools", "update",
                 "commands", "help"):
        assert f"`{name}`" in sentence, f"the readme misses --json support for {name}"
    assert "`window`" in sentence and "`path`" in sentence
    assert "do not" in sentence
    for module in ("run_cmd", "settings_cmd", "catalog_cmd", "tool_cmd",
                   "tools_cmd", "update_cmd", "help_cmd"):
        assert '"--json"' in read("scrinium", "commands", f"{module}.py"), (
            f"{module}.py lost its --json flag")
    commands = read("scrinium", "commands", "__init__.py")
    assert 'def _window(argv' in commands and 'def _path(argv' in commands
