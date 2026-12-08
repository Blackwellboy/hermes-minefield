"""argparse tree for ``hermes minefield …``."""

from __future__ import annotations

import argparse


def _menu_aliases() -> dict[str, list[str]]:
    from .menu import MENU

    out: dict[str, list[str]] = {}
    for item in MENU:
        out.setdefault(item.command, []).append(item.key)
    return out


def register_cli(subparser: argparse.ArgumentParser) -> None:
    subs = subparser.add_subparsers(dest="minefield_command")
    aliases = _menu_aliases()

    def add(name: str, **kw) -> argparse.ArgumentParser:
        # `hermes minefield 3 ...` works like `/minefield 3 ...` (menu item numbers).
        return subs.add_parser(name, aliases=aliases.get(name, []), **kw)

    p_status = add("status", help="Fingerprint, cache, recorder health")
    p_status.add_argument("--base-url")
    p_status.add_argument("--model")

    p_check = add("check", help="Minefield Lite (≤5 requests by default)")
    p_check.add_argument("--base-url")
    p_check.add_argument("--model")
    p_check.add_argument("--max-requests", type=int, default=None)
    p_check.add_argument("--force", action="store_true")
    p_check.add_argument("--no-detect", action="store_true")

    # Alias from design docs
    p_pre = add("preflight", help="Alias for check (Lite)")
    p_pre.add_argument("--base-url")
    p_pre.add_argument("--model")
    p_pre.add_argument("--max-requests", type=int, default=None)
    p_pre.add_argument("--force", action="store_true")
    p_pre.add_argument("--no-detect", action="store_true")

    p_doc = add("doctor", help="Full Doctor (explicit; single-slot guarded)")
    p_doc.add_argument("--base-url")
    p_doc.add_argument("--model")
    p_doc.add_argument("--yes", "-y", action="store_true")
    p_doc.add_argument("--max-requests", type=int, default=None)

    for name, help_text in (
        ("wtf", "Freeze flight recorder and explain weirdness"),
        ("incident", "Professional alias for wtf"),
    ):
        p = add(name, help=help_text)
        p.add_argument("window", nargs="?", default=None, help="e.g. 2m, 5m, 120s (default 5m)")
        p.add_argument("--session", default=None, help="current | all | <session id>")
        save = p.add_mutually_exclusive_group()
        save.add_argument(
            "--save", dest="save", action="store_true", default=None, help="always save the incident"
        )
        save.add_argument("--no-save", dest="save", action="store_false", help="never save the incident")

    p_con = add("contribute", help="Sanitized candidate / issue draft")
    p_con.add_argument("--incident")
    p_con.add_argument("--kind", choices=["1", "2", "3", "product", "trap", "unsure"])
    p_con.add_argument("--github", action="store_true")
    p_con.add_argument("--repo", dest="target_repo")
    p_con.add_argument(
        "--i-approve-submit",
        action="store_true",
        help="Explicit human approval to submit (still dry-run unless --submit)",
    )
    p_con.add_argument(
        "--submit",
        action="store_true",
        help="Actually submit after approval (default remains dry-run)",
    )
    p_con.add_argument("--submit-draft", default=None, help="submit a previously previewed draft by id")
    p_con.add_argument(
        "--remote-dedupe",
        action="store_true",
        default=None,
        help="search the target repo for similar issues (prints the terms first)",
    )

    p_iss = add("issues", help="List local incidents + linked GitHub status")
    p_iss.add_argument("--limit", type=int, default=20)
    p_iss.add_argument("--refresh", action="store_true")

    add("menu", help="Numbered menu of everything Minefield can do (also: no subcommand)")
    add("help", help="Every command and flag")

    p_guide = add("guide", help="Look up a symptom in the trap registry (offline)")
    p_guide.add_argument("symptom", nargs="*", help="what you are seeing, in plain words")
    p_guide.add_argument("--limit", type=int, default=5)

    p_scan = add("scan", help="Read-only scan for known traps (chat: your Hermes config only)")
    p_scan.add_argument("paths", nargs="*", help="files or folders (CLI only; default: Hermes config)")

    p_upd = add("update", help="What you have and what is newest; --yes updates (terminal only)")
    p_upd.add_argument("--check", action="store_true", help="ask PyPI and GitHub what is newest (read-only)")
    p_upd.add_argument("--yes", "-y", action="store_true", help="update now (terminal only)")
    p_upd.add_argument(
        "--from-main", action="store_true", help="install the core from GitHub main (unreleased traps)"
    )

    add("clear-cache", help="Clear fingerprint Lite cache")

    p_prune = add("prune", help="Delete old local incidents/candidates/drafts")
    p_prune.add_argument("--older-than", default=None, help="e.g. 30d (default: incident_retention_days)")
    p_prune.add_argument("--dry-run", action="store_true")

    for p in {id(p): p for p in subs.choices.values()}.values():
        p.add_argument("--json", action="store_true", help="machine-readable output (sanitized)")

    subparser.set_defaults(func=minefield_command)


def minefield_command(args: argparse.Namespace) -> int:
    from ..verdict import exit_code
    from . import dispatch

    result = dispatch.handle_cli(args)
    if getattr(args, "json", False):
        print(to_json(result))
    else:
        text = result.get("text") or ""
        if text:
            print(text)
    return exit_code(result)


def to_json(result: dict) -> str:
    """Structured result without the human text, run through the privacy sanitizer."""
    import json

    from ..privacy import sanitize_mapping

    data = {k: v for k, v in result.items() if k != "text"}
    if not result.get("ok", True) and result.get("text"):
        # Errors and refusals carry their reason only in the text; keep it.
        data["message"] = result["text"]
    data = json.loads(json.dumps(data, default=lambda o: getattr(o, "__dict__", str(o))))
    return json.dumps(sanitize_mapping(data), indent=2, sort_keys=True, default=str)
