---
date: 2026-12-19
repository: loomspan-cloud-test-suite
branch: main
commit: f3ec59aefe6cc63757d6493181b59193bd1ce8a4
ticket: ai/thoughts/tickets/2026-12-18-10-upgrade-and-rollback.md
tags: [cloud, installer, upgrade, rollback, k3s]
---

# Cloud build transitions and rollback research

## Research Question

What local evidence distinguishes two Cloud builds and establishes a compatible, protected image transition and return on the same populated installation?

## Summary

The local maintenance scenario holds one release constant. The separate site rehearsal changes K3s and guard rules along with Cloud. Cloud documents Reconcile for compatible image changes and allows explicit image overrides. Its network rollback guidance concerns matching guard inputs. It provides no general beta downgrade guarantee. One complete retained build and a newer source revision with unchanged persistence and network code were visible locally.

## Repository State

At 2026-12-19T10:47:04-08:00 the suite was clean on main, ten commits ahead of origin/main. Cloud paths below are relative to the read-only sibling `../loomspan-cloud` where indicated. Its main HEAD was `fc17d8a99f224536555b6143b949c55a05cbfbd7` with uncommitted documentation and instructions. Commit comparisons exclude these changes. No live environment was contacted.

## Current Behavior and Data Flow

### Local build evidence

Of four directories under `~/.loomspan-suite/candidates`, only `97b317593bfb96d9cce3ac693f3adca8` contained candidate.json. Its SHA-256 `65ac241b63c552dd5dcf2fe9555a6a656f1aeda794dd2c7eeea4b777c9bb3bfd` matches the passing build report. Metadata records clean Cloud `ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691`, version `1.0.0-beta.10`, amd64 bundle SHA-256 `42905d232f11306a2dfbe513d30bd30d2e93b02a3732e6c210ae775b1431d48f`. This inventory did not revalidate all archives.

Cloud `git diff ad6619c fc17d8a -- platform execution-engine` shows documentation and Go comment changes including line shifts in artifact, console and traceanalysis. Both revisions have the same platform/VERSION, Framework lock, execution engine, cloudbackend schema code, guard and installer implementation. This is source evidence of compatibility only. Neither distinct deployed binaries nor identical guard bytes follow from these facts. The older `5450c18` predates `82ac7d0` which introduced the current network preflight, CNI, rules and policy manifests. It lacks the same protection contract.

- `suite/candidate.py:43-74,133-174` clones Git metadata independently and copies tracked and nonignored inputs including documentation and local modifications. The input hash includes file paths, modes and contents. Build invokes Cloud scripts and creates a loopback registry, Buildx builder, verified OCI archives and both installer bundles. A different input hash alone can reflect documentation.
- `suite/candidate.py:177-218` checks the passing build report, metadata, receipt digest, version, workload index and archive hashes, recording platform manifest/config digests and Framework commit. Published selection has a separate contract. `suite/release.py:31-94` validates archive pins, guard checksum, bundled images and host installer version. Extraction uses architecture subdirectories. The installer version string alone cannot identify a build.
- `suite/local_images.py:37-106` derives guest-only amd64 images with local trust roots and a compiled executor and wrapper. It replaces lab.release with a shallow copy retaining the installer, writes fixed workspace paths including executor and role tar files, and updates ProbeImage in the profile. Base references and override evidence differ. `suite/local.py:113-140` verifies imported platform identities.

### Supported transitions

Cloud `docs/runbook-k3s.md:5,83-87` warns that beta upgrades can require fresh installs. Compatible installs use Reconcile or Recover. Incompatible network changes require stopping affected workloads, preventing replacements and removing eligibility before changing nodes. Policy updates retain the UID. Network rollback restores matching previous files, policy, probe revision and engine image. Existing sandboxes retain startup rules. `platform/internal/engineguard/profile.go:154-158` hashes rendered rules and truncates the selector to 60 characters. `platform/internal/engineguard/rules.go:8-29` uses DNS, ingress and exclusions. A ProbeImage change alone does not change this revision.

