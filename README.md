# Loomspan Cloud test suite

This repository will host repeatable integration tests for Loomspan Cloud. The first scenarios support V1 installer and outbound network qualification. Future scenarios can reuse the same environments for REST, MCP, browser, authentication, authorization, publication, execution, storage and recovery tests.

**Status** — Planning only. The tickets below describe the intended workflow. The archived milestone files have not been adapted or run from this checkout.

## Initial tickets

1. [Disposable K3s environments and scenario runner](ai/thoughts/tickets/01-2026-12-18-disposable-k3s-environments.md) provides the shared lifecycle, isolation and reporting.
2. [Cloud installer integration](ai/thoughts/tickets/02-2026-12-18-cloud-installer-integration.md) tests the distributed artifacts and produces a working installation for subsequent tests.
3. [Outbound network qualification](ai/thoughts/tickets/03-2026-12-18-outbound-network-qualification.md) exercises the protected installation and records evidence for Cloud's six release gates.

## How a run should work

Keep environment management, installation, scenarios and reporting as separate modules in this repository. Provision, inspect, install, test, reset and destroy should be available independently. The runner should also compose them into a fresh end-to-end run.

| Run | Environment lifecycle |
| --- | --- |
| Feature development | Select a named, healthy test installation. Run one scenario or group repeatedly with isolated data. Leave the installation available. |
| Fresh verification | Provision K3s, install the selected release, verify health, then share that installation across compatible scenarios. Collect evidence before cleanup. |
| Disruptive testing | Allocate a dedicated disposable environment for failures, upgrades, controller outages or recovery. Preserve results even when setup or cleanup fails. |

A fresh install is itself a test. Its result can serve as setup for other scenarios. When attaching to an existing installation, report the skipped installation steps explicitly. A full run may use several environments if scenarios require different starting states.

Use **one K3s node by default**. Request additional nodes for cross-node traffic, storage, scheduling or replacement. Node count describes infrastructure. Cloud V1 still runs one backend and one execution engine.

Use the packaged installer, node tools and container images for the selected Cloud release. Exercise supported interfaces. Record artifact identities and actual observations so a disposable environment can supply qualification evidence for the paths it exercises. Keep secrets and generated run output out of Git.

## Archived execution-engine recovery scenario

The first recovery scenario comes from Cloud's PR 1 single-engine milestone. Its K3s manifests, probe definitions and runner are preserved in [deploy/k3s](deploy/k3s/).

Publish a pack with a deterministic skill to a disposable engine. Verify that a failed replacement publication leaves the working skill available. Then publish an update, replace the engine pod, and verify that Cloud restores the acknowledged publication on the new JVM. Invoke the skill through Cloud and check its exact result end to end. Framework determines the generation when it accepts the invocation.

When suite work begins, use the finished V1 interfaces and build artifacts to exercise that scenario. The [original runner and checkpoints](deploy/k3s/milestone/README.md) assume the old Cloud repository layout, including the Java build output, Go milestone probe, and database migrations. Interpret paths and commands in the archived deployment guides relative to that original checkout. The production roadmap and V1 contracts define the behavior to test. Treat the milestone's Go internals and probe assertions as historical implementation details.

The original implementation and test fixtures can be recovered from [the Cloud milestone commit](https://github.com/loomspan/loomspan-cloud/commit/75358f8).

## Planned live email-code sign-in scenario

After Cloud V1, automate the Phase 1 owner walkthrough against the designated test installation and Supabase test project. Request a code for a dedicated test account, retrieve the delivered code through an authorized test inbox, and exchange it for a real session. Use that session through public REST to create the application, repeat creation, stage and validate the sample pack, publish it, and invoke the skill. Verify the result and Framework session ID. Use the Cloud Phase 1 deployment and walkthrough handoffs for setup. Keep inbox credentials, codes and tokens out of repository files, logs and test evidence.
