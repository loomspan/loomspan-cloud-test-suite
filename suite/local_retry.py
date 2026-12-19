"""Diagnose a single fault and verify the documented retry on a new guest."""
import base64
import json
import re
import signal
import subprocess
from contextlib import contextmanager
from pathlib import Path
from secrets import token_hex

from .cloud import GUARD, POLICY, PROMPT, terminal, uid
from .docker import Error, check, ready, valid, wait
from .local_install import ENGINE, MGMT, HOST, ISSUER, STAGES, InstalledFixture
from .regressions import pack, verify
from .release import private
from .virtual import VirtualMachine

INTERRUPT = ("interrupted", "partial")
DATABASE = ("database-offline", "invalid-credentials")
PREFLIGHT = ("missing-issuer", "network", "conflict")
CASES = (*PREFLIGHT, "storage", *INTERRUPT, *DATABASE, "repeat")
STATE = "loomspan-storage-state"
VARIABLE = "loomspan-variable-encryption-key"
ABSENT = "suite-absent"
QUOTA = "suite-capacity"
OWNER = "loomspan.io/storage-bootstrap"
ORDER = (
    ENGINE+"/networkpolicy/"+POLICY, MGMT+"/secret/loomspan-volume-passphrase",
    MGMT+"/secret/"+VARIABLE, MGMT+"/configmap/loomspan-initial-config",
    "storageclass/loomspan-encrypted-history-rwo", MGMT+"/pvc/loomspan-history",
    "history binding", MGMT+"/job/loomspan-history-bootstrap", "storageclass/loomspan-encrypted-rwx",
    MGMT+"/pvc/loomspan-data", "shared binding", MGMT+"/job/loomspan-storage-bootstrap",
    MGMT+"/deployment/loomspan-storage-keepalive", "NFS share", "pv/loomspan-engine-traces",
    ENGINE+"/pvc/loomspan-engine-traces", "trace binding", MGMT+"/secret/loomspan-console-api-key",
    ENGINE+"/secret/loomspan-console-api-key", MGMT+"/configmap/loomspan-console-key-initialized",
    MGMT+"/certificate/loomspan-management-client-tls", ENGINE+"/certificate/loomspan-engine-server-tls",
    ENGINE+"/certificate/loomspan-engine-readiness-tls", MGMT+"/certificate/loomspan-retention-server-tls",
    MGMT+"/certificate/loomspan-retention-worker-tls")
DIAGNOSTICS = {
    "missing-issuer": "missing cert-manager ClusterIssuer suite-absent (clusterissuer/suite-absent): resource not found",
    "network": "node loomspan-lab: guard eligibility, UID or readiness mismatch",
    "conflict": ORDER[2]+": found a resource outside the recorded bootstrap sequence. "
                "Inspect the installation and restore the recorded state before retrying",
    "storage": "create "+ORDER[5]+": kubectl create failed (Forbidden, exit 1)",
    **dict.fromkeys(DATABASE, "timed out waiting for requested deployments: "+MGMT+"/deployment/loomspan-cloud"),
    **dict.fromkeys(INTERRUPT, "")}
ADVICE = {
    "missing-issuer": "select-ready-issuer-and-initialize",
    "network": "verify-nodes-before-promotion-and-initialize",
    "conflict": "stop-inspect-and-restore-recorded-state",
    "storage": "restore-quota-and-resume-identical-initialize",
    "database-offline": "restore-postgres-and-reconcile",
    "invalid-credentials": "restore-password-refresh-backend-and-reconcile",
    **dict.fromkeys(INTERRUPT, "resume-identical-initialize-with-original-seed")}


class Contract(Error):
    """Unexpected observed Cloud behavior, separate from fixture failures."""


def require_contract(ok, reason):
    if not ok:
        raise Contract(reason)


def selection_from(path):
    try:
        data = json.loads(private(path).read_bytes())
        check(isinstance(data, dict) and set(data) == {"case", "candidate", "source"}
              and data["source"] == "checkout" and data["case"] in CASES, "invalid-selection")
        return data["case"]
    except (ValueError, OSError):
        raise Error("retry-config") from None


