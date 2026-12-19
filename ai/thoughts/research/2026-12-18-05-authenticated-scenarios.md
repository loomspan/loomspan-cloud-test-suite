---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 99e2abb10ed1ea4a0c67a775716d088da63038d5
ticket: ai/thoughts/tickets/2026-12-18-05-authenticated-scenarios.md
tags: [cloud, authentication, publication, scenarios, isolation]
---

# Authenticated scenarios research

## Research Question

Which suite entry points, Cloud operations and evidence connect a selected build to a private application, confirmed publication, invocation and reset?

## Summary

Two paths cover different parts of the workflow. A synchronous guest session proves private access. The installer smoke client stages and publishes a preconfigured ZIP over HTTPS. Neither performs application reset. Cloud confirms publication separately from invocation and accepts deletion asynchronously.

## Repository State

At 2026-12-18T15:18:43-08:00 main was clean and four commits ahead of origin/main. Sibling loomspan-cloud HEAD fc17d8a99f224536555b6143b949c55a05cbfbd7 has no platform/internal/cloudbackend diff from retained candidate source ad6619c. The orchestrator identified checkout candidate 97b317593bfb96d9cce3ac693f3adca8. Research inspected local sources only.

## Current Behavior and Data Flow

- `suite/runner.py:134-141` dispatches authenticated without a consumer. `suite/local.py:535-605,638-660` records release and cluster, requires both offline images on amd64 and stops at the first failed guest stage. `suite/authenticated.py:94-116,267-291` creates sales, confirms a retry returns the existing namespace, checks missing/invalid 401, nonowner status 404 and owner status 200. Followup runs between health checks. It discards the callback return, maps exceptions to consumer-failed and invalidates the session in finally.
- `suite/authenticated.py:84-92,136-152` builds issuer and HTTP tools against sibling Cloud and passes JSON via stdin. `suite/guestapi/main.go:24-30,61-94` fixes the guest Service address range, API prefix, JSON content type, ten-second timeout and redirect refusal. It mints per request inside the guest for just the selected role, returning HTTP status and raw body for Python decoding. Cloud `platform/internal/testissuer/issuer.go:75-96` binds expiry and email to signed claims. There is no guest ZIP transport.
- `suite/cloud.py:385-478,537-545` observes installation, release, workload and storage identity and compares the entire configured identity on attach before checking a preexisting application. `suite/smoke.py:13-41` reads one private token file per request, uses TLS and pins writes with bodies. `suite/smoke.py:43-84` checks a private pack digest, namespace, stage validation, receipt equality, serving status, current version and expected result. Attach skips invocation. There is no separate revalidation or second role here.
- `suite/report.py:12-38` generates a random run ID, persists report data, preserves suite Error messages verbatim and fails on unmet, failed or running steps, failed resets and unresolved cleanup. The fixture callback itself contributes only a boolean to followup. API results may contain private diagnostics, email, session and execution data.

## Key Components

Cloud anchors below are relative to `../loomspan-cloud/platform/internal/cloudbackend/`. Routes under `/api/cloud/v1/applications` are registered in `server.go:146-159`.

| Operation | Contract and evidence |
| --- | --- |
| Create | `applications_rest.go:17-57` accepts POST slug and distinguishes 201 from existing 200. `applications.go:221-242` derives u<owner ID>-<slug> from owner email. `../cloudidentity/namespace.go:11-15` limits the namespace to 61 characters. A reused slug can identify existing state. |
| Stage | `staging_rest.go:52-96` consumes POST /{app}/staging as application/zip up to 1,000,000 bytes. `staging.go:153-171,289-304` can reuse an identical current digest, stagedRevisionId and cached validation. |
| Validate | `staging_rest.go:17-50` and `staging.go:305-329` revalidate a stored stagedRevisionId via POST /{app}/validate. Both responses carry revision and validation. HTTP 200 can include unavailable feedback. `validation.go:15-41` and `../applicationclient/publication.go:95-97` distinguish completed, engineReport.valid, issues, cloudIssues and missingVariables. |
| Publish | `publication_rest.go:21-49,65-114` takes selectedRevisionId and optional currentStagedRevisionId. HTTP 200 also covers already_published selection. GET /{app}/requests/{requestId} returns the receipt. `publication_store.go:20-58,226-237` stores revision with request and version, exposes operation, requestId, targetVersion, status and optional confirmedAt. Pending, failed, outcome_unknown and succeeded are distinct. |
| Check and invoke | `application_status.go:105-154` reports serving and latest operation. `pack_history.go:23-42` exposes current publicationVersion on /packs. POST /{app}/invoke accepts skill and input object (`invocation_input.go:82-83`). `invocation_response.go:10-55` returns result string and sessionId with no publication version. Unknown outcome can mean execution occurred. A later status read alone cannot identify the invocation generation. |
| Delete | `application_deletion_rest.go:17-29` returns 202 and applicationId, namespace and state. `applications.go:21,116-117` distinguishes Deleting. `application_deletion_worker.go:98-139,165-229` resolves writers and drains before final row deletion. Status can still expose a deleting application. Invisibility also occurs for nonmembers. |

## Existing Tests and Fixtures

`tests/test_authenticated.py:21-117,195-289` covers dispatch, selection, proof, health failures and lifetime. `tests/test_live_cloud.py` exercises the separate installer fixture documented at `CLOUD.md:57-69`. Cloud `staging_fixture_test.go:77-94` builds a namespace-rooted ZIP with matching SKILL.md and loomspan/execution.yaml. `testdata/staging/README.md:3-17` includes an authored skill but explicitly depends on test-only milestone-host:echo-release. Cloud `execution-engine/pom.xml:22-45` includes Framework starter and no explicit milestone runtime dependency. `suite/local.py:441-470` starts the packaged engine launcher without the milestone fixture profile.

## Dependencies and Operational Constraints

`CLOUD.md:78-118,184-193` describes local Docker, KVM, resource, cache and guest-lifetime requirements. No external target or existing cluster was designated. Real Supabase and inbox delivery are separate connected QA per `README.md:175`. A controlled transport test provides no evidence of that live integration.

## Historical Context

1286c77 introduced installer integration. 99e2abb added the guest workflow documented by `ai/thoughts/research/2026-12-18-04-local-cloud-environment.md:36`. The recovery example at `README.md:167` and Ticket 06 distinguish a failed replacement from a successful update and separately exercise recovery.

## Open Questions

The inspected production engine sources do not establish availability of a deterministic callable matching Cloud's test-only echo pack. The ticket specifies no connected credential renewal mechanism beyond staying with the selected provider. No live timing, deletion completion or application execution was verified in this research step.
