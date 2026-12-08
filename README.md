# hermes-minefield

A standalone **Hermes Agent plugin** that brings [Model Serving Minefield](https://github.com/Blackwellboy/model-serving-minefield) into Hermes without modifying Hermes core.

Minefield stays framework-neutral. This plugin is the Hermes-specific adapter:

```
model-serving-minefield   registry, Doctor, traps, match_symptom (framework-neutral, 0.2.x)
          ↑
hermes-minefield          check / doctor adapter, flight recorder, wtf, contribution workflow
          ↑
Hermes
```

> **Status: experimental (0.2.x).** 0.1.x read the wrong Hermes hook arguments and could report the opposite of what happened. 0.2.0 fixes that. CI's automated Gate A suite runs real Hermes processes on every supported release; the owner's own sign-off on a real install is still pending (see [CHANGELOG.md](CHANGELOG.md) and [docs/IMPROVEMENT_PLAN.md](docs/IMPROVEMENT_PLAN.md)).

> **Modern TUI and desktop app: use the terminal or MCP.** On Hermes 0.22 and later those chats run on Hermes's shared gateway, which serves only its own reviewed built-in commands and refuses plugin slash commands, so `/minefield` answers "not available on the shared gateway". Use `hermes minefield <command>` in a terminal (same output and guards), or give the agent Minefield's MCP tools: `hermes mcp add minefield --command minefield-mcp`. `/minefield` still works in the classic `hermes` terminal chat.

**Install** (details under [Install](#install)):

```bash
hermes plugins install Blackwellboy/hermes-minefield --ref <release-sha> --enable
```

`<release-sha>` is the full 40-character commit of a tagged release (none is tagged yet for 0.2.1). Updates come only through Hermes: `hermes plugins update hermes-minefield`. The plugin never updates itself.

**What it touches:** files under `$HERMES_HOME/minefield/` (see [Privacy model](#privacy-model)), and the network only when you run a command that says so: your configured model endpoint for `check` / `doctor` (and `auto_lite` if you turn it on), and `api.github.com` for `issues --refresh`, `contribute --remote-dedupe` and `contribute --submit-draft … --submit`. No telemetry, no update checks.

## The integrity rule

Every diagnostic result carries an explicit **verdict**:

| Verdict | Meaning | Exit code |
|---|---|---|
| `PASS` | the target was tested and every finding is clean | 0 |
| `FAIL` | the target was tested and something is wrong | 1 |
| `UNKNOWN` | it could not be meaningfully tested: unreachable, no probes ran, no recorder events, stale cache, a provider Minefield can't probe | 3 |
| (blocked) | needs confirmation, e.g. Doctor on a single-slot server without `--yes` | 2 |

**Missing evidence never becomes negative evidence. `UNKNOWN` is not `PASS`.** Internal errors exit 1 with a message, never a traceback.

## Commands

Not sure where to start? Type **`/minefield`** on its own in a Hermes chat (or `hermes minefield` in a shell) for a numbered menu. Every item says what it touches before it runs, and `/minefield <number> [args]` runs it exactly like the named command, with the same guards:

```
1 quick check (≤5 requests)   2 what just happened (wtf)   3 look up a symptom
4 scan my Hermes config       5 full Doctor (needs --yes)  6 status
7 incidents and issues        8 report a trap or bug (a local markdown draft)
9 versions and how to update (offline)
```

| CLI (terminal) | Slash (inside a Hermes chat) | What it does |
|---|---|---|
| `hermes minefield` / `menu` | `/minefield` | The numbered menu |
| `hermes minefield guide <symptom>` | `/minefield guide <symptom>` | Look up a plain-words symptom in the trap registry. Offline |
| `hermes minefield scan [path ...]` | `/minefield scan` | Read-only scan for known traps. Chat scans only your Hermes config; naming paths is CLI-only |
| `hermes minefield check` | `/minefield check` | Lite preflight: at most 5 requests; cached per endpoint fingerprint (30-day TTL) |
| `hermes minefield doctor` | `/minefield doctor` | Full Doctor. Explicit only; asks for `--yes` on single-slot or unknown-concurrency servers |
| `hermes minefield wtf [5m]` | `/minefield wtf [5m]` | Freeze the flight recorder and explain what just happened (current session by default; `--session all`) |
| `hermes minefield incident` | `/minefield incident` | Alias for `wtf` |
| `hermes minefield contribute` | `/minefield contribute` | Sanitized candidate and, with `--github`, a sanitized issue **draft** saved as markdown for you to file yourself (drafting is terminal-only by default) |
| `hermes minefield issues` | `/minefield issues` | Local incidents and linked GitHub status (`--refresh`) |
| `hermes minefield update` | `/minefield update` | Installed versions (plugin, core, Hermes, Python) and the commands to update. Offline; it never installs or checks anything. Update with `hermes plugins update hermes-minefield` |
| `hermes minefield status` | `/minefield status` | Fingerprint, cached verdict, recorder health |
| `hermes minefield prune` | `/minefield prune` | Delete old local incidents, candidates and drafts (`--older-than 30d`, `--dry-run`) |
| `hermes minefield clear-cache` | `/minefield clear-cache` | Clear the Lite result cache |
| `hermes minefield help` | `/minefield help` | Every command and flag |

Every command accepts `--json` for machine-readable output, which goes through the privacy sanitizer. `/minefield <cmd> -h` shows help in chat.

`/minefield …` is a Hermes slash command: type it in a Hermes session. From a shell, use `hermes minefield …`. There is no `/minefield-doctor`.

### What `wtf` detects

The rules are evaluated in priority order (details in [docs/CLASSIFICATION.md](docs/CLASSIFICATION.md)):

- 401/403 from the model endpoint → `CONFIGURATION_ERROR`
- 429 storm → `PERFORMANCE_CONTENTION`
- 5xx / connection-error storm → `MODEL_SERVER_BUG`
- a tool dispatched more than 2 minutes ago that never finished → `TOOL_BUG` (hang)
- consecutive identical calls with the **same arguments and the same result**, ≥ 5 in a row → `AGENT_TOOL_LOOP`
- one tool failing repeatedly → `TOOL_BUG`
- model-emitted tool calls that were never dispatched → `HERMES_UI_ORCHESTRATION`
- very slow responses (p95 latency or time-to-first-token) → `PERFORMANCE_CONTENTION`
- nothing happened → `UNKNOWN`; everything lined up → `EXPECTED_BEHAVIOUR` (`PASS`)

Loop detection mirrors Hermes's own tool-loop guardrails: polling tools such as `process_manage` are exempt, and repeated calls whose results change count as progress.

## Install

Requires Hermes `>=0.21,<0.24` (see "Compatibility" below). The same steps are in Model Serving Minefield's [Hermes setup](https://github.com/Blackwellboy/model-serving-minefield/blob/main/docs/HERMES_SETUP.md).

```bash
# The plugin, pinned to a release commit. Hermes asks before installing its declared
# dependency, model-serving-minefield>=0.2.1,<0.3, from PyPI.
hermes plugins install Blackwellboy/hermes-minefield --ref <release-sha> --enable

# Once it is listed in the Hermes plugin catalog:
#   hermes plugins install hermes-minefield

hermes minefield status        # should name the endpoint your Hermes config points at
```

If `status` says the core is not importable (older Hermes without managed plugin environments, or a skipped dependency prompt), install it into the Python that runs Hermes, then run `hermes pm repair` where Hermes has it:

```bash
pip install "model-serving-minefield>=0.2.1,<0.3"
```

To update: `hermes plugins update hermes-minefield`, then restart Hermes. `/minefield update` shows what you have.

**Development install:** link a checkout instead:

```bash
ln -sfn /path/to/hermes-minefield ~/.hermes/plugins/hermes-minefield
# then in ~/.hermes/config.yaml:
# plugins:
#   enabled: [hermes-minefield]
```

## Configuration

Settings live where Hermes keeps plugin settings (the Desktop settings page edits the same place):

```yaml
plugins:
  enabled: [hermes-minefield]
  entries:
    hermes-minefield:
      settings:
        lite_max_requests: 5            # 0-5
        recorder_retention_seconds: 600
        recorder_max_events: 5000
        recorder_max_bytes: 8388608
        fingerprint_cache_ttl_days: 30  # older Lite results are stale → UNKNOWN
        incident_retention_days: 90     # default for `prune`
        loop_streak_threshold: 5
        repo_allowlist: [Blackwellboy/model-serving-minefield, ggml-org/llama.cpp]
        # Privacy-first switches, all off by default:
        remote_dedupe: false            # search GitHub for duplicates while drafting
        allow_submit_from_chat: false   # issue drafting and real submission from a chat slash command
        expose_agent_tool: false        # offer the read-only minefield_recent_incident tool to the model
        auto_lite: "false"              # "true": background Lite once per process, multi-slot servers only
```

Invalid values never break Hermes: each one falls back to its default, with one warning. Legacy locations (`…hermes-minefield.config`, the entry itself, or a top-level `minefield:` block) are still read.

`check` and `doctor` resolve the endpoint through **Hermes's own provider logic** (named providers, env config, credential pools) and pass its API key to Minefield. The key is never printed, cached or stored. An explicit `--base-url` only gets Hermes's key if it *is* Hermes's endpoint, and `--base-url` isn't accepted from chat. If Hermes's active provider isn't an OpenAI-compatible chat-completions API (for example Bedrock), the verdict is `UNKNOWN`: Minefield can't probe it.

## Privacy model

Everything stays under `$HERMES_HOME/minefield/` (directories `0700`, files `0600`, atomic writes).

| Stored | Never stored |
|---|---|
| event types, timestamps, tool **names** | tool arguments or results |
| SHA-256 fingerprints of arguments and results | prompts, messages, conversation history |
| lengths, counts, durations, HTTP status codes | API keys (exact-value scrubbed from probe output as well) |
| short enum-like error types and reasons | error **messages**, URLs, hostnames |
| hashed session, request and tool-call ids | raw ids |

The recorder writes one segment file per Hermes process (`recorder/events-<pid>-….jsonl`), so the CLI, the gateway and a fresh `wtf` process never overwrite each other. Recording does no disk I/O on the hook thread. A background thread flushes about every 2 s, so Hermes never waits on disk.

## Publishing is always a human step

- `contribute --github` writes a sanitized draft to `$HERMES_HOME/minefield/drafts/<id>.md` (and the `.json` it was built from) and prints it. Nothing is sent. You read it, check the bug reproduces, and file it yourself where it belongs.
- Every draft carries the Hermes, plugin, core, Python and OS versions, and the endpoint only as its shape (`http://[host]:8000/v1`). No conversation text, tool arguments, host names or keys.
- No repo is chosen for you unless the incident clearly belongs to llama.cpp (`ggml-org/llama.cpp`) or to Minefield's trap registry. Incidents the recorder attributes to Hermes (tool hangs, loops, undispatched tool calls) get **no** target: they are often a third-party tool or a small model, so check with plugins disabled before reporting anything to Hermes. Model-suggested repos are ignored, and a recommendation is never approval.
- Sending through the GitHub API is optional: `hermes minefield contribute --submit-draft <id> --i-approve-submit --submit` sends **exactly** the previewed bytes (the draft's SHA-256 covers title, body and target; tampered drafts are refused). It needs `GITHUB_TOKEN` set explicitly (a fine-grained token with Issues: write on that repo is enough), read through Hermes's profile-scoped secrets. Minefield never reads another tool's login (no `gh auth token`), and never prints or saves the token.
- Read-only GitHub calls (`issues --refresh`, `--remote-dedupe`) send no credentials. Remote duplicate search is opt-in and prints the exact sanitized terms before sending them.
- From a chat surface, drafting with `--github` and real submission are refused unless `allow_submit_from_chat: true`, because anyone in a room can type slash commands; even then a chat draft leaves out the endpoint. Without `--submit` it's a dry run.
- A closed GitHub issue is never assumed to be fixed.

## Optional agent tool

With `expose_agent_tool: true`, the model can call `minefield_recent_incident` when you ask something like "why did you just do that?". It returns only a summary: classification, verdict, counts and a recommendation. It never saves, contributes, or touches the network.

## Troubleshooting

- `HERMES_PLUGINS_DEBUG=1 hermes minefield status` shows plugin loading and any hook errors.
- `wtf` says `UNKNOWN — no recorder events`: either the plugin isn't enabled in the Hermes process that did the work, or nothing happened in that window. Try `hermes minefield wtf 30m --session all`.
- `check` says `UNKNOWN — endpoint could not be tested`: the server is down or unreachable. Nothing was cached.
- `/minefield is not available on the shared gateway yet` in the **modern TUI or the desktop app** (Hermes 0.22 and later): those chats run on Hermes's shared gateway, whose `slash.exec` serves only its reviewed built-in commands and refuses plugin commands (`gateway/session_commands.py`, `command_verdict`). Run the same thing from a terminal (`hermes minefield <command>`, identical output and guards), or let the agent use Minefield's MCP tools in chat (`hermes mcp add minefield --command minefield-mcp`).
- `/minefield update` shows an older core than the newest release: Hermes installs plugin dependencies under its own policy, which can hold back very new releases for a few days. Run `hermes plugins update hermes-minefield` (or `hermes pm repair`) again later. Minefield never installs anything itself.

## Compatibility

CI (`hermes-compat`) loads the plugin into, and replays the hook contract against:

- Hermes `v2026.8.31` (0.21.0, the minimum),
- the pinned known-good commit,
- the latest release `v2026.9.24` (0.21.5),
- release `v0.22.1` (Python 3.14),
- release `v0.23.6` (Python 3.14, current release; added 2026-12-08, first CI run pending),
- Hermes `main` (non-blocking).

It also runs the Gate A scenario suite, with real processes, on each of them. `tests/test_hermes_contract.py` reads Hermes's own source and fails if any hook argument the plugin relies on disappears.

## Development

```bash
./scripts/dev_setup.sh          # venv + pinned Minefield + pinned Hermes (editable)
source .venv/bin/activate
ruff check hermes_minefield tests && ruff format --check hermes_minefield tests
pytest -q                       # unit + contract + real-loader tests
pytest -q -m gate_a tests/e2e   # Gate A: real Hermes + CLI processes (~5 min)
./scripts/validate_plugin.sh    # `hermes plugins validate` on a clean copy
```

Override the pinned refs with `MINEFIELD_REF=<sha>` / `HERMES_REF=<sha>`. Coding agents: read [AGENTS.md](AGENTS.md).

Don't open NousResearch PRs, or submit to the Hermes plugin catalog, from this repo without separate owner approval.
