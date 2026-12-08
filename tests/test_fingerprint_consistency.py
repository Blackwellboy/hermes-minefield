"""status and check must share the same Lite-cache fingerprint key."""

from __future__ import annotations

from hermes_minefield.fingerprint import build_fingerprint, fingerprint_for_hermes_target


def test_shared_helper_matches_check_formula():
    # Historical check() formula that produced the live cache key family.
    legacy = build_fingerprint(
        model="Qwen3.8-27B-OBLITERATED-Q4_K_M",
        base_url="http://127.0.0.1:8007/v1",
        reasoning_mode="from_config",
    )
    shared = fingerprint_for_hermes_target(
        model="Qwen3.8-27B-OBLITERATED-Q4_K_M",
        base_url="http://127.0.0.1:8007/v1",
    )
    assert shared.key == legacy.key


def test_status_without_reasoning_mode_diverged():
    """Documents the pre-fix bug: status omitted reasoning_mode."""
    with_rm = build_fingerprint(
        model="m",
        base_url="http://127.0.0.1:8007/v1",
        reasoning_mode="from_config",
    )
    without = build_fingerprint(model="m", base_url="http://127.0.0.1:8007/v1")
    assert with_rm.key != without.key
    assert with_rm.short() != without.short()


def test_status_and_check_same_key(tmp_hermes_home, monkeypatch):
    import time

    from hermes_minefield.cache import CacheEntry, put_entry
    from hermes_minefield.commands.check import run_check
    from hermes_minefield.commands.status import run_status
    from hermes_minefield.fingerprint import fingerprint_for_hermes_target

    (tmp_hermes_home / "config.yaml").write_text(
        "model:\n  default: test-model\n  base_url: http://127.0.0.1:8007/v1\n",
        encoding="utf-8",
    )
    fp = fingerprint_for_hermes_target(model="test-model", base_url="http://127.0.0.1:8007/v1")
    put_entry(
        CacheEntry(
            fingerprint=fp.key,
            checked_at=time.time(),
            mode="lite",
            summary={
                "clean": 4,
                "problem": 1,
                "inconclusive": 0,
                "findings": [
                    {"level": "PROBLEM", "title": "warn"},
                    {"level": "OK", "title": "a"},
                    {"level": "OK", "title": "b"},
                    {"level": "OK", "title": "c"},
                    {"level": "OK", "title": "d"},
                ],
            },
            requests_executed=5,
            clean=4,
            problem=1,
            inconclusive=0,
        )
    )
    st = run_status()
    assert fp.short() in st["text"]
    assert "none" not in st["text"].split("cache:")[1].splitlines()[0]
    # Cached check — no network
    ck = run_check(force=False)
    assert ck["cached"] is True
    assert ck["fingerprint"] == fp.short()
    assert "4 clean" in ck["text"]


def test_different_hosts_or_ports_never_share_a_key():
    # NEON 4.5: host:port was replaced by "[host]" before hashing, so two servers collided.
    keys = {
        fingerprint_for_hermes_target(model="m", base_url=u).key
        for u in (
            "http://rtx5090:8000/v1",
            "http://dgx-spark:8000/v1",
            "http://localhost:8000/v1",
            "http://localhost:8001/v1",
        )
    }
    assert len(keys) == 4
    # Same server spelled with different host case still matches.
    a = fingerprint_for_hermes_target(model="m", base_url="http://Box:8000/v1")
    b = fingerprint_for_hermes_target(model="m", base_url="http://box:8000/v1")
    assert a.key == b.key


def test_fingerprint_never_holds_the_hostname():
    fp = fingerprint_for_hermes_target(model="m", base_url="http://internal-gpu.corp.example:8443/v1")
    assert "internal-gpu" not in repr(fp.components)


def test_core_version_is_part_of_the_key(monkeypatch):
    import hermes_minefield.fingerprint as f

    a = f.fingerprint_for_hermes_target(model="m", base_url="http://h:1/v1")
    monkeypatch.setattr(f, "_core_version", lambda: "9.9.9")
    b = f.fingerprint_for_hermes_target(model="m", base_url="http://h:1/v1")
    assert a.key != b.key


def test_future_cache_entry_is_not_fresh():
    import time

    from hermes_minefield.cache import CacheEntry, is_fresh

    def entry(ts):
        return CacheEntry("k", ts, "lite", {}, 0, 0, 0, 0)

    assert is_fresh(entry(time.time()))
    assert not is_fresh(entry(time.time() + 86400))
