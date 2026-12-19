"""Disposable authenticated Cloud fixture. All secrets and HTTP stay inside the VM."""
import base64
import json
import os
import re
import subprocess
from pathlib import Path

from .docker import ID, UID, Error, check, ready, valid, wait
from .local import BUSYBOX, HOST, ISSUER

MGMT = "loomspan-management"
ENGINE = "loomspan-engine"
AUTH = "https://test-issuer.default.svc.cluster.local:8443/auth/v1"
APPS = "/api/cloud/v1/applications"
STAGES = ("tools", "network", "administrator", "workloads", "prepare", "sandbox",
          "certificates", "storage", "claims", "database", "issuer", "engine",
          "privileges", "backend", "migrations", "mounts", "connection", "proof", "followup")
DATA = ("packs", "engine-traces", "manual-uploads", "application-history")
CLAIMS = {
    "db": ("default", "app=postgres", ("/var/lib/postgresql/data",)),
    "data": (MGMT, "app=backend", tuple("/var/lib/loomspan/"+name for name in DATA)),
    "traces": (ENGINE, "app.kubernetes.io/name=execution-engine", ("/var/lib/loomspan/engine-traces",))
}
CONFIG = f"""startup:
  mission-timeout-default: 60s
  mission-timeout-maximum: 120s
  issuer: {AUTH}
  supabase-publishable-key: sb_publishable_localfixture
  postgres:
    host: postgres.default.svc
    port: 5432
    database: postgres
    user: loomspan_backend
    tls:
      mode: verify-full
      root-ca-file: /etc/loomspan/postgres/ca.crt
    password-file: /etc/loomspan/postgres/password
"""


def backend_spec(image):
    security = dict(allowPrivilegeEscalation=False, readOnlyRootFilesystem=True,
                    capabilities=dict(drop=["ALL"]))
    data = [dict(name="data", mountPath="/var/lib/loomspan/"+name, subPath=name) for name in DATA]
    workspace = "/var/run/loomspan/saved-analysis"
    volumes = [dict(name="data", persistentVolumeClaim=dict(claimName="data")),
               dict(name="workspace", emptyDir={}), dict(name="config", configMap=dict(name="config"))]
    mounts = [*data, dict(name="workspace", mountPath=workspace),
              dict(name="config", mountPath="/etc/loomspan/config", readOnly=True)]
    for name in ("engine-tls", "retention-server-tls", "console", "variable-encryption",
                 "test-issuer", "postgres"):
        volumes.append(dict(name=name, secret=dict(secretName=name)))
        mounts.append(dict(name=name, mountPath="/etc/loomspan/"+name, readOnly=True))
    env = dict(LOOMSPAN_PUBLIC_ORIGIN="https://"+HOST, LOOMSPAN_RETENTION_LISTEN_ADDRESS=":8081",
               SSL_CERT_FILE="/etc/loomspan/test-issuer/ca.pem",
               LOOMSPAN_SAVED_ANALYSIS_WORKSPACE=workspace+"/workspace")
    common = dict(image=image, imagePullPolicy="Never", securityContext=security)
    history = next(m for m in data if m["subPath"] == "application-history")
    init = dict(name="history", args=["--initialize-history"], volumeMounts=[history], **common)
    cloud = dict(name="cloud", args=["--expect-mission-timeout", "60s", "120s"],
                 env=[dict(name=k, value=v) for k, v in env.items()], volumeMounts=mounts,
                 readinessProbe=dict(httpGet=dict(path="/readyz", port=8080), periodSeconds=2), **common)
    return dict(serviceAccountName="backend", restartPolicy="Never", volumes=volumes,
                securityContext=dict(runAsUser=10001, runAsGroup=10001, fsGroup=10001,
                                     runAsNonRoot=True, seccompProfile=dict(type="RuntimeDefault")),
                initContainers=[init], containers=[cloud])


def connected(logs, engine):
    events = [line for line in logs.decode().splitlines()
              if re.search(r"Engine Console (dis)?connected\b", line)]
    check(events and "Engine Console connected" in events[-1], "engine-disconnected")
    fields = dict(re.findall(r"(\w+)=([^ ]+)", events[-1]))
    check(fields.get("podUID") == engine["metadata"]["uid"]
          and fields.get("podIP") == engine["status"]["podIP"], "engine-stale")
    return valid(fields.get("instanceID", ""), UID)


