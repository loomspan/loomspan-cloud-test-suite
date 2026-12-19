"""Longhorn and database transport confined to two isolated suite guests."""
import base64
import io
import ipaddress
import json
import re
import tarfile
from contextlib import contextmanager
from secrets import token_hex
from urllib.parse import parse_qs

from .cloud import uid
from .docker import Error, check, ready, valid, wait
from .local import BUSYBOX
from .local_install import ENGINE, MGMT
from .release import digest
from .scenarios import poll

NS = "longhorn-system"
TARGET = "nfs://10.0.2.15:/srv/recovery"
SIZE = "1073741824"
LIMIT = 256 * 1024**2
CLAIMS = {"shared": "loomspan-data", "history": "loomspan-history"}
MODES = {"shared": "rwx", "history": "rwo"}
READER = "suite-reader"
WRITERS = ((MGMT, "loomspan-cloud"), (ENGINE, "execution-engine"))


@contextmanager
def component(name):
    """Translate transport and schema errors without leaking command output."""
    try:
        yield
    except Error as exc:
        if str(exc) not in ("command-failed", "identity-mismatch", "timeout", "docker-unavailable"):
            raise
        raise Error(name) from None
    except (KeyError, TypeError, ValueError, AttributeError, tarfile.TarError):
        raise Error(name) from None


def create(f, kind, name, spec, namespace=NS, labels=None):
    obj = dict(apiVersion="longhorn.io/v1beta2" if namespace == NS else "v1", kind=kind,
               metadata=dict(name=name, namespace=namespace, labels=labels or {}), spec=spec)
    return uid(json.loads(f.kube("create", "-f", "-", "-ojson", data=json.dumps(obj).encode())))


def target(f, data=None):
    lab = f.lab
    lab.execute("mkdir", "-m", "700", "/srv/recovery")
    if data is not None:
        files = inventory(data)
        lab.execute("tar", "-xf", "-", "-C", "/srv/recovery", data=data, timeout=120)
        check(manifest(lab)[1] == files, "target-import")
    pods = f.get("pods", namespace=NS)
    addresses = []
    for prefix in ("longhorn-manager-", "instance-manager-"):
        pod, = [p for p in pods if p["metadata"]["name"].startswith(prefix) and ready(p)]
        address = ipaddress.IPv4Address(pod["status"]["podIP"])
        check(address in ipaddress.IPv4Network("10.42.0.0/16")
              and pod["spec"]["nodeName"] == lab.node["name"], "backup-client")
        addresses.append(str(address))
    check(len(set(addresses)) == 2, "backup-client")
    clients = [ip+"(rw,sync,no_subtree_check,no_root_squash)" for ip in addresses]
    lab.execute("sh", "-ec", """
        mkdir -p /etc/exports.d
        cat >/etc/exports.d/suite.exports
        systemctl start nfs-server
        exportfs -ra
    """, data=("/srv/recovery "+" ".join(clients)+"\n").encode())
    patch = dict(spec=dict(backupTargetURL=TARGET, pollInterval="30s"))
    f.kube("-n", NS, "patch", "backuptargets.longhorn.io", "default", "--type=merge", "-p", json.dumps(patch))
    wait(lambda: f.get("backuptargets.longhorn.io", "default", NS).get("status", {}).get("available"),
         "backup-target")
    return addresses


def safe_path(name):
    return all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) and part not in (".", "..")
               for part in name.split("/"))


def paths(entries):
    return b"".join(name.encode()+b"\0" for name, size in entries.items() if size is not None)


def manifest(lab):
    """Only ordinary files and directories in the dedicated guest export."""
    entries = {}
    with component("target-list"):
        listing = lab.execute("sh", "-ec", r"""
            cd /srv/recovery
            umask 077
            ulimit -f 4096
            find . -mindepth 1 -printf '%y %n %s %P\0' >/srv/target.list
            cat /srv/target.list
        """)
        for item in listing.rstrip(b"\0").split(b"\0"):
            kind, links, size, name = item.decode().split(" ", 3)
            check(safe_path(name) and name not in entries and len(entries) < 10000
                  and (kind == "d" or kind == "f" and links == "1"), "target-layout")
            entries[name] = None if kind == "d" else int(size)
        check(0 < sum(size or 0 for size in entries.values()) < LIMIT, "target-size")
    with component("target-digests"):
        lines = lab.execute("sh", "-ec", "cd /srv/recovery; xargs -0 sha256sum --",
                            data=paths(entries), timeout=120).decode().splitlines()
        files = {line[66:]: valid(line[:64], "[a-f0-9]{64}") for line in lines}
        check(set(files) == {name for name, size in entries.items() if size is not None}, "target-files")
    return entries, files


