---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 416739ff887e234b620c73a81e3e31763679b37b
ticket: ai/thoughts/tickets/2026-12-18-07-local-installer.md
tags: [kvm, installer, k3s, regressions]
---

# Local installer research

## Research Question

Which checks and workloads currently run in an isolated guest, and what contracts govern first start and regression evidence for an installer-created deployment?

## Summary

The guest rehearsal stops at an expected DNS failure. Authenticated regressions bypass Initialize and use their own Pods and volumes. The connected installer workflow verifies actual installation identities but depends on site operations. No local path combines these behaviors.

## Repository State

At 2026-12-18T18:45:48-08:00 main was six commits ahead of origin/main. Only the pending ticket definitions 07 through 12 were untracked. The selected checkout candidate is 97b317593bfb96d9cce3ac693f3adca8 from Cloud ad6619c. Cloud references below are relative to ../loomspan-cloud, inspected at fc17d8a99f224536555b6143b949c55a05cbfbd7. The committed diff since ad6619c under platform/deploy/k3s is limited to two README files. This was a source investigation without live cluster actions.

## Current Behavior and Data Flow

- `suite/candidate.py:177-204` verifies the retained receipt, bundle and archive identities and records per-platform manifest and config digests. `suite/local.py:112-140` imports the selected architecture into guest containerd and checks the index and CRI config against these identities.
- `suite/virtual.py:38-85`, `suite/boot.sh:5-18` and `suite/local.py:61-82` bind kubectl to a verified container ID and guest kubeconfig. Docker networking is disabled. QEMU restricts networking and exposes SSH only on the container loopback. The temporary installer environment sets PATH, HOME and LOOMSPAN_NETWORK_PROFILE and uses context default (`suite/local.py:252-258`).
- `suite/local.py:141-193` verifies CoreDNS, Service CIDR and Flannel, tests private and NFS-port receivers, writes unused.invalid and the backend digest into the profile, runs guard prepare twice and restarts K3s. Prepare verifies restricted admission and stable namespace and RuntimeClass UIDs. Check parses nine observations. The rehearsal expects the named control DNS failure (`suite/local.py:263-285,349-363,631-658`).
- `suite/local.py:551-628,660-695` tracks stage dependencies, saves evidence and gaps, and tears down in finally. The authenticated path instead runs ordered Fixture actions and stops after failure. Connected qualification consumes installer reports through `suite/installer_checks.py:126-175`, including matching public-control evidence and site conditions.

## Key Components

Cloud paths in this section start under platform/deploy/k3s unless otherwise indicated.

