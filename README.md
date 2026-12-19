# Loomspan Cloud test suite

This repository will host repeatable integration tests for Loomspan Cloud. The first scenarios support V1 installer and outbound network qualification. Future scenarios can reuse the same environments for REST, MCP, browser, authentication, authorization, publication, execution, storage and recovery tests.

**Status** — The local K3s fixture runner, checkout build, [isolated Cloud rehearsal](CLOUD.md#local-prerequisites) and [outbound qualification suite](CLOUD.md#outbound-qualification) are available. Full installation, recovery and external qualification need a designated test site and its operator integration. All six Cloud release gates remain open.

## Initial tickets

1. [Disposable K3s environments and scenario runner](ai/thoughts/tickets/01-2026-12-18-disposable-k3s-environments.md) provides the shared lifecycle, isolation and reporting.
2. [Cloud installer integration](ai/thoughts/tickets/02-2026-12-18-cloud-installer-integration.md) tests the distributed artifacts and produces a working installation for subsequent tests.
3. [Outbound network qualification](ai/thoughts/tickets/03-2026-12-18-outbound-network-qualification.md) exercises the protected installation and records evidence for Cloud's six release gates.

## Local K3s fixture guide

For a named KVM guest with a prepared or installed Cloud checkout, follow
[Reusable Cloud guests](CLOUD.md#reusable-cloud-guests). Use `suite guest`
for its entire lifecycle, including inspection and destruction. The Docker
fixture commands below share the name registry and lock.

Use Ubuntu under WSL2 with Python 3.8+, Docker CLI and a trusted Linux Docker
daemon on `unix:///var/run/docker.sock`. From the checkout in Ubuntu, prepare
the local images once. These fixture commands never pull them. The separate
Cloud build and guest commands can fetch public dependencies.

```sh
docker --host=unix:///var/run/docker.sock pull rancher/k3s:v1.37.3-k3s1
docker --host=unix:///var/run/docker.sock pull rancher/mirrored-pause:3.6
python3 -m suite run --group basic
```

Budget roughly two CPUs, 4 GiB RAM and 5 GiB free disk for a small lab,
plus about 1 GiB RAM per extra worker. Docker needs a free IPv4 bridge subnet.
These are estimates. Each node uses a **privileged container** with root-level
access to the Docker VM. Use a dedicated test daemon. An internal bridge, no
host binds and no published ports limit accidental interference but do not
provide a security boundary. Only use trusted images and targets. Docker
administrators can see the ephemeral node token and cluster credentials.
The suite uses kubectl inside the server with its explicit K3s config. It
doesn't use host kubectl, modify native WSL2 K3s or switch host contexts.

### Keep a named lab

```sh
python3 -m suite provision lab            # one server
python3 -m suite install lab              # create the versioned fixture ConfigMap
python3 -m suite run --name lab --group basic
python3 -m suite reset lab
python3 -m suite run --name lab --scenario data
python3 -m suite inspect lab
python3 -m suite destroy lab

python3 -m suite provision pair --nodes 2
python3 -m suite run --name pair --scenario cross
python3 -m suite inspect pair
python3 -m suite destroy pair
```

Use unique lowercase names starting with a letter, up to 48 letters, digits
or hyphens. A positive node count adds workers after the first server. Inspect
reports Ready node identities, versions and the last verified pod placements
even after the pods have been removed. Named runs install on clean owned
labs and skip fresh installation on verified reuse. Reset verifies identity
and removes only journaled scenario objects from the default namespace.
Successful checks already reset automatically. Each check creates a new
random challenge and requires the exact value back.

### Attach an existing test fixture

Obtain trusted server (full container ID), cluster (kube-system UID) and
marker (loomspan-fixture ConfigMap UID) values independently from the test
owner, for example via `inspect` on the owner's lab. Only compatible local
Docker K3s test installations with one control plane, the same in-container
config path, fixture version and cached pause image are supported.

```sh
python3 -m suite attach shared --server "$SERVER" --cluster "$CLUSTER" --marker "$MARKER"
python3 -m suite run --name shared --group basic
```

An alias records an external reference. The suite never provisions, reinstalls
or destroys through it. The checks create and remove scoped ConfigMaps and
pods. Coordinate exclusive use with the owner. A per-user lock serializes
suite commands on this machine only. Never target production.

### Disposable runs and evidence

```sh
python3 -m suite run --scenario fresh
python3 -m suite run --group placement --retain-on-failure
python3 -m suite run --all
```

| Group | Scenarios and dependencies |
| --- | --- |
| setup | fresh creates and verifies the installation marker |
| basic | data checks isolated readback, then same checks two Ready pods on one node |
| placement | cross runs basic first and checks two local pods and one on a worker |
| destructive | disrupt deletes the installation marker on a dedicated disposable cluster |

Full runs share one sufficiently large lab for compatible checks. Full and
destructive selections reject named targets. Each run prints its private
JSON path under `~/.loomspan-suite/reports/`. Use a home directory outside
the checkout. Reports contain UTC timestamps, names, identities, versions,
placements, step reasons and cleanup results. Choose non-sensitive names.
Check `pass`, `fail`, `unmet` and `skipped` separately. A verified existing
installation skips fresh assertions. Blocked dependencies skip execution.
Failures, unmet prerequisites and incomplete cleanup return nonzero.

Disposable cleanup runs on success, failure and handled interrupts. To keep
a failed lab, use `--retain-on-failure`, then inspect and destroy the generated
name in the report. A killed process can leave a pending report. Preserve
`~/.loomspan-suite/NAME.json` until recovery succeeds. Retry
`python3 -m suite reset NAME` for interrupted scoped work and
`python3 -m suite destroy NAME` for partial or disposable owned labs.
Dirty, incomplete and retired labs reject ordinary reuse and may fail inspect.
An incomplete cleanup also blocks reuse across local aliases of that cluster.
Retry reset with the name recorded in the failed run's report.
Check the private journal and report for recovery identifiers. On identity
conflict stop and consult the owner. Never delete resources by name alone.

Run `python3 -m unittest discover -v` offline. On a designated test daemon,
`LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` explicitly enables
privileged disposable labs and exercises attachment using a newly created lab.

## Cloud workflow

Select [a checkout candidate or pinned published Cloud version](CLOUD.md).
Run `python3 -m suite cloud build --config /private/build.json` for a local
prepublication build. Reuse the resulting candidate ID across scenarios.
Published version verification uses authenticated bundles directly.

Run `python3 -m suite cloud local --config /private/local.json` to
[provision a disposable KVM guest](CLOUD.md#local-prerequisites) with K3s,
Longhorn, PostgreSQL, TLS and the selected guard. This path needs no
developer cluster or site operator. Expect a nonzero result identifying
the missing external authentication and public connectivity controls.

Run `python3 -m suite cloud authenticated --config /private/local.json`
with the same selection, a trusted sibling Cloud checkout and its Go
toolchain. The [authenticated guest](CLOUD.md#authenticated-guest) checks
owner access, nonowner denial and credential rejection before teardown.
A zero exit applies only to this local fixture.
For private application creation, validation, publication, invocation and
reset, use the [authenticated scenario API](CLOUD.md#authenticated-scenarios)
inside a trusted consumer. The authenticated command alone runs the access proof.

Run `python3 -m suite cloud local-install --config /private/local.json`
to [initialize Cloud from a checkout](CLOUD.md#local-installer) in a fresh
guest and run all four regressions against the installer-created workloads.
This requires JDK 21 and the pinned Cloud engine build output.

Run `python3 -m suite cloud local-retry --config /private/retry.json`
to [reproduce one installer failure or repeat a working installation](CLOUD.md#local-retry).
Add a single `case` to the private checkout selection. Each case gets its
own guest and checks the documented recovery or refusal before teardown.

Run `python3 -m suite cloud local-upgrade --config /private/upgrade.json`
to [rehearse a reviewed Cloud image change and rollback](CLOUD.md#local-upgrade)
on one populated guest with two verified checkout builds.

Run `python3 -m suite cloud local-recovery --config /private/recovery.json`
to [restore a populated backup on a replacement guest](CLOUD.md#local-recovery)
using one verified checkout build.

Run `python3 -m suite cloud regressions --config /private/local.json --all`
for [local regression scenarios](CLOUD.md#local-regressions) covering guarded
network access, membership, deterministic Java extension updates, rejection
and engine replacement. Each run uses a fresh guest. Publication and recovery
also require JDK 21 and the pinned Cloud engine build output.

Run `python3 -m suite cloud qualify --config /private/local.json` with the
same selection and a local Go toolchain to exercise isolated TCP, UDP and
packaged startup checks. The private report lists remaining release blockers
for each gate. Local qualification always leaves external checks open.

Use `python3 -m suite cloud install --config /private/install.json` to retain a
verified test installation, or `python3 -m suite cloud compose --config /private/compose.json`
to verify reuse and unchanged Reconcile before releasing the allocation.
See [Cloud setup, dedicated commands and evidence](CLOUD.md) before use.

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
