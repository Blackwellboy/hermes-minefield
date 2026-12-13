# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

Every pull request that changes the plugin, its tests or its docs adds a line here under the current version (CI: `.github/workflows/changelog.yml`; label `no-changelog` to skip a typo fix).

## [0.2.1] — release candidate (not yet tagged)

Catalog readiness for the Hermes plugin catalog (`NousResearch/hermes-agent` `plugin-catalog/`). 0.2.0 was never tagged; its entries below ship in this release.

**Release:** tag `v0.2.1` at commit `<release-sha>`. *(Owner: after tagging, replace `<release-sha>` here and in README.md with the tag's full 40-character commit SHA; the catalog entry pins that SHA.)*

### Removed — the self-updater (catalog rule 3: no self-updating code) (2026-12-08)
- `update` no longer pulls the plugin checkout, installs or upgrades the core with pip or uv, installs from GitHub `main` (`--from-main`), or asks PyPI and GitHub what is newest (`--check`). Those flags are gone. `/minefield update` (menu item 9) now prints the installed plugin, core, Hermes and Python versions, read locally with no network and no subprocess, and tells you to run `hermes plugins update hermes-minefield`; the pip / uv command for a core you installed yourself is printed as text only. A test fails if any plugin module uses `subprocess` or names an update host.

### Changed — issue drafts are local markdown; no ambient credentials (2026-12-08)
- `contribute --github` saves the sanitized draft as `$HERMES_HOME/minefield/drafts/<id>.md` (beside the `.json` it is verified against) for you to file yourself, and says so. A draft is written even when no target is chosen.
- Incidents classified as Hermes-side (`TOOL_BUG`, `AGENT_TOOL_LOOP`, `HERMES_UI_ORCHESTRATION`, ...) are no longer routed to `NousResearch/hermes-agent`, and it is no longer in the default `repo_allowlist`: no target is chosen, and the draft says to check with plugins disabled first. `--repo` still lets you name it.
- Drafts include the Hermes, plugin, core, Python and OS versions.
- The GitHub CLI login fallback (`gh auth token`) and `GH_TOKEN` are gone (catalog rule 11). Sending through the API needs `GITHUB_TOKEN`, read through Hermes's profile-scoped `agent.secret_scope.get_secret` when available. Public reads (`issues --refresh`, `--remote-dedupe`) send no credentials.

### Fixed — chat-surface leaks (2026-12-08)
- From chat, `contribute --github` is refused before anything is written unless `allow_submit_from_chat: true`; even then a chat draft leaves out the endpoint shape. `--json` output in chat shows `$HERMES_HOME` instead of the absolute Hermes home in saved-file and scanned paths. `scan` shows `$HERMES_HOME` in the terminal too.

### Compatibility (2026-12-08)
- `requires_hermes` widened to `>=0.21,<0.24` for Hermes v0.23.6 (the current release). The unit, contract and real-loader tests pass locally against v0.23.6; the new `hermes-compat` CI row (`release v0.23.6`, installed from Hermes's own `uv.lock` because pip cannot resolve its pins) is the proof and has not run yet. `hermes-admission` validates with Hermes's action at v0.23.6.
- Docs: one install path across this README and Model Serving Minefield's README and Hermes setup page; the shared-gateway limitation (modern TUI and desktop app refuse plugin slash commands) is at the top of the README with what to use instead, and the README lists every network call.

## [0.2.0] — never tagged (ships as 0.2.1)

Implements `docs/IMPROVEMENT_PLAN.md` (review of 0.1.0 against Hermes 0.21.x). Status: experimental until the owner signs off Gate A on a real install.

### Fixed — external review findings (2026-12-08)
- Submission safety: a saved draft's SHA-256 now covers its target repo and user-selected flag (editing either is refused); every GitHub repo name must be a strict `owner/name`; a one-shot `contribute --github --i-approve-submit --submit` only previews (send with `--submit-draft`); drafts carry only `scheme://[host]:port/path` for the endpoint; more token shapes are redacted (`sk-proj-`/`sk-ant-`/`sk-or-v1-`, `hf_`, `gh[pousr]_`, `AKIA`).
- Verdicts: `wtf` no longer reports `PASS` ("no errors") for windows with a few API errors (new `client_errors` and `some_api_errors` rules, see docs/CLASSIFICATION.md); `check`/`doctor` count the core's `UNKNOWN` ("could not check") findings as unresolved, so they block `PASS`; `UNKNOWN` Lite results are not cached; `failure_storm` checks every tool.
- Lite cache key includes a digest of host:port and the core version (two servers no longer share results; existing entries miss once); future-dated entries are not fresh.
- Routing: llama.cpp is `ggml-org/llama.cpp`; rate limits and slowness are never routed to an engine repo; only an explicit `--kind` overrides routing; an explicit empty `repo_allowlist` stays empty; drafts for model-serving-minefield are titled `[trap] ...`.
- Commands: malformed durations (`prune --older-than 30days`) are errors instead of the default; `update --yes` on a pinned (detached) checkout skips the pull and still upgrades the core, and orders pre-releases correctly; chat `check --max-requests` is capped at 5 and chat `doctor` always needs `--yes`; chat output shows no raw paths or exception text; `--json` keeps error messages and lists scan findings / guide matches; the CLI accepts menu numbers; `issues --refresh` saves the refreshed state.
- Recorder: no writes to the current directory when the profile cannot be resolved; per-profile `stats()` bytes and `auto_lite` (run in the caller's context); replayed rows reject NaN/inf and keep a deterministic identity.
- Core pin in CI and `dev_setup.sh` is v0.2.2 (`5fd8c81`); `changelog.yml` uses a three-dot diff; `validate_plugin.sh` works without GNU `cp`.

### Changed: secret scan and ignore rules (2026-11-22)
- CI gains a `secret-scan` job (checksum-pinned gitleaks, values redacted) over the commits in each push or pull request, with `.gitleaks.toml` allowlisting fake-credential fixtures. `.gitignore` gains rules for model weights, caches and secret/auth/session files. No plugin behaviour changes.

### Changed: neutral test fixtures (2026-11-02)
- Redaction and guard tests now use `/home/alice` and documentation-range addresses (`203.0.113.x`, TEST-NET-3) as fixtures instead of a real-looking home directory and private-range addresses. Assertions are unchanged.

### Fixed — clearer quick-check and update output (2026-10-15)
- When the core refuses a request at the cap (`budget_exceeded` with requests equal to the budget), `check` said "HARD_BUDGET_VIOLATION: executed 5 > budget 5". It now says it stopped at the 5-request cap before the plan finished, with none sent over the cap; the result is still UNKNOWN and not cached. A real overrun keeps the old message. Seen with core 0.2.1 on a TabbyAPI lane; core 0.2.2 completes the same plan within 5.
- `update` prints the home directory as `~` in its command lines (unquoted tokens only, so they still paste).

### Docs — Hermes 0.22 shared-gateway chats and the PM quarantine (2026-10-15)
- Troubleshooting: on Hermes 0.22 the modern TUI and the desktop app refuse `/minefield` (the shared gateway serves only reviewed built-in commands); the terminal command and the MCP tools work. `hermes pm repair` holds back core releases younger than 3 days (`exclude-newer`); `update --yes` installs them now. The `update` note says so.

### Fixed — the flight recorder files each event under its own profile (2026-10-15)
- On Hermes 0.22 one shared gateway serves every profile and scopes `HERMES_HOME` per turn with a context variable. The recorder's flusher thread does not inherit that context, so every profile's events were written to the default profile's `minefield/recorder/`: `wtf`/`incident` under another profile found nothing ("no recorder events"), and that profile's session metadata sat in the default profile's store. Each event now carries the recorder directory of the profile active on the hook thread, and the flusher keeps one segment per directory. Freezing, `status` and "current session" read only the caller's profile, so one profile's `incident` or agent tool never sees another profile's metadata from the shared process.
- The profile lookup on the hook path is cached per profile (a context-variable read, no filesystem call per event); `record()` stays under the existing per-event cost test.

### Fixed — `update --yes` installs where the core actually loads from (2026-10-15)
- Hermes 0.22 runs plugins on a shared base interpreter and adds a per-plugin-set environment (`installs/<id>/environments/<hash>/venv`) to `sys.path`, so upgrading `sys.executable` (as #13 did) changed the shared interpreter instead. The core upgrade now targets the environment that holds the imported `minefield` package, and says when Hermes manages it: Hermes rebuilds that environment from PyPI when plugins change, so a `--from-main` install lasts until then and a PyPI release is what reaches every install.

### Added — update Minefield from the menu; submit with a `gh` login (2026-10-15)
- `update` (menu item 9): shows the plugin version and checkout, the core version and its trap count, offline. `--check` asks PyPI and GitHub what is newest (read-only, names the hosts first) and says how many traps on core `main` are not in yours. `--yes` updates from a terminal only (chat can show and check, never install): `git pull --ff-only` for a clean plugin checkout, then a core upgrade in the Python that runs Hermes (pip, or uv when the environment has no pip); `--from-main` installs the core from GitHub `main`. Every command is printed, shell-quoted, before it runs; a failed step stops the run.
- Issue submission and duplicate search fall back to the GitHub CLI login (`gh auth token`) when `GITHUB_TOKEN` / `GH_TOKEN` are unset; before, a user signed in only with `gh auth login` got `missing_github_token`. That error now says how to sign in. Tests disable the fallback by default so a developer's real login can never reach a submission test.
- Menu item 8 reads "Report a trap" and says it is sent only on approval.

### Fixed — runs on Hermes 0.22 (2026-10-15)
- Hermes 0.22 enforces `requires_hermes`, so the plugin's `>=0.21,<0.22` made 0.22.1 refuse to load it ("requires hermes >=0.21,<0.22, running 0.22.1") and `/minefield` disappeared after updating. Range widened to `<0.23` after the full suite passed on 0.22.1 (319 passed) and Gate A ran 7/7 against real 0.22.1 processes; `hermes-compat` CI gains a `release v0.22.1` row on Python 3.14.

### Fixed — Hermes can install the core again (2026-10-15)
- The core dependency was a `git+https` pin. Hermes PM does not install direct-URL requirements (`hermes plugins validate`: "direct URL requirement(s) are not managed by PM", 0 installable), so on a fresh Hermes 0.21.6+ runtime the core was never installed and `check`, `doctor`, `guide` and `scan` said the core was missing even after `hermes pm repair`. Declared as `model-serving-minefield>=0.2.1,<0.3` (on PyPI) in `pyproject.toml` and `plugin.yaml`; CI still checks out the exact core commit. A test fails if a direct-URL dependency is declared again.

### Added — the `/minefield` menu (2026-10-15)
- `/minefield` on its own (and `hermes minefield` / `hermes minefield menu`) shows a numbered menu: 1 quick check, 2 what just happened, 3 look up a symptom, 4 scan my Hermes config, 5 full Doctor, 6 status, 7 incidents and issues, 8 draft a trap report. Each item says what it touches before it runs. `/minefield <number> [args]` runs the item exactly like its named command, so every guard still applies (`--base-url` CLI-only, Doctor needs `--yes`, nothing uploads without approval). `/minefield help` lists every command and flag.
- `guide <symptom>`: offline lookup of a plain-words symptom in the trap registry (no verdict: a lookup is not a test of your setup).
- `scan [path ...]`: read-only static scan for known traps. From chat it scans only the active Hermes config (naming paths is CLI-only, for the same reason as `--base-url`); nothing readable is `UNKNOWN`.
- CI: a changelog check fails a PR that changes the plugin without a CHANGELOG line.
- Core pin moved from `12822f3` (0.2.0) to `f74e109` (0.2.1 plus the core menu), because `guide` and `scan` need 0.2.1's renderer and static scanner. On an older core they say so (`UNKNOWN`, with the upgrade command) instead of failing; the suite passes on both pins.

### Fixed — diagnosis could say the opposite of reality
- **F1** Recorder read `params=`; Hermes sends `args=`. Every tool call got the fingerprint of `None`, so any 10+ distinct calls became `AGENT_TOOL_LOOP`/HIGH. (T1.1)
- **F2** Tool failures were recorded as successes (Hermes sends `status`/`error_type`, not an exception). (T1.1)
- **F3/F4** API hooks read the wrong keys: latency, status codes, TTFT and response length were lost, and `error_class` was `"dict"`. (T1.1)
- **F6** `check` against a dead endpoint printed "0 problems", exited 0 and cached it. It's now `UNKNOWN`, exit 3, and nothing is cached. (T1.3)
- **F7** Loops now need *consecutive* calls with the same arguments **and the same result**. Polling and re-reading after an edit are not loops, and pollers are exempt, mirroring Hermes guardrails. (T1.2, T3.2)
- **F24** The "prepare storm" rule could never fire on real data. Prepared/requested/executed now come from the right hooks. (T3.1)

### Fixed — safety, robustness, privacy
- **F15** No disk I/O on the hook thread (Hermes fails *closed* on a slow `pre_tool_call`). A background flusher does it. Recording is also ~2× cheaper. (T2.4)
- **F16** Per-process recorder segment files: concurrent CLI and gateway processes no longer lose each other's evidence. Atomic `0600` writes everywhere. (T2.5, T2.6)
- **F9** The Lite cache TTL is enforced, and stale results read `UNKNOWN (stale)`. (T1.4)
- **F13** No exception reaches the chat. Slash and CLI share one argparse parser. `--base-url` is CLI-only. (T1.5)
- **F17/F18** Canonical `plugins.entries.<id>.settings`, validated and clamped. Hermes-native home and config resolution. (T2.1, T2.2, T5.2)
- **F8** Target resolution goes through Hermes's provider ladder with API key support. The key is exact-value scrubbed from all output. Non-OpenAI-compatible providers are `UNKNOWN`. (T2.3)
- **F19** The plugin no longer inserts itself into `sys.path`. (T2.8)
- Security: `--incident ../../x` could read any `.json` file into a draft. Incident ids are now validated. (T2.7)
- **F11/F12** Submitted issues are linked back to their incident. `contribute` no longer matches itself or silently picks another incident. (T4.1, T4.3, T1.6)

### Added
- Explicit `PASS` / `FAIL` / `UNKNOWN` verdicts on every diagnostic command. Exit codes 0 / 1 / 3, and 2 for blocked. (T1.8)
- `wtf` rules: auth failure, 429 storm, 5xx storm, tool hang, failure storm, slow model (`docs/CLASSIFICATION.md`). (T3.4)
- `wtf` is scoped to the current session by default (`--session all`). Quiet windows aren't saved (`--save`/`--no-save`). (T3.5, T1.6)
- `--json` on every command. `prune` command. Bounded incident index. (T3.6, T2.7)
- Exact-draft submission (`--submit-draft <id>`, SHA-256 verified). Opt-in, transparent remote duplicate search. Real submission from chat is off by default. (T4.2, T4.4, T4.5)
- Manifest v2 (`requires_hermes >=0.21,<0.22`, `config_schema`, pinned dependency). Safe `auto_lite`. Opt-in read-only `minefield_recent_incident` agent tool. (T5.1, T5.3, T5.4)
- CI: lint; tests on 3.11–3.13; `hermes-compat` matrix (0.21.0, pinned, 0.21.5, and `main` non-blocking) with the hook contract test, real-loader tests and the Gate A scenario suite. (T0.3–T0.5, T3.8)

### Added — trap-form drafts (2026-10-15, from #5)
- `contribute` drafts aimed at `Blackwellboy/model-serving-minefield` use the public trap form's headings (What broke / What you saw / What fixed it / What were you serving / Optional diagnostic evidence) and carry the incident's known trap matches. "What fixed it" says `Not fixed yet.` and shows the rule's suggestion labelled *not yet applied*, so a report never claims a fix nobody made. The repository match ignores case.

### Fixed — integration onto main (2026-10-15)
- Carries main's #7: the file loader falls back to `ruamel.yaml` when PyYAML is missing (Hermes 0.21.6+ environments ship only ruamel), records why a read came back empty, and `target unresolved` says so. Provider blocks written as `api:` resolve.
- A missing Minefield core package is now `UNKNOWN` with an install hint (`pip install "model-serving-minefield>=0.2,<0.3"` or `hermes pm repair`), not "internal error (ModuleNotFoundError)".
- A Lite plan over budget shows its `HARD_BUDGET_VIOLATION` reason as `UNKNOWN` instead of "internal error (RuntimeError)".
- `HERMES_PLUGINS_DEBUG=1` now actually adds the traceback to an internal error. Without it, only the exception class is shown (exception text can carry paths or secrets).

### Changed
- Python `>=3.11` (Hermes's own floor). `auto_lite: prompt` is retired (it reads as `false`). Incident render drops duplicated lines. `NO_PROGRESS_STREAK` is now the real streak.
- Settings lookup order changed: `plugins.entries.<id>.settings` (then `.config`, then the entry itself) now wins over a top-level `minefield:` block, and settings written directly at the config root are no longer read. 0.1.x preferred the top-level `minefield:` block. Move settings under `plugins.entries.hermes-minefield.settings`.
- Dated notes moved to `docs/history/`.

## [0.1.0] — 2026-08-25
- Initial plugin: Lite check, guarded Doctor, flight recorder, `/minefield wtf`, review-gated contribution and issues.
