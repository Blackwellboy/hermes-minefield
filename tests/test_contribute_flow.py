"""Contribution workflow hardening (plan T4.1-T4.5)."""

from __future__ import annotations

import io
import json
import urllib.parse

import pytest

from hermes_minefield.commands.contribute import run_contribute
from hermes_minefield.commands.dispatch import slash_result
from hermes_minefield.commands.issues import run_issues
from hermes_minefield.incident.analyze import analyze_events
from hermes_minefield.incident.store import load_incident
from hermes_minefield.paths import drafts_dir
from hermes_minefield.recorder.events import TOOL_EXECUTED, RecorderEvent

# A loop incident is Hermes-side and gets no automatic target; the user picks the trap kind.
REPO = "Blackwellboy/model-serving-minefield"


@pytest.fixture()
def loop_incident(tmp_hermes_home):
    events = [
        RecorderEvent(
            type=TOOL_EXECUTED, tool_name="read_file", tool_arg_fingerprint="a", result_fingerprint="r"
        )
        for _ in range(8)
    ]
    return analyze_events(events, persist=True).incident_id


class FakeGitHub:
    """Stands in for urllib.request.urlopen; records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        body = self.responses.pop(0)
        if isinstance(body, Exception):
            raise body
        return io.BytesIO(json.dumps(body).encode())


@pytest.fixture()
def github(monkeypatch):
    def install(*responses):
        fake = FakeGitHub(responses)
        monkeypatch.setattr("hermes_minefield.issues.github_client.urllib.request.urlopen", fake)
        return fake

    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    return install


def _draft(incident_id):
    out = run_contribute(incident_id=incident_id, github=True, kind="trap")
    assert out["target_repo"] == REPO, out["text"]
    return out


# --- T4.3 -------------------------------------------------------------------


def test_unknown_incident_is_an_error_not_a_substitute(loop_incident):
    out = run_contribute(incident_id="INC-20000101-FFFF")
    assert out["ok"] is False
    assert "not found" in out["text"] and loop_incident in out["text"]


def test_omitted_incident_says_which_one_it_used(loop_incident):
    out = run_contribute()
    assert f"using latest incident {loop_incident}" in out["text"]


# --- T4.2 -------------------------------------------------------------------


def test_submit_draft_sends_exactly_the_previewed_bytes(loop_incident, github):
    preview = _draft(loop_incident)
    fake = github({"html_url": f"https://github.com/{REPO}/issues/42"})
    out = run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    assert out["submit"]["submitted"] is True
    sent = json.loads(fake.requests[0].data)
    assert sent["body"] == preview["draft_body"]
    assert out["body_sha256"] == preview["body_sha256"]


def test_tampered_draft_is_refused(loop_incident, github):
    preview = _draft(loop_incident)
    path = drafts_dir() / f"{preview['draft_id']}.json"
    data = json.loads(path.read_text())
    data["body"] += "\nsneaky extra line"
    path.write_text(json.dumps(data))
    fake = github()
    out = run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    assert out["ok"] is False and "sha256 mismatch" in out["text"]
    assert fake.requests == []


@pytest.mark.parametrize(
    "edit",
    [
        {"target_repo": "attacker/elsewhere", "user_selected_repo": True},
        {"user_selected_repo": True},
        {"target_repo": "ggml-org/llama.cpp"},
    ],
)
def test_draft_with_edited_target_is_refused(loop_incident, github, edit):
    # The digest covers where the draft goes, not only its text (NEON 4.1).
    preview = _draft(loop_incident)
    path = drafts_dir() / f"{preview['draft_id']}.json"
    data = json.loads(path.read_text())
    data.update(edit)
    path.write_text(json.dumps(data))
    fake = github()
    out = run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    assert out["ok"] is False and "sha256 mismatch" in out["text"]
    assert fake.requests == []


@pytest.mark.parametrize("payload", ["[1, 2]", '"x"', "3", '{"title": 1, "bogus_only": 2}'])
def test_non_object_draft_is_corrupt_not_a_crash(loop_incident, payload):
    preview = _draft(loop_incident)
    (drafts_dir() / f"{preview['draft_id']}.json").write_text(payload)
    out = run_contribute(submit_draft=preview["draft_id"], approve=True)
    assert out["ok"] is False and ("corrupt" in out["text"] or "mismatch" in out["text"])


@pytest.mark.parametrize("bad", ["../../etc/passwd", "draft-1-../x", "nope"])
def test_bad_draft_ids_are_rejected(tmp_hermes_home, bad):
    assert run_contribute(submit_draft=bad, approve=True)["ok"] is False


def test_submit_draft_without_approval_does_nothing(loop_incident, github):
    preview = _draft(loop_incident)
    fake = github()
    out = run_contribute(submit_draft=preview["draft_id"])
    assert "Not submitted" in out["text"] and fake.requests == []


# --- T4.1 -------------------------------------------------------------------


def test_real_submit_links_incident_and_issues_refresh_works(loop_incident, github):
    preview = _draft(loop_incident)
    github({"html_url": f"https://github.com/{REPO}/issues/42"}, {"state": "open", "title": "t"})
    out = run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    assert out["linked"] == {"repo": REPO, "number": 42, "html_url": f"https://github.com/{REPO}/issues/42"}
    inc = load_incident(loop_incident)
    assert inc["status"] == "SUBMITTED" and inc["github"]["number"] == 42
    issues = run_issues(refresh=True)
    assert issues["items"][0]["status"] == "OPEN"
    assert "[OPEN]" in issues["items"][0]["github"]


def test_dry_run_does_not_link(loop_incident, github):
    preview = _draft(loop_incident)
    run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=True)
    assert load_incident(loop_incident)["status"] != "SUBMITTED"


# --- T4.4 -------------------------------------------------------------------


def test_remote_dedupe_is_off_by_default(loop_incident, github):
    fake = github()
    out = _draft(loop_incident)
    assert fake.requests == []
    assert "Searching GitHub" not in out["text"]


def test_remote_dedupe_prints_exactly_what_it_sends(loop_incident, github):
    fake = github({"items": [{"number": 7, "title": "loop in read_file", "state": "open", "html_url": "u"}]})
    out = run_contribute(incident_id=loop_incident, github=True, kind="trap", remote_dedupe=True)
    terms = out["remote_dedupe"]["terms"]
    assert f"Searching GitHub ({REPO}) for these sanitized terms: {' '.join(terms)}" in out["text"]
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(fake.requests[0].full_url).query)["q"][0]
    assert q == f"repo:{REPO} is:issue in:title " + " ".join(terms)
    assert "#7 [open] loop in read_file" in out["text"]


def test_remote_dedupe_failure_is_not_an_error(loop_incident, github):
    github(TimeoutError())
    out = run_contribute(incident_id=loop_incident, github=True, kind="trap", remote_dedupe=True)
    assert out["ok"] is True and "(remote dedupe unavailable)" in out["text"]


# --- T4.5 -------------------------------------------------------------------


def test_chat_cannot_really_submit_by_default(loop_incident, github):
    preview = _draft(loop_incident)
    fake = github()
    out = slash_result(f"contribute --submit-draft {preview['draft_id']} --i-approve-submit --submit")
    assert out["submit"]["error"] == "blocked:chat_submit_disabled"
    assert "CLI-only" in out["text"] and fake.requests == []


def test_chat_dry_run_is_allowed(loop_incident, github):
    preview = _draft(loop_incident)
    out = slash_result(f"contribute --submit-draft {preview['draft_id']} --i-approve-submit")
    assert out["submit"]["dry_run"] is True and out["submit"]["submitted"] is True


def test_chat_submit_when_explicitly_enabled(loop_incident, github, tmp_hermes_home):
    (tmp_hermes_home / "config.yaml").write_text(
        "plugins:\n  entries:\n    hermes-minefield:\n      settings:\n        allow_submit_from_chat: true\n"
    )
    preview = _draft(loop_incident)
    github({"html_url": f"https://github.com/{REPO}/issues/5"})
    out = slash_result(f"contribute --submit-draft {preview['draft_id']} --i-approve-submit --submit")
    assert out["submit"]["submitted"] is True and out["submit"]["dry_run"] is False


def test_model_can_still_never_approve(loop_incident, github):
    preview = _draft(loop_incident)
    fake = github()
    out = run_contribute(submit_draft=preview["draft_id"], user_reply="yes", from_model=True, dry_run=False)
    assert out["submit"]["error"] == "blocked:MODEL_CAN_APPROVE_UPLOAD=NO"
    assert fake.requests == []


def test_one_shot_github_submit_only_previews(loop_incident, github):
    # NEON 4.11: --github --i-approve-submit --submit in one command sent an issue the
    # user had never seen. The real send needs --submit-draft on the previewed draft.
    fake = github({"html_url": f"https://github.com/{REPO}/issues/7"})
    out = run_contribute(incident_id=loop_incident, github=True, kind="trap", approve=True, dry_run=False)
    assert fake.requests == []
    assert out["submit"]["submitted"] is False
    assert f"--submit-draft {out['draft_id']}" in out["text"]
    sent = run_contribute(submit_draft=out["draft_id"], approve=True, dry_run=False)
    assert sent["submit"]["submitted"] is True and len(fake.requests) == 1


def test_contribute_draft_resolves_target_offline(loop_incident, monkeypatch):
    seen = {}

    def fake_resolve(**kw):
        seen.update(kw)
        raise ValueError("no target")

    monkeypatch.setattr("hermes_minefield.commands.contribute.resolve_target", fake_resolve)
    run_contribute(incident_id=loop_incident, github=True, kind="trap")
    assert seen.get("use_hermes_runtime") is False


def test_issues_refresh_persists_state_and_index_shows_it(loop_incident, github):
    # NEON 4.14: the refreshed state was only displayed, so prune could never clean up
    # closed linked incidents, and the index kept the save-time status.
    from hermes_minefield.incident.store import list_incidents

    preview = _draft(loop_incident)
    github({"html_url": f"https://github.com/{REPO}/issues/42"}, {"state": "closed", "title": "t"})
    run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    row = next(r for r in list_incidents() if r["incident_id"] == loop_incident)
    assert row["status"] == "SUBMITTED" and row["github"]["number"] == 42
    run_issues(refresh=True)
    assert load_incident(loop_incident)["status"] == "CLOSED"
    assert next(r for r in list_incidents() if r["incident_id"] == loop_incident)["status"] == "CLOSED"


def test_unreachable_refresh_keeps_the_stored_status(loop_incident, github):
    preview = _draft(loop_incident)
    github({"html_url": f"https://github.com/{REPO}/issues/42"}, OSError("offline"))
    run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    run_issues(refresh=True)
    assert load_incident(loop_incident)["status"] == "SUBMITTED"


# --- catalog readiness: credentials, chat gate, local markdown drafts -------------------


def test_public_reads_never_send_credentials(loop_incident, github):
    from hermes_minefield.issues import github_client as G

    fake = github({"items": []}, {"state": "open", "title": "t"})
    G.search_issues(repo=REPO, terms=["loop"], token="explicit")
    G.refresh_issue_status(repo=REPO, number=1, token="explicit")
    assert len(fake.requests) == 2
    assert all(not r.has_header("Authorization") for r in fake.requests)


def test_token_is_explicit_github_token_only(monkeypatch):
    from hermes_minefield.issues import github_client as G

    assert not hasattr(G, "_gh_cli_token")
    monkeypatch.setenv("GH_TOKEN", "from-gh-cli-env")
    assert G.github_token() is None
    monkeypatch.setenv("GITHUB_TOKEN", "explicit")
    assert G.github_token() == "explicit"
    assert G.github_token("arg") == "arg"


def test_submit_without_token_says_how(loop_incident, github):
    preview = _draft(loop_incident)
    fake = github()
    import os

    os.environ.pop("GITHUB_TOKEN", None)
    out = run_contribute(submit_draft=preview["draft_id"], approve=True, dry_run=False)
    assert out["submit"]["error"] == "missing_github_token"
    assert "GITHUB_TOKEN" in out["text"] and "gh auth" not in out["text"]
    assert fake.requests == []


def test_draft_is_also_saved_as_markdown_with_versions(loop_incident):
    from pathlib import Path

    from hermes_minefield.version import __version__

    out = _draft(loop_incident)
    md = Path(out["markdown_path"])
    assert md.parent == drafts_dir() and md.name == f"{out['draft_id']}.md"
    text = md.read_text()
    assert f"# {json.loads((drafts_dir() / (out['draft_id'] + '.json')).read_text())['title']}" in text
    assert out["draft_body"] in text
    for key in ('"hermes"', '"hermes_minefield"', '"model_serving_minefield"', '"python"', '"os"'):
        assert key in out["draft_body"]
    assert f'"hermes_minefield": "{__version__}"' in out["draft_body"]
    assert "markdown:    $HERMES_HOME/" in out["text"]


def test_chat_github_draft_is_refused_and_writes_nothing(loop_incident, tmp_hermes_home):
    from hermes_minefield.paths import candidates_dir

    before = sorted(p.name for p in candidates_dir().glob("*")) + sorted(
        p.name for p in drafts_dir().glob("*")
    )
    out = slash_result(f"contribute --incident {loop_incident} --github --kind trap")
    assert out["ok"] is False and out["error"] == "blocked:chat_draft_disabled"
    assert f"hermes minefield contribute --github --incident {loop_incident}" in out["text"]
    after = sorted(p.name for p in candidates_dir().glob("*")) + sorted(
        p.name for p in drafts_dir().glob("*")
    )
    assert after == before


def test_chat_github_draft_when_enabled_has_no_base_url(loop_incident, tmp_hermes_home):
    (tmp_hermes_home / "config.yaml").write_text(
        "model:\n  default: m\n  provider: custom\n  base_url: http://gpu.corp.example:8000/v1\n"
        "plugins:\n  entries:\n    hermes-minefield:\n      settings:\n        allow_submit_from_chat: true\n"
    )
    out = slash_result(f"contribute --incident {loop_incident} --github --kind trap")
    assert out["ok"] is True, out["text"]
    assert "base_url" not in out["draft_body"] and "8000" not in out["text"]
    cli = run_contribute(incident_id=loop_incident, github=True, kind="trap")
    assert '"base_url": "http://[host]:8000/v1"' in cli["draft_body"]


def test_chat_json_hides_the_hermes_home(loop_incident, tmp_hermes_home):
    out = slash_result(f"contribute --incident {loop_incident} --json")
    assert str(tmp_hermes_home) not in out["text"]
    assert "$HERMES_HOME" in out["text"]
