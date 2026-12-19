# Local installer Code Review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline on main at 416739f. Ticket 07 is the working tree delta after the six existing commits through ticket 06. No staged changes. Reviewed the CLI and run lifecycle, local and authenticated helpers, guest transport and socket changes, shared policy verification, README and CLOUD instructions, and the untracked installer, OCI helper, control receiver, tests and ticket 07 artifacts. Excluded pending tickets 08–12. Sibling projects remained read-only.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Fresh checkout installation and blocking | runner.run_cloud selects all four checks. local.run_local requires verified archives before VM creation. InstalledFixture verifies Check output, real HEAD counts and promotion before terminal Initialize. | Dispatch, stage dependencies, boundaries and missing-control guest below | Implemented |
| Isolated inputs and accurate provenance | VirtualMachine.verify pins guest, node and cluster. local_images.derive verifies base blobs and appends the trust or executor layer. The profile uses the effective backend before guard preparation. | Fixture identity, CRI drift and independent rebuild comparison | Implemented |
| Running installation | Target.health plus InstalledFixture.inspect, bindings and credentials compare rendered policies, workloads, encrypted Longhorn volumes, trace projection and immutable bootstrap state. The guest client uses the CA, SNI and Host through Traefik. | Installed health and credential mutations, migration 16, invalid and valid auth, observed console connection in both positive reports | Implemented |
| Isolation and regressions | Guarded sender stays in the engine namespace. Separate controls preserve installed policies. Fixture.followup uses ingress. InstalledFixture.replace constrains deletion by UID after verifying the VM and controller lineage. | Four complete capture windows per installation, membership, A/B and rejected publication, changed Pod and instance and first restored B. Controller and delete tests cover stale identities. | Implemented |
| Repeatability, cleanup and reporting | Ordered actions stop at the blocker. Secret values stay out of evidence. run_local destroys the owned VM in finally and fails on cleanup errors. Connected workflows retain separate dispatch. | Stage failure and interruption tests, distinct clusters, installations, bindings, issuer fingerprints and six regression apps. All three reports show destruction and corresponding journals are absent. | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The checkout, sibling fixture sources and retained private reports are trusted local inputs. The synthetic route and receiver exist inside the disconnected VM only.

## Verification Results

- PASS — `python3 -m unittest tests.test_local_install -v` — 9 passed, 1 gated skip.
- PASS — `python3 -m unittest tests.test_local tests.test_authenticated tests.test_regressions tests.test_scenarios -v` — 34 passed, 4 gated skips.
- PASS — `python3 -m unittest discover -v` — 98 passed, 10 gated skips.
- PASS — `git diff --check`.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v` — the three completed runs were available for direct inspection and no implementation files changed during review.

I checked the private JSON reports for 239e11d2825c7eba315d455615484859 and 4d0fbdafbe9b123f23793b403dab2b60 against the positive assertions above. Report cdb7c2c02275bf6f051b8278c7d2905e recorded the ordinary control probe failing public HTTPS and all subsequent stages blocked by verify-nodes. All three had verified prerequisites and local-only scope. In a temporary directory I reloaded the candidate through candidate.select, rebuilt the issuer, client, receiver and derived engine from current sources, and matched all three reports' release evidence, tool hashes and engine index, platform, config and added layer identities.

## Residual Risks and Optional Developer Checks

Review did not independently repeat VM timing, sentinel or ephemeral CA generation. GuestLive covers these environment-dependent paths. The local fixture supplies no evidence for public connectivity, hosted auth, email, multi-node operation or release qualification. No optional checks.

## Disposition

clean