Cloud `platform/deploy/k3s/README.md:124-133` documents Reconcile with bundled or explicit images and retry with the same images after a timeout. An applied update can persist on failure. `platform/deploy/k3s/reconcile.go:17-79` reads the completed bootstrap and original inputs, then overrides the requested backend and uses the requested engine, inspects budgets, plans runtime, drains for policy and deploys. There is no version ordering test in this sequence. Independent image flags carry no pair provenance. `network_preflight.go:168-181,194-237` checks handler and inventory, then control and guarded probes, including revision failures. A control failure alone cannot establish rejection of a guard mismatch.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Local entry and lifecycle | `suite/runner.py:134-159` and `suite/local_maintenance.py:16-38` accept one private checkout selection and case. `suite/local.py:555-599,630-663,695-748` loads before guest creation, tracks blocked checks and gaps, saves failures and attempts destruction only for a created guest. |
| Installer | `suite/local_install.py:139-182` checks simulated control HEADs, verifies and promotes the pinned node and initializes with both overrides. `suite/local_maintenance.py:239-247` runs Reconcile with the current pair and checks control evidence. |
| Workload and policy | `suite/cloud.py:380-484` compares node, admission, policy, Deployment and pod image references and CRI index, manifest or config IDs. `suite/local_install.py:193-213,269-310` adds handler fingerprint, live engine marker, privileges, binding UIDs and encryption Secret references. |
| Bootstrap and runtime identity | `suite/local_install.py:215-249` expects immutable bootstrap Image to equal the current backend. The bootstrap retains the initializing image across Reconcile. `suite/local_maintenance.py:120-183` allows specified process replacements only and compares all Secret values, DB volume identities, config, password and raw profile privately. A changed probe image alters that comparison. |
| Populated application | `suite/local_maintenance.py:41-117,291-344` uses one application, Manager grant, random variable, staged revision, confirmed receipt, quotas and paginated history. Each verification checks prior rows exactly, invokes echo with a fresh nonce and the secret-derived expected response, and checks a single new row and distinct session. Sensitive baselines stay in memory. |
| Site maintenance | `suite/cloud.py:498-516`, `suite/rehearsal.py:101-155` and `suite/installer_checks.py:107-123` require different bundles, K3s switch, quarantine, failed mixed probe, changed guard, policy UID continuity and audited sandbox starts on an external target. This is separate from a fixed-K3s image transition. |

## Existing Tests and Fixtures

`tests/test_local_maintenance.py:15-26,115,209,284,349,377` covers selection, blocking, preservation, settings, snapshots, replacement and reboot. Its live test at lines 414-445 uses LOOMSPAN_KVM and LOOMSPAN_CANDIDATE, a sentinel kubeconfig, cleanup and report leakage assertions. Cloud `platform/deploy/k3s/reconcile_test.go:117-178,407-423` exercises image revisions with stable Deployment UIDs, incompatible state and retries. These tests do not demonstrate a populated local A to B to A run.

## Dependencies and Operational Constraints

`CLOUD.md:39-75,90-139,157-205` describes retained checkout artifacts, Docker/KVM, cached dependencies and local overrides. Guest trust, issuer, public responder and fixture executor are local simulations. Local authenticated reports explicitly disable release credit and list public-control, Supabase and email gaps. No existing cluster or external maintenance target was used.

## Historical Context

Suite commits `218717e`, `248f254` and `f3ec59a` introduced the disposable installer, retry and persistence workflows respectively. `ai/thoughts/research/02-2026-12-18-cloud-installer-integration.md:53,69` records network maintenance assumptions and the absence of live compatibility evidence at that stage.

## Open Questions

No second complete candidate was available to compare actual amd64 workloads, installer and guard hashes. Whether a second build provides distinct runtime artifacts under the reused label, and whether the same guest serves the original application after both transitions, remain unobserved.
