"""Installed versions, read locally. Never touches the network or runs a subprocess.

Used by ``/minefield update`` and by issue drafts (so a report says what it ran on).
"""

from __future__ import annotations

import importlib.metadata
import platform
import sys
from pathlib import Path
from typing import Any

from .version import __version__

CORE_DIST = "model-serving-minefield"
PLUGIN_DIR = Path(__file__).resolve().parents[1]


def hermes_version() -> str | None:
    """The running Hermes release (``0.23.6``), or None when it cannot be told."""
    try:
        # Public plugin API (hermes_cli/data/plugin_api.json): "<product>/<base version>".
        from hermes_cli.version_info import hermes_user_agent  # type: ignore[import-not-found]

        v = hermes_user_agent("hermes").split("/", 1)[1].strip()
        if v and v != "0.0.0":
            return v
    except Exception:
        pass
    try:
        v = importlib.metadata.version("hermes-agent")
        # A source checkout's package metadata says 0.0.0; that is not a version.
        return v if v and v != "0.0.0" else None
    except Exception:
        return None


def core_version() -> str | None:
    try:
        return importlib.metadata.version(CORE_DIST)
    except importlib.metadata.PackageNotFoundError:
        return None


def core_trap_count() -> int | None:
    try:
        from minefield.registry import load_registry  # type: ignore[import-not-found]

        return len(load_registry().get("entries") or [])
    except Exception:  # an old or broken core still reports its version
        return None


def plugin_commit(plugin_dir: Path = PLUGIN_DIR) -> str | None:
    """The checked-out commit when the plugin is a git checkout (Hermes installs are).

    Reads ``.git/HEAD`` directly: no ``git`` subprocess.
    """
    git = plugin_dir / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:].strip()
            loose = git / ref
            if loose.is_file():
                head = loose.read_text(encoding="utf-8").strip()
            else:
                head = ""
                for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
                    if line.endswith(" " + ref):
                        head = line.split(" ", 1)[0]
                        break
    except OSError:
        return None
    return head if len(head) == 40 and all(c in "0123456789abcdef" for c in head) else None


def environment() -> dict[str, Any]:
    """What a bug report needs: Hermes, plugin, core, Python and OS. No paths, no host names."""
    return {
        "hermes": hermes_version() or "unknown",
        "hermes_minefield": __version__,
        "model_serving_minefield": core_version() or "not installed",
        "python": platform.python_version(),
        "os": f"{platform.system() or 'unknown'} {platform.machine() or ''}".strip(),
    }


def python_label() -> str:
    return f"Python {platform.python_version()} ({sys.implementation.name})"