def export(lab):
    entries, files = manifest(lab)
    with component("target-read"):
        data = lab.execute("sh", "-ec", "cd /srv/recovery; xargs -0 cat -- | head -c "+str(LIMIT),
                           data=paths(entries), timeout=240)
        out, offset = io.BytesIO(), 0
        with tarfile.open(fileobj=out, mode="w") as archive:
            for name, size in entries.items():
                item = tarfile.TarInfo(name)
                if size is None:
                    item.type, item.mode = tarfile.DIRTYPE, 0o700
                    archive.addfile(item)
                    continue
                block = data[offset:offset+size]
                check(len(block) == size and digest(block) == files[name], "target-checksum")
                item.size, item.mode = size, 0o600
                archive.addfile(item, io.BytesIO(block))
                offset += size
        check(offset == len(data), "target-length")
        return out.getvalue()


def inventory(data):
    check(0 < len(data) <= LIMIT, "target-size")
    files, seen = {}, set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for item in archive:
            name = item.name[2:] if item.name.startswith("./") else item.name
            check((item.isfile() or item.isdir()) and not item.sparse and name not in seen
                  and len(seen) < 10000 and safe_path(name), "target-layout")
            seen.add(name)
            if item.isfile():
                files[name] = digest(archive.extractfile(item).read())
    check(files, "empty-target")
    return files


def jobs_idle(f):
    check(f.get("cronjob", "loomspan-retention", MGMT)["spec"].get("suspend") is True, "retention")
    return (all(any(c["type"] in ("Complete", "Failed") and c["status"] == "True"
                    for c in j.get("status", {}).get("conditions", []))
                for j in f.get("jobs", namespace=MGMT))
            and all(p["status"]["phase"] in ("Succeeded", "Failed")
                    for p in f.get("pods", namespace=MGMT) if "job-name" in p["metadata"].get("labels", {})))


def silent(f, reader):
    check(jobs_idle(f), "retention-job")
    for ns, name in WRITERS:
        check(f.get("deployment", name, ns)["spec"]["replicas"] == 0, "writer")
        for p in f.get("pods", namespace=ns):
            if p["status"]["phase"] in ("Succeeded", "Failed"):
                continue
            meta = p["metadata"]
            if ns == MGMT and meta["name"] == READER and uid(p) == reader:
                continue
            spec = p["spec"]
            check(ns == MGMT and meta.get("labels", {}).get("app.kubernetes.io/name")
                  == "loomspan-storage-keepalive" and not spec.get("initContainers")
                  and len(spec["containers"]) == 1 and all(m.get("readOnly")
                  for m in spec["containers"][0]["volumeMounts"]), "unexpected-writer")


def quiesce(f):
    # The isolated network check leaves its short-lived guarded control Pod.
    probe = f.get("pod", "protected", ENGINE)
    if probe:
        check(probe["spec"].get("runtimeClassName") == "loomspan-guard"
              and not any("persistentVolumeClaim" in v for v in probe["spec"]["volumes"]), "probe-drift")
        unbind(f, "pods", "protected", uid(probe), ENGINE)
    f.kube("-n", MGMT, "patch", "cronjob", "loomspan-retention", "--type=merge",
           "-p", '{"spec":{"suspend":true}}')
    wait(lambda: jobs_idle(f), "retention-drain")
    for ns, name in WRITERS:
        f.kube("-n", ns, "scale", "deployment/"+name, "--replicas=0")
        wait(lambda: not f.get("pods", namespace=ns, selector="app.kubernetes.io/name="+name), "writer-exit")
    silent(f, None)


