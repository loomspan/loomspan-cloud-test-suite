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
archive pins. This path never invokes a source build. Do not combine the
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
