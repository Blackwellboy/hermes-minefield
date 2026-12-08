from __future__ import annotations

from hermes_minefield.contribute.candidate import build_candidate
from hermes_minefield.privacy import redact_text, sanitize_mapping


def test_no_trap_prose_execution_import():
    # Guard: contribute/analyze never import minefield trap markdown as code.
    import inspect

    import hermes_minefield.incident.trap_match as tm

    src = inspect.getsource(tm)
    assert "exec(" not in src
    assert "eval(" not in src
    assert "compile(" not in src


def test_sanitize_mapping_drops_auth():
    cleaned = sanitize_mapping(
        {
            "Authorization": "Bearer SECRET",
            "ok": "fine",
            "nested": {"api_key": "x", "n": 1},
        }
    )
    assert cleaned["Authorization"] == "[REDACTED]"
    assert cleaned["nested"]["api_key"] == "[REDACTED]"
    assert cleaned["ok"] == "fine"


def test_candidate_never_assigns_trap_number():
    art = {
        "incident_id": "INC-1",
        "classification": "AGENT_TOOL_LOOP",
        "observed_symptom": "loop",
        "likely_root_cause": "loop",
        "serving_failure": False,
        "is_engineering_bug": True,
        "actual_execution_counts": {},
        "repeated_call_counts": {},
        "severity": "HIGH",
    }
    pkt = build_candidate(artifact=art, user_choice="2")
    assert pkt.official_trap_number is None
    assert "OFFICIAL_TRAP_NUMBER_BEFORE_ACCEPTANCE=NO" in pkt.notes


def test_home_paths_redacted():
    assert "/home/alice" not in redact_text("see /home/alice/secret/file.txt")


def test_issue_draft_environment_never_carries_host_names():
    # NEON 4.6: only IPv4 literals were redacted; host names shipped verbatim.
    from hermes_minefield.issues.sanitize import sanitize_packet

    for url, shape in [
        ("https://internal-gpu.corp.example:8443/v1", "https://[host]:8443/v1"),
        ("http://box.local:8000/v1", "http://[host]:8000/v1"),
        ("http://user:pw@203.0.113.5:8007/v1", "http://[host]:8007/v1"),
        ("http://[::1]:8000/v1", "http://[host]:8000/v1"),
    ]:
        env = sanitize_packet({"environment": {"base_url": url}})["environment"]
        assert env["base_url"] == shape, url


def test_provider_token_shapes_redacted():
    samples = [
        "sk-proj-abcdefghij_KLMNOPQRSTUV-wxyz012345",
        "sk-ant-api03-abcdefghijklmnopqrstuvwxyz",
        "sk-or-v1-0123456789abcdef0123456789abcdef",
        "hf_abcdefghijklmnopqrstuvwxyz123456",
        "gho_abcdefghijklmnopqrstuvwxyz123456",
        "ghs_abcdefghijklmnopqrstuvwxyz123456",
        "AKIAABCDEFGHIJKLMNOP",
    ]
    for s in samples:
        out = redact_text(f"error from upstream: {s} rejected")
        assert s not in out and "[REDACTED]" in out, s


def test_sanitize_mapping_recurses_into_nested_lists_and_tuples():
    data = {"a": [["/home/alice/x"], ({"token": "t"},), ("203.0.113.9",)]}
    out = sanitize_mapping(data)
    assert "alice" not in repr(out) and "203.0.113.9" not in repr(out) and "'t'" not in repr(out)


def test_strip_url_credentials_keeps_ipv6_brackets():
    from hermes_minefield.privacy import strip_url_credentials

    assert strip_url_credentials("http://u:p@[::1]:8000/v1") == "http://[::1]:8000/v1"
