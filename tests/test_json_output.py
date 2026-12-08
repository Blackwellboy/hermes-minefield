"""--json output for every command (plan T3.6)."""

from __future__ import annotations

import json

import pytest

from hermes_minefield.commands.cli import to_json
from hermes_minefield.commands.dispatch import handle_slash


@pytest.mark.parametrize(
    ("cmd", "keys"),
    [
        ("status --json", {"ok", "recorder", "last_verdict"}),
        ("wtf --json", {"ok", "verdict", "classification", "scope", "saved", "artifact"}),
        ("check --json", {"ok", "verdict"}),
        ("doctor --json", {"ok", "verdict"}),
        ("issues --json", {"ok", "items"}),
        ("clear-cache --json", {"ok"}),
    ],
)
def test_json_shapes(cmd, keys, tmp_hermes_home, fresh_recorder):
    data = json.loads(handle_slash(cmd))
    assert keys <= set(data), sorted(data)
    assert "text" not in data


def test_json_is_sanitized():
    out = json.loads(to_json({"ok": True, "text": "x", "note": "token=abc123 at /home/alice/p 203.0.113.3"}))
    assert out["note"] == "[REDACTED] at [REDACTED_PATH] [REDACTED_IP]"


def test_cli_json_flag(tmp_hermes_home, fresh_recorder, capsys):
    import argparse

    from hermes_minefield.commands.cli import minefield_command

    rc = minefield_command(
        argparse.Namespace(minefield_command="wtf", window="1m", session=None, save=None, json=True)
    )
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "UNKNOWN" and rc == 3


# --- NEON 4.12 ------------------------------------------------------------------


def test_json_keeps_the_reason_of_an_error(tmp_hermes_home):
    data = json.loads(handle_slash("prune --older-than 30days --json"))
    assert data["ok"] is False and "not a duration" in data["message"]


def test_guide_json_lists_the_matches(tmp_hermes_home):
    data = json.loads(handle_slash("guide --json blank replies from the model"))
    assert isinstance(data["match_list"], list) and len(data["match_list"]) == data["matches"]


def test_scan_json_lists_the_findings(tmp_hermes_home):
    (tmp_hermes_home / "config.yaml").write_text("model:\n  default: m\n", encoding="utf-8")
    data = json.loads(handle_slash("scan --json"))
    assert isinstance(data.get("finding_list"), list)
    assert len(data["finding_list"]) == data["findings"]


def test_cli_accepts_menu_numbers_and_preflight_no_detect():
    import argparse

    from hermes_minefield.commands.cli import register_cli

    parser = argparse.ArgumentParser()
    register_cli(parser)
    assert parser.parse_args(["3", "blank", "replies"]).symptom == ["blank", "replies"]
    assert parser.parse_args(["preflight", "--no-detect"]).no_detect is True


def test_cli_menu_number_runs_the_command(tmp_hermes_home, monkeypatch):
    from hermes_minefield.commands import dispatch

    monkeypatch.setattr(dispatch, "run_guide", lambda **kw: {"ok": True, "text": f"guide {kw['symptom']}"})
    import argparse

    out = dispatch.handle_cli(argparse.Namespace(minefield_command="3", symptom=["x"], limit=5))
    assert out["text"] == "guide ['x']"