def reader(f, claims):
    volumes = [dict(name=k, persistentVolumeClaim=dict(claimName=v, readOnly=True)) for k, v in claims.items()]
    containers = [dict(name=k, image=BUSYBOX, imagePullPolicy="Never", command=["sleep", "1800"],
                  volumeMounts=[dict(name=k, mountPath="/"+k, readOnly=True)],
                  securityContext=dict(runAsUser=0 if k == "shared" else 10001,
                                       allowPrivilegeEscalation=False, readOnlyRootFilesystem=True,
                                       capabilities=dict(drop=["ALL"]))) for k in claims]
    spec = dict(containers=containers, restartPolicy="Never", terminationGracePeriodSeconds=1,
                automountServiceAccountToken=False, volumes=volumes,
                securityContext=dict(runAsUser=0, seccompProfile=dict(type="RuntimeDefault")))
    identity = create(f, "Pod", READER, spec, MGMT)
    wait(lambda: ready(f.get("pod", READER, MGMT)), "reader-mount")
    check(uid(f.get("pod", READER, MGMT)) == identity, "reader-changed")
    return identity


def inspect(f):
    args = ("-n", MGMT, "exec", READER, "-c")
    key = f.kube(*args, "shared", "--", "sh", "-ec", """
        cd /shared
        test ! -L operator-recovery
        test "$(stat -c %u:%g:%a operator-recovery)" = 0:0:700
        p=operator-recovery/variable-encryption-key
        test ! -L "$p"
        test "$(stat -c %u:%g:%a:%s "$p")" = 0:0:400:44
        cat "$p"
    """)
    rows = f.kube(*args, "history", "--", "sh", "-ec", """
        cd /history
        test -s history.sqlite
        for file in history.sqlite*; do
            test -f "$file" && test ! -L "$file" || exit 1
            sha256sum "$file"
        done
    """).splitlines()
    check(rows and all(re.fullmatch(rb"[0-9a-f]{64}  history\.sqlite[-a-z0-9]*", row) for row in rows),
          "history-inventory")
    return key, sorted(rows)


def volume(f, role, handle):
    obj = f.get("volumes.longhorn.io", handle, NS)
    spec = obj["spec"]
    check(spec["size"] == SIZE and spec["encrypted"] is True and not spec.get("migratable")
          and spec["accessMode"] == MODES[role] and not obj["metadata"].get("deletionTimestamp"),
          role+"-volume")
    return obj


def binding(f, role):
    pvc = f.get("pvc", CLAIMS[role], MGMT)
    pv = f.get("pv", pvc["spec"]["volumeName"])
    handle = valid(pv["spec"]["csi"]["volumeHandle"], "[a-z0-9-]+")
    obj = volume(f, role, handle)
    check(digest(handle.encode()) == f.identity["storage"][CLAIMS[role]]
          and obj["status"]["state"] == "attached" and obj["status"]["robustness"] == "healthy"
          and uid(pvc) == pv["spec"]["claimRef"]["uid"], role+"-binding")
    return dict(handle=handle, volume=uid(obj), claim=uid(pvc), pv=uid(pv))


def observe(f, role, source, name, snap):
    for _ in poll(240):
        obj = f.get("backups.longhorn.io", name, NS)
        status = (obj or {}).get("status", {})
        check(not status.get("error") and status.get("state") not in ("Error", "Unknown"), role+"-backup")
        if status.get("state") == "Completed" and status.get("lastSyncedAt") and status.get("size"):
            break
    url = status["url"]
    root, _, query = url.partition("?")
    check(root == TARGET and parse_qs(query) == dict(backup=[name], volume=[source])
          and status["volumeName"] == source and status["snapshotName"] == snap
          and status["volumeSize"] == SIZE and int(status["size"]) > 0
          and status["backupTargetName"] == "default", role+"-provenance")
    return url


def snapshot(f, role, source):
    handle = source["handle"]
    snap, name = "snapshot-"+token_hex(8), "backup-"+token_hex(8)
    identity = create(f, "Snapshot", snap, dict(volume=handle, createSnapshot=True))
    for _ in poll(180):
        obj = f.get("snapshots.longhorn.io", snap, NS)
        status = obj.get("status", {})
        check(uid(obj) == identity and obj["spec"]["volume"] == handle and not status.get("error"),
              role+"-snapshot")
        if status.get("readyToUse"):
            break
    labels = {"backup-target": "default", "backup-volume": handle}
    create(f, "Backup", name, dict(snapshotName=snap, backupMode="full"), labels=labels)
    url = observe(f, role, handle, name, snap)
    return dict(source, snapshot=snap, backup=name, url=url)


def secrets(f):
    def read(name, key):
        return base64.b64decode(f.get("secret", name, MGMT)["data"][key], validate=True)

    return (read("loomspan-variable-encryption-key", "key"), read("loomspan-console-api-key", "api-key"),
            read("ingress", "tls.key"), read("postgres", "password"))



