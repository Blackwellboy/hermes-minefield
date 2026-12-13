"""`update`: local versions only. No self-update, no network, no subprocess (catalog rule 3)."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

from hermes_minefield import versions
from hermes_minefield.commands import update as U
from hermes_minefield.commands.dispatch import slash_result

PKG = Path(U.__file__).resolve().parents[1]


@pytest.fixture()
def sealed(monkeypatch):
    """Any network or subprocess use fails the test."""

    def boom(*a, **k):
        raise AssertionError("update must not touch the network or run a command")

    import socket
    import urllib.request

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(subprocess, "Popen", boom)


@pytest.mark.parametrize("surface_cmd", ["update", "9"])
def test_update_prints_versions_and_the_hermes_update_command(
    tmp_hermes_home, sealed, monkeypatch, surface_cmd
):
    monkeypatch.setattr(versions, "core_version", lambda: "0.2.2")
    monkeypatch.setattr(versions, "core_trap_count", lambda: 166)
    monkeypatch.setattr(versions, "hermes_version", lambda: "0.23.6")
    monkeypatch.setattr(versions, "plugin_commit", lambda: "a" * 40)
    out = slash_result(surface_cmd)
    assert out["ok"] is True
    text = out["text"]
    assert f"hermes-minefield {versions.__version__}, commit {'a' * 12}" in text
    assert "model-serving-minefield 0.2.2, 166 traps" in text
    assert "hermes  0.23.6" in text
    assert "hermes plugins update hermes-minefield" in text
    # the core commands are shown as text, quoted so "<" is not a shell redirect
    assert '"model-serving-minefield>=0.2.1,<0.3"' in text
    assert out["core"] == {"version": "0.2.2", "installed": True, "traps": 166}


def test_update_without_core(tmp_hermes_home, sealed, monkeypatch):
    monkeypatch.setattr(versions, "core_version", lambda: None)
    out = U.run_update()
    assert out["ok"] is True
    assert "not installed" in out["text"]
    assert out["core"]["installed"] is False


@pytest.mark.parametrize("flag", ["--check", "--yes", "--from-main"])
def test_old_updater_flags_are_gone(tmp_hermes_home, flag):
    out = slash_result(f"update {flag}")
    assert out["ok"] is False
    assert "unrecognized arguments" in out["text"]


def test_plugin_has_no_self_update_code():
    """No module may fetch or install code: no pip/uv/git invocations, no update hosts."""
    banned_hosts = ("pypi.org", "raw.githubusercontent.com", "git+https://")
    for py in PKG.rglob("*.py"):
        src = py.read_text(encoding="utf-8")
        for host in banned_hosts:
            assert host not in src, f"{py.name} mentions {host}"
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id == "subprocess":
                    pytest.fail(f"{py.name}:{node.lineno} uses subprocess.{node.attr}")


def test_plugin_commit_reads_git_head(tmp_path):
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "refs" / "heads" / "main").write_text("b" * 40 + "\n", encoding="utf-8")
    assert versions.plugin_commit(tmp_path) == "b" * 40
    (git / "HEAD").write_text("c" * 40 + "\n", encoding="utf-8")  # detached (catalog pin)
    assert versions.plugin_commit(tmp_path) == "c" * 40
    (git / "HEAD").write_text("ref: refs/heads/gone\n", encoding="utf-8")
    (git / "packed-refs").write_text(f"# pack\n{'d' * 40} refs/heads/gone\n", encoding="utf-8")
    assert versions.plugin_commit(tmp_path) == "d" * 40


def test_plugin_commit_none_outside_a_checkout(tmp_path):
    assert versions.plugin_commit(tmp_path) is None


def test_environment_has_versions_and_no_paths():
    env = versions.environment()
    assert set(env) == {"hermes", "hermes_minefield", "model_serving_minefield", "python", "os"}
    assert env["hermes_minefield"] == versions.__version__
    assert not any("/" in str(v) or "\\" in str(v) for v in env.values())
