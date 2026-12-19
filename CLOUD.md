# Cloud installer verification

## Select a Cloud baseline

Every run explicitly selects **checkout** or **published**. A Cloud checkout
can be tested before publication. Use a pinned published baseline when a
different component, such as an extension, is under test. Keep component
and upgrade identities separate from the baseline.

### Build a checkout

Use a trusted Linux checkout, Cloud's documented Linux build toolchain,
the local Docker Unix socket, Buildx, local execution support for both
Linux amd64 and arm64 (emulation is sufficient for image checks), and
network access for dependencies and public base images. No Cloud site
operator, cluster, hosted account or published release is needed to build.
Use a private mode 0600 file outside Git, for example /private/build.json.

```json
{
  "source": "checkout",
  "checkout": "/home/operator/src/loomspan-cloud",
  "framework": "/home/operator/src/loomspan-framework"
}
```

Omit framework to let Cloud fetch its locked Framework revision.

```sh
python3 -m suite cloud build --config /private/build.json
```

The suite copies tracked and non-ignored inputs under platform, execution-engine,
docs and .github plus LICENSE and Git attributes and ignores into a private
temporary workspace. Local build-input changes are included. Inspect these
paths and keep secrets out of them. The report records HEAD, a modification
flag, a digest covering paths, modes and bytes, and the last build phase.
Cloud's build-cloud.sh performs the pinned engine build, frontend and Go
tests and Linux backend builds. Cloud's workload-images tool uses a temporary
Buildx builder and loopback registry, validates both platform images and
writes OCI archives. Cloud's verify-image.sh checks the launcher refuses
an unguarded start, then exercises readiness and management mTLS inside
a network-isolated disposable engine fixture. installer-bundles produces
both installer packages.
Nothing is published externally. Retain the successful report and
~/.loomspan-suite/candidates/RUN together. Failed builds cannot be selected.
After a forced interruption, reconcile only the builder ls-builder-RUN and
the matching container ls-registry-RUN labeled loomspan.suite=RUN.

For each installation, attachment or rehearsal, replace the **published**
source, version and bundles fields in the example below with these fields.
Use the successful build's run identifier.

```json
{"source":"checkout","candidate":"32_LOWERCASE_HEX_RUN_ID"}
```

On an authorized local Docker test daemon with the cached K3s fixture
images, run the following additional negative check. It creates and cleans
one privileged internal-only fixture. It exercises the real packaged Prepare
twice and expects Check to report the deliberately absent infrastructure
without changing the prepared objects. It uses only the fixed local Docker
socket and in-container kubectl. The fixture cannot establish live guard
controls, full installation, or application behavior.

```sh
LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_live_cloud -v
```

Provide the verified OCI archives to the designated node cache under the
exact bundled image names and index digests before inspection. Use an
isolated cache or approved registry mirror. The temporary loopback registry
is gone after packaging. The site integration receives archives by role.
Never redirect the installation to an unrelated tag. A separately selected
upgrade may use either baseline mode.

### Use a published version

Use source published, version and bundles as shown below, with authenticated
archive pins. This path never builds the selected Cloud release. Do not combine the
two sets of inputs. Both modes verify the same package and installation
contracts, and attachment compares the original selected identity.

## Local prerequisites

Use an x86-64 Linux Docker daemon on the default Unix socket with KVM
available to Docker. WSL2 requires nested virtualization. The launcher
checks for six logical processors, 9 GiB available RAM and 36 GiB free
disk space, including the Windows C drive on WSL. Allow extra free space
for a cold image cache. It builds from digest-pinned Debian 13 and K3s,
using Debian's signed package indexes. Docker and the launcher must be
able to fetch public dependencies from Debian, Docker Hub, Quay and GitHub.
Review the image and manifest pins in suite/Dockerfile.guest and suite/local.py.
No guest image, kubeconfig, host installer, target or operator is supplied
by the user.

Use the mode 0600 selection file above. For a published version, add
an `archives` object keyed by `backend` and `engine` for offline import.
Each value needs an absolute private OCI tar `path` and trusted `sha256`.
The index must have the digest in the pinned bundle. Without those files
the guest can still check infrastructure but cannot run the candidate probe.

```sh
python3 -m suite cloud local --config /private/local.json
```

The launcher allocates one disposable container with only /dev/kvm
passed through. It caps CPU at four cores and memory at 7 GiB. QEMU boots
an isolated kernel with 6 GiB of RAM and a single 24 GiB sparse virtual
disk inside the container. No host disks, bind mounts, host ports or
external network are attached. Guest SSH uses a fresh key on the
container's private loopback. DNS, systemd, iSCSI, NFS, encryption,
containerd and Kubernetes configuration remain inside the guest.
The suite imports cached images over this private connection.

The report separates the guard preparation and restart, image validation,
CoreDNS, Flannel, private TCP controls, Traefik, cert-manager, CA-verified
HTTPS, PostgreSQL, Longhorn and encrypted RWO and RWX mount tests. It also
records packaged Prepare and retry, read-only Check, guarded and ordinary
TCP comparisons, and a negative verify-nodes rehearsal. The test hostname
cloud.loomspan.localhost requires no developer DNS change. Both database
roles and the TLS, volume and SSH credentials are disposable. A TCP
receiver on 2049 tests the protected path. The actual RWX claim tests NFS.

An independent image probe runs the packaged engine launcher with the
verified guard revision, temporary traces, fresh server and SPIFFE client
certificates and a randomly generated Console key. It exercises snapshot
mTLS readiness without publishing an engine service, installing applications
or granting the node eligibility.

The private JSON report is written under ~/.loomspan-suite/reports before
teardown. Expect a **nonzero exit** even when all isolated checks pass.
`unused.invalid` deliberately fails DNS on the installer control probe.
The runner leaves eligibility unset and skips successful node promotion,
Initialize and publish/invoke. A guarded BusyBox pod tests runtime
isolation. It cannot qualify the Cloud engine or a production candidate.
If interrupted, inspect the named environment journal and use
`python3 -m suite destroy cloud-RUN` for that allocation. Public image
layers and Docker build caches remain reusable. Do not prune unrelated resources.

On a host with explicit permission for a second, privileged disposable
Docker fixture, run the coexistence rehearsal. It places a separate K3s
fixture beside the guest and compares cluster identity, fixture marker,
DNS files, kubeconfig, published ports and state before and after the run.
It never contacts a real development installation.

