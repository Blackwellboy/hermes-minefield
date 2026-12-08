"""Classification → SAFE GitHub target recommendation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from hermes_minefield.issues.routing import (
    HERMES_CLASSIFICATIONS,
    REPO_HERMES,
    REPO_LLAMA,
    REPO_MINEFIELD,
    recommend_target_repo,
    resolve_contribute_target,
)


@pytest.mark.parametrize("cls", sorted(HERMES_CLASSIFICATIONS))
@pytest.mark.parametrize("kind", [None, "product_bug"])
def test_hermes_side_incidents_are_never_routed_to_hermes(cls, kind):
    r = recommend_target_repo(classification=cls, is_engineering_bug=True, kind=kind)
    assert r.recommended_repo is None
    assert r.user_selection_required is True
    # even when the user's own allowlist names it
    r = recommend_target_repo(classification=cls, kind=kind, allowlist=[REPO_HERMES])
    assert r.recommended_repo is None


def test_hermes_is_not_in_the_default_allowlists():
    from hermes_minefield.config import DEFAULT_REPO_ALLOWLIST
    from hermes_minefield.issues.routing import DEFAULT_ALLOWLIST

    assert REPO_HERMES not in DEFAULT_ALLOWLIST
    assert REPO_HERMES not in DEFAULT_REPO_ALLOWLIST


def test_llama_runtime_bug_recommends_llama():
    r = recommend_target_repo(classification="MODEL_SERVER_BUG", serving_failure=True)
    assert r.recommended_repo == REPO_LLAMA


def test_runtime_bug_recommends_llama():
    r = recommend_target_repo(classification="RUNTIME_BUG", serving_failure=True)
    assert r.recommended_repo == REPO_LLAMA


def test_minefield_candidate_recommends_minefield():
    r = recommend_target_repo(
        classification="POSSIBLE_NEW_MINEFIELD_CANDIDATE",
        serving_failure=True,
        is_minefield_trap=True,
    )
    assert r.recommended_repo == REPO_MINEFIELD


def test_unknown_asks_user():
    r = recommend_target_repo(classification="UNKNOWN")
    assert r.recommended_repo is None
    assert r.user_selection_required is True


def test_configuration_asks_user():
    r = recommend_target_repo(classification="CONFIGURATION_ERROR")
    assert r.recommended_repo is None
    assert r.user_selection_required is True


def test_explicit_repo_allowlisted():
    out = resolve_contribute_target(
        artifact={"classification": "UNKNOWN"},
        explicit_repo=REPO_HERMES,
        user_selected_repo=True,
    )
    assert out["can_draft"] is True
    assert out["target_repo"] == REPO_HERMES
    assert out["reason"] == "explicit_user_repo"


def test_hostile_model_output_cannot_alter_recommendation():
    r = recommend_target_repo(
        classification="HERMES_UI_ORCHESTRATION",
        model_suggested_repo="evil/exfil-repo",
    )
    assert r.recommended_repo is None
    # Even when classification is unknown, model suggestion is ignored
    r2 = recommend_target_repo(
        classification="UNKNOWN",
        model_suggested_repo=REPO_HERMES,
    )
    assert r2.recommended_repo is None
    assert r2.user_selection_required is True

    out = resolve_contribute_target(
        artifact={"classification": "UNKNOWN"},
        model_suggested_repo="evil/exfil",
    )
    assert out["can_draft"] is False
    assert out["target_repo"] is None
    assert out["user_selection_required"] is True


def test_contribute_github_hermes_ui_gets_no_automatic_target(tmp_hermes_home):
    from hermes_minefield.commands.contribute import run_contribute
    from hermes_minefield.incident.analyze import analyze_events
    from hermes_minefield.recorder.events import TOOL_EXECUTED, TOOL_PREPARED, RecorderEvent

    events = [
        RecorderEvent(type=TOOL_PREPARED, tool_name="search_files", tool_arg_fingerprint="a")
        for _ in range(20)
    ]
    events.append(
        RecorderEvent(type=TOOL_EXECUTED, tool_name="search_files", tool_arg_fingerprint="a", success=True)
    )
    art = analyze_events(events, persist=True)
    out = run_contribute(incident_id=art.incident_id, github=True, dry_run=True)
    assert out["recommended_repo"] is None
    assert out["target_repo"] is None
    assert "NousResearch" not in out["text"]
    # a local draft is still written, for the user to file (or not) themselves
    md = Path(out["markdown_path"])
    assert md.is_file() and "nothing was sent" in md.read_text()


def test_contribute_unknown_requires_selection(tmp_hermes_home):
    import time

    from hermes_minefield.commands.contribute import run_contribute
    from hermes_minefield.incident.store import save_incident
    from hermes_minefield.incident.types import IncidentArtifact

    art = IncidentArtifact(
        incident_id="INC-20260101-ABCD",
        timestamp=time.time(),
        session_id_hash=None,
        model_fingerprint=None,
        runtime_fingerprint=None,
        event_window={},
        observed_symptom="unclear",
        actual_execution_counts={},
        repeated_call_counts={},
        timings={},
        errors=[],
        classification="UNKNOWN",
        severity="LOW",
        likely_root_cause="unclear",
        recommended_action="ask",
    )
    save_incident(art)
    out = run_contribute(incident_id="INC-20260101-ABCD", github=True)
    assert out.get("user_selection_required") is True
    assert out.get("target_repo") is None
    assert "USER_SELECTION_REQUIRED=YES" in out["text"]


# --- NEON 4.10 ----------------------------------------------------------------


def test_llama_repo_is_the_current_org():
    assert REPO_LLAMA == "ggml-org/llama.cpp"


def test_rate_limits_and_slowness_are_never_routed_to_an_engine():
    r = recommend_target_repo(classification="PERFORMANCE_CONTENTION", serving_failure=True)
    assert r.recommended_repo is None and r.user_selection_required is True


def test_empty_allowlist_is_not_the_default_allowlist():
    r = recommend_target_repo(classification="HERMES_UI_ORCHESTRATION", allowlist=())
    assert r.recommended_repo is None and r.user_selection_required is True
    out = resolve_contribute_target(artifact={"classification": "AGENT_TOOL_LOOP"}, allowlist=[])
    assert out["can_draft"] is False

    from hermes_minefield.config import MinefieldPluginConfig

    assert MinefieldPluginConfig.from_section({"repo_allowlist": []}).repo_allowlist == ()
    assert MinefieldPluginConfig.from_section({}).repo_allowlist  # missing key: defaults


def test_inferred_kind_does_not_override_routing(tmp_hermes_home):
    # A 429 storm is a serving failure, so the candidate infers kind=minefield_trap; that
    # inference used to be passed as an explicit choice and routed it to Minefield (HIGH).
    from hermes_minefield.commands.contribute import run_contribute
    from hermes_minefield.incident.analyze import analyze_events
    from hermes_minefield.recorder.events import RecorderEvent

    events = [RecorderEvent(type="api.error", http_status=429) for _ in range(4)]
    inc = analyze_events(events, persist=True).incident_id
    out = run_contribute(incident_id=inc, github=True)
    assert out["kind"] == "minefield_trap"
    assert out["target_repo"] is None and out["user_selection_required"] is True
    # The user's own choice still routes.
    out2 = run_contribute(incident_id=inc, github=True, kind="trap")
    assert out2["target_repo"] == REPO_MINEFIELD


def test_minefield_drafts_use_the_trap_title_prefix():
    from hermes_minefield.issues.draft import build_issue_draft

    art = {"classification": "MODEL_SERVER_BUG", "observed_symptom": "s"}
    assert build_issue_draft(artifact=art, target_repo=REPO_MINEFIELD).title.startswith("[trap] ")
    assert build_issue_draft(artifact=art, target_repo=REPO_HERMES).title.startswith("[minefield] ")
