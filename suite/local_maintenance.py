"""Maintenance of a single installed Cloud application on a disposable guest."""
import json
import subprocess
from secrets import token_hex
from urllib.parse import urlencode

from .cloud import uid
from .docker import Error, ID, check, ready, valid, wait
from .local import BUSYBOX
from .local_install import CONFIG, ENGINE, HOST, MGMT, InstalledFixture
from .local_retry import diagnostic
from .regressions import pack
from .release import private
from .scenarios import poll

ACTIONS = {"reconcile": ("reconcile-1", "reconcile-2"),
           "settings": ("settings", "settings-reconcile"),
           "backend": ("backend",), "engine": ("engine",), "reboot": ("reboot",)}
ROLES = {"backend": (MGMT, "loomspan-cloud"), "engine": (ENGINE, "execution-engine")}
LIMITS = ("manualUploads", "retainedEngineTraces", "eligiblePackHistory")


def sequence(case):
    check(case in (*ACTIONS, "all"), "invalid-selection")
    return ("network", "baseline", *(step for key, steps in ACTIONS.items()
                                     if case in ("all", key) for step in steps))


def selection_from(path):
    try:
        cfg = json.loads(private(path).read_bytes())
        check(isinstance(cfg, dict) and set(cfg) == {"source", "candidate", "case"}
              and cfg["source"] == "checkout" and isinstance(cfg["candidate"], str), "invalid-selection")
        valid(cfg["candidate"], "[a-f0-9]{32}")
        sequence(cfg["case"])
        return cfg
    except (OSError, ValueError):
        raise Error("maintenance-config") from None


def history(app):
    rows, seen, query = {}, set(), ""
    for _ in range(10):
        page = app.call("history", app.path+"/invocation-history"+query)
        for row in page["entries"]:
            nonce = row["arguments"]["text"]
            check(nonce not in rows and row["skill"] == "echo" and row["interface"] == "REST"
                  and row["email"] == "owner@example.test" and row["at"]
                  and row["routingDecision"] == "Engine selected", "history-entry")
            rows[nonce] = row
        cursor = page["nextCursor"]
        if cursor is None:
            return rows
        check(isinstance(cursor, str) and cursor and cursor not in seen, "history-cursor")
        seen.add(cursor)
        query = "?"+urlencode(dict(cursor=cursor))
    raise Error("history-pages")


def limits(app):
    data = app.call("quotas", app.path+"/quotas", role="nonowner")
    return {k: valid(data[k]["effectiveLimitBytes"], "[0-9]+") for k in LIMITS}


class Persistence:
    """Keep sensitive baselines in memory only."""
    def __init__(self, app):
        self.app = app
        self.rows = {}
        self.sessions = set()
        self.value = token_hex(24)
        app.call("grant", app.path+"/members", dict(email="nonowner@example.test", role="Manager"),
                 method="PUT", codes=(204,))
        app.call("variable", app.path+"/variables", dict(name="suite.release", value=self.value),
                 method="PUT", codes=(204,))
        self.revision = app.stage(lambda name: pack(name, "{$var: suite.release}"))
        self.receipt = app.publish(self.revision)
        self.limits = limits(app)

    def verify(self):
        app = self.app
        app.control()
        for _ in poll(120):
            status = app.call("restore", app.path+"/status")
            check(status["applicationId"] == app.app and status["latestOperation"] == self.receipt, "restore")
            if status["servingStatus"] == "serving":
                break
            check(status["servingStatus"] == "temporarily_unavailable", "restore")
        members = app.call("members", app.path+"/members")["members"]
        check(sorted((m["email"], m["role"]) for m in members) ==
              [("nonowner@example.test", "Manager"), ("owner@example.test", "Owner")], "membership")
        variables = app.call("variables", app.path+"/variables", role="nonowner")["variables"]
        check(variables == [dict(name="suite.release", configured=True)]
              and variables[0]["configured"] is True, "variables")
        check(limits(app) == self.limits, "quota-drift")
        check(app.call("receipt", app.path+"/requests/"+self.receipt["requestId"]) == self.receipt, "receipt")
        staged = app.call("staged", app.path+"/packs")["staged"]
        check(len(staged) == 1 and staged[0]["current"] is True
              and staged[0]["stagedRevisionId"] == self.revision, "revision-drift")
        app.current(self.receipt)
        check(history(app) == self.rows, "history-loss")
        nonce = token_hex(16)
        session, _ = app.invoke("echo", dict(text=nonce), self.value+"/"+nonce)
        check(session not in self.sessions, "session-reuse")
        self.sessions.add(session)
        app.current(self.receipt)
        for _ in poll():
            rows = history(app)
            if nonce in rows:
                check(rows[nonce]["arguments"] == dict(text=nonce)
                      and rows == {**self.rows, nonce: rows[nonce]}, "history-drift")
                self.rows = rows
                break
            check(rows == self.rows, "history-loss")
        return dict(application=app.app, manager=True, variable=True, history=len(rows),
                    firstInvocation=True, limits=self.limits, **{k: app.step[k] for k in
                    ("revision", "request", "version")})


