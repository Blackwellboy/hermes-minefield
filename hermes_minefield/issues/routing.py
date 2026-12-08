"""Deterministic SAFE GitHub target recommendation from incident classification.

Recommended repo != approval. Model output cannot choose the repository.
Ambiguous ownership → no recommendation; user must select.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

# Canonical destinations (recommendation candidates only).
# Hermes's tracker is never a default target: an incident the recorder blames on Hermes
# (a tool hang, a loop, a denied approval) is often a third-party tool or a small model,
# and a plugin must not funnel auto-drafted reports there. The user can still name it
# with --repo after checking the bug reproduces without plugins.
REPO_HERMES = "NousResearch/hermes-agent"
# llama.cpp moved from ggerganov/ to the ggml-org organisation; the API does not follow
# the rename for an issue POST.
REPO_LLAMA = "ggml-org/llama.cpp"
REPO_MINEFIELD = "Blackwellboy/model-serving-minefield"

DEFAULT_ALLOWLIST = (REPO_LLAMA, REPO_MINEFIELD)

HERMES_CLASSIFICATIONS = frozenset(
    {
        "HERMES_UI_ORCHESTRATION",
        "HERMES_ORCHESTRATION_BUG",
        "UI_RENDERING_BUG",
        "AGENT_LOOP",
        "AGENT_TOOL_LOOP",
        "TOOL_BUG",
    }
)

LLAMA_CLASSIFICATIONS = frozenset(
    {
        "MODEL_SERVER_BUG",
        "RUNTIME_BUG",
    }
)

MINEFIELD_CLASSIFICATIONS = frozenset(
    {
        "KNOWN_MINEFIELD_TRAP",
        "POSSIBLE_NEW_MINEFIELD_CANDIDATE",
    }
)

# Explicitly do not guess for these.
AMBIGUOUS_CLASSIFICATIONS = frozenset(
    {
        "UNKNOWN",
        "CONFIGURATION_ERROR",
        "EXPECTED_BEHAVIOUR",
        "MODEL_BEHAVIOUR",
        # Rate limits (429) and slow responses are load or provider quota, not an engine
        # bug: never recommend an engine repo for them.
        "PERFORMANCE_CONTENTION",
    }
)


@dataclass(frozen=True)
class TargetRecommendation:
    recommended_repo: str | None
    user_selection_required: bool
    reason: str
    confidence: str  # HIGH | MEDIUM | LOW | NONE


def recommend_target_repo(
    *,
    classification: str,
    serving_failure: bool = False,
    is_engineering_bug: bool = False,
    is_minefield_trap: bool = False,
    kind: str | None = None,
    allowlist: Sequence[str] | None = None,
    model_suggested_repo: str | None = None,
) -> TargetRecommendation:
    """Return a SAFE recommendation. Ignores hostile model_suggested_repo."""
    del model_suggested_repo  # MODEL_CANNOT_SELECT_REPO — never consulted
    # An explicit empty allowlist means "recommend nothing", not "use the defaults".
    allow = set(DEFAULT_ALLOWLIST if allowlist is None else allowlist)
    cls = (classification or "").strip().upper()

    def _ok(repo: str, reason: str, confidence: str) -> TargetRecommendation:
        if repo not in allow:
            return TargetRecommendation(
                None,
                True,
                f"recommended {repo} but not in allowlist — user must select",
                "NONE",
            )
        return TargetRecommendation(repo, False, reason, confidence)

    # Explicit contribution kind overrides soft classification hints.
    if kind in {"minefield_trap", "trap", "2"}:
        return _ok(REPO_MINEFIELD, "contribution_kind=minefield_trap", "HIGH")

    if cls in AMBIGUOUS_CLASSIFICATIONS or not cls:
        return TargetRecommendation(
            None,
            True,
            "ambiguous_or_unknown_ownership — user must select target",
            "NONE",
        )

    if is_minefield_trap or cls in MINEFIELD_CLASSIFICATIONS:
        return _ok(REPO_MINEFIELD, f"classification={cls}", "HIGH")

    if cls in HERMES_CLASSIFICATIONS:
        return TargetRecommendation(
            None,
            True,
            f"hermes_side classification={cls}: no automatic target; check it reproduces "
            "with plugins disabled, then file it yourself",
            "NONE",
        )

    if cls in LLAMA_CLASSIFICATIONS:
        return _ok(REPO_LLAMA, f"runtime/server classification={cls}", "MEDIUM")

    if serving_failure and not is_engineering_bug:
        # Serving failure without clear stack → do not guess
        return TargetRecommendation(
            None,
            True,
            "serving_failure_without_clear_stack_owner — user must select",
            "NONE",
        )

    if is_engineering_bug:
        # Engineering bug but not in Hermes set — still ask
        return TargetRecommendation(
            None,
            True,
            "engineering_bug_mixed_ownership — user must select",
            "NONE",
        )

    return TargetRecommendation(
        None,
        True,
        f"no_safe_mapping for classification={cls}",
        "NONE",
    )


def resolve_contribute_target(
    *,
    artifact: Mapping[str, Any],
    kind: str | None = None,
    explicit_repo: str | None = None,
    user_selected_repo: bool = False,
    allowlist: Sequence[str] | None = None,
    model_suggested_repo: str | None = None,
) -> dict[str, Any]:
    """Resolve draft target for contribute --github.

    Returns keys:
      target_repo, recommended_repo, user_selection_required, reason,
      can_draft (False when no repo chosen and selection required)
    """
    allow = tuple(DEFAULT_ALLOWLIST if allowlist is None else allowlist)
    # Hostile model suggestion is intentionally discarded.
    rec = recommend_target_repo(
        classification=str(artifact.get("classification") or ""),
        serving_failure=bool(artifact.get("serving_failure")),
        is_engineering_bug=bool(artifact.get("is_engineering_bug")),
        is_minefield_trap=bool(artifact.get("is_minefield_trap")),
        kind=kind,
        allowlist=allow,
        model_suggested_repo=model_suggested_repo,
    )

    if explicit_repo:
        repo = explicit_repo.strip()
        if user_selected_repo or repo in set(allow):
            return {
                "target_repo": repo,
                "recommended_repo": rec.recommended_repo,
                "user_selection_required": False,
                "reason": "explicit_user_repo",
                "can_draft": True,
                "user_selected": True,
            }
        return {
            "target_repo": None,
            "recommended_repo": rec.recommended_repo,
            "user_selection_required": True,
            "reason": f"explicit repo {repo} not allowlisted and not marked user-selected",
            "can_draft": False,
            "user_selected": False,
        }

    if rec.recommended_repo and not rec.user_selection_required:
        return {
            "target_repo": rec.recommended_repo,
            "recommended_repo": rec.recommended_repo,
            "user_selection_required": False,
            "reason": rec.reason,
            "can_draft": True,
            "user_selected": False,
        }

    return {
        "target_repo": None,
        "recommended_repo": None,
        "user_selection_required": True,
        "reason": rec.reason,
        "can_draft": False,
        "user_selected": False,
    }
