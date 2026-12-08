"""Hermes PM must be able to install every declared dependency (no direct-URL requirements)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
packaging = pytest.importorskip("packaging.requirements")
yaml = pytest.importorskip("yaml")


def _declared():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    manifest = (
        yaml.safe_load((ROOT / "plugin.yaml").read_text(encoding="utf-8")).get("python_dependencies") or []
    )
    return project, manifest


def test_no_direct_url_requirements():
    for spec in [*_declared()[0], *_declared()[1]]:
        assert packaging.Requirement(spec).url is None, f"Hermes PM will not install {spec!r}"


def test_pyproject_and_manifest_agree_and_need_core_021():
    project, manifest = _declared()
    assert sorted(project) == sorted(manifest)
    core = [
        packaging.Requirement(s)
        for s in project
        if packaging.Requirement(s).name == "model-serving-minefield"
    ]
    assert core and core[0].specifier.contains("0.2.1") and not core[0].specifier.contains("0.2.0")


def test_core_missing_hint_and_dev_pins_match_the_declared_range():
    # NEON 4.15: the hint suggested >=0.2,<0.3 and dev_setup.sh pinned a 0.2.0 commit.
    from hermes_minefield.commands.dispatch import CORE_MISSING

    project, _ = _declared()
    assert project[0].split("model-serving-minefield", 1)[1] in CORE_MISSING
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    dev = (ROOT / "scripts" / "dev_setup.sh").read_text(encoding="utf-8")
    ci_ref = ci.split("MINEFIELD_REF: ", 1)[1].split()[0]
    assert ci_ref in dev, "dev_setup.sh must pin the same core commit as CI"


def test_slash_args_hint_lists_every_menu_item():
    import re

    from hermes_minefield.commands.menu import MENU

    src = (ROOT / "hermes_minefield" / "plugin.py").read_text(encoding="utf-8")
    hint = re.search(r'args_hint="\[1-(\d)\]', src)
    assert hint and int(hint.group(1)) == len(MENU)