def restored(f, role, handle, url, identity):
    obj = volume(f, role, handle)
    status = obj["status"]
    check(uid(obj) == identity and obj["spec"]["fromBackup"] == url
          and status.get("restoreInitiated") is True and status.get("restoreRequired") is False
          and status["state"] == "detached" and not obj["spec"].get("nodeID")
          and not status.get("currentNodeID") and status.get("robustness") != "faulted",
          role+"-restore")
    return dict(Handle=handle, UID=identity, Capacity=SIZE)


def unbind(f, kind, name, identity, ns=None):
    path = "/api/v1/"+("namespaces/"+ns+"/" if ns else "")+kind+"/"+name
    options = dict(apiVersion="v1", kind="DeleteOptions", preconditions=dict(uid=identity))
    f.kube("delete", "--raw="+path, "-f", "-", data=json.dumps(options).encode())
    wait(lambda: f.get(kind, name, ns) is None, "reader-cleanup")


def inspect_restored(f, password):
    secret = "suite-restore-key"
    payload = dict(apiVersion="v1", kind="Secret", metadata=dict(name=secret, namespace=MGMT),
                   immutable=True, type="Opaque", stringData=dict(CRYPTO_KEY_PROVIDER="secret",
                   CRYPTO_KEY_VALUE=password.decode("ascii")))
    key_id = uid(json.loads(f.kube("create", "-f", "-", "-ojson", data=json.dumps(payload).encode())))
    claims, bindings = {}, []
    for role, mode in (("history", "ReadWriteOnce"), ("shared", "ReadWriteMany")):
        name = claims[role] = "suite-"+role
        csi = dict(driver="driver.longhorn.io", fsType="ext4", volumeAttributes=dict(encrypted="true"),
                   volumeHandle=f.recovered[role.title()]["Handle"])
        for ref in ("nodeStageSecretRef", "nodePublishSecretRef", "nodeExpandSecretRef"):
            csi[ref] = dict(name=secret, namespace=MGMT)
        flags = dict(storageClassName="", accessModes=[mode])
        pv = create(f, "PersistentVolume", name, dict(flags, csi=csi, persistentVolumeReclaimPolicy="Retain",
                    claimRef=dict(name=name, namespace=MGMT), capacity=dict(storage=SIZE)), None)
        pvc = create(f, "PersistentVolumeClaim", name, dict(flags, volumeName=name,
                     resources=dict(requests=dict(storage=SIZE))), MGMT)
        bindings.append((name, pv, pvc))
    identity = reader(f, claims)
    result = inspect(f)
    unbind(f, "pods", READER, identity, MGMT)
    for name, pv, pvc in bindings:
        unbind(f, "persistentvolumeclaims", name, pvc, MGMT)
        unbind(f, "persistentvolumes", name, pv)
    unbind(f, "secrets", secret, key_id, MGMT)
    return result


