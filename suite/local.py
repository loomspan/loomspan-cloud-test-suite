"""Provision only a new, journaled Docker K3s node. No host K3s or host mounts."""
import json
import os
import re
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

from .candidate import file_digest, select
from .docker import ID, K3S, PAUSE, Error, Missing, check, docker, ready, valid, wait
from .virtual import EXEC, VirtualMachine, capacity
from .release import digest, private, require
from .report import now, reason

SOCKET = ["docker", "--host=unix:///var/run/docker.sock"]
DNS = "rancher/mirrored-coredns-coredns:1.15.0"
HELM = "rancher/klipper-helm:v0.14.0-build20261106"
TRAEFIK = "traefik:3.8.2"
CERT = "v1.21.3"
CERT_IMAGES = ["quay.io/jetstack/cert-manager-" + part + ":" + CERT
               for part in ("cainjector", "controller", "webhook")]
CERT_SHA = "c04a51295adda2b1a775146751f973e787190778c7f35180861d9678876e5c74"
BUSYBOX = "busybox:1.37.0"
POSTGRES = "postgres:16-alpine"
HOST = "cloud.loomspan.localhost"
ISSUER = "loomspan-local"
GUARD = "loomspan-guard"
LONGHORN = "v1.13.0"
LONGHORN_SHA = "d0f99488e7b2789312d45b0127ce7388df71a971e6fca2085e88635303cc0a1f"


def cached(image):
    try:
        docker("image", "inspect", image)
    except Error:
        docker("pull", image, timeout=300)
    return valid(json.loads(docker("image", "inspect", image))[0]["Id"], "sha256:" + ID)


def baseline(cfg, work):
    check(set(cfg) <= {"source", "candidate", "bundles", "version", "archives"}, "local-only")
    check("archives" not in cfg or cfg.get("source") == "published", "source-selection")
    release = select(cfg, work)
    if cfg["source"] == "published" and "archives" in cfg:
        pins = cfg["archives"]
        check(set(pins) == set(release.images), "published-oci")
        release.archives = {}
        release.evidence["archives"] = {}
        for role, pin in pins.items():
            path = private(pin["path"])
            checksum = file_digest(path)
            check(checksum == pin["sha256"], "published-archive")
            release.archives[role] = path
            release.evidence["archives"][role] = checksum
    return release