def stages(case):
    check(case in CASES, "invalid-selection")
    start = STAGES[:STAGES.index("initialize")]
    if case == "conflict":
        return start+("fault",)
    run = ("initialize",) if case == "repeat" else ("fault", "correction", "retry")
    return start+run+("installed", "migrations", "connection", "proof", "followup")


def installer_terminal(args, env, password, **options):
    try:
        return terminal(args, env, password, **options)
    except Error as exc:
        if str(exc) == "unexpected-prompt":
            raise Contract("unexpected-prompt") from None
        raise


def diagnostic(status, output, expected, prompted=False, killed=False):
    # Require the whole transcript. Unexpected content (including leaks) stays private.
    parts = [b"Context: default"] + ([PROMPT.strip()] if prompted else [])
    lines = [line.rstrip() for line in output.strip().splitlines()]
    if expected == DIAGNOSTICS["database-offline"]:
        if lines == parts+[b"kubectl get: context deadline exceeded"]:
            raise Contract("unexpected-kubectl-read-deadline")
        # Rollout resets pending before observing the engine, then the backend.
        # A deadline inside the first read can list both. Check engine readiness
        # independently and still require the named backend and its fresh logs.
        both = expected.replace(": ", ": "+ENGINE+"/deployment/execution-engine, ")
        if lines == parts+[both.encode()]:
            require_contract(status == 1, "unexpected-installer-exit")
            return both
    if expected:
        parts.append(expected.encode())
    if lines != parts:
        for fragment, reason in (
                (b"timed out waiting for requested deployments:", "unexpected-pending-deployments"),
                (b"kubectl ", "unexpected-kubectl-error"),
                (b"Full Cloud is ready.", "unexpected-readiness"),
                (b"before retrying", "unexpected-recovery-fault")):
            if fragment in output:
                raise Contract(reason)
        raise Contract("unexpected-installer-output")
    require_contract(status == (-signal.SIGKILL if killed else (1 if expected in DIAGNOSTICS.values() else 0)),
                     "unexpected-installer-exit")
    return expected


@contextmanager
def forwarding(work, case):
    proxy, original = work/"kubectl", work/"forward"
    proxy.rename(original)
    try:
        proxy.write_bytes(Path(__file__).with_name("retry_proxy.py").read_bytes())
        proxy.chmod(0o700)
        yield (work/"checkpoint").exists if case in INTERRUPT else None
    finally:
        original.replace(proxy)


def quota_denied(stderr):
    check(re.search(rb'persistentvolumeclaims "loomspan-history" is forbidden: exceeded quota: suite-capacity, '
                    rb'requested: requests\.storage=1Gi, used: requests\.storage=0, limited: requests\.storage=512Mi\s*$',
                    stderr), "quota-evidence")


def startup(log, case):
    reason = (b"PostgreSQL SQLSTATE 28P01" if case == "invalid-credentials"
              else b"check PostgreSQL reachability, login and TLS trust")
    lines = [line for line in log.splitlines() if b"Cloud startup waiting for PostgreSQL" in line]
    require_contract(lines and all(b"stage=database" in line and b'reason="'+reason+b'"' in line
                                   for line in lines), "database-diagnostic")


def preservation(old, new):
    for field in ("state", "inputs"):
        require_contract(old[field] == new[field], "bootstrap-identity")
    require_contract(old["entries"] == new["entries"][:len(old["entries"])], "checkpoint-drift")
    for name, identity in old["objects"].items():
        if name != ORDER[3]:
            require_contract(new["objects"].get(name) == identity, "object-drift")


def checkpoints(state, objects, size):
    record = json.loads(state["data"]["bootstrap.json"])
    entries = record["Entries"]
    complete = size == len(ORDER)
    require_contract(record["Version"] == 1 and record["Complete"] is complete
                     and tuple(row["Name"] for row in entries) == ORDER[:size], "checkpoint-order")
    for row in entries:
        name = row["Name"]
        if "/" not in name:
            require_contract(row.get("Facts"), "missing-binding")
        elif complete and name == ORDER[3]:
            require_contract(row.get("UID") and name not in objects, "seed-cleanup")
        else:
            require_contract(objects.get(name, (None,))[0] == row["UID"], "checkpoint-uid")
    return dict(state=uid(state), inputs=record["Inputs"], entries=entries, objects=objects)