class Backup:
    """Trust only the source observations, independent of the transfer inputs."""
    def capture(self, f, candidate):
        with component("backup-target"):
            addresses = target(f)
        f.health()
        self.original = secrets(f)
        self.password = f.password.read_bytes()
        self.origin = dict(candidate=candidate, cluster=f.cluster, node=f.lab.node["uid"],
                           installation=f.identity["installation"], set=token_hex(16))
        sources = {role: binding(f, role) for role in CLAIMS}
        with component("quiescence"):
            quiesce(f)
        with component("source-reader"):
            identity = reader(f, CLAIMS)
            silent(f, identity)
            self.files = inspect(f)
        check(self.files[0] == self.original[0], "variable-key")
        with component("postgres-dump"):
            dump = f.lab.execute("sh", "-ec", """
                umask 077
                ulimit -f 262144
                kubectl exec deployment/postgres -- pg_dump -U postgres -Fc postgres >/srv/db.dump
                cat /srv/db.dump
            """, timeout=120)
        check(dump.startswith(b"PGDMP") and len(dump) <= LIMIT, "postgres-dump")
        parts = {}
        for role, source in sources.items():
            silent(f, identity)
            with component(role+"-backup"):
                parts[role] = snapshot(f, role, source)
                check(binding(f, role) == source, role+"-binding")
        check(parts["shared"]["backup"] != parts["history"]["backup"], "backup-collision")
        with component("target-freeze"):
            for address in addresses:
                f.lab.execute("exportfs", "-u", address+":/srv/recovery")
        with component("target-export"):
            data = export(f.lab)
            files = inventory(data)
        check(inspect(f) == self.files, "inventory-drift")
        silent(f, identity)
        self.seal(parts, dump, data)
        return dict(self.origin, quiesced=True, sqliteFiles=len(self.files[1]), targetFiles=len(files),
                    postgres=digest(dump), target=digest(data), **parts)

    def seal(self, parts, dump, data):
        self.parts = parts
        self.hashes = dict(postgres=digest(dump), target=digest(data))
        self.inputs = dict(origin=dict(self.origin), postgres=dump, target=data, password=self.password,
                           **{k: dict(v) for k, v in parts.items()})
        self.gate(self.inputs)

    def gate(self, inputs):
        check(inputs.get("origin") == self.origin, "backup-origin")
        for role in CLAIMS:
            check(inputs.get(role) == self.parts[role], role+"-backup")
        for key, expected in self.hashes.items():
            data = inputs.get(key)
            check(data and digest(data) == expected, key+"-backup")
        check(inputs.get("password") == self.password, "passphrase")

    def reject(self):
        failures = {}
        for key, value, expected in (("postgres", None, "postgres-backup"),
                                     ("shared", None, "shared-backup"),
                                     ("history", self.inputs["shared"], "history-backup"),
                                     ("target", self.inputs["target"][:-1], "target-backup"),
                                     ("password", token_hex(32).encode(), "passphrase")):
            try:
                self.gate(dict(self.inputs, **{key: value}))
            except Error as exc:
                check(str(exc) == expected, "unexpected-rejection")
                failures[key] = expected
            else:
                raise Error("unsafe-input")
        self.gate(self.inputs)
        return failures

    def restore(self, f, candidate):
        self.gate(self.inputs)
        check(candidate == self.origin["candidate"], "candidate")
        f.password.touch(mode=0o600, exist_ok=False)
        f.password.write_bytes(self.inputs["password"])
        try:
            f.kube("exec", "-i", "deployment/postgres", "--", "pg_restore", "--exit-on-error",
                   "--single-transaction", "-U", "postgres", "-d", "postgres", data=self.inputs["postgres"])
        except Error:
            raise Error("postgres-restore") from None
        with component("target-import"):
            target(f, self.inputs["target"])
        f.recovered = dict(EmptyHistory=False)
        for role, part in self.parts.items():
            with component(role+"-sync"):
                url = observe(f, role, part["handle"], part["backup"], part["snapshot"])
            check(url == part["url"], role+"-url")
            handle = "suite-"+role+"-"+token_hex(6)
            spec = dict(fromBackup=url, encrypted=True, accessMode=MODES[role], numberOfReplicas=1,
                        frontend="blockdev", size=SIZE, dataEngine="v1", backupTargetName="default")
            with component(role+"-create"):
                identity = create(f, "Volume", handle, spec)
            wait(lambda: restored(f, role, handle, url, identity), role+"-restore")
            f.recovered[role.title()] = restored(f, role, handle, url, identity)
        with component("restored-reader"):
            key, rows = inspect_restored(f, self.password)
        check(key == self.original[0], "variable-key")
        check(rows == self.files[1], "history-inventory")
        wait(lambda: self.verify(f, candidate), "restore-detach")
        return dict(set=self.origin["set"], bindings=f.recovered, sqliteFiles=len(rows), detached=True)

    def verify(self, f, candidate):
        self.gate(self.inputs)
        check(candidate == self.origin["candidate"] and f.password.read_bytes() == self.password, "passphrase")
        ids = {p["volume"] for p in self.parts.values()}
        handles = {p["handle"] for p in self.parts.values()}
        for role, part in self.parts.items():
            v = f.recovered[role.title()]
            check(v["UID"] not in ids and v["Handle"] not in handles and
                  restored(f, role, v["Handle"], part["url"], v["UID"]) == v, role+"-restore")
            ids.add(v["UID"])
            handles.add(v["Handle"])
        check(not any(p["spec"].get("csi", {}).get("volumeHandle") in handles
                      for p in f.get("pv")), "restore-bound")
        return True

    def credentials(self, f):
        current = secrets(f)
        check(current[0] == self.original[0] and all(a != b for a, b in zip(current[1:], self.original[1:])),
              "credential-continuity")
