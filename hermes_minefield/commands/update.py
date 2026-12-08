"""``update``: which Minefield you have, and how to update it. Offline.

The plugin never updates itself and never asks the network what is newest. A catalog
install is pinned to a reviewed commit; updates arrive through Hermes
(``hermes plugins update hermes-minefield``), which also reinstalls the declared core
dependency. This command only reads local facts and prints the commands to run.
"""

from __future__ import annotations

from typing import Any

from .. import versions

PLUGIN_NAME = "hermes-minefield"
CORE_DIST = versions.CORE_DIST
CORE_SPEC = "model-serving-minefield>=0.2.1,<0.3"

UPDATE_PLUGIN = f"hermes plugins update {PLUGIN_NAME}"
# Text only: Minefield never runs these.
UPDATE_CORE_PIP = f'python -m pip install --upgrade "{CORE_SPEC}"'
UPDATE_CORE_UV = f'uv pip install --upgrade "{CORE_SPEC}"'


def run_update(**_ignored: Any) -> dict[str, Any]:
    commit = versions.plugin_commit()
    core = versions.core_version()
    traps = versions.core_trap_count() if core else None
    hermes = versions.hermes_version()
    result: dict[str, Any] = {
        "ok": True,
        "plugin": {"version": versions.__version__, "commit": commit},
        "core": {"version": core, "installed": core is not None, "traps": traps},
        "hermes": hermes,
    }
    where = f", commit {commit[:12]}" if commit else ""
    lines = [
        "Minefield versions (local, offline)",
        "",
        f"  plugin  {PLUGIN_NAME} {versions.__version__}{where}",
    ]
    if core:
        lines.append(f"  core    {CORE_DIST} {core}" + (f", {traps} traps" if traps is not None else ""))
    else:
        lines.append(f"  core    {CORE_DIST} not installed in the Python that runs Hermes")
    lines.append(f"  hermes  {hermes or 'unknown'}")
    lines.append(f"  python  {versions.python_label()}")
    lines += [
        "",
        "Minefield does not update itself or check for updates. To update:",
        f"  {UPDATE_PLUGIN}",
        "  (updates the plugin to the reviewed release and reinstalls its core dependency;",
        "   if the core is still old afterwards, run: hermes pm repair)",
        "",
        "Installed the core yourself (not through Hermes)? Upgrade it in that Python:",
        f"  {UPDATE_CORE_PIP}",
        f"  {UPDATE_CORE_UV}",
        "",
        "Restart Hermes afterwards so the gateway and app load the new code.",
    ]
    result["text"] = "\n".join(lines)
    return result
