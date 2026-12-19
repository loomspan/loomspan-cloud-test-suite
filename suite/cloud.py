"""Cloud verification on explicitly allocated Linux test clusters."""
import ipaddress
import json
import os
import re
import select
import signal
import subprocess
import termios
import time

from .docker import ID, UID, Error, Missing, check, ready, valid
from .release import digest, private, require

GUARD = "loomspan.node-restriction.kubernetes.io/guard"
MANAGEMENT = "loomspan-management"
ENGINE = "loomspan-engine"
POLICY = "loomspan-engine-workload-egress"
NAME = r"[a-z0-9][a-z0-9.-]{0,252}"
CONTROLS = ("private", "NFS", "DNS", "public HTTPS")
PROMPT = b"Saved Longhorn volume passphrase: "


def probe_failure(output, nodes):
    for node in nodes:
        for role in ("control", "guarded"):
            for path in (*CONTROLS, "revision"):
                line = f"node {node} {role} probe: {path} check failed"
                if output.strip() == line.encode():
                    raise Missing(line)


def process(args, env, data=b"", timeout=90, probe_nodes=()):
    try:
        result = subprocess.run(args, input=data, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Error("timeout") from None
    if probe_nodes and result.returncode == 1:
        probe_failure(result.stderr, probe_nodes)
    check(result.returncode == 0, "command-failed")
    return result.stdout


def terminal(args, env, password, *, trigger=None, timeout=1200):
    """Capture both streams privately. Negative probes must never supply input."""
    master, slave = os.openpty()
    output = bytearray()
    deadline = time.monotonic() + timeout
    try:
        with subprocess.Popen(args, stdin=slave, stderr=slave, stdout=slave, env=env,
                              start_new_session=True) as child:
            try:
                supplied = False
                killed = False
                while True:
                    check(time.monotonic() < deadline, "installer-timeout")
                    if trigger and not killed and trigger():
                        check(supplied and child.poll() is None, "early-interruption")
                        os.killpg(child.pid, signal.SIGKILL)
                        killed = True
                    if select.select([master], [], [], .1)[0]:
                        output.extend(os.read(master, 65536))
                    elif child.poll() is not None:
                        check(not trigger or (killed and child.returncode == -signal.SIGKILL),
                              "missed-interruption")
                        return child.returncode, bytes(output)
                    if output.count(PROMPT) > int(supplied):
                        check(password and not supplied, "unexpected-prompt")
                        if not termios.tcgetattr(slave)[3] & termios.ECHO:
                            value = private(password).read_bytes().rstrip(b"\r\n")
                            check(0 < len(value) < 4096 and min(value) >= 32 and 127 not in value,
                                  "passphrase-format")
                            os.write(master, value + b"\n")
                            supplied = True
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
    finally:
        os.close(slave)
        os.close(master)


def uid(obj):
    return valid(obj["metadata"]["uid"], UID)


def infrastructure(observation, profile, release):
    for key, value in {
        "flannel": "1.0.0", "containerd": 3, "runtime": "runc", "policy": "enforcing",
        "authorization": "Node", "admission": "NodeRestriction", "nfs": "4.1",
        "encryption": "dm-crypt", "auth": 200, "postgres": "migrated",
        "images": release.images, "issuer": ["dns", "uri", "client", "server", "ca"],
        "private": profile["Private"], "NFS": profile["NFS"], "DNS": profile["DNS"],
        "public HTTPS": profile["PublicHost"],
    }.items():
        require(observation.get(key) == value, key)
    require(observation.get("privateTCP") == "connected", "private")
    require(observation.get("nfsTCP") == "connected", "NFS")
    require(200 <= observation.get("head", 0) < 400, "public HTTPS")
    addresses = require(observation.get("answers"), "DNS")
    networks = [ipaddress.IPv4Network(n) for n in profile["Routes"] + profile["Translations"]
                + [profile["Pods"], profile["Services"]]]
    for address in addresses:
        ip = ipaddress.IPv4Address(address)
        require(ip.is_global and address != profile.get("Ingress")
                and not any(ip in n for n in networks), "independent-public")


def public_hostname(host):
    return (isinstance(host, str) and len(host) <= 253 and
            re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
            and not host.endswith((".localhost", ".local", ".invalid")))


class Target:
    def __init__(self, config, release, case, run):
        self.config, self.release, self.case, self.run = config, release, case, run
        self.shared = case == "attach"
        for key in ("purpose", "cluster", "context", "hostname", "issuer", "nodes",
                    "kubeconfig", "operator", "profile", "ingress", "smoke"):
            require(config.get(key), "missing-" + key)
        check(config["purpose"] == case, "allocation-purpose")
        self.cluster = valid(config["cluster"], UID)
        self.context = valid(config["context"], NAME)
        self.host = valid(config["hostname"], NAME)
        self.issuer = valid(config["issuer"], NAME)
        self.nodes = config["nodes"].copy()
        check(self.nodes and (self.shared or case.startswith("qualify-") or len(self.nodes) == 1),
              "topology")
        for name, node in self.nodes.items():
            valid(name, NAME)
            valid(node["uid"], UID)
            require(node["arch"] in release.bundles, "node-bundle")
            check(node["execution"] in ("native", "emulated"), "execution")
        self.env = dict(PATH=os.defpath + ":/usr/local/bin", HOME=os.environ["HOME"],
                        KUBECONFIG=str(private(config["kubeconfig"])))
        self.operator = private(config["operator"])
        self.set_profile(config["profile"])
        self.revision = None
        self.owned = False

    def set_profile(self, path):
        self.env["LOOMSPAN_NETWORK_PROFILE"] = str(private(path))
        p = self.profile = json.loads(private(path).read_bytes())
        check(p["Nodes"] == {k: v["uid"] for k, v in self.nodes.items()}, "profile-nodes")
        require(p.get("Version") == 1 and p.get("Routes") and isinstance(p.get("Translations"), list),
                "network-profile")
        for key in ("Private", "DNS", "NFS", "PublicHost", "ProbeImage"):
            require(p.get(key), key)
        host = require(self.config.get("publicControl"), "public-control-disabled")
        check(public_hostname(host) and host == p["PublicHost"], "public-control-hostname")
        check(host != self.host.rstrip(".")
              and p["ProbeImage"] == self.release.images["backend"], "profile-controls")

    def kube(self, *args):
        return process(["kubectl", "--context", self.context, "--request-timeout=30s",
                        *args], self.env)

    def get(self, resource, name=None, namespace=None, selector=None):
        args = ["get", resource, "-ojson"]
        if name:
            args.extend([name, "--ignore-not-found"])
        if namespace:
            args.extend(["-n", namespace])
        if selector:
            args.extend(["-l", selector])
        result = self.kube(*args)
        obj = json.loads(result) if result.strip() else None
        return obj if name else obj["items"]

    def pin(self, write=False):
        check(not write or not self.shared, "read-only")
        check(json.loads(private(self.env["LOOMSPAN_NETWORK_PROFILE"]).read_bytes())
              == self.profile, "profile-changed")
        ns = self.get("namespace", "kube-system")
        check(uid(ns) == self.cluster, "cluster")
        if not self.shared:
            lease = valid(self.config["lease"], ID)
            labels = ns["metadata"].get("annotations", {})
            check(labels.get("suite.loomspan.dev/allocation") == self.case + ":" + lease,
                  "allocation")
        nodes = self.get("nodes")
        check(len(nodes) == len(self.nodes)
              and {n["metadata"]["name"] for n in nodes} == set(self.nodes), "topology")
        for node in nodes:
            spec = self.nodes[node["metadata"]["name"]]
            info = node["status"]["nodeInfo"]
            check(uid(node) == spec["uid"] and ready(node) and info["operatingSystem"] == "linux"
                  and info["architecture"] == spec["arch"]
                  and info["kubeletVersion"] == spec["version"], "node")
        return nodes

    def site(self, action, observe=None, **inputs):
        self.pin(write=action not in ("inspect", "snapshot", "handler", "credentials", "image-platform"))
        payload = dict(run=self.run, case=self.case, cluster=self.cluster, context=self.context,
                       nodes=self.nodes, hostname=self.host, images=self.release.images,
                       archives=getattr(self.release, "archives", {}),
                       lease=self.config.get("lease"), **inputs)
        result = json.loads(process([self.operator, action], self.env,
                                    json.dumps(payload).encode(), timeout=1200))
        if observe is not None:
            # Examine possible delivery before discarding an incomplete envelope.
            observe(result)
        check(result["cluster"] == self.cluster and result["run"] == self.run, "site-target")
        return result

    def inventory(self, clean=True):
        nodes = self.pin()
        if clean and not self.shared:
            for ns in (MANAGEMENT, ENGINE):
                check(not self.get("namespace", ns), "not-clean")
            check(not self.get("runtimeclass", "loomspan-guard")
                  and all(GUARD not in n["metadata"]["labels"] for n in nodes), "not-clean")
        p = self.profile
        try:
            ranges = self.get("servicecidrs.networking.k8s.io")
        except Error:
            raise Missing("service-cidr") from None
        require([r["spec"]["cidrs"] for r in ranges] == [[p["Services"]]], "service-cidr")
        dns = require(self.get("service", "kube-dns", "kube-system"), "DNS")
        require(dns["spec"]["clusterIP"] == p["DNS"], "DNS")
        for kind, name, reason in [("crd", "ingressroutes.traefik.io", "traefik-crd"),
                                   ("crd", "certificates.cert-manager.io", "certificate-api"),
                                   ("crd", "clusterissuers.cert-manager.io", "issuer-api"),
                                   ("csidriver", "driver.longhorn.io", "longhorn-csi"),
                                   ("crd", "volumes.longhorn.io", "longhorn-api")]:
            require(self.get(kind, name), reason)
        issuer = require(self.get("clusterissuer", self.issuer), "issuer")
        require(ready(issuer), "issuer")
        versions = {}
        for kind, name, ns, minimum in [
                ("deployment", "traefik", "kube-system", (3, 8)),
                ("daemonset", "longhorn-manager", "longhorn-system", (1, 13))]:
            obj = require(self.get(kind, name, ns), name)
            containers = obj["spec"]["template"]["spec"]["containers"]
            image, = [c["image"] for c in containers if c["name"] == name]
            match = re.search(r":v?(\d+)\.(\d+)\.(\d+)(?:@|$)", image)
            require(match and tuple(map(int, match.groups()[:2])) >= minimum
                    and obj.get("status", {}).get("availableReplicas" if kind == "deployment"
                                          else "numberReady", 0) > 0, name)
            versions[name] = ".".join(match.groups())
        observed = self.site("inspect")["observations"]
        facts = []
        for n in nodes:
            name = n["metadata"]["name"]
            subnet, = n["spec"]["podCIDRs"]
            require(ipaddress.IPv4Network(subnet).subnet_of(ipaddress.IPv4Network(p["Pods"])),
                    "pod-cidr")
            info, expected = n["status"]["nodeInfo"], self.nodes[name]
            check(observed[name]["uid"] == uid(n)
                  and observed[name]["execution"] == expected["execution"], "provenance")
            infrastructure(observed[name], p, self.release)
            facts.append(dict(name=name, uid=uid(n), arch=expected["arch"],
                              execution=expected["execution"],
                              k3s=valid(info["kubeletVersion"], r"v\d+\.\d+\.\d+\+k3s\d+"),
                              runtime=valid(info["containerRuntimeVersion"], r"containerd://[0-9a-z.+-]+"),
                              kernel=valid(info["kernelVersion"], r"[0-9][a-zA-Z0-9.+_-]+")))
        return dict(cluster=self.cluster, nodes=facts, versions=versions, family="IPv4",
                    controls=list(CONTROLS), ingress=valid(self.config["ingress"], "local|public"))

    def admin(self, name):
        check(GUARD not in next(n for n in self.pin(write=True)
                                if n["metadata"]["name"] == name)["metadata"]["labels"],
              "not-quarantined")
        node = self.nodes[name]
        arch = node["arch"]
        guard = self.release.bundles[arch]["guard"]
        response = self.site("prepare-node", node=name, binary=str(self.release.root / arch /
                             "loomspan-guard"), sha256=guard)
        match = re.fullmatch(r"guard v1 (" + ID + r") installed; restart K3s and verify before scheduling",
                             response["stdout"].strip())
        check(match and response["sha256"] == guard, "node-preparation")
        revision = match.group(1)
        check(self.revision in (None, revision), "mixed-revision")
        self.revision = revision
        self.site("restart", node=name)
        self.handler(name)
        return dict(revision=revision, binary=guard)

    def handler(self, name):
        obs = self.site("handler", node=name)
        check(obs["handler"] == "loomspan-guard" and obs["revision"] == self.revision
              and obs["sha256"] == self.release.bundles[self.nodes[name]["arch"]]["guard"]
              and obs["cgroup"] in ("systemd", "cgroupfs")
              and obs["cgroup"] == obs["hostCgroup"], "handler")

    def installer(self, operation, handles=None, negative=False):
        self.pin(write=operation not in ("check", "render-egress"))
        args = [self.release.installer, operation, "--context", self.context]
        if operation in ("initialize", "recover", "check"):
            args.extend(["--cluster-issuer", self.issuer])
        if operation in ("initialize", "recover"):
            args.extend(["--hostname", self.host, "--ingress-tls-secret", "loomspan-ingress-tls",
                         "--postgres-secret", "loomspan-postgres"])
            if "postgresCAKey" in self.config:
                args.extend(["--postgres-ca-key", self.config["postgresCAKey"]])
            if operation == "initialize":
                args.extend(["--initial-config", str(private(self.config["initial"]))])
            else:
                args.extend(["--recovered-volume", valid(handles["shared"], NAME),
                             "--recovered-history-volume", valid(handles["history"], NAME)])
        if negative or operation in ("initialize", "recover"):
            code, output = terminal(args, self.env, None if negative else self.config["passphrase"])
            if negative:
                check(code == 1 and PROMPT not in output, "preflight-not-rejected")
                return output
            lines = output.splitlines()
            if code == 1 and len(lines) == 2 and lines[0] == ("Context: "+self.context).encode():
                probe_failure(lines[1], self.nodes)
            check(code == 0, "installer")
            return output
        return process(args, self.env, timeout=1200,
                       probe_nodes=self.nodes if operation in ("verify-nodes", "reconcile") else ())

    def check(self):
        before = self.site("snapshot")["resources"]
        check(before and self.get("runtimeclass", "loomspan-guard")["handler"]
              == "loomspan-guard", "runtime-class")
        self.installer("check")
        check(before == self.site("snapshot")["resources"], "check-wrote")
        return dict(liveProbes="not-established-by-check")

    def promote(self):
        output = self.installer("verify-nodes").decode().strip()
        label = GUARD + "=" + self.revision[:60]
        check(output.splitlines() == ["Context: " + self.context,
                                      "Verified candidates. Administrator eligibility label " + label],
              "eligibility")
        for n in self.pin(write=True):
            meta = n["metadata"]
            if GUARD in meta["labels"]:
                check(meta["labels"][GUARD] == self.revision[:60], "eligibility")
                continue
            self.pin(write=True)
            self.kube("label", "node", meta["name"], label,
                      "--resource-version=" + valid(meta["resourceVersion"], r"\d+"))
        check(all(n["metadata"]["labels"].get(GUARD) == self.revision[:60]
                  for n in self.pin()), "promotion")
        return dict(revision=self.revision, controls=list(CONTROLS), guarded=True,
                    preflight="verify-nodes", publicControl=self.config["publicControl"])

    def network_policies(self, expected_ingress=None):
        # Kubernetes unions the permissions of all matching policies. As in
        # Cloud's checkEnginePolicies, allow extra deny-only policies.
        specs = {}
        for namespace, names in (
                (ENGINE, {POLICY, "loomspan-engine-api-ingress"}),
                (MANAGEMENT, {"loomspan-management-default-deny", "loomspan-backend-ingress"})):
            for policy in self.get("networkpolicy", namespace=namespace):
                meta, spec = policy["metadata"], policy["spec"]
                name = meta["name"]
                if name in names:
                    check(not meta.get("deletionTimestamp"), "deleting-policy")
                    specs[name] = spec
                else:
                    check(not spec.get("ingress") and not spec.get("egress"), "extra-policy")
            check(names <= specs.keys(), "missing-policy")
        desired = json.loads(self.installer("render-egress"))
        check(specs[POLICY] == desired["spec"], "engine-egress")
        if expected_ingress is not None:
            check(all(specs[name] == spec for name, spec in expected_ingress.items()), "ingress-policy")
        return digest(json.dumps(specs, sort_keys=True).encode())

    def trace_projection(self, spec, shared, recorded):
        # The engine sees only the trace subdirectory, never the whole CSI volume.
        volume = self.get("volumes.longhorn.io", shared, "longhorn-system")
        service = self.get("service", shared, "longhorn-system")
        host = str(ipaddress.IPv4Address(service["spec"]["clusterIP"]))
        path = "/" + shared + "/engine-traces"
        check(service["spec"]["type"] == "ClusterIP" and
              any(p["port"] == 2049 and p["protocol"] == "TCP" for p in service["spec"]["ports"])
              and volume["status"]["shareEndpoint"] == "nfs://" + host + "/" + shared
              and recorded == dict(host=host, path=path, serviceUID=uid(service)), "nfs-share")
        nfs = spec.get("nfs", {})
        check(nfs.get("server") == host and nfs.get("path") == path and not nfs.get("readOnly")
              and spec["persistentVolumeReclaimPolicy"] == "Retain"
              and spec["mountOptions"] == ["nfsvers=4.1", "hard", "noresvport", "proto=tcp"],
              "trace-projection")

    def health(self):
        nodes = self.pin()
        namespace = self.get("namespace", ENGINE)
        check(namespace and not namespace["metadata"].get("deletionTimestamp") and
              namespace["metadata"]["labels"].get("pod-security.kubernetes.io/enforce")
              == "restricted", "engine-admission")
        policies = self.network_policies()
        for node in nodes:
            check(node["metadata"]["labels"][GUARD] == self.revision[:60], "eligibility")
            self.handler(node["metadata"]["name"])
        state = self.get("configmap", "loomspan-storage-state", MANAGEMENT)
        record = json.loads(state["data"]["bootstrap.json"])
        check(record["Complete"] is True, "incomplete-bootstrap")
        facts = {entry["Name"]: entry["Facts"] for entry in record["Entries"] if "Facts" in entry}
        identity = dict(cluster=self.cluster, origin="https://" + self.host, policies=policies,
                        profile=digest(json.dumps(self.profile, sort_keys=True).encode()),
                        installation=uid(state),
                        nodes=sorted(uid(n) for n in nodes), revision=self.revision,
                        release=self.release.evidence, workloads={})
        handles = {}
        for role, namespace, name, claims in [
                ("backend", MANAGEMENT, "loomspan-cloud",
                 {"loomspan-data": "ReadWriteMany", "loomspan-history": "ReadWriteOnce"}),
                ("engine", ENGINE, "execution-engine", {"loomspan-engine-traces": "ReadWriteMany"})]:
            deployment = self.get("deployment", name, namespace)
            check(deployment["spec"]["replicas"] == 1 and all(
                deployment["status"][k] == 1 for k in ("replicas", "readyReplicas",
                                                       "updatedReplicas", "availableReplicas")),
                  "singleton")
            certs = self.get("certificates", namespace=namespace)
            required = ({"loomspan-management-client-tls", "loomspan-retention-server-tls",
                         "loomspan-retention-worker-tls"} if role == "backend" else
                        {"loomspan-engine-server-tls", "loomspan-engine-readiness-tls"})
            check(required <= {c["metadata"]["name"] for c in certs if ready(c)
                               and c["spec"]["issuerRef"]["name"] == self.issuer
                               and c["spec"]["issuerRef"]["kind"] == "ClusterIssuer"}, "certificates")
            pods = self.get("pods", namespace=namespace, selector="app.kubernetes.io/name=" + name)
            check(len(pods) == 1 and ready(pods[0]), "singleton-pod")
            pod = pods[0]
            spec = pod["spec"]
            container, = spec["containers"]
            status, = pod["status"]["containerStatuses"]
            image = self.release.images[role]
            check(spec["nodeName"] in self.nodes and status["ready"] is True and
                  container["image"] == image == deployment["spec"]["template"]["spec"]
                  ["containers"][0]["image"], "workload-image")
            image_id = valid(status["imageID"].split("@")[-1], "sha256:" + ID)
            if "oci" in self.release.evidence:
                arch = self.nodes[spec["nodeName"]]["arch"]
                platform = self.release.evidence["oci"][role]["platforms"][arch]
                check(image_id in (image.split("@")[1], platform["manifestDigest"],
                                   platform["configDigest"]), "platform-image")
            elif image_id != image.split("@")[1]:
                # Some CRI implementations report the platform manifest or config.
                node = spec["nodeName"]
                platform = self.site("image-platform", node=node, role=role)
                check(platform["index"] == image and platform["arch"] == self.nodes[node]["arch"]
                      and image_id in (valid(platform["manifestDigest"], "sha256:"+ID),
                                       valid(platform["configDigest"], "sha256:"+ID)), "platform-image")
            if role == "engine":
                for template in (spec, deployment["spec"]["template"]["spec"]):
                    engine, = template["containers"]
                    check(template.get("runtimeClassName") == "loomspan-guard"
                          and template.get("nodeSelector", {}).get(GUARD) == self.revision[:60]
                          and engine.get("command") == ["/app/guard-launch.sh"]
                          and {"name": "LOOMSPAN_GUARD", "value": self.revision} in engine["env"],
                          "unguarded")
            else:
                check({"name": "LOOMSPAN_PUBLIC_ORIGIN", "value": identity["origin"]}
                      in container["env"], "origin")
            volumes = {v["name"]: v["persistentVolumeClaim"]["claimName"] for v in spec["volumes"]
                       if "persistentVolumeClaim" in v}
            mounts = {(volumes[m["name"]], m["mountPath"], m.get("subPath", ""))
                      for m in container["volumeMounts"] if m["name"] in volumes}
            expected = ({("loomspan-data", "/var/lib/loomspan/"+path, path)
                         for path in ("packs", "engine-traces", "manual-uploads")} |
                        {("loomspan-history", "/var/lib/loomspan/application-history", ""),
                         ("loomspan-data", "/etc/loomspan/config", "config")}
                        if role == "backend" else
                        {("loomspan-engine-traces", "/var/lib/loomspan/engine-traces", "")})
            check(mounts == expected, "mounts")
            for claim, access in claims.items():
                pvc = self.get("pvc", claim, namespace)
                check(pvc["status"]["phase"] == "Bound" and access in pvc["spec"]["accessModes"],
                      "claim")
                pv = self.get("pv", pvc["spec"]["volumeName"])
                stage = {"loomspan-data": "shared binding", "loomspan-history": "history binding",
                         "loomspan-engine-traces": "trace binding"}[claim]
                binding = facts[stage]
                check(pv["status"]["phase"] == "Bound" and uid(pv) == binding["pvUID"]
                      and pv["spec"]["claimRef"]["uid"] == uid(pvc) == binding["claimUID"], "binding")
                if role == "engine":
                    self.trace_projection(pv["spec"], handles["loomspan-data"], facts["NFS share"])
                    continue
                csi = pv["spec"]["csi"]
                check(csi["driver"] == "driver.longhorn.io"
                      and pvc["spec"]["volumeName"] == binding["pvName"]
                      and csi["volumeHandle"] == binding["volumeHandle"], "binding")
                handle = handles[claim] = csi["volumeHandle"]
                volume = self.get("volumes.longhorn.io", handle, "longhorn-system")
                check(uid(volume) == binding["volumeUID"] and volume["spec"]["encrypted"] is True
                      and volume["spec"]["accessMode"] == ("rwx" if access == "ReadWriteMany" else "rwo")
                      and volume["status"]["state"] == "attached", "encrypted-storage")
            identity["workloads"][role] = dict(deployment=uid(deployment), pod=uid(pod),
                                               imageID=image_id, node=spec["nodeName"])
        check(handles["loomspan-data"] != handles["loomspan-history"], "storage")
        identity["storage"] = {key: digest(value.encode()) for key, value in handles.items()}
        identity["storage"]["bindings"] = digest(json.dumps(facts, sort_keys=True).encode())
        return identity


def workflow(run, case, config, directory, targets, group):
    from pathlib import Path
    from . import rehearsal
    from .candidate import select as select_cloud
    from .smoke import Application

    def release():
        nonlocal cfg, selected, upgrade
        cfg = json.loads(private(config).read_bytes())
        selected = select_cloud(cfg, Path(directory))
        if case == "maintenance":
            extra = Path(directory) / "upgrade"
            extra.mkdir()
            upgrade = select_cloud(cfg["upgrade"], extra)
        return selected.evidence

    def inventory():
        nonlocal primary, secondary, app
        primary = Target(cfg, selected, case, run)
        targets.append(primary)
        if case == "maintenance":
            arch = next(iter(primary.nodes.values()))["arch"]
            require(arch in upgrade.bundles, "upgrade-node-bundle")
            check(upgrade.bundles[arch] != selected.bundles[arch], "same-release")
            # Validate the upgraded profile and probe before mutating the base allocation.
            Target(dict(cfg, profile=cfg["upgrade"]["profile"]), upgrade, case, run)
        if case in ("recover", "fault-recover"):
            for key in ("source", "checkout", "framework", "candidate", "version", "bundles", "archives"):
                if key in cfg["replacement"]:
                    check(key in cfg and cfg["replacement"][key] == cfg[key], "replacement-release")
            secondary = Target(cfg["replacement"], selected, case, run)
            check(primary.cluster != secondary.cluster and primary.config["lease"]
                  != secondary.config["lease"], "aliased-allocation")
            targets.append(secondary)
        observations = [t.inventory() for t in targets]
        app = Application(primary)
        for t in targets:
            if not t.shared:
                for key in ("passphrase", "initial") if t is primary else ("passphrase",):
                    private(require(t.config.get(key), "missing-"+key))
                private(require(t.config["smoke"].get("token"), "missing-token"))
                require(t.config["smoke"].get("invoke") and "expected" in t.config["smoke"],
                        "missing-smoke-input")
                if "postgresCAKey" in t.config:
                    valid(t.config["postgresCAKey"], r"[a-zA-Z0-9._-]+")
        if not primary.shared:
            pack = private(require(app.cfg.get("pack"), "missing-pack"))
            check(digest(pack.read_bytes()) == require(app.cfg.get("sha256"), "missing-pack-pin"), "pack")
        for t in targets:
            if not t.shared:
                claim = t.site("claim")
                check(claim["holder"] == run, "not-exclusive")
                t.owned = True
        return observations

    def attach():
        primary.revision = valid(cfg["identity"]["revision"], ID)
        primary.check()
        observed = primary.health()
        check(observed == cfg["identity"], "incompatible")
        app.verify(invoke=False)
        group["identity"] = observed
        return observed

    def fresh():
        primary.installer("initialize")
        group["identity"] = primary.health()
        evidence = app.publish()
        check(group["identity"] == primary.health(), "changed-installation")
        if case == "install":
            primary.site("preserve")
            primary.owned = False
            group["preserved"] = True
        return evidence

    def reconcile():
        before = primary.health()
        check(before == group["identity"], "identity")
        app.verify()
        primary.installer("reconcile")
        check(before == primary.health(), "reconcile-changed")
        return dict(session=app.verify(), engine=before["workloads"]["engine"]["pod"])

    def prepare(target):
        target.installer("prepare")

    def inputs(target):
        target.site("inputs")

    def restore():
        nonlocal snapshot, handles, restored_app
        snapshot, handles = rehearsal.backup(primary, secondary, app)
        restored_app = Application(secondary)
        check(restored_app.namespace == app.namespace and
              all(restored_app.cfg[k] == app.cfg[k] for k in ("invoke", "expected")), "wrong-smoke")
        restored_app.version = app.version
        return dict(backup=snapshot["set"])

    def recover():
        secondary.installer("recover", handles)
        return rehearsal.recovered(secondary, restored_app, snapshot, handles)

    cfg = selected = upgrade = primary = secondary = app = snapshot = handles = restored_app = None
    actions = dict(release=release, inventory=inventory)
    if case == "attach":
        actions.update(attach=attach, fresh=lambda: None)
        return actions
    if case == "retry":
        actions["retry"] = lambda: rehearsal.interruptions(primary)
    actions.update(administrator=lambda: primary.admin(next(iter(primary.nodes))),
                   prepare=lambda: prepare(primary), check=lambda: primary.check(),
                   promote=lambda: primary.promote(), inputs=lambda: inputs(primary))
    if case == "fault-initialize":
        actions[case] = lambda: rehearsal.fault(primary, "initialize")
    actions["fresh"] = fresh
    if case == "compose":
        actions["reuse"] = lambda: dict(session=app.verify())
        actions["reconcile"] = reconcile
    if case == "fault-reconcile":
        actions[case] = lambda: rehearsal.fault(primary, "reconcile", app)
    if case == "worker":
        actions[case] = lambda: rehearsal.worker(primary, app)
    if case == "maintenance":
        actions[case] = lambda: rehearsal.maintenance(primary, app, upgrade)
    if case in ("recover", "fault-recover"):
        actions.update(restore=restore,
                       replacement_admin=lambda: secondary.admin(next(iter(secondary.nodes))),
                       replacement_prepare=lambda: prepare(secondary),
                       replacement_check=lambda: secondary.check(),
                       replacement_promote=lambda: secondary.promote(),
                       replacement_inputs=lambda: inputs(secondary))
        if case == "fault-recover":
            actions[case] = lambda: rehearsal.fault(secondary, "recover", handles=handles)
        actions["recover"] = recover
    return actions