class Local:
    def __init__(self, env, work, release):
        self.env, self.work, self.release = env, work, release
        self.server = env.server
        self.node, = env.verify()["nodes"]
        self.arch = release.evidence["host"]
        self.dependencies = {}
        self.profile = work / "network.json"
        proxy = work / "kubectl"
        proxy.write_text("#!/bin/sh\nexec /usr/bin/docker --host=unix:///var/run/docker.sock "
                         "exec -i " + valid(self.server, ID)
                         + " " + " ".join(EXEC) + ' kubectl --kubeconfig=/etc/rancher/k3s/k3s.yaml "$@"\n')
        proxy.chmod(0o700)

    def execute(self, *args, data=b"", timeout=60):
        return self.env.command(*args, data=data, timeout=timeout)

    def kube(self, *args, data=b""):
        return self.execute("kubectl", "--kubeconfig=/etc/rancher/k3s/k3s.yaml",
                            "--request-timeout=35s", *args, data=data)

    def get(self, resource, name, namespace="default"):
        return json.loads(self.kube("-n", namespace, "get", resource, name, "-ojson"))

    def apply(self, kind, name, spec, namespace="default", api="v1", labels=None):
        meta = dict(name=name)
        if labels:
            meta["labels"] = labels
        if namespace:
            meta["namespace"] = namespace
        payload = dict(apiVersion=api, kind=kind, metadata=meta, spec=spec)
        self.kube("apply", "-f", "-", data=json.dumps(payload).encode())

    def import_images(self, *images):
        for image in images:
            self.dependencies[image] = cached(image)
        for image in images:
            args = [*SOCKET, "exec", "-i", self.server, *EXEC, "ctr", "-n", "k8s.io",
                    "images", "import", "--local", "--snapshotter", "overlayfs", "-"]
            self.env.verify()
            env = dict(PATH=os.defpath, HOME=str(self.work))
            with subprocess.Popen([*SOCKET, "save", image], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, env=env) as producer:
                try:
                    result = subprocess.run(args, stdin=producer.stdout, env=env,
                                            capture_output=True, timeout=240)
                    check(result.returncode == 0 and producer.wait(timeout=10) == 0,
                          "image-transfer")
                finally:
                    if producer.poll() is None:
                        producer.kill()

    def workloads(self):
        archives = require(getattr(self.release, "archives", None), "offline-oci-archives")
        for role, archive in archives.items():
            ref = self.release.images[role]
            self.env.verify()
            args = [*SOCKET, "exec", "-i", self.server, *EXEC, "ctr", "-n", "k8s.io", "images",
                    "import", "--local", "--snapshotter", "overlayfs", "--digests",
                    "--platform", "linux/"+self.arch, "--base-name", ref.split("@")[0], "-"]
            with Path(archive).open("rb") as stream:
                result = subprocess.run(args, stdin=stream, capture_output=True,
                                        env={"PATH": os.defpath, "HOME": str(self.work)}, timeout=240)
            check(result.returncode == 0, "oci-import")
            Local.verify_image(self, role)
        return dict(arch=self.arch, images=self.release.images)

    def verify_image(self, role):
        ref = self.release.images[role]
        rows = self.execute("ctr", "-n", "k8s.io", "images", "ls").decode().splitlines()
        check(any(row.split()[0] == ref and row.split()[2] == ref.split("@")[1] for row in rows),
              "oci-index")
        info = json.loads(self.execute("crictl", "inspecti", ref))
        index = json.loads(self.execute("ctr", "-n", "k8s.io", "content", "get", ref.split("@")[1]))
        manifest, = [m["digest"] for m in index["manifests"]
                     if m.get("platform", {}).get("architecture") == self.arch
                     and m["platform"]["os"] == "linux"]
        content = json.loads(self.execute("ctr", "-n", "k8s.io", "content", "get",
                                          valid(manifest, "sha256:"+ID)))
        check(info["status"]["id"] == content["config"]["digest"], "oci-platform")
        if "oci" in self.release.evidence:
            expected = self.release.evidence["oci"][role]["platforms"][self.arch]
            check(manifest == expected["manifestDigest"] and
                  info["status"]["id"] == expected["configDigest"], "oci-receipt")

    def network(self, public_host="unused.invalid"):
        self.import_images(DNS, BUSYBOX)
        wait(lambda: self.get("deployment", "coredns", "kube-system")["status"].get("readyReplicas"),
             "coredns")
        dns = self.get("service", "kube-dns", "kube-system")["spec"]["clusterIP"]
        cidrs = json.loads(self.kube("get", "servicecidrs", "-ojson"))["items"]
        check(len(cidrs) == 1 and cidrs[0]["spec"]["cidrs"] == ["10.43.0.0/16"], "service-cidr")
        name = "suite-controls"
        ports = [dict(name="private", port=8080), dict(name="nfs", port=2049)]
        self.apply("Service", name, dict(selector=dict(app=name), ports=ports))
        service = self.get("service", name)["spec"]["clusterIP"]
        labels = dict(app=name)
        container = dict(name="receiver", image=BUSYBOX, imagePullPolicy="Never",
                         command=["sh", "-ec", "mkdir /www; echo ready >/www/index.html; "
                                  "httpd -p 2049 -h /www; exec httpd -f -p 8080 -h /www"])
        self.apply("Deployment", name, dict(replicas=1, selector=dict(matchLabels=labels),
                   template=dict(metadata=dict(labels=labels), spec=dict(containers=[container],
                                 automountServiceAccountToken=False))), api="apps/v1")
        wait(lambda: self.get("deployment", name)["status"].get("readyReplicas"), "receivers")
        for port in ("8080", "2049"):
            wait(lambda: self.kube("exec", "deployment/"+name, "--", "wget", "-T", "3", "-qO-",
                                   "http://suite-controls.default.svc.cluster.local:"+port).strip()
                 == b"ready", "dns-receiver")
        raw = self.execute("cat", "/var/lib/rancher/k3s/agent/etc/cni/net.d/10-flannel.conflist")
        flannel = json.loads(raw)
        check(flannel["cniVersion"] == "1.0.0" and flannel["plugins"][0]["type"] == "flannel",
              "flannel")
        profile = dict(Version=1, Pods="10.42.0.0/16", Services="10.43.0.0/16", DNS=dns,
                       Nodes={self.node["name"]: self.node["uid"]}, Routes=["10.0.2.0/24"],
                       Translations=[], Private=service+":8080", NFS=service+":2049",
                       PublicHost=public_host, ProbeImage=self.release.images["backend"])
        self.profile.touch(mode=0o600)
        self.profile.write_text(json.dumps(profile))
        return dict(cni="flannel-1.0.0", dns=DNS, family="IPv4", tcp=[8080, 2049])

    def administrator(self):
        self.execute("install", "-d", "-m", "700", "/etc/loomspan")
        guard = self.release.root / self.arch / GUARD
        checksum = self.release.bundles[self.arch]["guard"]
        for file, path in [(guard, "/etc/loomspan/guard"), (self.profile, "/etc/loomspan/network")]:
            self.execute("sh", "-ec", "umask 077; cat >"+path, data=file.read_bytes())
        self.execute("chmod", "700", "/etc/loomspan/guard")
        command = ("/etc/loomspan/guard", "prepare", "/etc/loomspan/network", checksum)
        output = self.execute(*command)
        check(self.execute(*command) == output, "guard-retry")
        revision = re.fullmatch(rb"guard v1 ([0-9a-f]{64}) installed; restart K3s and verify before scheduling\n",
                                output)
        check(revision, "guard-revision")
        self.env.verify()
        self.execute("systemctl", "restart", "k3s", timeout=100)
        wait(self.env.verify, "restart")
        wait(lambda: b"loomspan-guard" in self.execute("crictl", "info"), "guard-handler")
        return dict(revision=revision[1].decode(), binary=checksum, handler=GUARD)

    def ingress(self):
        self.apply("HelmChartConfig", "traefik", dict(valuesContent=
                   "image:\n  repository: library/traefik\n  tag: 3.8.2\n"
                   "service:\n  type: ClusterIP\n"), "kube-system", "helm.cattle.io/v1")
        self.import_images(HELM, TRAEFIK)
        wait(lambda: self.get("deployment", "traefik", "kube-system")["status"].get("readyReplicas"),
             "traefik")
        self.get("crd", "ingressroutes.traefik.io")
        return dict(image=TRAEFIK, crd="ingressroutes.traefik.io")

    def certificates(self):
        self.import_images(*CERT_IMAGES)
        url = "https://github.com/cert-manager/cert-manager/releases/download/"+CERT+"/cert-manager.yaml"
        with urllib.request.urlopen(url, timeout=60) as response:
            manifest = response.read()
        check(digest(manifest) == CERT_SHA, "cert-manager-checksum")
        self.kube("apply", "--server-side", "-f", "-", data=manifest)
        for name in ("cert-manager", "cert-manager-cainjector", "cert-manager-webhook"):
            wait(lambda: self.get("deployment", name, "cert-manager")["status"].get("readyReplicas"),
                 "cert-manager")
        api = "cert-manager.io/v1"

        def bootstrap():
            self.apply("Issuer", "bootstrap", dict(selfSigned={}), "cert-manager", api)
            return True

        wait(bootstrap, "cert-manager-webhook")
        self.apply("Certificate", "root", dict(isCA=True, commonName="Suite CA", secretName="root",
                   issuerRef=dict(kind="Issuer", name="bootstrap")), "cert-manager", api)
        wait(lambda: ready(self.get("certificate", "root", "cert-manager")), "ca")
        self.apply("ClusterIssuer", ISSUER, dict(ca=dict(secretName="root")), None, api)
        wait(lambda: ready(self.get("clusterissuer", ISSUER)), "issuer")
        for name, dns, namespace in [("ingress", HOST, "default"),
                                     ("database", "postgres.default.svc", "default")]:
            self.apply("Certificate", name, dict(secretName=name, dnsNames=[dns],
                       uris=["spiffe://loomspan-cloud/suite/"+name],
                       usages=["server auth", "client auth"], issuerRef=dict(
                       name=ISSUER, kind="ClusterIssuer")), namespace, api)
            wait(lambda: ready(self.get("certificate", name)), "certificate")
        return dict(version=CERT, issuer=ISSUER, certificates=["ingress", "database"])

    def tls(self):
        self.apply("IngressRoute", "probe", dict(entryPoints=["websecure"],
                   routes=[dict(match="Host(\x60"+HOST+"\x60)", kind="Rule",
                                services=[dict(name="suite-controls", port=8080)])],
                   tls=dict(secretName="ingress")), api="traefik.io/v1alpha1")
        addr = self.get("service", "traefik", "kube-system")["spec"]["clusterIP"]
        public_ca = self.kube("get", "secret", "ingress", "-o", r"jsonpath={.data.ca\.crt}")
        require(public_ca, "trust-bundle")
        self.execute("sh", "-ec", "base64 -d >/etc/loomspan/test-ca.pem", data=public_ca)
        wait(lambda: b"200 OK" in self.execute("/usr/bin/openssl", "s_client",
             "-connect", addr+":443", "-servername", HOST, "-verify_hostname", HOST,
             "-verify_return_error", "-CAfile", "/etc/loomspan/test-ca.pem", "-quiet",
             "-ignore_unexpected_eof", data=("GET / HTTP/1.0\r\nHost: "+HOST+"\r\n\r\n").encode()),
             "ingress-tls")
        return dict(origin="https://"+HOST, status=200)

    def command(self, *args):
        self.env.verify()
        return ([self.release.installer, *args, "--context", "default"],
                dict(PATH=str(self.work), HOME=str(self.work), LOOMSPAN_NETWORK_PROFILE=str(self.profile)))

    def installer(self, *args):
        argv, env = self.command(*args)
        return subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=180)

    def resources(self):
        return [self.get(kind, name) for kind, name in (("namespace", "loomspan-management"),
                ("namespace", "loomspan-engine"), ("runtimeclass", GUARD))]

    def prepare(self):
        check(self.installer("prepare").returncode == 0, "prepare")
        before = self.resources()
        check(before[1]["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"
              and before[2]["handler"] == GUARD, "guard")
        check(self.installer("prepare").returncode == 0, "retry")
        check([obj["metadata"]["uid"] for obj in before] ==
              [obj["metadata"]["uid"] for obj in self.resources()], "recreated")
        return dict(retry="stable", admission="restricted", runtimeClass=GUARD)

    def check(self):
        before = self.resources()
        result = self.installer("check", "--cluster-issuer", ISSUER)
        check(before == self.resources(), "check-modified-resources")
        observations = {}
        for label in ("Traefik deployment", "Traefik route timeouts", "Longhorn CSI driver",
                      "Longhorn Volume API", "Longhorn manager", "cert-manager Certificate API",
                      "cert-manager ClusterIssuer", "Guard RuntimeClass", "IPv4 inventory"):
            match = re.search(r"^(verified|missing|unverified)  "+label, result.stdout.decode(), re.M)
            check(match, "installer-check")
            observations[label] = match[1]
        return observations, result.returncode

    def database(self, encrypted=False):
        self.import_images(POSTGRES)
        self.apply("Service", "postgres", dict(selector=dict(app="postgres"), ports=[dict(port=5432)]))
        # Generate a lab-only password in the disposable node. No Kubernetes
        # Secret values enter process arguments, output or the report.
        self.execute("sh", "-ec", "umask 077; /usr/bin/openssl rand -hex 32 >/etc/loomspan/password; "
                     "openssl rand -hex 32 >/etc/loomspan/backend; "
                     "kubectl -n default create secret generic db-auth "
                     "--from-file=backend=/etc/loomspan/backend "
                     "--from-file=password=/etc/loomspan/password")
        spec = dict(automountServiceAccountToken=False, volumes=[
            dict(name="tls", secret=dict(secretName="database")),
            dict(name="password", secret=dict(secretName="db-auth"))],
            containers=[dict(name="postgres", image=POSTGRES, imagePullPolicy="Never",
                volumeMounts=[dict(name="tls", mountPath="/tls", readOnly=True),
                              dict(name="password", mountPath="/auth", readOnly=True)],
                env=[dict(name="POSTGRES_PASSWORD_FILE", value="/auth/password")],
                command=["sh", "-ec", "cp /tls/tls.key /tmp/server.key; chmod 600 /tmp/server.key; "
                         "chown postgres /tmp/server.key; exec docker-entrypoint.sh postgres "
                         "-c ssl=on -c ssl_cert_file=/tls/tls.crt -c ssl_key_file=/tmp/server.key"])])
        if encrypted:
            spec["volumes"].append(dict(name="db", persistentVolumeClaim=dict(claimName="db")))
            container = spec["containers"][0]
            container["volumeMounts"].append(dict(name="db", mountPath="/var/lib/postgresql/data"))
            container["env"].append(dict(name="PGDATA", value="/var/lib/postgresql/data/pgdata"))
        self.apply("Deployment", "postgres", dict(replicas=1, selector=dict(matchLabels=dict(app="postgres")),
                   template=dict(metadata=dict(labels=dict(app="postgres")), spec=spec)), api="apps/v1")
        wait(lambda: self.kube("exec", "deployment/postgres", "--", "sh", "-ec",
             'export PGPASSWORD="$(cat /auth/password)"; '
             'psql "host=postgres.default.svc user=postgres sslmode=verify-full sslrootcert=/tls/ca.crt" '
             '-Atc "select ssl from pg_stat_ssl where pid=pg_backend_pid()"').strip() == b"t",
             "database-tls")
        self.kube("exec", "-i", "deployment/postgres", "--", "psql", "-U", "postgres",
                  "-qAt", "-v", "ON_ERROR_STOP=1", data=b"""
            create role anon;
            create role authenticated;
            do language plpgsql $setup$
            begin
              execute format('create role loomspan_backend login password %L',
                             trim(trailing chr(10) from pg_read_file('/auth/backend')));
            end $setup$;
            grant connect on database postgres to loomspan_backend;
            grant usage,create on schema public to loomspan_backend;
        """)
        grants = self.kube("exec", "-i", "deployment/postgres", "--", "sh", "-ec",
             'export PGPASSWORD="$(cat /auth/backend)"; '
             'psql "host=postgres.default.svc dbname=postgres user=loomspan_backend '
             'sslmode=verify-full sslrootcert=/tls/ca.crt" -qAt -v ON_ERROR_STOP=1', data=b"""
            begin;
            create table public.suite_data (id integer);
            create sequence public.suite_ids;
            select current_user, rolname,
                   has_table_privilege(rolname,'public.suite_data',
                     'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'),
                   has_sequence_privilege(rolname,'public.suite_ids','SELECT,UPDATE,USAGE')
            from pg_roles where rolname in ('anon','authenticated') order by rolname;
            rollback;
        """)
        check(grants.splitlines() == [b"loomspan_backend|anon|f|f",
                                      b"loomspan_backend|authenticated|f|f"], "database-grants")
        return dict(image=POSTGRES, tls="verify-full", scope="disposable-postgres-only",
                    login="loomspan_backend", clientGrants="none-on-test-table-and-sequence")

    def offline_preflight(self):
        before = self.resources()
        result = self.installer("verify-nodes")
        node = self.node["name"]
        message = "node "+node+" control probe: DNS check failed"
        check(result.returncode == 1 and result.stderr.strip() == message.encode(),
              "unexpected-preflight")
        check(before == self.resources(), "preflight-changed-resources")
        for ns in ("loomspan-management", "loomspan-engine"):
            pods = json.loads(self.kube("get", "pods", "-n", ns, "-ojson"))
            check(not any(p["metadata"]["name"].startswith("loomspan-probe-")
                          for p in pods["items"]), "preflight-cleanup")
        return dict(node=node, probe="control", path="DNS", expected="blocked",
                    host="unused.invalid", actual="blocked")

    def sandbox(self):
        """Exercise the real runtime without enabling candidate scheduling."""
        profile = json.loads(self.profile.read_text())
        revision = digest(self.execute("cat", "/var/lib/rancher/k3s/agent/etc/loomspan-guard/guard.nft"))
        for name, guarded in (("positive", False), ("guarded", True)):
            command = ["set -eu"]
            if guarded:
                command.append('test "$(cat /sys/class/net/lo/ifalias)" = '+revision)
            for key in ("Private", "NFS"):
                url = "http://" + profile[key]
                request = 'wget -T 3 -qO- ' + url
                command.append(("if "+request+"; then exit 1; fi") if guarded else
                               'test "$('+request+')" = ready')
            container = dict(name="control", image=BUSYBOX, imagePullPolicy="Never",
                             command=["sh", "-ec", "; ".join(command)],
                             securityContext=dict(allowPrivilegeEscalation=False,
                                                  readOnlyRootFilesystem=True, capabilities=dict(drop=["ALL"])))
            spec = dict(automountServiceAccountToken=False, restartPolicy="Never",
                        activeDeadlineSeconds=40, containers=[container],
                        securityContext=dict(runAsNonRoot=True, runAsUser=10001,
                                             seccompProfile=dict(type="RuntimeDefault")))
            if guarded:
                spec["runtimeClassName"] = GUARD
            self.apply("Pod", name, spec, "loomspan-engine")
            for _ in range(30):
                phase = self.get("pod", name, "loomspan-engine")["status"]["phase"]
                if phase in ("Succeeded", "Failed"):
                    break
                time.sleep(1)
            check(phase == "Succeeded", "guarded-sandbox" if guarded else "positive-control")
        return dict(revision=revision, ports=[8080, 2049], control="reachable",
                    guarded="unreachable", scope="local-tcp-fixtures")

    def qualify(self, report, namespace="loomspan-engine"):
        from .guest_checks import sockets
        return sockets(self, report, namespace)

    def startup(self):
        from .guest_checks import startup
        return startup(self)

    def privileges(self, pod="suite-launcher"):
        raw = self.kube("-n", "loomspan-engine", "exec", pod, "--",
                        "cat", "/proc/1/status")
        fields = dict(line.split(":", 1) for line in raw.decode().splitlines() if ":" in line)
        check(fields["Uid"].split() == ["10001"]*4 and fields["NoNewPrivs"].strip() == "1"
              and fields["Seccomp"].strip() == "2" and int(fields["CapEff"], 16) == 0,
              "engine-privileges")
        return dict(uid=10001, capabilities=[], seccomp="filter", noNewPrivileges=True)

    def engine_probe(self, persistent=False, scenario_grace=False, executor=False):
        """Isolated image test only. Never label a node or publish an engine service."""
        ns = "loomspan-engine"
        profile = json.loads(self.profile.read_text())
        revision = digest(self.execute("cat", "/var/lib/rancher/k3s/agent/etc/loomspan-guard/guard.nft"))
        issuer = dict(kind="ClusterIssuer", name=ISSUER)
        identities = {
            "engine-transport": dict(dnsNames=["execution-engine.loomspan-engine.svc"],
                                     usages=["server auth"]),
            "engine-readiness": dict(uris=["spiffe://loomspan-cloud/engine/readiness"],
                                     usages=["client auth"]),
        }
        volumes = [dict(name="tmp", emptyDir={}), dict(name="traces", emptyDir={})]
        mounts = [dict(name="tmp", mountPath="/tmp"),
                  dict(name="traces", mountPath="/var/lib/loomspan/engine-traces")]
        for name, identity in identities.items():
            secret = "suite-"+name
            self.apply("Certificate", secret, dict(secretName=secret, issuerRef=issuer,
                       **identity), ns, "cert-manager.io/v1")
            wait(lambda: ready(self.get("certificate", secret, ns)), "engine-certificate")
            volumes.append(dict(name=name, secret=dict(secretName=secret, defaultMode=0o444)))
            mounts.append(dict(name=name, mountPath="/var/run/loomspan/"+name, readOnly=True))
        self.execute("sh", "-ec", "umask 077; openssl rand -hex 32 | tr -d '\\n' >/run/probe-key; "
                     "kubectl -n loomspan-engine create secret generic suite-console "
                     "--from-file=api-key=/run/probe-key")
        key = dict(secretKeyRef=dict(name="suite-console", key="api-key"))
        probe = dict(timeoutSeconds=3, periodSeconds=3,
                     **{"exec": dict(command=["/app/snapshot-readiness.sh"])})
        container = dict(name="launcher", image=self.release.images["engine"], imagePullPolicy="Never",
                         args=["--loomspan-cloud.engine.termination-message-path=/dev/termination-log"],
                         readinessProbe=probe, volumeMounts=mounts,
                         env=[dict(name="LOOMSPAN_GUARD", value=revision),
                              dict(name="SPRING_PROFILES_ACTIVE", value="k3s"),
                              dict(name="LOOMSPAN_CONSOLE_API_KEY", valueFrom=key)],
                         securityContext=dict(allowPrivilegeEscalation=False,
                                              readOnlyRootFilesystem=True, capabilities=dict(drop=["ALL"])))
        spec = dict(runtimeClassName=GUARD, restartPolicy="Never", activeDeadlineSeconds=150,
                    dnsPolicy="None", dnsConfig=dict(nameservers=[profile["DNS"]]),
                    securityContext=dict(runAsNonRoot=True, runAsUser=10001, runAsGroup=10001,
                                         seccompProfile=dict(type="RuntimeDefault")),
                    automountServiceAccountToken=False, enableServiceLinks=False,
                    volumes=volumes, containers=[container])
        labels = None
        if persistent:
            if scenario_grace:
                # The engine defers writer drain until successful trace grace expires.
                container["args"].append("--loomspan.observability.completion-grace-ttl=5s")
            del spec["activeDeadlineSeconds"]
            labels = {"app.kubernetes.io/name": "execution-engine"}
            container["name"] = "execution-engine"
            spec["securityContext"]["fsGroup"] = 10001
            volumes[1] = dict(name="traces", persistentVolumeClaim=dict(claimName="traces"))
        evidence = {}
        if executor:
            from .regressions import install
            evidence = install(self, spec)
        self.launch = (spec, labels, revision)
        self.start_engine()
        return dict(image=self.release.images["engine"], revision=revision, readiness="snapshot-mtls",
                    scope="authenticated" if persistent else "isolated-image-only",
                    traces="encrypted" if persistent else "emptyDir", **evidence)

    def start_engine(self):
        ns = "loomspan-engine"
        spec, labels, revision = self.launch
        self.apply("Pod", "suite-launcher", spec, ns, labels=labels)
        wait(lambda: ready(self.get("pod", "suite-launcher", ns)), "guarded-engine-readiness")
        pod = self.get("pod", "suite-launcher", ns)
        check(pod["spec"]["nodeName"] == self.node["name"] and pod["spec"]["runtimeClassName"] == GUARD
              and pod["status"]["containerStatuses"][0]["restartCount"] == 0, "engine-placement")
        self.kube("-n", ns, "exec", "suite-launcher", "--", "/app/snapshot-readiness.sh")
        if any(v["name"] == "executor" for v in spec["volumes"]):
            marker = self.kube("-n", ns, "exec", "suite-launcher", "--", "cat", "/sys/class/net/lo/ifalias")
            check(marker.decode().strip() == revision, "engine-marker")

    def storage(self):
        self.execute("sh", "-ec", "systemctl is-active iscsid; command -v mount.nfs4; "
                     "command -v cryptsetup; test -d /sys/module/iscsi_tcp; "
                     "test -d /sys/module/dm_crypt")
        url = "https://raw.githubusercontent.com/longhorn/longhorn/"+LONGHORN+"/deploy/longhorn.yaml"
        with urllib.request.urlopen(url, timeout=60) as response:
            manifest = response.read()
        check(digest(manifest) == LONGHORN_SHA, "longhorn-checksum")
        images = sorted(set(re.findall(r"docker.io/(longhornio/[a-z0-9.-]+:v[0-9.]+)",
                                       manifest.decode())))
        check(len(images) == 13, "longhorn-images")
        self.import_images(*images)
        namespace = "longhorn-system"
        self.kube("apply", "--server-side", "-f", "-", data=manifest)
        wait(lambda: self.get("daemonset", "longhorn-manager", namespace)["status"].get("numberReady"),
             "longhorn-manager")
        wait(lambda: self.get("csidriver", "driver.longhorn.io"), "longhorn-csi")
        return dict(version=LONGHORN, manifest=LONGHORN_SHA, driver="driver.longhorn.io")

    def encrypted_class(self):
        self.execute("sh", "-ec", "umask 077; openssl rand -hex 32 >/run/volume-key; "
                     "kubectl create secret generic suite-key --from-literal=CRYPTO_KEY_PROVIDER=secret "
                     "--from-file=CRYPTO_KEY_VALUE=/run/volume-key")
        params = dict(numberOfReplicas="1", encrypted="true", fsType="ext4")
        for op in ("node-stage", "node-publish", "node-expand"):
            prefix = "csi.storage.k8s.io/"+op+"-secret-"
            params[prefix+"name"] = "suite-key"
            params[prefix+"namespace"] = "default"
        storage = dict(apiVersion="storage.k8s.io/v1", kind="StorageClass",
                       metadata=dict(name="suite-encrypted"), provisioner="driver.longhorn.io",
                       parameters=params)
        self.kube("create", "-f", "-", data=json.dumps(storage).encode())

    def verify_volume(self, name, namespace, mode):
        volume = self.get("pvc", name, namespace)["spec"]["volumeName"]
        obj = self.get("volumes.longhorn.io", volume, "longhorn-system")
        check(obj["spec"]["encrypted"] and obj["spec"]["accessMode"] == mode
              and obj["status"]["robustness"] == "healthy", "encrypted-"+name)
        devices = self.execute("lsblk", "-rno", "NAME,TYPE").decode().splitlines()
        check(volume+" crypt" in devices, "dm-crypt-"+name)

    def volumes(self):
        self.encrypted_class()
        results = {}
        for mode, name in [("ReadWriteOnce", "rwo"), ("ReadWriteMany", "rwx")]:
            self.apply("PersistentVolumeClaim", name, dict(storageClassName="suite-encrypted",
                       accessModes=[mode], resources=dict(requests=dict(storage="1Gi"))))
            container = dict(name="writer", image=BUSYBOX, imagePullPolicy="Never",
                             command=["sh", "-ec", "echo probe >/data/test; sync; sleep 600"],
                             volumeMounts=[dict(name="data", mountPath="/data")])
            self.apply("Pod", name, dict(automountServiceAccountToken=False, containers=[container],
                       volumes=[dict(name="data", persistentVolumeClaim=dict(claimName=name))]))
            wait(lambda: ready(self.get("pod", name)), "mount-"+name)
            check(self.kube("exec", name, "--", "cat", "/data/test").strip() == b"probe", "read-"+name)
            self.verify_volume(name, "default", name)
            if name == "rwx":
                options = self.execute("findmnt", "-nrt", "nfs4", "-o", "OPTIONS")
                check(b",vers=4.1," in options, "nfs-version")
            results[name] = "encrypted-read-write"
        return results


def run_local(report, config, qualify=False, authenticated=False, consumer=None, *, scenario_grace=False,
              regressions=(), installed=False, retry=None, maintenance=None, upgrade=None):
    if upgrade is not None:
        from .local_upgrade import load_pair, validate
        check(installed and authenticated and scenario_grace and consumer is None
              and maintenance is None and not (qualify or regressions or retry), "requires-disposable")
        validate(upgrade)
        selected = ("network", "baseline", "upgrade", "rollback")
    elif maintenance is not None:
        from .local_maintenance import sequence
        check(installed and authenticated and scenario_grace and consumer is None
              and not (qualify or regressions or retry), "requires-disposable")
        check(isinstance(maintenance, dict), "invalid-selection")
        selected = sequence(maintenance.get("case"))
    env = VirtualMachine("cloud-" + report.id)
    names = ("release", "cluster", "network", "administrator", "workloads", "ingress",
             "certificates", "tls", "database", "prepare", "sandbox", "engine-probe",
             "storage", "volumes", "check",
             "offline-preflight", "auth", "public-control", "verify-nodes", "initialize", "smoke")
    if qualify:
        names = tuple("fixture" if n == "sandbox" else n for n in names) + ("startup", "privileges")
    if authenticated:
        from .authenticated import Fixture, STAGES
        if installed:
            from .local_install import InstalledFixture as Fixture, STAGES
        if maintenance:
            from .local_maintenance import MaintenanceFixture as Fixture
        if upgrade:
            from .local_upgrade import UpgradeFixture as Fixture
        if retry:
            from .local_retry import RetryFixture as Fixture, stages
            STAGES = stages(retry)
        names = ("release", "cluster") + STAGES
    steps = {key: dict(scenario=key, status="skipped", reason="blocked") for key in names}
    group = dict(name=env.name, steps=list(steps.values()), cleanup="pending",
                 configuration=dict(cluster="CLOUD.md#local-prerequisites",
                                    storage="CLOUD.md#local-prerequisites",
                                    auth="CLOUD.md#external-prerequisites",
                                    publicControl="CLOUD.md#external-prerequisites"))
    if authenticated:
        group.update(scope="local-authenticated", configuration="CLOUD.md#authenticated-guest",
                     releaseCredit=False)
    if regressions:
        check(authenticated and not qualify and consumer is None, "requires-disposable")
        group.update(selection=regressions, connectedGaps=["public-control", "supabase", "email"],
                     checks={case: dict(status="skipped", reason="blocked") for case in regressions})
    if maintenance or upgrade:
        scope = "local-upgrade" if upgrade else "local-maintenance"
        group.update(scope=scope, case="upgrade" if upgrade else maintenance["case"], configuration="CLOUD.md#"+scope,
                     connectedGaps=["public-control", "supabase", "email"],
                     checks={key: dict(status="skipped", reason="blocked") for key in selected})
    elif retry:
        check(installed and authenticated and not (regressions or consumer or qualify), "requires-disposable")
        group.update(scope="local-retry", case=retry, configuration="CLOUD.md#local-retry",
                     connectedGaps=["public-control", "supabase", "email"])
    elif installed:
        from .regressions import CASES
        check(authenticated and regressions == CASES and scenario_grace, "installer-selection")
        group.update(scope="local-install", configuration="CLOUD.md#local-installer")
    report.data["environments"].append(group)
    report.save()

    def execute(name, action, dependencies=()):
        if any(steps[key]["status"] != "pass" for key in dependencies):
            return
        step = steps[name]
        step.update(status="running", started=now(), reason="checking")
        report.save()
        try:
            evidence = action()
            if name == "check":
                evidence, status = evidence
                step["evidence"] = evidence
                require(status == 0, "installer-prerequisites")
            step.update(status="pass", reason="verified", evidence=evidence)
        except (Exception, KeyboardInterrupt) as exc:
            step.update(status="unmet" if isinstance(exc, Missing) else "fail", reason=reason(exc))
            if isinstance(exc, KeyboardInterrupt) or "incident" in report.data:
                raise
        finally:
            step.update(ended=now())
            report.save()

    with TemporaryDirectory() as directory:
        work = Path(directory)
        release = lab = pair = None

        def load():
            nonlocal release, pair
            try:
                cfg = json.loads(private(config).read_bytes())
                if upgrade:
                    check(cfg == upgrade, "invalid-selection")
                    pair = load_pair(cfg, work)
                    release = pair["A"]
                    return {k: v.evidence for k, v in pair.items()}
                if maintenance:
                    check(cfg == maintenance, "invalid-selection")
                    cfg.pop("case")
                if retry:
                    check(cfg.pop("case") == retry, "invalid-selection")
                if installed:
                    check(set(cfg) == {"source", "candidate"} and cfg["source"] == "checkout",
                          "checkout-required")
                release = baseline(cfg, work)
            except FileNotFoundError:
                raise Missing("release-file-missing") from None
            except (KeyError, TypeError, ValueError, AttributeError, tarfile.TarError, EOFError):
                raise Error("release-format") from None
            if authenticated:
                require(set(getattr(release, "archives", {})) == {"backend", "engine"},
                        "offline-oci-archives")
                check(release.evidence["host"] == "amd64", "guest-platform")
            return release.evidence

        def cluster():
            nonlocal lab
            capacity()
            for image in (K3S, PAUSE):
                cached(image)
            env.provision()
            identity = env.verify()
            lab = Local(env, work, release)
            return dict(cluster=identity["cluster"], nodes=identity["nodes"], image=K3S,
                        guest=env.state["node_image"], isolation="kvm", network="none",
                        hostPorts=[], hostMounts=[], cpus=4, memoryGiB=7, diskGiB=24)

        def rehearsal(lab):
            execute("network", lab.network)
            execute("administrator", lab.administrator, ("network",))
            execute("workloads", lab.workloads)
            execute("ingress", lab.ingress, ("network",))
            execute("certificates", lab.certificates, ("network",))
            execute("tls", lab.tls, ("certificates", "ingress", "administrator"))
            execute("database", lab.database, ("certificates", "administrator"))
            execute("prepare", lab.prepare)
            if qualify:
                execute("fixture", lambda: lab.qualify(report), ("prepare", "administrator"))
                execute("startup", lab.startup, ("prepare", "administrator", "workloads"))
                execute("engine-probe", lab.engine_probe,
                        ("prepare", "administrator", "certificates", "workloads"))
                execute("privileges", lab.privileges, ("engine-probe",))
            else:
                execute("sandbox", lab.sandbox, ("prepare", "administrator"))
                execute("engine-probe", lab.engine_probe, ("sandbox", "certificates", "workloads"))
            execute("storage", lab.storage, ("network",))
            execute("volumes", lab.volumes, ("storage",))
            execute("check", lab.check, ("prepare", "network"))
            execute("offline-preflight", lab.offline_preflight,
                    ("prepare", "administrator", "workloads"))
            # The isolated lab cannot reach a public HTTPS receiver or a Supabase project.
            # Full installation goes through the independently qualified site path.
            steps["auth"].update(status="unmet", reason="designated-supabase")
            steps["public-control"].update(status="unmet", reason="isolated-network")

        try:
            execute("release", load)
            execute("cluster", cluster, ("release",))
            if steps["cluster"]["status"] == "pass":
                if authenticated:
                    fixture = Fixture(lab)
                    if upgrade:
                        fixture.builds = pair
                    if maintenance or upgrade:
                        fixture.checks = group["checks"]
                        consumer = fixture.exercise
                    if retry:
                        fixture.group = group
                        consumer = fixture.exercise
                    if regressions:
                        fixture.checks = group["checks"]
                        consumer = fixture.regressions
                    fixture.scenario_grace = scenario_grace and consumer is not None
                    if fixture.scenario_grace:
                        group.update(completionGrace="5s")
                    fixture.report, fixture.steps = report, group["steps"]
                    for name, action in fixture.actions(consumer):
                        execute(name, action)
                        if steps[name]["status"] != "pass":
                            break
                else:
                    rehearsal(lab)
        except (Exception, KeyboardInterrupt) as exc:
            report.data["error"] = reason(exc)
        finally:
            group["gaps"] = [name for name in names if steps[name]["status"] != "pass"]
            if maintenance or upgrade:
                blocker = next((k for k, v in group["checks"].items() if v["status"] == "fail"), None)
                for item in group["checks"].values():
                    if item["status"] != "pass":
                        report.data.setdefault("error", "maintenance-incomplete")
                    if item["status"] == "fail":
                        item.setdefault("reason", "check-failed")
                    if item["status"] == "skipped":
                        item["reason"] = "blocked-by-"+(blocker or next(iter(group["gaps"]), "setup"))
            if regressions and any(c["status"] != "pass" for c in group["checks"].values()):
                report.data.setdefault("error", "regressions-incomplete")
            if authenticated and group["gaps"]:
                report.data.setdefault("error", "authenticated-incomplete")
                blocker = group["gaps"][0]
                if steps[blocker]["status"] == "skipped":
                    steps[blocker].update(status="fail", reason="stage-not-run")
                for step in steps.values():
                    if step["status"] == "skipped":
                        step["reason"] = "blocked-by-" + blocker
            group["cleanup"] = "nothing-created"
            if env.created:
                try:
                    env.destroy()
                    group["cleanup"] = "destroyed"
                except (Exception, KeyboardInterrupt) as exc:
                    group.update(cleanup="failed", cleanup_reason=reason(exc))
            report.save()
    return report.finish()