class RetryFixture(InstalledFixture):
    def actions(self, consumer):
        self.selected = self.group["case"]
        baseline = dict(super().actions(consumer))
        for name in stages(self.selected):
            action = baseline.get(name) or getattr(self, name)
            yield name, lambda action=action: self.observe_action(action)

    def observe_action(self, action):
        try:
            return action()
        except BaseException as exc:
            self.group.setdefault("origin", "cloud-contract" if isinstance(exc, Contract) else "suite-or-environment")
            raise

    def owned(self):
        env = self.lab.env
        check(type(env) is VirtualMachine and env.created and env.name == "cloud-"+self.report.id
              and env.state["external"] is False and env.server == self.lab.server, "requires-disposable")
        return self.pin()[0]["metadata"]

    def heads(self):
        return self.lab.execute("cat", "/run/heads")

    def inventory(self):
        resources = {}
        for ns in (MGMT, ENGINE):
            kinds = ("secret,configmap,service,deploy,job,cronjob,pvc,networkpolicy,certificate,"
                     "ingress,ingressroute,role,rolebinding,serviceaccount,pod,replicaset,statefulset,daemonset")
            for obj in self.get(kinds, namespace=ns):
                meta = obj["metadata"]
                if (obj["kind"] == "Pod" and meta.get("deletionTimestamp")
                        and re.fullmatch("loomspan-probe-[0-9a-f]{24}", meta["name"])):
                    continue
                resources[ns, obj["kind"], meta["name"]] = (
                    uid(obj), obj.get("data"), obj.get("spec"), meta.get("annotations"), meta.get("labels"))
        return resources, self.storage_inventory()

    def storage_inventory(self):
        items = json.loads(self.kube("get", "pvc,pv,storageclass,volumes.longhorn.io", "-A", "-ojson"))["items"]
        result = {(obj["kind"], obj["metadata"]["name"]): uid(obj) for obj in items}
        require_contract(len(result) == len(items), "duplicate-storage-name")
        return result

    def bindings_inventory(self):
        inventory = self.storage_inventory()
        expected = dict(self.base_storage)
        for name in ("loomspan-encrypted-history-rwo", "loomspan-encrypted-rwx"):
            key = ("StorageClass", name)
            expected[key] = inventory[key]
        for ns, name in [(MGMT, "loomspan-history"), (MGMT, "loomspan-data"), (ENGINE, "loomspan-engine-traces")]:
            claim = self.get("pvc", name, ns)
            pv = self.get("pv", claim["spec"]["volumeName"])
            expected["PersistentVolumeClaim", name] = uid(claim)
            expected["PersistentVolume", pv["metadata"]["name"]] = uid(pv)
            if ns == MGMT:
                volume = pv["spec"]["csi"]["volumeHandle"]
                expected["Volume", volume] = uid(self.get("volumes.longhorn.io", volume, "longhorn-system"))
        require_contract(inventory == expected and len(expected) == len(self.base_storage)+10, "storage-inventory")
        return inventory

    def snapshot(self, size=len(ORDER)):
        state = self.get("configmap", STATE, MGMT)
        objects = {}
        for name in ORDER[:size + int(self.selected == "partial" and size == 2)]:
            if "/" not in name or (size == len(ORDER) and name == ORDER[3]):
                continue
            ns, kind, resource = (name if name.count("/") == 2 else "/"+name).split("/")
            obj = self.get(kind, resource, ns)
            require_contract(obj and obj["metadata"].get("annotations", {}).get(OWNER) == uid(state)
                             and not obj["metadata"].get("deletionTimestamp"), "foreign-object")
            objects[name] = (uid(obj), obj.get("data"))
        if size == 2 and self.selected == "interrupted":
            require_contract(not self.get("secret", VARIABLE, MGMT), "late-interrupt")
        if size == len(ORDER):
            require_contract(not self.get("configmap", "loomspan-initial-config", MGMT), "seed-cleanup")
            objects["storage"] = self.bindings_inventory()
        else:
            require_contract(not self.get("deployment", namespace=MGMT)
                             and not self.get("deployment", namespace=ENGINE)
                             and not self.get("service", namespace=MGMT)
                             and not self.get("service", namespace=ENGINE), "early-publication")
        return checkpoints(state, objects, size)

    def patch(self, kind, ns, name, identity, path, old, new):
        self.owned()
        live = self.get(kind, name, ns)
        check(uid(live) == identity, "foreign-control")
        changes = [dict(op="test", path="/metadata/uid", value=identity),
                   dict(op="test", path=path, value=old), dict(op="replace", path=path, value=new)]
        self.lab.kube("-n", ns, "patch", kind, name, "--type=json", "--patch-file=/dev/stdin",
                      data=json.dumps(changes).encode())

    def delete(self, ns, kind, name, identity):
        self.owned()
        body = dict(apiVersion="v1", kind="DeleteOptions", preconditions=dict(uid=identity))
        self.lab.kube("delete", "--raw=/api/v1/namespaces/"+ns+"/"+kind+"/"+name, "-f", "-",
                      data=json.dumps(body).encode())

    def postgres(self):
        return self.kube("exec", "deployment/postgres", "--", "sh", "-ec",
                         'export PGPASSWORD="$(cat /auth/backend)"; '
                         'psql "host=postgres.default.svc dbname=postgres user=loomspan_backend '
                         'sslmode=verify-full sslrootcert=/tls/ca.crt" -Atc "select current_user"'
                         ).strip() == b"loomspan_backend"

    def offline(self):
        slices = self.get("endpointslices", namespace="default", selector="kubernetes.io/service-name=postgres")
        return (not self.get("pods", namespace="default", selector="app=postgres")
                and not any(item.get("endpoints") for item in slices))

    def inject(self):
        case = self.selected
        node = self.owned()
        self.inputs_before = self.protected()
        self.base_storage = self.storage_inventory()
        self.argv = self.initialization()
        self.files = (self.password.read_bytes(), self.config.read_bytes(), self.lab.profile.read_bytes())
        if case == "network":
            check(node["labels"][GUARD] == self.revision[:60], "promotion")
            self.restore = self.repromote
            self.kube("label", "node", node["name"], GUARD+"-",
                      "--resource-version="+valid(node["resourceVersion"], r"\d+"))
            check(GUARD not in self.owned()["labels"], "withdrawal")
        elif case == "missing-issuer":
            check(self.get("clusterissuer", ABSENT) is None, "issuer-present")
        elif case == "conflict":
            self.kube("-n", MGMT, "create", "secret", "generic", VARIABLE, "--from-literal=unexpected=residue")
            self.conflict = self.get("secret", VARIABLE, MGMT)
            check(OWNER not in self.conflict["metadata"].get("annotations", {}), "owned-conflict")
        elif case == "storage":
            hard = {"requests.storage": "512Mi"}
            quota = json.loads(self.kube("-n", MGMT, "create", "quota", QUOTA,
                                         "--hard=requests.storage=512Mi", "-ojson"))
            self.restore = lambda: self.remove_quota(uid(quota))
            wait(lambda: self.get("quota", QUOTA, MGMT).get("status", {}).get("hard") == hard, "quota")
        elif case in DATABASE:
            self.database_passwords = {self.inputs_before["postgres"][1]["password"]}
            check(not self.get("pods", namespace=MGMT, selector="app.kubernetes.io/name=loomspan-cloud")
                  and not self.get("deployment", "loomspan-cloud", MGMT), "stale-backend")
            if case == "database-offline":
                control = ("deployment", "default", "postgres", uid(self.get("deployment", "postgres")),
                           "/spec/replicas", 1, 0)
            else:
                identity, data = self.inputs_before["postgres"]
                control = ("secret", MGMT, "postgres", identity, "/data/password", data["password"],
                           base64.b64encode(token_hex(32).encode()).decode())
                self.database_passwords.add(control[-1])
            self.restore = lambda: self.restore_database(*control)
            self.patch(*control)
            if case == "database-offline":
                wait(self.offline, "database-still-online")
            else:
                check(self.protected()["postgres"][1]["password"] == control[-1]
                      and self.postgres(), "password-fixture")
        if case in PREFLIGHT:
            self.before = self.inventory()

    def protected(self):
        return {name: (uid(obj), obj["data"]) for name in ("postgres", "ingress", "test-issuer")
                for obj in [self.get("secret", name, MGMT)]}

    def repromote(self):
        if GUARD not in self.owned()["labels"]:
            self.verify(self.heads())
            self.promotion()
        check(self.owned()["labels"][GUARD] == self.revision[:60], "restore-label")

    def remove_quota(self, identity):
        self.delete(MGMT, "resourcequotas", QUOTA, identity)
        check(self.get("quota", QUOTA, MGMT) is None, "quota-remains")

    def restore_database(self, kind, ns, name, identity, path, old, new):
        live = self.get(kind, name, ns)
        check(uid(live) == identity, "foreign-control")
        _, field, key = path.split("/")
        if live[field][key] != old:
            self.patch(kind, ns, name, identity, path, new, old)
        restored = self.get(kind, name, ns)
        check(uid(restored) == identity and restored[field][key] == old, "database-restoration")
        wait(self.postgres, "database-access")
        if self.selected == "invalid-credentials" and hasattr(self, "pending"):
            name, identity = self.pending
            self.delete(MGMT, "pods", name, identity)

    def pending_backend(self):
        self.engine()
        deployment = self.get("deployment", "loomspan-cloud", MGMT)
        pod, = self.get("pods", namespace=MGMT, selector="app.kubernetes.io/name=loomspan-cloud")
        name = valid(pod["metadata"]["name"], "loomspan-cloud-[a-z0-9-]+")
        ref, = [r for r in pod["metadata"]["ownerReferences"] if r.get("controller")]
        replica = self.get("replicaset", ref["name"], MGMT)
        owner, = [r for r in replica["metadata"]["ownerReferences"] if r.get("controller")]
        check(not ready(pod) and not pod["metadata"].get("deletionTimestamp")
              and not deployment["status"].get("readyReplicas")
              and ref["kind"] == "ReplicaSet" and uid(replica) == ref["uid"]
              and owner["kind"] == "Deployment" and owner["uid"] == uid(deployment), "backend-controller")
        lines = self.kube("-n", MGMT, "logs", name, "-c", "cloud")
        check(uid(self.get("pod", name, MGMT)) == uid(pod), "backend-replaced")
        for encoded in self.database_passwords:
            require_contract(encoded.encode() not in lines and base64.b64decode(encoded, validate=True) not in lines,
                             "database-secret-disclosure")
        startup(lines, self.selected)
        check(self.offline() if self.selected == "database-offline" else self.postgres(), "database-state")
        self.pending = (name, uid(pod))

    def fault(self):
        self.restore = None
        self.group["restoration"] = "pending"
        try:
            self.inject()
            result = self.observe_fault()
            self.group.update(expectedFault=result)
            self.report.save()
            return result
        except BaseException as exc:
            # Restoration can also fail. Keep the primary observation independently.
            if isinstance(exc, Contract):
                self.group.update(origin="cloud-contract", faultReason=str(exc))
            else:
                self.group["faultReason"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "suite-failure"
            raise
        finally:
            try:
                if self.restore:
                    self.restore()
                self.group["restoration"] = "verified" if self.restore else "not-required"
            except BaseException:
                self.group["restoration"] = "failed"
                raise
            finally:
                self.report.save()

    def observe_fault(self):
        case = self.selected
        before = self.heads()
        extra = ("--rollout-timeout", "90s") if case in DATABASE else ()
        args, env = self.initialization(ABSENT if case == "missing-issuer" else ISSUER, extra)
        password = None if case in PREFLIGHT else self.password
        if case in (*INTERRUPT, "storage"):
            with forwarding(self.lab.work, case) as trigger:
                status, output = installer_terminal(args, dict(env, SUITE_CASE=case), password, trigger=trigger)
        else:
            status, output = installer_terminal(args, env, password)
        observed = diagnostic(status, output, DIAGNOSTICS[case], bool(password), case in INTERRUPT)
        delta = b"" if case in ("network", "missing-issuer") else b"HH"
        require_contract(self.heads() == before+delta, "preflight-control")
        if case in PREFLIGHT:
            require_contract(self.inventory() == self.before, "preflight-mutation")
            if case == "conflict":
                require_contract(self.get("secret", VARIABLE, MGMT) == self.conflict, "unsafe-takeover")
            if case == "network":
                check(GUARD not in self.owned()["labels"], "guard-fixture")
        else:
            size = 2 if case in INTERRUPT else 5 if case == "storage" else len(ORDER)
            self.prefix = self.snapshot(size)
            if case == "storage":
                quota_denied(private(self.lab.work/"denial").read_bytes())
                require_contract(not self.get("pvc", "loomspan-history", MGMT), "unexpected-claim")
            if case in DATABASE:
                self.pending_backend()
        return dict(stage="preflight" if case in PREFLIGHT[:2] else "rollout" if case in DATABASE else "bootstrap",
                    installer=observed or "none-interrupted", suiteAdvice=ADVICE[case],
                    observation={"missing-issuer":"issuer-absent", "network":"eligibility-withdrawn",
                                 "conflict":"unowned-unchanged", "storage":"quota-512Mi-denied-1Gi",
                                 "database-offline":"no-endpoints-and-connect-failure",
                                 "invalid-credentials":"healthy-postgres-and-28P01",
                                 "partial":"sigkill-after-owned-create",
                                 "interrupted":"sigkill-after-passphrase-checkpoint"}[case],
                    heads=len(delta), checkpoints=0 if case in PREFLIGHT else size)

    def correction(self):
        check(self.group["restoration"] in ("verified", "not-required")
              and self.owned()["labels"][GUARD] == self.revision[:60]
              and ready(self.get("clusterissuer", ISSUER))
              and self.protected() == self.inputs_before, "correction")
        return dict(action=ADVICE[self.selected], restored=True)

    def retry(self):
        before = self.heads()
        reconcile = self.selected in DATABASE
        if reconcile:
            images = self.lab.release.images
            args, env = self.lab.command("reconcile", "--backend-image", images["backend"],
                                         "--engine-image", images["engine"], "--rollout-timeout", "180s")
            result = subprocess.run(args, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=600)
            status, output = result.returncode, result.stdout+result.stderr
        else:
            args, env = self.initialization()
            check(self.argv == (args, env) and self.files == (
                self.password.read_bytes(), self.config.read_bytes(), self.lab.profile.read_bytes()), "retry-inputs")
            password = self.password if self.selected in PREFLIGHT else None
            status, output = installer_terminal(args, env, password)
        diagnostic(status, output, "Full Cloud is ready. Console URL: https://"+HOST,
                   self.selected in PREFLIGHT)
        require_contract(self.heads() == before+b"HH", "retry-control")
        return dict(operation="reconcile" if reconcile else "initialize", heads=2, ready=True)

    def initialize(self):
        self.inject()
        args, env = self.argv
        before = self.heads()
        status, output = installer_terminal(args, env, self.password)
        diagnostic(status, output, "Full Cloud is ready. Console URL: https://"+HOST, True)
        require_contract(self.heads() == before+b"HH", "initialize-control")
        return dict(ready=True, heads=2)

    def installed(self):
        identity = super().installed()
        snapshot = self.snapshot()
        if hasattr(self, "prefix"):
            preservation(self.prefix, snapshot)
        require_contract(self.protected() == self.inputs_before, "input-drift")
        self.prefix = snapshot
        return identity

    def exercise(self, session):
        with session.scenarios.application(self.selected) as app:
            revision = app.stage(lambda name: pack(name, "A"))
            receipt = app.publish(revision)
            verify(app, "A", receipt)
            if self.selected == "repeat":
                self.group.update(repeat="running")
                self.report.save()
                try:
                    self.group["repeatInitialization"] = self.retry()
                    preservation(self.prefix, self.snapshot())
                    require_contract(self.protected() == self.inputs_before, "input-drift")
                    self.health()
                    require_contract(app.call("history", app.path+"/requests/"+receipt["requestId"]) == receipt,
                                     "receipt-changed")
                    verify(app, "A", receipt)
                    self.group["repeat"] = "verified"
                except BaseException as exc:
                    if isinstance(exc, Contract):
                        self.group["origin"] = "cloud-contract"
                    self.group.update(repeat="failed", repeatReason=str(exc) if isinstance(exc, Contract)
                                      else "repeat-validation")
                    raise