def compare(old, new, action):
    reboot = action == "reboot"
    check((new["boot"] != old["boot"]) == reboot, "boot-drift")
    check((new["instance"] != old["instance"]) == (reboot or action == "engine"), "instance-drift")
    for role in ROLES:
        before, after = old[role], new[role]
        if reboot or action == role:
            check(after["container"] != before["container"] and
                  (reboot or after["pod"] != before["pod"]), "stale-process")
        else:
            check(after == before, "unexpected-restart")


class MaintenanceFixture(InstalledFixture):
    persistent_issuer = True

    def workload(self, role):
        ns, name = ROLES[role]
        pods = self.get("pods", namespace=ns, selector="app.kubernetes.io/name="+name)
        check(len(pods) == 1 and ready(pods[0]), "workload-not-ready")
        return pods[0]

    def inspect(self):
        identity = super().inspect()
        for role, (ns, name) in ROLES.items():
            record = identity["workloads"][role]
            pod = self.workload(role)
            check(uid(pod) == record["pod"], "workload-stale")
            record["controller"] = self.controller(pod, record["deployment"], ns, name)
            status, = pod["status"]["containerStatuses"]
            count = status["restartCount"]
            check(type(count) is int and count >= 0 and status["state"]["running"], "runtime")
            record.update(container=valid(status["containerID"], "containerd://"+ID), restarts=count)
        return identity

    def private_state(self):
        self.lab.verify_volume("db", "default", "rwo")
        pvc = self.get("pvc", "db", "default")
        name = pvc["spec"]["volumeName"]
        pv = self.get("pv", name)
        volume = self.get("volumes.longhorn.io", name, "longhorn-system")
        check(pv["spec"]["claimRef"]["uid"] == uid(pvc) and pv["spec"]["csi"]["volumeHandle"] == name
              and pvc["status"]["phase"] == pv["status"]["phase"] == "Bound", "database-binding")
        secrets = {}
        for ns in (MGMT, ENGINE, "default", "cert-manager"):
            for secret in self.get("secrets", namespace=ns):
                secrets[ns, secret["metadata"]["name"]] = (uid(secret), secret.get("data"))
        return (uid(pvc), uid(pv), uid(volume), secrets, self.config.read_bytes(),
                self.password.read_bytes(), self.lab.profile.read_bytes())

    def snapshot(self, action):
        current = self.inspect()
        fields = ("pod", "container", "restarts")
        runtime = {role: {key: obj[key] for key in fields} for role, obj in current["workloads"].items()}
        expected = {r: dict(obj, **runtime[r]) for r, obj in self.identity["workloads"].items()}
        check(current == dict(self.identity, workloads=expected), "installation-drift")
        self.identity = current
        wait(self.observe, "connection-timeout")
        self.instance = self.observe()
        check(self.jwks() == self.fingerprint, "issuer-changed")
        runtime.update(instance=self.instance, boot=self.lab.env.boot_id())
        compare(self.previous, runtime, action)
        check(self.private_state() == self.original, "credentials-or-storage")
        self.settings_file(action)
        return runtime

    def settings_file(self, action, edit=None):
        self.disposable(action)
        name = "suite-config-"+token_hex(6)
        mount = dict(name="data", mountPath="/config", subPath="config", readOnly=edit is None)
        container = dict(name="writer", image=BUSYBOX, imagePullPolicy="Never",
                         securityContext=dict(allowPrivilegeEscalation=False, readOnlyRootFilesystem=True,
                                              capabilities=dict(drop=["ALL"], add=[] if edit is None else ["CHOWN"]),
                                              seccompProfile=dict(type="RuntimeDefault")),
                         command=["sleep", "120"], volumeMounts=[mount])
        spec = dict(automountServiceAccountToken=False, restartPolicy="Never", containers=[container],
                    terminationGracePeriodSeconds=1,
                    volumes=[dict(name="data", persistentVolumeClaim=dict(claimName="loomspan-data"))])
        payload = dict(apiVersion="v1", kind="Pod", metadata=dict(name=name, namespace=MGMT), spec=spec)
        pod = json.loads(self.kube("create", "-f", "-", "-ojson", data=json.dumps(payload).encode()))
        identity = uid(pod)
        try:
            wait(lambda: ready(self.get("pod", name, MGMT)), "config-mount")
            check(uid(self.get("pod", name, MGMT)) == identity, "config-identity")
            args = ("-n", MGMT, "exec", "-i", name, "--", "sh", "-ec")
            read = ('cd /config; test ! -L cloud.yaml; '
                    'test "$(stat -c %u:%g:%a cloud.yaml)" = 0:10001:640; cat cloud.yaml')
            check(self.kube(*args, read) == self.expected, "config-drift")
            if edit is not None:
                self.disposable("settings")
                self.kube(*args, 'cd /config; umask 077; file=$(mktemp ./settings.XXXXXX); '
                          'cat >"$file"; chown 0:10001 "$file"; chmod 0640 "$file"; mv "$file" cloud.yaml',
                          data=edit)
                check(self.kube(*args, read) == edit, "config-write")
                self.expected = edit
        finally:
            self.disposable(action)
            self.remove(MGMT, name, identity)
            wait(lambda: self.get("pod", name, MGMT) is None, "config-cleanup")

    def remove(self, ns, name, identity):
        options = dict(apiVersion="v1", kind="DeleteOptions", preconditions=dict(uid=identity))
        self.kube("delete", "--raw=/api/v1/namespaces/"+ns+"/pods/"+name, "-f", "-",
                  data=json.dumps(options).encode())

    def change(self):
        state = self.state
        target = "12345678" if state.limits["manualUploads"] != "12345678" else "87654321"
        edit = self.expected + ("reloadable:\n  application-overrides:\n    "+state.app.app+
                                ":\n      manual-upload-bytes: "+target+"\n").encode()
        self.settings_file("settings", edit)
        updated = dict(state.limits, manualUploads=target)
        for _ in poll():
            observed = limits(state.app)
            if observed == updated:
                state.limits = updated
                return
            check(observed == state.limits, "quota-drift")

    def reconcile(self):
        lab = self.lab
        before = lab.execute("cat", "/run/heads")
        images = lab.release.images
        args, env = lab.command("reconcile", "--backend-image", images["backend"],
                                "--engine-image", images["engine"], "--rollout-timeout", "180s")
        result = subprocess.run(args, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=600)
        diagnostic(result.returncode, result.stdout+result.stderr, "Full Cloud is ready. Console URL: https://"+HOST)
        check(lab.execute("cat", "/run/heads") == before+b"HH", "reconcile-control")

    def replace_role(self, role):
        ns, name = ROLES[role]
        old = self.identity["workloads"][role]
        self.disposable(role)
        pod = self.workload(role)
        check(uid(pod) == old["pod"] and self.controller(pod, old["deployment"], ns, name)
              == old["controller"], "stale-target")
        self.disposable(role)
        self.remove(ns, valid(pod["metadata"]["name"], name+"-[a-z0-9-]+"), uid(pod))
        wait(lambda: uid(self.workload(role)) != old["pod"], "replacement-timeout")

    def reboot(self):
        self.disposable("reboot")
        lab = self.lab
        check(lab.env.boot_id() == self.previous["boot"], "boot-drift")
        lab.execute("systemd-run", "--on-active=3s", "/usr/bin/systemctl", "reboot")
        for _ in poll(300, 5):
            try:
                if lab.env.boot_id() != self.previous["boot"]:
                    break
            except Error:
                continue  # SSH goes away during shutdown.
        wait(lab.env.verify, "guest-recovery")
        self.disposable("reboot")
        lab.execute("sh", "-ec", r"""
            umask 077
            cp /etc/loomspan/issuer/state/ca.pem /run/issuer.pem
            kubectl -n cert-manager get secret root -o 'jsonpath={.data.tls\.crt}' | base64 -d >/run/ingress.pem
        """)
        self.receiver()
        wait(lambda: lab.execute("systemctl", "is-active", "suite-control"), "control-recovery")
        wait(self.jwks, "issuer-recovery")
        check(self.jwks() == self.fingerprint, "issuer-changed")
        for _ in poll(360, 5):
            try:
                if all(self.workload(role)["status"]["containerStatuses"][0]["containerID"]
                       != self.previous[role]["container"] for role in ROLES):
                    break
            except (Error, KeyError, IndexError):
                continue
        self.ingress_trust()

    def transition(self, action, app):
        result = self.checks[action]
        app.operation = "ownership"
        self.disposable(action)
        if action == "baseline":
            self.expected = CONFIG.encode()
            self.original = self.private_state()
            self.previous = dict(instance=self.instance, boot=self.lab.env.boot_id())
            for role, record in self.identity["workloads"].items():
                self.previous[role] = {k: record[k] for k in ("pod", "container", "restarts")}
            self.state = Persistence(app)
        else:
            app.operation = "preconditions"
            if action in ROLES or action == "reboot":
                self.health()
            check(self.lab.env.boot_id() == self.previous["boot"], "boot-drift")
            check(self.private_state() == self.original, "credentials-or-storage")
            result.update(before=self.previous)
            self.report.save()
            app.operation = action
            if action in ROLES:
                self.replace_role(action)
            elif action == "reboot":
                self.reboot()
            elif action == "settings":
                self.change()
            else:
                self.reconcile()
                result.update(heads=2)
        app.operation = "snapshot"
        self.previous = self.snapshot(action)
        result.update(after=self.previous, credentials=True, storage=True, guarded=True, settings=True)
        result.update(self.state.verify())

    def exercise(self, session):
        with session.scenarios.application("maintenance") as app:
            for action in self.checks:
                if action == "network":
                    continue
                try:
                    self.case(action, lambda: self.transition(action, app))
                except BaseException as exc:
                    result = self.checks[action]
                    result["reason"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else app.operation
                    if isinstance(exc, Error) and str(exc) in (
                            "installation-drift", "credentials-or-storage", "issuer-changed", "instance-drift",
                            "boot-drift", "stale-process", "unexpected-restart", "config-drift", "config-write",
                            "config-mount", "connection-timeout", "timeout", "command-failed",
                            "guest-recovery", "issuer-recovery", "control-recovery", "history-loss",
                            "reconcile-control", "unexpected-readiness", "unexpected-installer-output"):
                        result.update(detail=str(exc))
                    raise
