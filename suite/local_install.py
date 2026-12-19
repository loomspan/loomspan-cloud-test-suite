"""Packaged installer on an owned, disconnected single-node VM."""
import base64
import json
import os
import re
import subprocess
from pathlib import Path
from secrets import token_hex

from .authenticated import CONFIG, ENGINE, MGMT, Fixture, Session, connected
from .cloud import GUARD, POLICY, Target, probe_failure, terminal, uid
from .docker import Error, check, ready, valid, wait
from .local import HOST, ISSUER
from .local_images import workloads
from .release import digest
from .virtual import VirtualMachine

CONTROL = "control.suite.test"
STAGES = ("tools", "network", "prepare", "issuer", "ingress", "certificates",
          "control", "workloads", "administrator", "storage", "database", "inputs", "check",
          "verify-nodes", "promotion", "initialize", "installed", "migrations",
          "connection", "proof", "isolation", "followup")


class InstalledFixture(Fixture):
    host, issuer = HOST, ISSUER
    get = Target.get
    trace_projection = Target.trace_projection

    def actions(self, consumer):
        lab = self.lab
        actions = {"issuer": super().issuer,
                   "network": lambda: lab.network(CONTROL),
                   "verify-nodes": self.verify,
                   "isolation": lambda: self.case("network", self.isolation),
                   "followup": lambda: self.followup(consumer)}
        for stage in STAGES:
            yield stage, actions.get(stage) or getattr(self, stage, None) or getattr(lab, stage)

    def isolation(self):
        # Installed egress selects every engine Pod, including ordinary controls.
        ns = "suite-isolation"
        self.lab.apply("Namespace", ns, {}, None, labels={"pod-security.kubernetes.io/enforce": "restricted"})
        return self.lab.qualify(self.report, ns)

    def workloads(self):
        return workloads(self.lab)

    def control(self):
        lab = self.lab
        source = Path(__file__).parent.resolve()/"control/main.go"
        dest = lab.work/"control"
        subprocess.run(["go", "build", "-o", dest, source], capture_output=True, check=True,
                       timeout=120, cwd=lab.work, env=dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"],
                       GOTOOLCHAIN="local", CGO_ENABLED="0", GOPROXY="off", GOENV="off", GOWORK="off"))
        lab.apply("Certificate", "control", dict(secretName="control", dnsNames=[CONTROL],
                  usages=["server auth"], issuerRef=dict(kind="ClusterIssuer", name=ISSUER)),
                  "default", "cert-manager.io/v1")
        wait(lambda: ready(lab.get("certificate", "control")), "control-certificate")
        lab.execute("sh", "-ec", r"""
            umask 077
            cat >/usr/local/bin/suite-control
            chmod 700 /usr/local/bin/suite-control
        """, data=dest.read_bytes())
        self.receiver()
        lab.kube("-n", "kube-system", "create", "configmap", "coredns-custom",
                 "--from-literal=control.server="+CONTROL+":53 {\n hosts {\n 11.0.0.7 "+CONTROL+"\n }\n}")
        lab.kube("-n", "kube-system", "rollout", "restart", "deployment/coredns")
        wait(lambda: b"11.0.0.7" in lab.kube("exec", "deployment/suite-controls", "--",
             "nslookup", CONTROL+"."), "control-dns")
        lab.execute("systemctl", "is-active", "suite-control")
        return dict(address="11.0.0.7", host=CONTROL, simulated=True, gateway="10.55.0.2",
                    binaries={k: digest((lab.work/k).read_bytes()) for k in ("issuer", "client-api", "control")})

    def receiver(self):
        self.lab.execute("sh", "-ec", r"""
            umask 077
            kubectl get secret control -o 'jsonpath={.data.ca\.crt}' | base64 -d >/run/control.pem
            kubectl get secret control -o 'jsonpath={.data.tls\.key}' | base64 -d >/run/control.key
            kubectl get secret control -o 'jsonpath={.data.tls\.crt}' | base64 -d >/run/control.crt
            # A separate, isolated gateway. Only private addresses on the node.
            ip netns add receiver
            ip link add suite0 type veth peer name gateway netns receiver
            ip addr add 10.55.0.1/30 dev suite0
            ip link set suite0 up
            ip -n receiver addr add 10.55.0.2/30 dev gateway
            ip -n receiver link set gateway up
            ip -n receiver link set lo up
            ip -n receiver addr add 11.0.0.7/32 dev lo
            ip -n receiver route add 10.42.0.0/16 via 10.55.0.1
            ip route add default via 10.55.0.2 table 77
            ip rule add to 11.0.0.7/32 lookup 77
            systemd-run --unit=suite-control /usr/bin/ip netns exec receiver /usr/local/bin/suite-control
        """)

    def administrator(self):
        evidence = self.lab.administrator()
        self.revision = evidence["revision"]
        return evidence

    def database(self):
        lab = self.lab
        # The installer leaves Longhorn replica count to the storage operator.
        replicas = json.dumps(dict(value=json.dumps(dict(v1="1", v2="1"))))
        lab.kube("-n", "longhorn-system", "patch", "settings.longhorn.io", "default-replica-count",
                 "--type=merge", "-p", replicas)
        lab.encrypted_class()
        lab.apply("PersistentVolumeClaim", "db", dict(storageClassName="suite-encrypted",
                  accessModes=["ReadWriteOnce"], resources=dict(requests=dict(storage="1Gi"))))
        evidence = lab.database(encrypted=True)
        lab.verify_volume("db", "default", "rwo")
        return dict(evidence, encrypted=True, dependencies=lab.dependencies, longhornReplicas=1)

    def operator_secrets(self):
        lab = self.lab
        lab.apply("Certificate", "ingress", dict(secretName="ingress", dnsNames=[HOST],
                  usages=["server auth"], issuerRef=dict(kind="ClusterIssuer", name=ISSUER)),
                  MGMT, "cert-manager.io/v1")
        wait(lambda: ready(lab.get("certificate", "ingress", MGMT)), "ingress-certificate")
        lab.execute("sh", "-ec", r"""
            umask 077
            kubectl get secret database -o 'jsonpath={.data.ca\.crt}' | base64 -d >/run/database.pem
            kubectl -n cert-manager get secret root -o 'jsonpath={.data.tls\.crt}' | base64 -d >/run/ingress.pem
            tr -d '\n' </etc/loomspan/backend >/run/db-password
            kubectl -n loomspan-management create secret generic postgres \
                --from-file=password=/run/db-password --from-file=ca.crt=/run/database.pem
        """)
        self.password = lab.work/"passphrase"

    def inputs(self):
        self.operator_secrets()
        lab = self.lab
        self.config = lab.work/"initial.yaml"
        for path, data in [(self.password, token_hex(32)), (self.config, CONFIG)]:
            path.touch(mode=0o600, exist_ok=False)
            path.write_text(data)
        return dict(config=digest(CONFIG.encode()), origin="https://"+HOST, issuer=ISSUER)

    def check(self):
        observations, status = self.lab.check()
        return observations, status or int(len(observations) != 9 or set(observations.values()) != {"verified"})

    def verify(self, previous=b""):
        lab = self.lab
        result = lab.installer("verify-nodes")
        if result.returncode:
            probe_failure(result.stderr, [lab.node["name"]])
            raise Error("verify-nodes")
        self.label = GUARD+"="+self.revision[:60]
        check(result.stdout.decode().splitlines() == ["Context: default",
              "Verified candidates. Administrator eligibility label "+self.label], "eligibility")
        check(lab.execute("cat", "/run/heads") == previous+b"HH", "control-head")
        return dict(revision=self.revision, https="simulated", heads=2, guarded=True)

    def pin(self):
        lab = self.lab
        lab.env.verify()
        node = lab.get("node", lab.node["name"])
        check(uid(node) == lab.node["uid"] and ready(node), "node-identity")
        return [node]

    def promotion(self):
        meta = self.pin()[0]["metadata"]
        check(GUARD not in meta["labels"], "premature-promotion")
        self.lab.kube("label", "node", self.lab.node["name"], self.label,
                      "--resource-version="+valid(meta["resourceVersion"], r"\d+"))
        check(self.pin()[0]["metadata"]["labels"][GUARD] == self.revision[:60], "promotion")
        return dict(label=self.label)

    def initialization(self, issuer=ISSUER, extra=()):
        lab = self.lab
        return lab.command("initialize", "--hostname", HOST, "--cluster-issuer", issuer,
                     "--ingress-tls-secret", "ingress", "--postgres-secret", "postgres",
                     "--postgres-ca-key", "ca.crt", "--initial-config", self.config,
                     "--capacity", "1Gi", "--history-capacity", "1Gi",
                     "--backend-image", lab.release.images["backend"],
                     "--engine-image", lab.release.images["engine"], *extra)

    def initialize(self):
        lab = self.lab
        args, env = self.initialization()
        status, output = terminal(args, env, self.password)
        check(status == 0 and output.strip().endswith(
            ("Full Cloud is ready. Console URL: https://"+HOST).encode()), "deployment-incomplete")
        check(lab.execute("cat", "/run/heads") == b"HHHH", "initialize-control")
        return dict(ready=True, heads=2, hostname=HOST)

    def kube(self, *args, **kwargs):
        return self.lab.kube(*args, **kwargs)

    def installer(self, operation):
        check(operation == "render-egress", "unexpected-operation")
        result = self.lab.installer(operation)
        check(result.returncode == 0, "render-egress")
        return result.stdout

    def handler(self, name):
        from .guest_checks import fingerprint
        check(self.lab.get("runtimeclass", "loomspan-guard")["handler"] == "loomspan-guard"
              and fingerprint(self.lab) == self.revision, "guard-changed")

    def network_policies(self):
        def app(name):
            return dict(matchLabels={"app.kubernetes.io/name": name})

        def allow(ns, name, port):
            source = dict(namespaceSelector=dict(matchLabels={"kubernetes.io/metadata.name": ns}),
                          podSelector=app(name))
            return {"from": [source], "ports": [dict(protocol="TCP", port=port)]}

        expected = {
            "loomspan-engine-api-ingress": dict(podSelector=app("execution-engine"),
                policyTypes=["Ingress"], ingress=[allow(MGMT, "loomspan-cloud", 8443)]),
            "loomspan-management-default-deny": dict(podSelector={}, policyTypes=["Ingress"]),
            "loomspan-backend-ingress": dict(podSelector=app("loomspan-cloud"), policyTypes=["Ingress"],
                ingress=[allow("kube-system", "traefik", 8080), allow(MGMT, "loomspan-retention", 8081)])}
        return Target.network_policies(self, expected)

    def credentials(self, installation):
        state = self.get("configmap", "loomspan-storage-state", MGMT)
        record = json.loads(state["data"]["bootstrap.json"])
        entries = {item["Name"]: item.get("UID") for item in record["Entries"]}
        expected = dict(Namespaces={ns: uid(self.get("namespace", ns)) for ns in [MGMT, ENGINE]},
                        ConfigDigest=digest(CONFIG.encode()), Issuer=ISSUER, Hostname=HOST,
                        Image=getattr(self, "bootstrap_image", self.release.images["backend"]), IngressSecret="ingress",
                        PostgresSecret="postgres", PasswordKey="password", CAKey="ca.crt",
                        Capacity="1Gi", HistoryCapacity="1Gi")
        if hasattr(self, "recovered"):
            expected.update(ConfigDigest="", Recovery=self.recovered,
                            Capacity=self.recovered["Shared"]["Capacity"],
                            HistoryCapacity=self.recovered["History"]["Capacity"])
        check(record["Version"] == 1 and record["Complete"] is True and state["immutable"] is True
              and uid(state) == installation and record["Inputs"] == expected
              and len(entries) == len(record["Entries"]), "bootstrap-record")

        def owned(kind, name, ns=MGMT):
            obj = self.get(kind, name, ns)
            check(obj["immutable"] is True and not obj["metadata"].get("deletionTimestamp")
                  and obj["metadata"]["annotations"]["loomspan.io/storage-bootstrap"] == installation
                  and uid(obj) == entries[ns+"/"+kind+"/"+name], "credential-owner")
            if kind == "configmap":
                return obj["data"]
            check(obj["type"] == "Opaque", "credential-type")
            return {k: base64.b64decode(v, validate=True) for k, v in obj["data"].items()}

        check(owned("secret", "loomspan-volume-passphrase") ==
              dict(CRYPTO_KEY_VALUE=self.password.read_bytes(), CRYPTO_KEY_PROVIDER=b"secret"),
              "storage-credential")
        variable = owned("secret", "loomspan-variable-encryption-key")
        raw = base64.b64decode(variable["key"], validate=True)
        check(len(raw) == 32 and variable == dict(key=base64.b64encode(raw)), "variable-credential")
        console = owned("secret", "loomspan-console-api-key")
        key = console["api-key"]
        check(re.fullmatch(rb"[0-9a-f]{64}", key) and len(console) == 1
              and console == owned("secret", "loomspan-console-api-key", ENGINE)
              and owned("configmap", "loomspan-console-key-initialized") ==
              dict(version="1", keySHA256=digest(key)), "console-credential")

    def controller(self, pod, deployment, ns=ENGINE, name="execution-engine"):
        def owner(child, kind):
            ref, = [r for r in child["metadata"]["ownerReferences"] if r.get("controller")]
            check(ref["kind"] == kind and ref["apiVersion"] == "apps/v1", "controller")
            return ref

        ref = owner(pod, "ReplicaSet")
        rs = self.get("replicaset", ref["name"], ns)
        parent = owner(rs, "Deployment")
        check(uid(rs) == ref["uid"] and not rs["metadata"].get("deletionTimestamp")
              and parent["uid"] == deployment and parent["name"] == name, "controller")
        return uid(rs)

    def engine(self):
        pods = self.get("pods", namespace=ENGINE, selector="app.kubernetes.io/name=execution-engine")
        check(len(pods) == 1 and ready(pods[0]), "engine-not-ready")
        return pods[0]

    def inspect(self):
        identity = Target.health(self)
        self.credentials(identity["installation"])
        self.bindings(identity["installation"])
        for role, ns, name in [("engine", ENGINE, "execution-engine"), ("backend", MGMT, "loomspan-cloud")]:
            obj = self.get("deployment", name, ns)
            check(uid(obj) == identity["workloads"][role]["deployment"]
                  and obj["status"]["observedGeneration"] == obj["metadata"]["generation"]
                  and not obj["metadata"].get("deletionTimestamp"), "stale-deployment")
        pod = self.engine()
        engine = identity["workloads"]["engine"]
        check(uid(pod) == engine["pod"], "engine-stale")
        engine["controller"] = self.controller(pod, engine["deployment"])
        name = pod["metadata"]["name"]
        marker = self.lab.kube("-n", ENGINE, "exec", name, "--", "cat", "/sys/class/net/lo/ifalias")
        check(marker.decode().strip() == self.revision, "engine-marker")
        identity["privileges"] = self.lab.privileges(name)
        return identity

    def bindings(self, installation):
        state = self.get("configmap", "loomspan-storage-state", MGMT)
        entries = {item["Name"]: item for item in json.loads(state["data"]["bootstrap.json"])["Entries"]}
        check(uid(state) == installation and uid(self.get("networkpolicy", POLICY, ENGINE)) ==
              entries[ENGINE+"/networkpolicy/"+POLICY]["UID"], "policy-binding")
        for stage, ns, claim, mode in [("history", MGMT, "loomspan-history", "ReadWriteOnce"),
                                       ("shared", MGMT, "loomspan-data", "ReadWriteMany"),
                                       ("trace", ENGINE, "loomspan-engine-traces", "ReadWriteMany")]:
            pvc = self.get("pvc", claim, ns)
            pv = self.get("pv", pvc["spec"]["volumeName"])
            spec = pv["spec"]
            facts = entries[stage+" binding"]["Facts"]
            check(uid(pvc) == facts["claimUID"] == entries[ns+"/pvc/"+claim]["UID"]
                  and uid(pv) == facts["pvUID"] and spec["claimRef"]["name"] == claim
                  and spec["claimRef"]["namespace"] == ns and spec["persistentVolumeReclaimPolicy"] == "Retain"
                  and pvc["spec"]["accessModes"] == spec["accessModes"] == [mode], "storage-binding")
            if stage == "trace":
                check(uid(pv) == entries["pv/loomspan-engine-traces"]["UID"], "trace-binding")
                continue
            quantities = ("1Gi",)
            if hasattr(self, "recovered"):
                source = self.recovered[stage.title()]
                check(source["Capacity"] == "1073741824"
                      and spec["csi"]["volumeHandle"] == facts["volumeHandle"] == source["Handle"]
                      and facts["volumeUID"] == source["UID"], "recovered-binding")
                quantities += (source["Capacity"],)
            check(spec["capacity"]["storage"] == facts["capacity"] in quantities
                  and all(spec["csi"][ref] == dict(namespace=MGMT, name="loomspan-volume-passphrase")
                          for ref in ("nodeStageSecretRef", "nodePublishSecretRef", "nodeExpandSecretRef")),
                  "storage-key-reference")

    def installed(self):
        lab = self.lab
        self.profile = json.loads(lab.profile.read_bytes())
        self.nodes = {lab.node["name"]: dict(arch=lab.arch)}
        self.cluster = lab.env.verify()["cluster"]
        self.release = lab.release
        self.identity = self.inspect()
        self.address = self.get("service", "traefik", "kube-system")["spec"]["clusterIP"]
        self.ingress_trust()
        return self.identity

    def ingress_trust(self):
        def handshake(ca, host):
            return self.lab.execute("openssl", "s_client", "-brief", "-connect", self.address+":443",
                                    "-servername", HOST, "-verify_hostname", host, "-verify_return_error",
                                    "-CAfile", "/run/"+ca+".pem", timeout=10)

        wait(lambda: handshake("ingress", HOST) is not None, "ingress-trust")
        for ca, host in [("issuer", HOST), ("ingress", CONTROL)]:
            try:
                handshake(ca, host)
            except Error as exc:
                check(str(exc) == "command-failed", "ingress-verification")
            else:
                raise Error("ingress-trusted-wrong-peer")
        handshake("ingress", HOST)

    def logs(self):
        return self.lab.kube("-n", MGMT, "logs", "deployment/loomspan-cloud", "-c", "cloud")

    def observe(self):
        engine = self.engine()
        check(uid(engine) == self.identity["workloads"]["engine"]["pod"], "engine-stale")
        return connected(self.logs(), engine)

    def connection(self):
        wait(self.observe, "engine-connection")
        self.instance = self.observe()
        return dict(instance=self.instance, probe="console-mtls")

    def health(self):
        check(self.inspect() == self.identity and self.observe() == self.instance
              and self.jwks() == self.fingerprint, "installation-drift")

    def session(self):
        return Session(self.lab, self.address, ingress=True)

    def disposable(self, case):
        lab = self.lab
        env = lab.env
        check(self.checks.get(case, {}).get("status") == "running" and type(env) is VirtualMachine
              and env.created and env.name == "cloud-"+self.report.id and env.state["external"] is False
              and env.server == lab.server, "requires-disposable")
        env.verify()

    def replace(self):
        self.disposable("recovery")
        lab = self.lab
        env = lab.env
        self.health()
        old = self.identity["workloads"]["engine"]
        pod = self.engine()
        check(uid(pod) == old["pod"] and self.controller(pod, old["deployment"]) == old["controller"],
              "engine-stale")
        name = valid(pod["metadata"]["name"], "execution-engine-[a-z0-9-]+")
        env.verify()
        options = dict(apiVersion="v1", kind="DeleteOptions", preconditions=dict(uid=uid(pod)))
        lab.kube("delete", "--raw=/api/v1/namespaces/"+ENGINE+"/pods/"+name, "-f", "-",
                 data=json.dumps(options).encode())
        wait(lambda: uid(self.engine()) != old["pod"], "controller-replacement")
        replacement = self.engine()
        new = uid(replacement)
        check(new != old["pod"], "engine-stale")
        before = dict(pod=old["pod"], instance=self.instance)
        self.identity = dict(self.identity, workloads=dict(self.identity["workloads"], engine=dict(old, pod=new)))
        wait(self.observe, "replacement-connection")
        self.instance = self.observe()
        check(self.instance != before["instance"], "replacement-identity")
        self.health()
        return dict(before=before, after=dict(pod=new, instance=self.instance))
