"""Flight recorder bounds + privacy."""

from __future__ import annotations

import time

from hermes_minefield.privacy import arg_fingerprint, redact_text
from hermes_minefield.recorder.events import TOOL_PREPARED, RecorderEvent
from hermes_minefield.recorder.store import FlightRecorder


def test_recorder_retention_and_max_events():
    rec = FlightRecorder(retention_seconds=1, max_events=10, max_bytes=10_000_000, persist=False)
    for _i in range(20):
        rec.record(RecorderEvent(type=TOOL_PREPARED, tool_name="t", ts=time.time()))
    assert rec.stats().events_in_memory <= 10
    time.sleep(1.1)
    rec.record(RecorderEvent(type=TOOL_PREPARED, tool_name="t", ts=time.time()))
    # old events trimmed by retention
    assert rec.stats().events_in_memory <= 10


def test_recorder_byte_ceiling():
    rec = FlightRecorder(retention_seconds=600, max_events=5000, max_bytes=2000, persist=False)
    for _i in range(200):
        rec.record(
            RecorderEvent(
                type=TOOL_PREPARED,
                tool_name="search_files",
                tool_arg_fingerprint="x" * 32,
                extra={"pad": "y" * 64},
            )
        )
    assert rec.stats().approx_bytes <= 2000 + 500  # allow trim slack
    assert rec.stats().events_in_memory < 200


def test_secrets_redacted():
    text = "Authorization: Bearer ghp_abcdefghijklmnopqrstuvwx and api_key=sk-abc1234567890123456789"
    out = redact_text(text)
    assert "ghp_" not in out
    assert "sk-abc" not in out
    assert "Bearer ghp" not in out
    assert "[REDACTED]" in out


def test_arg_fingerprint_stable():
    assert arg_fingerprint({"a": 1, "b": 2}) == arg_fingerprint({"b": 2, "a": 1})


def test_from_dict_rejects_non_finite_and_bool_values():

    now = time.time()
    assert RecorderEvent.from_dict({"type": "tool.executed", "ts": "nan"}, now=now) is None
    assert RecorderEvent.from_dict({"type": "tool.executed", "ts": float("inf")}, now=now) is None
    ev = RecorderEvent.from_dict(
        {"type": "api.response", "ts": now - 1, "wall_ms": "nan", "http_status": True}, now=now
    )
    assert ev is not None and ev.http_status is None
    assert ev.wall_ms is None


def test_legacy_row_without_event_id_has_a_stable_identity():
    now = time.time()
    row = {"type": "tool.executed", "ts": now - 5, "tool_name": "t"}
    a = RecorderEvent.from_dict(dict(row), now=now)
    b = RecorderEvent.from_dict(dict(row), now=now)
    assert a.identity() == b.identity() and a.identity().startswith("meta:")
