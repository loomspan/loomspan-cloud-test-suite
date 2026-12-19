# Reusable development environments Code Review — Cycle 3

## Scope and Repository State

Full 5-Step Pipeline. The ticket changes start at main HEAD 36e1fa5. The twelve local commits ahead of origin/main predate this work. The index was clean. Reviewed both guide edits, CLI, environment, local, scenarios and virtual changes, untracked reusable module and tests, ticket, research and both plans. Prior review records were excluded. Traced candidate verification, installer stage order, guest isolation, authenticated requests, retention, report completion and failure cleanup through their callers.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Provision once, prepare through Check, install through proof and reuse | reusable.advance, restore, prerequisites and exercise use InstalledFixture actions with distinct boundaries and compare live identities | Lifecycle transitions, dependencies and drift tests plus the seven retained reports below | implemented |
| Scoped reset and invalidation | dispatch holds flock. Scenarios persists intent and confirmation, checks exact absence and validates sales. Failed cases cannot be cleared by a later reset | Lifecycle lease, reset, failed case, drift and private evidence tests. Distinct live application IDs and completed resets | implemented |
| Refuse disruptive work and recover safely | CLI and dispatch restrict selection. Guest validates scope, image and container identity. Environment refuses generic access. Scratch and journal disappear on successful teardown | Lifecycle selection, interrupted stages, interrupted private files and destroy tests, plus Docker absence checks | implemented |
| Document costs, credentials, recovery and evidence | README and CLOUD cover lifecycle and costs. Reports project stage dispositions and safe identifiers without release credit | Lifecycle private evidence and stage failure tests, retained report mode and content scan | implemented |
| Keep disposable contracts intact | Local shares OCI verification after import. InstalledFixture still requires a new disposable VM for recovery | local installer, environment and regression suites | implemented |

## Active Project Guardrails

None recorded. The guest still requires the existing administrator guard, node verification, promotion and TLS checks.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `python3 -m unittest tests.test_reusable.Lifecycle.test_create_clean -v` — one test.
- PASS — `python3 -m unittest tests.test_reusable tests.test_environment tests.test_local_install tests.test_scenarios tests.test_regressions -v` — 41 passed, four gated skips.
- PASS — `python3 -m unittest discover -v` — 145 passed, 23 gated skips.
- PASS — `git diff HEAD --check` and whitespace inspection with `git ls-files --others --exclude-standard -- suite tests ai/thoughts/{plans,research} | xargs -n1 git diff --no-index --check /dev/null` — no whitespace diagnostics. No-index reports differences for added files.
- PASS — `stat -c "%a" ~/.loomspan-suite/reports/{de9f4d*,b3ca90*,021763*,e201b7*,4d8ed9*,4b25f1*,8f58bd*}` — seven private 0600 files. `rg -il "private-canary|Bearer |PRIVATE KEY|sessionId|CRYPTO_KEY_VALUE|nonowner@|passphrase|password" ~/.loomspan-suite/reports/{de9f4d*,b3ca90*,021763*,e201b7*,4d8ed9*,4b25f1*,8f58bd*}` returned no matches.
- PASS — inspected the latest lifecycle for reuse-a0d4962a23f71d892105036f. Reports 8f58bd, 4b25f1, 4d8ed9, e201b7, 021763, b3ca90 and de9f4d passed in sequence. The same build, server, boot, cluster and node span create through reset. Derived image digests match from prepare onward. Installation, engine instance and sales match from install onward. Only install executed Initialize. Membership and publication used separate apps and completed cleanup. Reset had nothing pending. Destroy recorded destroyed. The journal and scratch directory were absent. Neither recorded ID appeared in `docker --host=unix:///var/run/docker.sock container ls -aq --no-trunc` or `docker --host=unix:///var/run/docker.sock image ls -aq --no-trunc` respectively.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_reusable.GuestLive -v` — used direct inspection of retained cross-process evidence and current offline tests. No new guest created in this cycle.

## Residual Risks and Optional Developer Checks

The latest live reports predate the last edits to reusable.py and its tests. They establish actual stage reuse and cleanup, without proving a fresh live execution of every final revision. Fault injection and interruption coverage was offline. No optional developer checks.

## Disposition

clean