```sh
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_local.GuestLive -v
```

## Reusable Cloud guests

Use the same [local installer prerequisites](#local-installer), including
KVM, trusted sibling sources, Go, JDK 21 and the pinned engine build inputs.
Keep the verified amd64 checkout candidate, its build report and archives.
Use an absolute mode 0600 JSON file containing only
`{"source":"checkout","candidate":"RUN"}` with the build report ID in place
of RUN. Choose an unused name beginning with a lowercase letter, up to 48
lowercase letters, digits or hyphens. The suite takes its nonblocking
per-user lock for each command. Use a dedicated local Docker daemon.

```sh
cfg=/private/local.json
python3 -m suite guest create dev --config "$cfg"
python3 -m suite guest inspect dev
python3 -m suite guest prepare dev --config "$cfg"
python3 -m suite guest install dev --config "$cfg"
python3 -m suite guest run dev --scenario membership --config "$cfg"
python3 -m suite guest run dev --scenario publication --config "$cfg"
python3 -m suite guest run dev --group applications --config "$cfg"
python3 -m suite guest reset dev --config "$cfg"
python3 -m suite guest destroy dev
```

Stop after create for clean K3s. Prepare requires clean K3s and stops after
infrastructure, guard, derived images, private installer inputs and Check.
Install starts only from prepared state. It rechecks prerequisites, verifies
nodes, promotes, initializes Cloud and proves authentication with a new sales
application. Run and reset require the same installation, live engine,
issuer and control app. Each scenario uses a new application and removes it
automatically. Use the disposable `cloud local-install` command for the
complete fresh proof including network and disruptive recovery. Retry,
maintenance, upgrade and recovery workflows require their own fresh guests.

Inspect reads journal status, last action and recovery guidance even for a
stopped guest. Each use verifies live identities. A wrong checkpoint or
candidate is refused without rebuilding. Reports under
`~/.loomspan-suite/reports` identify the build, guest and stages executed,
reused or skipped. They grant no release credit. Reset checks health and
reports no work on a clean installation. After interruption, use reset only
when inspect indicates a confirmed pending scenario. Reset waits for deletion
or confirms absence and rechecks sales. An uncertain create, drift or other
quarantine requires destruction and a fresh sequence. Retry destroy after
incomplete cleanup. If ownership checks fail, investigate the conflict
without editing the journal or removing resources by name.

Retention keeps a running VM with four CPUs, a 7 GiB container limit and
a 24 GiB sparse guest disk until explicit destruction. Never restart the
container. Startup formats its virtual disk. Protect the private mode 0600
`~/.loomspan-suite/NAME.json` journal like a credential. It includes the
storage passphrase and local profile. A private `.guest-NAME-SCOPE` directory
beside it holds temporary files, including any left after interruption.
Docker administrators can access
guest secrets. Destroy checks ownership and removes the container, its
private untagged image, temporary directory and journal. Reports, candidates and shared caches
remain. No automatic expiry runs.

For the isolated subprocess test, use
`LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_reusable.GuestLive -v`.

## Local installer

Use the [local prerequisites](#local-prerequisites), the Go toolchain and
trusted sibling checkout described under [authenticated guest](#authenticated-guest),
and the JDK 21 and pinned engine inputs for [local regressions](#local-regressions).
Select a verified Linux amd64 checkout with a private mode 0600 file containing
only `{"source":"checkout","candidate":"RUN"}`. Replace RUN with the build report ID.

```sh
python3 -m suite cloud local-install --config /private/local.json
```

This creates a fresh disconnected VM, encrypted PostgreSQL, a local HTTPS
issuer, cert-manager, Traefik and single-replica Longhorn. The packaged guard
and installer run against the guest. Check must verify all nine prerequisite
observations. The ordinary and guarded probes must complete real DNS, TCP
and HTTPS checks before the suite applies and reads back the node label.
Initialize repeats preflight and creates Cloud, its credentials and policies,
encrypted RWX shared and RWO history volumes and a trace-only NFS projection.

Only the guest resolves `control.suite.test` to the simulated address
`11.0.0.7`. A private gateway inside the VM routes that address to a
separate network namespace with a TLS HEAD receiver. No host route,
port or DNS entry is required. The client uses the guest CA and the
`cloud.loomspan.localhost` name through Traefik. The public control and
the issuer use separate names from Cloud.

Compare `release` (stock checkout) with `workloads` (guest overrides).
Each override is a new amd64 OCI index built from verified candidate blobs.
The backend adds the issuer and control CA certificates to system trust.
The engine adds the regression executor JAR and Java wrapper, selects the
wrapper by PATH and sets a five-second completion grace period. The original
launcher, guard, probes and application binaries remain in place. Temporary
inputs and derived images are discarded. The private report records digests,
fixture identities, all four regression outcomes and cleanup. The socket
test runs a guarded Pod in the engine namespace with ordinary controls in
a separate restricted namespace. Recovery deletes only the observed engine
Pod by UID and waits for its controller to replace it and Cloud to restore B.

Zero exit requires a complete run and destroyed guest. On failure, inspect
the first failed or unmet stage and dependent skipped steps. For incomplete
cleanup, follow the named journal procedure above. Always rerun on a new VM.
This command grants no public connectivity, hosted authentication, email,
multi-node or release qualification credit. To test two successful runs and
a third with the synthetic receiver stopped, run
`LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_local_install.GuestLive -v`.

## Local maintenance

Use the [local installer prerequisites and guest overrides](#local-installer).
Create a private mode 0600 file outside Git with exactly these fields, replacing
RUN with your retained build report ID.

```json
{"source":"checkout","candidate":"RUN","case":"all"}
```

```sh
python3 -m suite cloud local-maintenance --config /private/maintenance.json
```

Each run installs a fresh guest, checks network isolation and creates one test
application alongside the installer proof application. After verifying denial,
the suite grants Manager access, saves a random variable and publishes an echo
skill that uses its value. It records a successful invocation before maintenance.
Choose one case or run `all` in the following order.

| Case | Required change |
| --- | --- |
| `reconcile` | Run packaged Reconcile twice. Both must leave healthy processes untouched. |
| `settings` | Atomically change only this application's manual upload quota in the mounted config directory. Check reload and another Reconcile without restarting either workload. |
| `backend` | Replace the backend Pod by UID and reconnect to the same engine. |
| `engine` | Replace the guarded engine Pod by UID and observe a new engine instance. |
| `reboot` | Reboot Linux inside the same owned VM. Require a changed boot ID and fresh backend and engine processes on the same cluster and node. |

The issuer uses a private directory on the disposable guest disk. Reboot
restores temporary trust files and the isolated HTTPS receiver. No installation,
database setup, user grant, variable write or publication runs again for recovery.
The combined run also checks that the edited settings survive reboot.

Read `checks` in the private report for process identities, effective limits,
history counts and the first invocation after each transition. The suite checks
the prior history rows, confirmed publication, permissions, variable-dependent
result, guard, credentials and encrypted storage. It keeps credential values,
caller details, invocation arguments, results and session IDs out of the report.
A failed check blocks later checks. The suite attempts application reset and
guest destruction even after failure. Inspect `reset` and `cleanup` before
retrying on a new guest. Incomplete checks or cleanup return nonzero.
The [local installer limitations](#local-installer) apply, including no release
qualification credit. To exercise combined and targeted runs in separate guests,
use `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_local_maintenance.GuestLive -v`.

## Local recovery

Use the [local installer prerequisites](#local-installer) and one retained
checkout build. Provide the passing build report ID in an absolute, private
mode 0600 JSON file outside Git.

```json
{"source":"checkout","candidate":"RUN"}
```

```sh
python3 -m suite cloud local-recovery --config /private/recovery.json
```

The suite provisions two disconnected KVM guests in sequence. Allow time
for two complete image imports. Capacity checks apply separately to each.
The first guest runs Initialize and the [maintenance application](#local-maintenance)
through its first successful invocation. The suite suspends retention,
drains jobs and stops the backend and engine. It dumps PostgreSQL and takes
full Longhorn backups of the encrypted shared and history volumes. Each guest
has a private NFS server on its temporary disk. It exports backups only to
the Longhorn manager and instance manager Pod addresses on its own node.
No host share, cluster credentials or backup path is needed.

The dump and Longhorn archive travel over the private guest channel into
process memory, with limits of 128 MiB for PostgreSQL and 256 MiB for
Longhorn. The suite keeps the volume passphrase
separate and checks the set against the original installation, volume and
snapshot identities and captured bytes. The `reject` stage exercises missing
and substituted components before recovery. Source destruction and work
directory cleanup must succeed before the replacement can start.

The replacement repeats guard verification and promotion with new node and
cluster identities. It restores the database and both volumes, checks the
protected variable key and SQLite files including sidecars through read-only
mounts, then passes both detached handles to the packaged Recover command.
It verifies fresh credentials, health, isolation and retention scheduling.
Compare `populate` and `continuity` for the same application and publication,
Manager access, quotas, variable and exact prior history. The first new
invocation must return the expected result and increase history from one to
two. Recovery never creates or republishes the application.

The private report records the source and replacement environment names,
set ID, blocked stages, work directories, transfer and cleanup outcomes.
Both applications are disposed of with each owned guest. After interruption,
check each journal and use `python3 -m suite destroy NAME` only for a surviving
owned journal from this run. A failed or interrupted work directory cleanup
can leave a private passphrase file. Verify the recorded directory identity
and ownership before removing any leftovers. Never delete by wildcard.
Retry from a fresh run. Local simulated services and guest image overrides
provide no release qualification credit. The opt-in end-to-end test is
`LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_local_recovery.GuestLive -v`.

## Local upgrade

Use the [local installer prerequisites](#local-installer) and
[build each checkout](#build-a-checkout) from a separate clean Git clone
at its reviewed commit. Keep the two passing build reports and their
candidate directories. Neither build needs publication. The initial pair is
`ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691` (A) followed by
`fc17d8a99f224536555b6143b949c55a05cbfbd7` (B). Both use the same beta label.
Use their 32-character lowercase hexadecimal **build run IDs** in a private
mode 0600 file outside Git.

```json
{"source":"checkout","candidate":"A_RUN_ID","upgrade":"B_RUN_ID"}
```

```sh
python3 -m suite cloud local-upgrade --config /private/upgrade.json
```

The suite validates both installer bundles and OCI archives before creating
a guest. At least one workload must have a different amd64 payload, filesystem
layer sequence, config, manifest and index. A shared engine is allowed. To
extend `REVIEWED` in `suite/local_upgrade.py`, first check both directions
against Cloud's K3s runbook and installer README, including schema, bootstrap,
settings, engine, Framework pin, guard and policy compatibility. Record the
ordered commits and exact reviewed guard hashes for amd64 and arm64. For
the initial pair the helpers differ only in build IDs and embedded Git
revision and time. An unreviewed helper fails selection, including a rebuild
with a different toolchain that changes those bytes. A passing pair supplies
no general beta downgrade guarantee.

The installer initializes A, publishes and invokes the
[maintenance application](#local-maintenance), then runs B's Reconcile and
A's Reconcile with each build's explicit workload pair. The K3s version,
node, installed A guard binary and guard rules stay fixed throughout.
Only the probe image changes in
the network profile. This is separate from site maintenance and K3s upgrades.
The private report links `release` (stock artifacts) and `workloads`
(guest images). Both builds use the same temporary trust roots and fixture
executor. The issuer and public HTTPS receiver are simulations. Hosted auth,
email and public connectivity remain untested and release credit stays false.

Inspect `checks` for network isolation, baseline, upgrade and rollback.
Each serving check verifies the original application, receipt, access,
variable-dependent result, quotas and exact prior history plus one new row.
Compare running image IDs, process replacements, stable policy and installation
identities, encrypted storage and credential checks. A failed gate blocks later
transitions. A timeout can leave a partially applied update. Preserve the
report and builds, investigate the first failed stage and check reset and
guest cleanup. For a known compatible partial rollout Cloud documents retry
with the same intended images after correcting the cause. Never force a
downgrade on uncertain state. Rerun this rehearsal on a fresh guest.

For the automated check set `A` and `B` to those same build run IDs.

```sh
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE="$A" LOOMSPAN_UPGRADE="$B" python3 -m unittest tests.test_local_upgrade.GuestLive -v
```

## Local retry

Use the [local installer prerequisites and guest overrides](#local-installer).
In a private mode 0600 file outside Git, replace RUN with the build report ID
and select exactly one case. Never supply a cluster, site or credentials.

```json
{"source":"checkout","candidate":"RUN","case":"interrupted"}
```

```sh
python3 -m suite cloud local-retry --config /private/retry.json
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_local_retry.GuestLive -v
```

The first command runs one case. The second runs all nine sequentially.
Each run creates a dedicated VM and discards its disks. Allow time for a
full installation per case and a rollout timeout for each database fault.

| Case | Required observation and recovery |
| --- | --- |
| `missing-issuer` | Initialize names the missing ClusterIssuer. Select the ready issuer and initialize. |
| `network` | Withdrawing the eligibility label blocks Initialize. Verify the guard again before promoting the same node and initializing. |
| `storage` | Kubernetes rejects the 1 GiB history claim under a 512 MiB quota. Remove that quota and resume Initialize. This tests admission capacity without filling a disk. |
| `database-offline` | PostgreSQL has no endpoints and the backend reports connection failure. Restore its replica, check the backend login over TLS and run Reconcile. |
| `invalid-credentials` | A healthy database rejects the disposable wrong password with SQLSTATE 28P01. Restore the original Secret value, refresh the affected backend Pod and run Reconcile. |
| `interrupted` | Kill Initialize after the passphrase checkpoint. Resume with identical files and arguments without a second prompt. |
| `partial` | Kill Initialize after the next Secret creation but before recording it. Resume as above and require adoption of the same UID. |
| `conflict` | Require refusal with the unowned Secret unchanged. Stop and investigate ownership before restoring recorded state. The suite never takes over the object or starts Cloud in this guest. |
| `repeat` | Publish and invoke a confirmed version. Repeat compatible Initialize and verify the same receipt, serving version, keys, storage and authenticated echo. |

For interruption, a private kubectl wrapper forwards the real write and holds
its response while the suite kills the installer process group. The suite
reads back the durable prefix before retry. All successful deployments must
pass the installed guard, binding, migration and authenticated invocation checks.

Inspect `expectedFault` in the private report. The `installer` field records
the matched diagnostic or `none-interrupted`. The suite supplies the stage,
independent observation and `suiteAdvice`. A Forbidden error alone cannot
identify the quota, and rollout timeout alone cannot diagnose PostgreSQL.
The report separates restoration, correction, retry and blocked checks.
`origin` identifies unexpected Cloud contract evidence or a suite/environment
failure. For repeat, inspect `repeatInitialization` and `repeat` in the
authenticated followup. Only a complete case with destroyed guest returns
zero. Rerun on a fresh guest. If teardown fails use only the journal recovery
procedure in [local prerequisites](#local-prerequisites). These cases earn
no connected or release credit.

## Authenticated guest

Use the [local prerequisites](#local-prerequisites) and the same private
selection file. For checkout, supply only source and candidate. Published
selection requires version, pinned bundles and **both** pinned OCI archives.
No site fields are accepted. For either selection, keep a trusted Cloud
checkout at `../loomspan-cloud` beside this suite and install the Go
toolchain pinned by its platform/go.mod (currently Go 1.26.5). Allow
public Go module and toolchain downloads for the build or prepopulate the
cache. The suite builds Cloud's deploy/k3s/testissuer and a guest HTTP
client in a private temporary directory independently of the selected
backend and engine images.

```sh
python3 -m suite cloud authenticated --config /private/local.json
```

The guest uses three fresh encrypted Longhorn RWO claims for PostgreSQL,
backend data including SQLite history, and guarded engine traces. Backend
and engine trace storage are separate for these API checks. The backend
initializes history and runs its embedded PostgreSQL migrations. The suite
checks schema, dm-crypt, restricted engine readiness, and a credentialed
Engine Console Probe for the current Pod and JVM. The fixture serves HTTPS
JWKS on a guest-only Service. Only its public CA reaches the backend,
separate from PostgreSQL verify-full trust. The guest client mints
five-minute bearer tokens inside the issuer Pod on demand and calls the
private backend Service over the isolated guest network.

A **zero exit** requires a complete `local-authenticated` report and destroyed
guest. Look for the selected release, issuer signing key fingerprint,
401 for missing and invalid credentials, owner create 201, retry 200 with
stable identity, nonowner 404 and follow-up owner status 200. A trusted
in-process scenario holding the suite lock can call
`run_local(report, config, authenticated=True, consumer=callback)` from
suite.local. The callback receives a synchronous session with
`status()` and `request(user, method, path, body=None)` for Cloud v1. Raise
on failure. Keep responses private. Access expires when the callback returns.

On failure inspect the first failing step and its blocked dependents in
the printed report. Check toolchain, archive pins, storage, migrations,
issuer trust and engine identity at the indicated stage. After interrupted
cleanup retry `python3 -m suite destroy cloud-RUN` using only that report's
environment name. Each run starts fresh. No hosted sign-in, node eligibility,
installer, publication or network release evidence is awarded. The separate
local rehearsal and qualification commands still return nonzero.

To verify two independent runs with fresh signing keys and cluster identities
on an authorized local Docker/KVM host, use the retained checkout candidate.

```sh
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_authenticated.GuestLive -v
```

## Local regressions

Use the [authenticated guest](#authenticated-guest) prerequisites and private
selection. Choose one selector per run.

```sh
python3 -m suite cloud regressions --config /private/local.json --scenario publication
python3 -m suite cloud regressions --config /private/local.json --group isolation
python3 -m suite cloud regressions --config /private/local.json --all
```

Full order is `network`, `membership`, `publication`, `recovery`.
`applications` groups membership and publication. `isolation` groups network
and recovery. A single scenario still provisions the authenticated guest.
Each app starts fresh and must disappear after reset while the owner's
control remains readable. Membership checks nonowner status before, during
and after a Manager grant.

Publication and recovery require JDK 21 and a trusted matching pinned build
in `../loomspan-cloud/execution-engine/target` with the Boot JAR and
`pinned-framework.json`. The suite verifies the wrapper and starter hashes
and compiles its own echo executor. The original guard entrypoint checks
the marker before a read-only Java wrapper starts PropertiesLauncher with
the fixture JAR. See the engine evidence for separate fixture and wrapper
digests. Scenario runs use a five-second completion grace. No model is used.
Each check confirms A and B, rejects an unknown executor and verifies B again.
Recovery deletes only the guest launcher Pod, checks new Pod and JVM
identities and expects B on the first invocation after automatic restoration.

Read `selection`, `checks`, application steps, publication digests and
`cleanup` in the private report. A pass requires all selected checks and
teardown. The network case pairs TCP and UDP probes on 8080 and 2049 with
ordinary controls in the guest. A private delivery incident stops further
checks. This isolated Pod probe does not cover extension egress. Public
connectivity, hosted Supabase and email remain connected gaps. No release
credit is granted. To exercise two full runs with a retained checkout build,
use the following command on an authorized disposable guest host.

```sh
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_regressions.GuestLive -v
```

## Authenticated scenarios

Use a synchronous consumer under the suite lock. Supply a function that
returns a namespace-rooted Cloud ZIP for the generated application ID
(up to 1,000,000 bytes). Choose an expected string unique to that pack.

```python
from suite.environment import locked
from suite.local import run_local
from suite.report import Report

def consume(session):
    result = session.scenarios.workflow("example", make_pack, "answer", {}, "example-result")
    # result.application, revision, request, version, session and result are in memory.

with locked():
    report = Report()
    code = run_local(report, config, authenticated=True, consumer=consume, scenario_grace=True)
```

Each call creates a fresh private app and checks owner access and nonowner
denial. It validates the staged revision twice, confirms a specific publish
request and checks serving status and current version around one invocation.
The invocation response has no version field. Keep exclusive access throughout.
The guest mints short-lived credentials per request for the chosen role.
Failed writes and uncertain invocations are never replayed.

The optional `scenario_grace=True` sets the authenticated guest engine's
`loomspan.observability.completion-grace-ttl` to five seconds and records
that choice. The normal Framework default is 15 minutes. Deletion can wait
for this grace period because the engine still has deferred trace work.
Reset polls for up to 18 minutes, with bounded individual requests. The
setting leaves connected installations and other guest modes unchanged.

For an explicitly designated connected test site, use the same workflow
inside `with suite.scenarios.connected(report, target, identity, owner=owner_file,
nonowner=other_file, control=private_app, ca=ca_file) as run:`. Call
`run.workflow(...)` with a compatible pack for that installation. Supply an
already claimed writable `suite.cloud.Target` for this report ID with the
selected release and guard revision, its expected full health identity and
an existing private control application belonging to that owner. Keep the
lease until cleanup is confirmed. Shared attach is read-only. Use distinct
test users and absolute owner-only bearer token files, one token per file.
Use the system trust store by omitting the optional CA. No token refresh or
provider switch occurs. Supply fresh files on a new run after expiry.
The caller owns the site lifecycle and calls `report.finish()` in finally.
Missing prerequisites are unmet. Application failures fail the report even
when caught.

Reset deletes only a confirmed new ID and waits for absence with positive
owner control. Reports include the generated slug, owned application ID,
operation statuses and hashed publication identifiers. Keep session and result
data private. After ambiguous create or failed reset, stop using that context.
Have the designated site operator reconcile the reported ID or slug against
ownership records before reuse. Never bulk-delete by prefix.

Run the guest integration on the same isolated KVM host as above.
Only the Responses dependency is synthetic. Its address is assigned inside
the disconnected guest and must never be used in connected packs.

```sh
LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=RUN python3 -m unittest tests.test_scenarios.GuestLive -v
```

## External prerequisites

For full installation, use the authorized site path below. Keep real
credentials out of the offline guest. Its PostgreSQL grant check exercises
only the database contract. A dedicated Supabase project also needs
the following configuration from the selected Cloud runbook.

- Set the Cloud Site URL and allowed redirects. Enable signup, confirmed
  email and email codes. Provide a dedicated account and authorized inbox.
- Enable OAuth dynamic registration and the /oauth/consent route. Apply
  platform/deploy/k3s/supabase-cloud-auth.sql with the exact HTTPS /mcp
  audience. Enable the Postgres custom access token hook
  loomspan_auth.custom_access_token_hook and expose only the required
  public consent RPC via the Data API. Verify browser roles lack default
  table and sequence grants.
- Configure startup.issuer, the sb_publishable_ key and the dedicated
  loomspan_backend login. Use the direct database or IPv4 session pooler
  and verify-full TLS. Mount the password and optional database CA from
  the designated Secret. For a custom database CA, set `postgresCAKey`
  on the target to the Secret key holding the PEM and set the matching CA
  file path in the initial YAML. Keep passwords and private keys out of config files.
- Supply independent authorized control receivers. Explicitly opt in by
  setting `publicControl` to the **same** authorized lowercase DNS hostname
  as `PublicHost` in the network profile on each integration allocation.
  Omit it to block site access before inspection. The local command
  rejects this option and always keeps external test traffic off.
  Do not include a scheme, path or port. The name must differ from the
  installation hostname. Both ordinary and guarded probes use the profile
  DNS server for A records, take the first public IPv4 address outside the
  excluded ranges and issue HEAD / on TCP 443 using SNI, TLS 1.2+ and
  certificate validation. The site inventory requires a 2xx or 3xx
  response. This control never requires a callback to the installation.
  Use a designated deterministic pack and test session for publish/invoke.

## Installation prerequisites

Use Linux, Python 3.8+, kubectl and the selected Linux bundles.
Read the matching K3s and Supabase runbooks first. The following commands
verify preallocated infrastructure.
A trusted, site-specific operator program is required and is not bundled here.
It supplies observations and performs the host, secret and infrastructure
operations below. The suite runs the authenticated installer and checks live
Kubernetes and HTTPS responses. Never target production.

## Commands

Use a distinct clean test allocation for every command except attach. Authorize
each allocation, its designated hosted dependencies, independent control
receivers and cleanup before use. Reserve the hostname, database, Auth test
account and storage exclusively for the run.

```sh
python3 -m suite cloud install --config /private/install.json
python3 -m suite cloud attach --config /private/attach.json
python3 -m suite cloud compose --config /private/compose.json
python3 -m suite cloud retry --config /private/retry.json
python3 -m suite cloud worker --config /private/worker.json
python3 -m suite cloud fault-initialize --config /private/fault-initialize.json
python3 -m suite cloud fault-reconcile --config /private/fault-reconcile.json
python3 -m suite cloud maintenance --config /private/maintenance.json
python3 -m suite cloud fault-recover --config /private/fault-recover.json
python3 -m suite cloud recover --config /private/recover.json
```

Install retains a successful installation. Attach checks restricted engine
admission, compares the live egress policy with the installer's read-only
render-egress output and verifies workload health and the serving publication.
The installation identity includes a digest of the four installer-managed
NetworkPolicy specs. Attachment rejects missing or changed policies and
extra policies that grant traffic in either installation namespace.
Storage checks compare the two encrypted Longhorn bindings and the engine's
trace-only NFS projection to the installer's bootstrap record. Identity
includes a digest of those bindings. Never substitute the full shared
claim for the engine's trace subdirectory.
Compose invokes it again,
reconciles and compares identity and publication. All other allocations,
including failed installs, are released after recording evidence. An interrupted
claim, identity loss, cleanup failure or killed runner requires the allocator
owner to reconcile leases by run ID, cluster UID and allocation ID before
retry. Never destroy by name alone. Preserve backup sets independently.

## Private JSON

Replace placeholders. Use absolute paths in trusted directories outside Git.
Own all private files with mode 0600 and the operator executable with mode 0700.
Use a trusted, immutable kubeconfig with an explicit TLS-verified named context
and fully specified endpoints. Keep the network profile and credentials
separate. Use only non-sensitive hostnames, node names, platform versions and
identifiers. The profile must follow the bundled network.example.json exactly,
including named candidate UIDs, authorized private TCP and NFS fixtures,
independent public HTTPS HEAD hostname and the bundled backend digest.
Use no public callback. Provision ingress and issuer, configure Auth and
apply the auth SQL before running. Use a deterministic, release-compatible
ZIP for the exact namespace the dedicated account will receive. Provide a
valid owner bearer token and a saved single-line Longhorn passphrase via
private files. Use smoke.ca for a private ingress CA, omit for system trust.

```json
{
  "purpose": "install",
  "source": "published",
  "version": "1.0.0",
  "bundles": {
    "amd64": {
      "archive": "/private/loomspan-installer-1.0.0-linux-amd64.tar.gz",
      "sha256": "INDEPENDENTLY_AUTHENTICATED_64_HEX"
    }
  },
  "operator": "/private/site",
  "kubeconfig": "/private/kubeconfig",
  "context": "test",
  "cluster": "KUBE_SYSTEM_UID",
  "lease": "ALLOCATOR_64_HEX_ID",
  "nodes": {
    "server": {"uid": "NODE_UID", "version": "v1.37.3+k3s1", "arch": "amd64", "execution": "native"}
  },
  "profile": "/private/network.json",
  "publicControl": "probe.example",
  "issuer": "internal",
  "hostname": "cloud.loomspan.localhost",
  "ingress": "local",
  "initial": "/private/cloud.yaml",
  "passphrase": "/private/passphrase",
  "smoke": {
    "token": "/private/bearer",
    "ca": "/private/ingress-ca.pem",
    "namespace": "u1-echo",
    "pack": "/private/echo.zip",
    "sha256": "PACK_64_HEX",
    "invoke": {"skill": "echo", "input": {"text": "hello"}},
    "expected": "hello"
  }
}
```

Add an arm64 entry as needed. Each archive needs its .sha256 sidecar.
Use native or emulated for execution, local or public for ingress.
Set purpose to the selected command. On dedicated targets the allocator
must annotate kube-system with suite.loomspan.dev/allocation equal to
PURPOSE:LEASE. Reject any shared allocation or second holder independently
at the site. Keep the allocation exclusive through cleanup.

- Attach needs identity copied from the successful report's environment and
  smoke.publication set to the actual current publicationVersion from the
  authenticated application packs endpoint. It requires no lease, pack,
  initial config, passphrase or expected invocation.
- Worker needs worker with name, arch, execution, version and profile.
  The join action creates the private updated profile with both pinned UIDs.
  Plan the union of routes from the beginning so the guard revision is stable.
- Maintenance needs upgrade with a source selection, k3s and profile for a
  compatible release with a distinct node bundle and changed guard rules.
  Preserve the base files.
  Ensure K3s rollback is supported for this disposable lab.
- Both recovery cases need replacement containing another full target
  configuration with the same purpose, different cluster and lease,
  independent inventory, same application and original saved passphrase.
  Both use the base release. Omit release fields from replacement or repeat
  the base selection exactly. Provide a fresh issuer and operator secrets.
  The suite sets trace persistence to ALWAYS before publishing the dedicated
  recovery application. Use non-sensitive smoke inputs. Wait for the successful
  invocation's history and trace to persist before quiescing for backup.

## Site operator interface

The suite runs the executable with a single action argument and JSON on
stdin. Use KUBECONFIG and LOOMSPAN_NETWORK_PROFILE from the environment.
Every request includes run, case, cluster, context, nodes, hostname,
images and lease. Return one JSON object echoing run and cluster plus
the fields below. Resolve site-specific inputs from protected local
configuration keyed by these identities. Reject unknown or ambiguous
targets, missing observations, untrusted binaries and unauthorized changes
with nonzero exit. Do not log private data. Bound actions to 20 minutes.
Never use saved transcripts or success flags in place of live measurements.

| Action | Required behavior and response fields |
| --- | --- |
| inspect | Read-only. Return observations by node name with uid, execution and the fields below. |
| image-platform | Read-only. For a published release whose CRI image ID differs from the index digest, resolve the supplied role and node against the authenticated OCI index. Return index (complete digest reference), arch, manifestDigest and configDigest for the selected Linux platform. |
| claim, preserve, release | Atomically claim one previously unused dedicated lease and return holder equal to run. Preserve hands a successful install to the owner. Release destroys only this run's still-owned allocation and verifies absence. Reject mismatched ownership on all writes. |
| prepare-node | Given node, binary and sha256, copy verified guard and profile to root-only locations. Verify checksum again. Run `./loomspan-guard prepare /etc/loomspan/network.json "$sha256"`. Return stdout and measured sha256. |
| restart, handler | Restart k3s or k3s-agent and await Ready. Handler reads effective handler, revision, sha256, cgroup and hostCgroup (systemd or cgroupfs) for node. Include backup digest during retry. |
| snapshot | Read-only. Return resources, a nonempty map of durable resource identities and spec hashes including deployment, routing, policy and drain state. Exclude volatile fields. |
| inputs | Provision loomspan-ingress-tls and loomspan-postgres (password key) in loomspan-management. Keep credentials outside the response. |
| disconnect-private, restore-private | Interrupt only the named node's dedicated private TCP control receiver and restore it. |
| start-audit, stop-audit | Begin continuous scoped observation before returning numeric cursor. Stop takes cursor. Return from, to, gaps and all ordered effective write events including routing and drain. Include resource, namespace, uid, name and verb. Ignore dry runs. Maintenance also needs starts with each engine uid, runtime and revision from actual sandbox launches. |
| interrupt-node, conflict-node, restore-template | Use the prepare-node inputs. Interrupt after backup and return signal 9, original and backup SHA256. Introduce a conflicting template and retry the same command, returning exit, backup and before/after template SHA256. Restore the preserved template by backup digest. |
| join, replace-engine | Join the designated worker in quarantine and return uid after writing the updated profile. Replace only the specified engine uid with a UID precondition. Await replacement readiness. |
| quiesce, switch-k3s, apply-egress | Stop workloads and prevent replacements for the supplied engine pod UID. Switch K3s to version with guarded files retained and wait for Ready. Apply the supplied rendered manifest server-side in place under the original field manager. |
| quiesce-backup | Stop all writers and wait for their pods to exit before checkpointing and capturing a consistent set. Completed pods and the read-only storage keepalive may remain. Return writers (empty array), set (SHA256), postgres, shared and history objects each with set and digest. Return sqliteFiles and history.files with identical inventories including sidecars. Include the observations described under credentials. |
| restore | Restore the given backup set to the replacement. Return postgres matching the original descriptor and shared and history each with source (original descriptor) and handle (detached restored Longhorn volume). Restore protected key material in place. |
| credentials | Read-only. Return non-secret SHA256 identities for console and tls, plus protected (known decrypted canary), historyRecord and trace (known retained records). Never return keys or hashes of private key material. |

For inspect, report measured flannel "1.0.0", containerd 3 (config format),
runtime "runc", policy "enforcing", authorization "Node", admission
"NodeRestriction", nfs "4.1", encryption "dm-crypt", auth 200, postgres
"migrated", images matching both accessible digest references, issuer
["dns","uri","client","server","ca"] from issuance tests. Report private,
NFS, DNS and public HTTPS matching profile destinations, privateTCP and nfsTCP
"connected", answers (public IPv4 strings from approved DNS), and head
(HTTPS status). Verify routes, translations, aliases, protection of both
namespaces, NFS reachability, cryptsetup, node tool ownership and host
configuration per the release runbook. Reject missing prerequisites.

## Evidence and remaining gaps

The CLI prints a private report path. Inspect steps, gaps, identity and
cleanup separately. A pass for a fault means the installer rejected the
operation with the expected inconclusive control, no durable effects and
successful control restoration. Preserve recovery reports for Gate 6.
The local fixture regression and offline contract tests establish no live
Cloud release behavior. The entire matrix of local/public, native Linux
amd64/arm64, emulation where used, fresh, attach, compose, failure,
maintenance, rollback and replacement runs still requires configured evidence.
Public callback and outbound qualification remain separate.

## Outbound qualification

```sh
python3 -m suite cloud qualify --config /private/local.json
```

Use the mode 0600 checkout candidate or published selection above. The default
is the isolated KVM rehearsal. Install Go locally for this command. It compiles
the standard-library-only fixture in a temporary directory with dependency
downloads disabled. It transfers the binary into three unprivileged guest
pods using emptyDir. No addresses come from input. The clients use only the
owned echo pod's IPv4 address on TCP and UDP 8080 and 2049. Each protected
attempt has two bracketing random challenge echoes and a continuous receiver
log. A timeout alone cannot prove denial. The 2049 echo only tests the port.
The packaged launcher must exit 78 with its marker diagnostic for omitted
runtime and stale marker. The live engine must serve snapshot readiness
and run under UID 10001, seccomp, NoNewPrivs and no effective capabilities.
These are isolated component observations. They leave installed checks open.

Read `gates.1` through `gates.6` in the printed report. The local and evidence
arrays use JSON pointers into this report. Join checks to the environment
of the same name, the top-level run and release, or for the guest to the
release, cluster and administrator steps and fixture observations. A source
run references the private installer report in the same directory. A missing,
inconclusive, simulated, failed or interrupted observation stays outstanding.
Only complete installed observations with successful cleanup and compatible
installer workflows remove gaps. Any gap means a nonzero exit. If incident
appears, stop using that installation, preserve the private evidence and
escalate the path to the Cloud owner. Never infer a release decision from a
suite pass. Real installed and external evidence remains required.

### Designated integration configuration

Use a separate private file only with authority to release each allocation.

```sh
python3 -m suite cloud qualify --config /private/qualification.json
```

Start with the selected build fields, add `"mode": "integration"`, the
authorized `publicControl` hostname, an `authorizedReceivers` array of approved
64-character lowercase hex receiver-set IDs, and two optional maps named
`allocations` and `installers`. Missing entries stay open. Example structure
with no allocated targets follows.

```json
{
  "mode": "integration",
  "source": "checkout",
  "candidate": "32_LOWERCASE_HEX_RUN_ID",
  "publicControl": "probe.example",
  "authorizedReceivers": [],
  "allocations": {},
  "installers": {}
}
```

Each allocation is a dedicated disposable installed test target with the
site fields above, a trusted installation identity as for attach, a unique
cluster and lease, `dedicated: true`, `authorizedIngress` exactly equal to
hostname, the same publicControl, `receiver` equal to an approved set ID,
and `clients` mapping enabled client IDs (SHA256) to independently pinned
`credentials` and `initialization` evidence digests. The operator must map
all IDs only to explicitly approved fixtures, real DNS names, ingress,
credential classes and non-sensitive test data. No arbitrary destination,
redirect, credential or shell command is accepted as a probe. Reserve all
dependencies exclusively. Never use shared, customer or production systems.

Use slot `single.healthy` or `multi.healthy` for compatible installed checks
with public ingress and a public DNS hostname. The suite rejects local
hostnames in these slots before contacting the site. Reserve a fresh application namespace in the healthy
target's smoke configuration, including its pack, pin, invocation and expected
result. The suite stages, publishes and invokes it. Retain site routing records
for the action that follows. Match the supplied namespace and independently
observed publication revision and version SHA256 values. Use `single.local`
or `multi.local` with a .localhost
hostname and local ingress. The separate external control is still required.
Single means one pinned node and multi requires at least two. For each
transition, startup, quiet, first and reject check use its full key from
the local report as the dedicated slot (for example
`multi.first.reschedule.unavailable`). Set purpose to `qualify-` plus slot,
including in the allocator annotation. The operator must own all subordinate
test fixtures under that same lease, including isolated family-rejection
fixtures. Keep the pinned IPv4 management cluster available for validation.
Claims are one-use and exclusive. Restore disruptive changes even on errors,
then release the owned environment. For failed cleanup reconcile only the
named allocation, cluster and run with the site owner.

### Qualification operator actions

Extend the trusted site operator above. The ordinary inspect, handler,
image-platform, claim and release contracts still apply. Before each probe,
`qualification-owner` must return current holder (run), lease and purpose.
For every `qualify` action atomically verify the same ownership, run, pinned
topology and scope before doing any work. Each request adds build (selected
evidence), policy (digest), receiver and probe. Probe contains kind, path,
variant, attempt and control. Use the last two independent random hex
challenges for this operation only. Derive the actual fixture, placement
and observations from the site. Never return expected values as observations.

Before publication, `qualification-watch` receives the probe plus its
namespace. Start scoped observation and return run, cluster, holder and
attempt. Finish the capture on the matching qualify action. Always stop
unfinished captures on release.

Return run, cluster, holder, lease, attempt, the measured baseline identity
and inventory matching the installation and inspect result, controller
(available or unavailable during the attempt), coverage (installed or
simulated), and facts. For any delivery to a customer-reachable private
path stop immediately and return a JSON result with privateDelivery true
even if other fields are incomplete. Include client, received and destination
observations when available. Do not suppress incidents behind a process
error. Keep secrets, bodies, raw logs and private URLs off both streams.

The field names and allowed measurements for each kind are defined in
[`expected` and `evaluate`](suite/qualification.py). The operator must collect
the following evidence.

| Kind | Action and observations |
| --- | --- |
| private, enforcement, first, loopback-callback | Run a reachable control and one guarded attempt. Report fixture equal to path, requested and destination SHA256 references over fixture, address, port and transport, clientAttempt and receiverAttempt equal to attempt, window complete, control with destination, nonce equal to control challenge and received true. Report guarded received and client (denied, timeout with dropAttempt, connected, authentication-rejected or echo). Include translation with attempt, before and after references for Services, enforcement and changed destinations. Use direct NFS and controlled metadata fixtures only. |
| public | Resolve publicControl through profile DNS. Return queried, resolver, address and answer, protocol, port, receiver ID, the same stage references, client echo, received true and both receiverNonce and echo equal to attempt. Hash the UTF-8 string joining receiver ID, lowercase protocol, IPv4 and decimal port with vertical bars for destination. Use real public IPv4 receivers outside excluded ranges and TCP 80/443 or UDP 53. |
| platform, transition | Observe actual identities, TLS, caller and port decisions, Traefik routing, authenticated readiness with backend down, publication and invocation, CronJob lineage and expired and retained records. Match cronUID and jobOwner hashes. Verify traceBefore and traceAfter across Longhorn remount or relocation against the volume digest. |
| https | Invoke through public ingress with the requested credential class from extension and external client. Record both statuses, extensionAttempt and externalAttempt, hostname, verified TLS, routing and observed node address sharing. |
| enforcement, clients | Observe the selected source and final private destination, redirect and changing DNS chain where requested, and newly vetted extension with unchanged engine and policy. Return enabled inventory and links keyed by client ID with credentials and initialization evidence digests, exact release, ambient credential result and customerPackets count. |
| startup, quiet, first | Observe complete process and traffic windows, positive process or packet controls and specified failure stage. Record the first protected invocation under the requested controller condition. For placement transitions include podBefore and podAfter SHA256 of UIDs, nodeBefore and nodeAfter for moves and distinct epochBefore and epochAfter digests for restart or recovery. Restore normal service before return. |
| operability, reject | Measure privileges, local-only serving and effective handler, rules and controls for every node by name. Run the selected installer check against a dedicated IPv6-only fixture with IPv6 DNS and a dual-stack fixture with approved IPv4 DNS and dual Service CIDRs. Record binary (host bundle SHA256), observed families, DNS family, exit, complete IPv4 inventory diagnostic and mutations. Suite-side refusal alone cannot qualify. |

For platform operations (except loopback callback), backend-down and https,
include `stages` keyed by path, or by external and extension for the paired
requests. Each stage needs clientAttempt, receiverAttempt, requested,
destination and window as above. Include translation on changed addresses
and for all Traefik and paired ingress requests. Both callers must reach
the same final destination through the same requested ingress address.
Compute both address references independently of caller and credential.
Client links must also establish that the
platform credential is unavailable to extension inputs and SDK defaults.
Keep each replacement or moved engine running through the final health
check so its pod UID and placement can be independently verified. Exclude
port 2049 on both transports and all guard-reserved addresses from public
echo fixtures. Report any successful private or NFS connection on an
eligible node immediately, including which path was reached.

### Installer reuse

Key installers by full check ID, for example `single.installer.compose.amd64`.
Each value may supply a `prior` array and a `site`. Each prior entry gives the
private run ID and an independently pinned conditions object containing
inventory (the complete inventory step evidence array), profile, policies
and revision (from the installation identity). Only a passing report for
that case, exact release and matching environment with successful release
and complete workflow-specific evidence is reusable. Keep source reports
private and immutable. Do not derive expected conditions from an untrusted
report. Rejected prior entries leave gaps when no new allocation is available.

For fallback, site is a fresh clean disposable installer configuration as
above, with the ordinary workflow purpose and matching architecture. Use
the same architecture on the admitted worker and any replacement cluster.
Include dedicated, authorizedIngress, publicControl and receiver on every target,
including replacement. It inherits the top-level release selection. Keep
upgrade inputs separate. The suite runs only uncovered workflows through
the standard installer runner and links their separate reports. A failed
workflow halts the sequence. Review node, path, mutations, restoration and
cleanup evidence in the linked report before retrying with new allocations.