class Session:
    """Synchronous, guest-only API access for a trusted same-run consumer."""
    def __init__(self, lab, address, ingress=False):
        self.lab, self.address, self.ingress = lab, address, ingress

    def request(self, user, method, path, body=None):
        check(self.lab is not None, "session-closed")
        check(user in ("missing", "invalid", "owner", "nonowner"), "fixture-user")
        payload = dict(method=method, path=path)
        if isinstance(body, bytes):
            check(method == "POST" and re.fullmatch(APPS+r"/u[0-9]+-[a-z0-9-]+/staging", path)
                  and 0 < len(body) <= 1_000_000, "fixture-zip")
            payload.update(archive=base64.b64encode(body).decode())
        elif body is not None:
            payload.update(body=body)
        identity = "ingress-"+user if self.ingress else user
        raw = self.lab.execute("/usr/local/bin/client-api", self.address, identity, data=json.dumps(payload).encode())
        code, _, content = raw.partition(b"\n")
        return int(code), json.loads(content) if content else None

    def proof(self):
        def create(user, expected):
            code, result = self.request(user, "POST", APPS, dict(slug="sales"))
            check(code != 503, "issuer-or-backend-unavailable")
            check(code == expected, "create-"+user)
            return result

        create("missing", 401)
        create("invalid", 401)
        first = create("owner", 201)
        check(isinstance(first, dict) and isinstance(first.get("applicationId"), str), "new-identity")
        app = valid(first["applicationId"], "u[0-9]+-sales")
        check(first.get("namespace") == app and first.get("existing") is False, "new-identity")
        again = create("owner", 200)
        check(isinstance(again, dict) and again.get("applicationId") == again.get("namespace") == app
              and again.get("existing") is True,
              "retry-identity")
        self.application = app
        check(self.status("nonowner")[0] == 404, "private-access")
        return dict(missing=401, invalid=401, owner=201, retry=200, nonowner=404, application=app)

    def status(self, user="owner"):
        return self.request(user, "GET", APPS+"/"+self.application+"/status")