- `check.go:26-73,130-175,215-233` checks available Traefik 3.8+, websecure and CRD provider settings, route read/write timeout schema and Longhorn 1.13+ readiness among other cluster facts. Live checks remain separate. `cli.go:166-185` prints the candidate label after successful verify-nodes. The connected administrator compares the output, then labels with a resourceVersion precondition and reads back the selector (`suite/cloud.py:316-334`).
- `network_preflight.go:26-99,101-181` checks node identities, eligibility, IPv4 inventory, DNS and all Service addresses including external ones. It probes ordinary and guarded Pods on each candidate between inventory checks. `network_preflight.go:183-235` validates admission on dry run, create and observation, checks the termination nonce and deletes by UID. Probe specs provide no fixture CA mounts or environment overrides.
- `platform/cmd/loomspan-cloud/probe.go:16-85` checks the guarded loopback alias, TCP reachability versus denial on both controls, then resolves the absolute hostname via approved DNS. The first IPv4 must be global unicast, nonprivate and outside every exclusion. `platform/internal/engineguard/profile.go:32-43,102-109` excludes documentation, benchmark, private and configured protected ranges and requires a digest probe reference. The client directly dials that address on 443 with hostname verification, system trust and TLS 1.2 minimum. HEAD transport success suffices regardless of HTTP status. No public receiver exists in the isolated rehearsal.
- `initialize.go:241-267,312-337,375-433,487-515` accepts backend and engine image overrides, otherwise uses bundled digests. It requires an independent installation hostname, an initial configuration, management namespace ingress key pair matching the host and PostgreSQL password and optional CA keys. It rechecks cluster observations, policies, admission, labeled node preflight and engine server dry run before durable bootstrap.
- `initialize.go:30-158` validates prior state and inputs, obtains a passphrase on fresh start, persists state and installs egress before exposing shared storage. `suite/cloud.py:44-74` provides private terminal input only at the known prompt with echo disabled. Local rehearsal stdin is disabled. `bootstrap_credentials.go:68-152,230-260` handles immutable storage credentials, variable key and paired console keys with ownership and marker checks. `bootstrap_storage.go:219-253,398-499` checks actual Longhorn binding and establishes the share and trace projection.
- `cli.go:173-185` distinguishes bootstrap completion from successful deployment. `deploy.go:70-97,132-195,223-284` inspects mounted timeout budgets, applies routing and workloads and waits for requested revisions. `manifests/ingress.yaml:8-38` sends invocation and publication traffic through specific routes and excludes readiness and internal retention from the general route.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Ingress and trust | `suite/local.py:195-250` installs ClusterIP Traefik, cert-manager and a guest CA. Its default-namespace route serves suite-controls. The ingress certificate there and its 200 response concern that fixture. Cloud requires a management Secret and its own route. |
| Database and issuer | `suite/local.py:286-346,489-522` supports encrypted PostgreSQL, verifies TLS and grants, and provides Longhorn. `suite/authenticated.py:24-58,149-197` uses verify-full and builds Cloud testissuer and a guest client from local sources. The issuer initializes its own CA and signing state and serves HTTPS JWKS. The hand-built backend mounts that CA via SSL_CERT_FILE. Cloud's `platform/deploy/k3s/manifests/backend.yaml:66-132` projects PostgreSQL credentials separately and lacks this issuer mount. `suite/guestapi/main.go:28-38,79` checks JWKS over trusted TLS and sends application requests directly over internal HTTP. |
| Regression extension | `suite/regressions.py:90-142` validates sibling wrapper and starter pins, compiles Java 21 classes and mounts a ConfigMap with a PATH wrapper using PropertiesLauncher. `suite/local.py:458-460` shortens completion grace for scenarios. Cloud's `execution-engine/src/main/docker/guard-launch.sh:4-8` verifies the full marker then invokes java by PATH. `platform/deploy/k3s/manifests/engine.yaml:17-65` sets the runtime, selector, launcher, termination argument, readiness and trace mount without these fixture additions. |
| Installation evidence | `suite/cloud.py:335-481` compares policies to render-egress, checks bootstrap.json completion, workload images and platform IDs, guard and origin, shared RWX, history RWO, trace-only projection and recorded claim and PV identities. Its site and release assumptions differ from a guest with fixture image overrides. `suite/authenticated.py:238-269` checks goose migrations and separately expects fixture-specific RWO names and selectors. |
| Replacement | `suite/authenticated.py:271-300` guards deletion by VM ownership and Pod identity, deletes suite-launcher and calls start_engine itself. Cloud's execution-engine is Deployment managed. `suite/regressions.py:62-88` checks the confirmed publication after a failed publication, polls restoration status and checks the first invocation. |

## Existing Tests and Fixtures

`tests/test_local.py:71-190` covers target rejection, isolation, resource constraints, negative probe attribution and cleanup. `tests/test_authenticated.py:21-258` covers guest API transport, readiness, identity, authentication and session lifetime. `tests/test_regressions.py:15-253,327-441` covers membership, publication, replacement, controls, fixture compilation, selection and guest execution. Cloud has admission and guard tests in `platform/deploy/k3s/network_preflight_test.go:15-188`. These separate checks do not demonstrate a successful local installer run.

## Dependencies and Operational Constraints

`CLOUD.md:88-101,154-172` distinguishes Linux Docker/KVM capacity and build prerequisites from guest execution. The host obtains pinned manifests for cert-manager and Longhorn (`suite/local.py:205-212,489-504`). Guest isolation does not imply offline host provisioning. Neither fixture users nor simulated HTTPS demonstrate hosted auth, email, real public connectivity or release qualification.

## Historical Context

Commit 1286c77 introduced candidate and installer integration. Commit 99e2abb added the authenticated guest and 416739f added regressions. `ai/thoughts/reviews/2026-12-18-06-local-cloud-regressions-review-1.md:20-23,39-44` records separate clean guest identities and successful recovery on the selected candidate with the fixture deployment. That evidence excludes public connectivity and installer initialization.

## Open Questions

Current evidence does not establish successful admission, storage binding, trusted simulated HTTPS or first-start timing with the packaged installer in this guest. The retained build identities describe the stock archives only. Fixture differences and live installation identities are absent from that receipt.
