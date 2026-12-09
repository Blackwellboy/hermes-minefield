# Handoff for Aaron's agent

Written 9 Dec 2026, 10:47pm AEDT, when Aaron's Claude usage ran out. The master handoff (private) is Blackwellboy/qwen4-dense-weight-quant, branch `findings`, HANDOFF.md.

## What this repo is
A standalone Hermes Agent plugin that brings Model Serving Minefield (check, doctor, flight recorder, contribution drafts) into Hermes without touching Hermes core.

## Current state
- main `615ff88` is published. 0.2.1 release candidate is in PR #24.
- PR #23 (bug fixes) was closed unmerged on 8 Dec; all of its commits are inside #24. Ask Aaron if closing #23 was intended.

## Open PRs
- **#24** `hermes/catalog-readiness`: no self-updater, local-only issue drafts, `requires_hermes >=0.21,<0.24`, v0.2.1 RC. `hermes plugins validate --install-deps` passes on Hermes v0.23.6. **Its base is the closed #23 branch: retarget it to main before merging.**

## What's running
Nothing.

## Next steps (after model-serving-minefield #243/#244 merge and 0.2.3 is on PyPI)
1. Retarget #24 to main and merge.
2. **Tag v0.2.1** and fill `<release-sha>` in the catalog entry.
3. **Open the plugin-catalog PR** (`plugin-catalog/hermes-minefield.yaml`) on NousResearch/hermes-agent from Aaron's own account.

## Rules
- Nothing new goes public (merges to main, releases, PyPI, posts) without Aaron's explicit yes.
- No secrets, private hostnames, IPs or home paths in this repo. Run the secret scan / sanitizer before any push.
- Quote measured numbers only, and say how they were measured.