class Fixture:
    persistent_issuer = False
    scenario_grace = False
    checks = None

    def __init__(self, lab):
        self.lab = lab

    def actions(self, consumer):
        lab = self.lab
        actions = dict(database=lambda: lab.database(encrypted=True),
                       engine=lambda: lab.engine_probe(persistent=True, scenario_grace=self.scenario_grace),
                       followup=lambda: self.followup(consumer))
        if self.checks:
            if "network" in self.checks:
                actions["sandbox"] = lambda: self.case("network", lambda: lab.qualify(self.report))
            if {"publication", "recovery"} & self.checks.keys():
                actions["engine"] = lambda: lab.engine_probe(persistent=True, scenario_grace=True, executor=True)
        for name in STAGES:
            if name in actions:
                yield name, actions[name]
            elif hasattr(self, name):
                yield name, getattr(self, name)
            else:
                yield name, getattr(lab, name)

    def tools(self):
        source = Path(__file__).resolve().parents[2]/"loomspan-cloud/platform"
        env = dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"], GOARCH=self.lab.arch,
                   GOOS="linux", CGO_ENABLED="0", GOWORK="off", GOENV="off")
        for name, package in [("issuer", "./deploy/k3s/testissuer"),
                              ("client-api", Path(__file__).resolve().parent/"guestapi/main.go")]:
            dest = self.lab.work/name
            try:
                result = subprocess.run(["go", "build", "-mod=readonly", "-buildvcs=false",
                                         "-o", dest, package], cwd=source, env=env,
                                        capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired):
                raise Error("fixture-toolchain") from None
            check(result.returncode == 0, "fixture-build")
        self.lab.execute("sh", "-ec", "umask 077; cat >/usr/local/bin/client-api; chmod 700 /usr/local/bin/client-api",
                         data=dest.read_bytes())
        return dict(issuer="cloud-testissuer", platform="linux/"+self.lab.arch)

    def claims(self):
        self.lab.encrypted_class()
        for name, (ns, _, _) in CLAIMS.items():
            self.lab.apply("PersistentVolumeClaim", name, dict(storageClassName="suite-encrypted",
                           accessModes=["ReadWriteOnce"], resources=dict(requests=dict(storage="1Gi"))), ns)
        return dict(claims=list(CLAIMS))

    def jwks(self):
        addr = self.lab.get("service", "test-issuer")["spec"]["clusterIP"]
        return valid(self.lab.execute("/usr/local/bin/client-api", addr, "jwks").decode(), ID)

    def issuer(self):
        lab = self.lab
        name = "test-issuer"
        container = dict(name="issuer", image=BUSYBOX, imagePullPolicy="Never",
                         command=["sh", "-ec", "while ! test -f /fixture/start; do sleep 1; done; "
                                  "exec /fixture/tool serve -dir /fixture/state -listen 0.0.0.0:8443"],
                         volumeMounts=[dict(name="fixture", mountPath="/fixture")])
        volume = dict(emptyDir={})
        if self.persistent_issuer:
            lab.execute("install", "-d", "-m", "700", "/etc/loomspan/issuer")
            volume = dict(hostPath=dict(path="/etc/loomspan/issuer", type="Directory"))
        lab.apply("Pod", name, dict(automountServiceAccountToken=False,
                  restartPolicy="Always" if self.persistent_issuer else "Never",
                  volumes=[dict(name="fixture", **volume)], containers=[container]), labels=dict(app=name))
        lab.apply("Service", name, dict(selector=dict(app=name), ports=[dict(port=8443)]))
        wait(lambda: ready(lab.get("pod", name)), "issuer-pod")
        lab.kube("exec", "-i", name, "--", "sh", "-ec", "umask 077; cat >/fixture/tool; "
                 "chmod 700 /fixture/tool; /fixture/tool init -dir /fixture/state -issuer "+AUTH+
                 "; touch /fixture/start", data=(lab.work/"issuer").read_bytes())
        lab.execute("sh", "-ec", "kubectl exec test-issuer -- cat /fixture/state/ca.pem >/run/issuer.pem; "
                    "kubectl -n loomspan-management create secret generic test-issuer "
                    "--from-file=ca.pem=/run/issuer.pem")
        wait(self.jwks, "issuer-trust")
        self.fingerprint = self.jwks()
        return dict(https=True, signingKeyFingerprint=self.fingerprint)

    def backend(self):
        lab = self.lab
        lab.kube("-n", MGMT, "create", "serviceaccount", "backend")
        lab.kube("-n", ENGINE, "create", "role", "watch", "--verb=list,watch", "--resource=pods")
        lab.kube("-n", ENGINE, "create", "rolebinding", "watch", "--role=watch",
                 "--serviceaccount="+MGMT+":backend")
        for name, identity in [
                ("engine-tls", dict(uris=["spiffe://loomspan-cloud/management/backend"],
                                    usages=["client auth"])),
                ("retention-server-tls", dict(dnsNames=["loomspan-retention-api.loomspan-management.svc"],
                                              usages=["server auth"]))]:
            lab.apply("Certificate", name, dict(secretName=name, issuerRef=dict(kind="ClusterIssuer",
                      name=ISSUER), **identity), MGMT, "cert-manager.io/v1")
            wait(lambda: ready(lab.get("certificate", name, MGMT)), "backend-certificate")
        lab.execute("sh", "-ec", r"""
            umask 077
            kubectl get secret database -o 'jsonpath={.data.ca\.crt}' | base64 -d >/run/database.pem
            openssl rand -base64 32 | tr -d '\n' >/run/variable
            kubectl -n loomspan-management create secret generic console --from-file=api-key=/run/probe-key
            kubectl -n loomspan-management create secret generic variable-encryption --from-file=key=/run/variable
            tr -d '\n' </etc/loomspan/backend >/run/db-password
            kubectl -n loomspan-management create secret generic postgres \
                --from-file=password=/run/db-password --from-file=ca.crt=/run/database.pem
        """)
        lab.kube("-n", MGMT, "create", "configmap", "config", "--from-literal=cloud.yaml="+CONFIG)
        lab.apply("Service", "backend", dict(selector=dict(app="backend"), ports=[dict(port=8080)]), MGMT)
        lab.apply("Pod", "backend", backend_spec(lab.release.images["backend"]), MGMT,
                  labels=dict(app="backend"))
        try:
            wait(lambda: ready(lab.get("pod", "backend", MGMT)), "backend-readiness")
        except Error:
            check(b"Cloud startup migration failed" not in self.logs(), "migration-failed")
            raise
        check(b"history database unavailable" not in self.logs(), "history-unavailable")
        return dict(image=lab.release.images["backend"], ready=True)

    def logs(self):
        return self.lab.kube("-n", MGMT, "logs", "backend", "-c", "cloud")

    def migrations(self):
        schema = self.lab.kube("exec", "deployment/postgres", "--", "psql", "-U", "postgres", "-Atc",
            "select max(version_id),bool_and(is_applied),to_regclass('public.cloud_applications') "
            "from public.goose_db_version")
        check(re.fullmatch(rb"[1-9][0-9]*\|t\|cloud_applications", schema.strip()), "migration-schema")
        return dict(goose=int(schema.split(b"|")[0]), applications=True)

    def pod(self, name):
        ns, selector, _ = CLAIMS[name]
        rows = json.loads(self.lab.kube("-n", ns, "get", "pods", "-l", selector, "-ojson"))["items"]
        check(len(rows) == 1 and ready(rows[0]) and
              rows[0]["status"]["containerStatuses"][0]["restartCount"] == 0, "unhealthy-"+name)
        return rows[0]

    def mounts(self):
        self.uids, self.volumes = self.inspect_mounts()
        return dict.fromkeys(CLAIMS, "encrypted-rwo")

    def inspect_mounts(self):
        uids, volumes = {}, {}
        for name, (ns, _, paths) in CLAIMS.items():
            pod = self.pod(name)
            uids[name] = pod["metadata"]["uid"]
            spec = pod["spec"]
            mounts = {m["mountPath"] for m in spec["containers"][0]["volumeMounts"]
                      if m["name"] == name and not m.get("readOnly")}
            check(any(v["name"] == name and v.get("persistentVolumeClaim", {}).get("claimName") == name
                      for v in spec["volumes"]) and mounts == set(paths),
                  "mount-"+name)
            self.lab.verify_volume(name, ns, "rwo")
            volumes[name] = self.lab.get("pvc", name, ns)["spec"]["volumeName"]
        return uids, volumes

    def replace(self):
        from .virtual import VirtualMachine
        lab = self.lab
        env = lab.env
        check(self.checks and self.checks.get("recovery", {}).get("status") == "running"
              and type(env) is VirtualMachine and env.created and env.name == "cloud-"+self.report.id
              and env.state["external"] is False and env.server == lab.server, "requires-disposable")
        env.verify()
        self.health()
        before = dict(pod=self.uids["traces"], instance=self.instance)
        pod = lab.get("pod", "suite-launcher", ENGINE)
        check(pod["metadata"]["uid"] == before["pod"], "engine-stale")
        lab.kube("-n", ENGINE, "delete", "pod", "suite-launcher", "--wait=true", "--timeout=32s")
        lab.start_engine()
        lab.privileges()
        uids, volumes = self.inspect_mounts()
        check(volumes == self.volumes and uids["traces"] != before["pod"]
              and uids == dict(self.uids, traces=uids["traces"]), "replacement-drift")

        def observe():
            engine = self.pod("traces")
            check(engine["metadata"]["uid"] == uids["traces"], "engine-stale")
            return connected(self.logs(), engine)

        wait(observe, "replacement-connection")
        instance = observe()
        check(instance != self.instance and self.jwks() == self.fingerprint, "replacement-identity")
        self.uids, self.instance = uids, instance
        self.health()
        return dict(before=before, after=dict(pod=uids["traces"], instance=instance))

    def case(self, name, action):
        result = self.checks[name]
        result.clear()
        result.update(status="running")
        self.report.save()
        try:
            evidence = action()
            result.update(status="pass")
            return evidence
        except BaseException:
            result.update(status="fail")
            raise
        finally:
            self.report.save()

    def regressions(self, session):
        from .regressions import membership, publication

        def exercise(name):
            with session.scenarios.application(name) as app:
                self.checks[name].update(application=app.app)
                if name == "membership":
                    membership(app)
                else:
                    publication(app, self if name == "recovery" else None)

        for name in self.checks:
            if name != "network":
                self.case(name, lambda: exercise(name))

    def observe(self):
        pods = {name: self.pod(name) for name in CLAIMS}
        check({k: v["metadata"]["uid"] for k, v in pods.items()} == self.uids, "pod-replaced")
        return connected(self.logs(), pods["traces"])

    def connection(self):
        wait(self.observe, "engine-connection")
        self.instance = self.observe()
        return dict(instance=self.instance, pod=self.uids["traces"], probe="console-mtls")

    def health(self):
        check(self.observe() == self.instance, "engine-replaced")
        check(self.jwks() == self.fingerprint, "issuer-changed")

    def session(self):
        return Session(self.lab, self.lab.get("service", "backend", MGMT)["spec"]["clusterIP"])

    def proof(self):
        evidence = self.session().proof()
        self.application = evidence["application"]
        return evidence

    def followup(self, consumer):
        self.health()
        session = self.session()
        session.application = self.application
        try:
            code, body = session.status()
            check(code == 200 and isinstance(body, dict) and body.get("applicationId") == self.application,
                  "owner-status")
            if consumer is not None:
                try:
                    from .scenarios import Scenarios
                    with Scenarios(session, self.report, self.steps, self.application) as session.scenarios:
                        consumer(session)
                except Exception:
                    raise Error("consumer-failed") from None
        finally:
            session.lab = None
        self.health()
        return dict(owner=200, consumer=consumer is not None)
