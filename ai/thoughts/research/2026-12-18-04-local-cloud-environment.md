---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 469201d35d4c0140608368d6e283d5c34772f018
ticket: ai/thoughts/tickets/2026-12-18-04-local-cloud-environment.md
tags: [cloud, k3s, kvm, postgres, authentication]
---

# Local authenticated Cloud environment research

## Research Question

Which parts of the disposable guest already exercise a selected build, and what does Cloud itself expose as evidence of migrations, authentication, authorization and backend-to-engine communication?

## Summary

The rehearsal imports both real images but starts only the engine as a time-limited probe. PostgreSQL, encrypted volumes and ingress are separate checks. Cloud embeds migrations in backend startup. Its readiness, authenticated engine snapshot and first successful signed API call establish different facts.

## Repository State

At 2026-12-18T14:23:06-08:00 main was three commits ahead of origin. The only pending files were developer tickets 04–06, all untracked. Cloud paths below are relative to ../loomspan-cloud/platform on main at 2d364ec. Its unrelated pending ai/thoughts changes were untouched. The supplied retained candidate 97b317593bfb96d9cce3ac693f3adca8 came from ad6619c. Git shows no intervening changes under platform/{cmd,deploy,internal}. This is source inspection only, with no live targets or candidate execution.

## Current Behavior and Data Flow

1. suite/__main__.py:29–31 accepts a Cloud case and config. suite/runner.py:138–161 routes local and qualify separately from build and connected workflows. suite/local.py:42–57 accepts only source selection fields, checks published archive pins, and rejects site fields. suite/candidate.py:177–219 verifies the checkout build report, metadata, receipt, archives and indexes or loads a published release. suite/local.py:109–136 requires offline archives and checks containerd index, guest platform and CRI config, plus checkout receipt digests.
2. suite/virtual.py:17–92 gates x86 Docker, six CPUs, 9 GiB available memory, 36 GiB disk including WSL backing storage and /dev/kvm. The labeled Docker container has four CPUs, 7 GiB, no network, host mounts or published ports. The suite verifies identity and runs commands through the guest bridge. suite/local.py:138–191 builds private controls and the unused.invalid profile, installs the guard and restarts K3s. prepare at :260 checks restricted admission and runtime class. offline_preflight at :341 checks the exact public DNS failure and probe cleanup.
3. suite/local.py:202–247 issues a disposable CA and separate database and ingress certificates. Ingress serves a control. At :283–339 PostgreSQL 16 uses a disposable container filesystem, file passwords, verify-full on postgres.default.svc and a loomspan_backend role with schema creation rights. The grant check rolls back its test objects. At :457–510 Longhorn provisions encrypted RWO and RWX test claims in default, checking mounted data, device encryption and NFS. Those claims are separate from PostgreSQL and the engine.
4. suite/local.py:406–455 runs suite-launcher with the guard revision, restricted privileges, snapshot probe, test console key and emptyDir traces. It expires after 150 seconds. No management backend observes it. The connected installation checks at suite/cloud.py:385–459 inspect production labels, certificates, placement, images and volume bindings.
5. suite/local.py:513–end records blocked skips, failures and unmet dependencies, marks Supabase and public control unmet, then destroys the environment. No scenario receives a verified authenticated environment. suite/report.py:12–38 preserves suite Error text, masks other exceptions and fails on unmet, failed, running or incomplete cleanup. Skips alone do not fail. suite/qualification.py:67–88 records local evidence separately from gate completion.

## Key Components

Cloud source anchors follow.

- go.mod:3–5 and deploy/k3s/testissuer/README.md:3–37,43–81 describe Go 1.26.5, an independent Linux issuer binary, fresh state, HTTPS service FQDN, ES256 JWKS, owner and nonowner tokens with five-minute default lifetime. Only CA PEM is distributed to the backend through SSL_CERT_FILE. Signing and leaf keys remain in the fixture. Token minting writes to stdout for private capture.
- deploy/k3s/cloud.example.yaml:1–20 and internal/cloudconfig/decode.go:154–170 show startup policy, separate database CA and password paths and a required syntactically valid publishable key with sb_publishable_ prefix. The issuer README alone does not enumerate this validation.
- deploy/k3s/manifests/backend.yaml:19–132 describes UID 10001, public origin, writable data and history, config, workspace and mounted credentials. internal/cloudbackend/variables.go:60–68 validates canonical base64 for a 32-byte key. internal/cloudbackend/startup.go:120–169 connects, runs embedded Goose migrations, stops startup on migration error, waits for the variable key and constructs the verifier. History open failure can degrade separately. internal/cloudbackend/migrate.go:20–53 uses a session lock. internal/cloudbackend/server.go:128–142 checks runtime state for /readyz. The issuer README at :82–96 explicitly describes ready Go with an unavailable issuer.
- deploy/k3s/manifests/identity.yaml:1–28 grants the management service account list/watch on engine Pods. internal/cloudbackend/pod_watch.go:26–29,141,207–246 checks namespace, app.kubernetes.io/name label and execution-engine container identity. deploy/k3s/manifests/engine-certificates.yaml:1–35 distinguishes management client, engine server DNS and readiness client identities. internal/cloudbackend/engine_observation.go:22–26,392–453 requires a synchronized singleton watch and credentialed Probe before logging Engine Console connected with Pod UID/IP, JVM instance ID, compatibility version and publication count. Disconnects are logged separately. This event precedes stream establishment.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Create and retry | internal/cloudbackend/applications_rest.go:14–70 authenticates POST /api/cloud/v1/applications before JSON slug parsing. Creation returns 201, retry 200. Both applicationId and namespace equal the application namespace and existing distinguishes the responses. |
| Access | internal/cloudbackend/application_status_rest.go:7–23 and application_status.go:87–100 expose GET /api/cloud/v1/applications/{applicationId}/status. applications_rest.go:80–130 maps missing or invalid credentials to 401, issuer failure to 503 and hidden applications to 404. The issuer README at :85–88 shows a different user can create the same slug independently. |
| Isolation and evidence | suite/environment.py:31–56,173 onward journals and verifies scoped resources for cleanup. CLOUD.md:104–148,366–395 separates rehearsal and qualification. Public image and manifest acquisition occurs on the host at suite/local.py:34–39,202–210,457–470. No public test receiver is available in the guest. |

## Existing Tests and Fixtures

tests/test_local.py:71–187 covers target rejection, controlled published pins, capacity, identity, interruption, cleanup and strict negative preflight. GuestLive at :189 uses opt-in KVM and a retained candidate for coexistence. Cloud internal/cloudbackend/applications_rest_test.go:203,328,365 covers authentication, issuer recovery and permissions. startup_test.go:417 and engine_observation_test.go:29,341 exercise readiness failure and observation changes. These do not demonstrate the full authenticated suite path. No published version is supplied.

## Historical Context

8223d41 introduced disposable environments, 1286c77 added installer integration, and 469201d separated six qualification gates. ai/thoughts/research/03-2026-12-18-outbound-network-qualification.md:58–62 records the isolation and external authorization boundary.

## Open Questions

The existing suite has no authenticated guest lifetime interface or combined storage topology for this fixture. Source inspection does not establish live component timing, resource fit or end-to-end compatibility of the retained candidate.
