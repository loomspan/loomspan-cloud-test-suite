import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from suite.__main__ import main


class CloudTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        env = patch.dict("os.environ", HOME=temp.name, KUBECONFIG="/canary")
        env.start()
        self.addCleanup(env.stop)
        self.config = self.home / "canary"
        self.config.touch(mode=0o600)

    def invoke(self, config, case="install", status=1):
        self.config.write_text(json.dumps(config))
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(main(["cloud", case, "--config", str(self.config)]), status)
        path = Path(out.getvalue().splitlines()[0])
        self.assertFalse(path.stat().st_mode & 0o077)
        self.assertNotIn("canary", out.getvalue() + path.read_text())
        return json.loads(path.read_text())["environments"][0]

    def test_missing_release_blocks_install(self):
        with patch("subprocess.Popen") as launch:
            steps = self.invoke({"source": "published"})["steps"]
            launch.assert_not_called()
        self.assertEqual(("unmet", "release"), (steps[0]["status"], steps[0]["reason"]))
        self.assertTrue(all(s["status"] == "skipped" for s in steps[1:]))

    def bundle(self, arch, extra=None, engine=None, version="1.0.0"):
        import tarfile
        from suite.release import digest
        top = "loomspan-installer-1.0.0-linux-" + arch
        path = self.home / (top + ".tar.gz")
        binary = b"\x7fELF\x02\x01" + bytes(12) + bytes([62 if arch == "amd64" else 183, 0])
        self.images = dict(backend="ghcr.io/loomspan/loomspan-management-backend@sha256:" + "a"*64,
                           engine=engine or "ghcr.io/loomspan/loomspan-execution-engine@sha256:" + "b"*64)
        self.guard = digest(binary)
        with tarfile.open(path, "w:gz") as tar:
            for name, data in [
                    ("loomspan-guard", binary), ("loomspan-installer", binary),
                    ("loomspan-guard.sha256", (self.guard + "  loomspan-guard").encode()),
                    ("workload-images.json", json.dumps(dict(schemaVersion=1, cloudVersion=version,
                                                            **self.images)).encode())]:
                info = tarfile.TarInfo(top + "/" + name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            if extra:
                info = tarfile.TarInfo(top + "/" + extra)
                if extra == "link":
                    info.type = tarfile.SYMTYPE
                tar.addfile(info)
        sha = digest(path.read_bytes())
        Path(str(path) + ".sha256").write_text(sha + "  " + path.name)
        return dict(archive=str(path), sha256=sha)

    def test_release_binding(self):
        for extra in ("../escape", "link", "loomspan-guard"):
            with self.subTest(extra=extra), patch("subprocess.run") as launch:
                cfg = dict(source="published", version="1.0.0", bundles={"amd64": self.bundle("amd64", extra)})
                self.assertEqual("fail", self.invoke(cfg)["steps"][0]["status"])
                launch.assert_not_called()
        for kwargs in (dict(engine="mutable"), dict(version="2.0.0"), {}):
            cfg = dict(source="published", version="1.0.0", bundles={"amd64": self.bundle("amd64", **kwargs)})
            if not kwargs:
                cfg["bundles"]["amd64"]["sha256"] = "a"*64
            with patch("subprocess.run") as launch:
                self.assertEqual("fail", self.invoke(cfg)["steps"][0]["status"])
                launch.assert_not_called()

    def configure(self):
        from suite.release import digest
        from uuid import uuid4
        self.ids = [str(uuid4()) for _ in range(8)]
        self.calls = []
        self.revision = "c"*64
        self.labels = {"node-role.kubernetes.io/control-plane": "true"}
        self.prepared = False
        self.fault = False
        self.probe = ""
        self.writes = []
        self.bad = ""
        self.joined = False
        self.version = "v1.37.3+k3s1"
        self.stopped = False
        self.backup = "d"*64
        self.replacement = False
        self.omit = ""
        self.fail_cleanup = False
        self.bundles = {k: self.bundle(k) for k in ("arm64", "amd64")}
        self.profile = dict(Version=1, Nodes={"server": self.ids[1]}, ProbeImage=self.images["backend"],
                            Private="10.0.0.1:80", NFS="10.0.0.2:2049", PublicHost="probe.example",
                            Services="10.43.0.0/16", Pods="10.42.0.0/16", DNS="10.43.0.10",
                            Routes=["10.0.0.0/24"], Translations=[])
        profile = self.home / "profile"
        profile.touch(mode=0o600, exist_ok=True)
        profile.write_text(json.dumps(self.profile))
        private = self.home / "token"
        private.touch(mode=0o600, exist_ok=True)
        private.write_bytes(b"canary")
        self.cfg = dict(source="published", version="1.0.0", bundles=self.bundles, cluster=self.ids[0], lease="a"*64,
                        context="test", hostname="cloud.localhost", issuer="issuer", ingress="local",
                        publicControl="probe.example",
                        nodes=dict(server=dict(arch="amd64", execution="native", uid=self.ids[1],
                                               version="v1.37.3+k3s1")), profile=str(profile),
                        operator=str(private), kubeconfig=str(private), initial=str(private),
                        passphrase=str(private), smoke=dict(namespace="u1-test", token=str(private),
                        pack=str(private), sha256=digest(b"canary"), invoke=dict(skill="echo"),
                        expected="canary"))
        return self.cfg

    def site(self, action, data):
        self.calls.append(action)
        out = dict(cluster=self.ids[0], run=data["run"])
        if action == "inspect":
            obs = dict(uid=self.ids[1], execution="native", flannel="1.0.0", containerd=3,
                       runtime="runc", policy="enforcing", authorization="Node",
                       admission="NodeRestriction", nfs="4.1", encryption="dm-crypt",
                       auth=200, postgres="migrated", images=self.images, privateTCP="connected",
                       nfsTCP="connected", head=200, answers=["1.1.1.1"],
                       issuer=["dns", "uri", "client", "server", "ca"],
                       private=self.profile["Private"], DNS=self.profile["DNS"], NFS=self.profile["NFS"])
            obs["public HTTPS"] = self.profile["PublicHost"]
            obs.pop(self.omit, None)
            out["observations"] = {"server": obs}
            if self.joined:
                out["observations"]["worker"] = dict(obs, uid=self.ids[6])
        if action == "join":
            self.joined = True
            out["uid"] = self.ids[6]
            path = self.home / "worker"
            path.touch(mode=0o600)
            path.write_text(json.dumps(dict(self.profile, Nodes=dict(self.profile["Nodes"], worker=self.ids[6]))))
        if action == "replace-engine" and self.bad != "replacement":
            self.ids[2] = self.ids[4]
        if action == "interrupt-node":
            out.update(signal=9, original=self.backup, backup=self.backup)
        if action == "conflict-node":
            out.update(exit=1, before="f"*64, after="f"*64, backup=self.backup)
        if action == "quiesce":
            self.stopped = True
        if action == "switch-k3s":
            self.version = data["version"]
            self.revision = ("e" if self.version == "v1.38.0+k3s1" else "c")*64
            if self.version == "v1.37.3+k3s1" and self.bad == "rollback":
                self.revision = "d"*64
        if action in ("quiesce-backup", "restore"):
            for key in ("postgres", "shared", "history"):
                value = dict(set=self.backup, digest="a"*64, files=["sqlite", "wal"])
                out[key] = value if action == "quiesce-backup" or key == "postgres" else dict(source=value, handle=key)
            if action == "quiesce-backup":
                self.stopped = True
                out.update(writers=[], sqliteFiles=["sqlite", "wal"], console="a"*64,
                           tls="b"*64, set=self.backup)
                if self.bad == "missing-sidecar":
                    out["history"]["files"] = ["sqlite"]
            else:
                self.replacement = True
                if self.bad == "wrong-backup":
                    out["shared"]["source"]["digest"] = "f"*64
        if action in ("quiesce-backup", "credentials"):
            out.update(protected="d"*64, historyRecord="b"*64, trace="e"*64)
            if action == "credentials":
                out.update(console="c"*64, tls="c"*64)
                if self.bad == "credential-reuse":
                    out["console"] = "a"*64
                if self.bad == "wrong-trace":
                    out["trace"] = "a"*64
        if action == "claim":
            out["holder"] = data["run"]
        if action == "image-platform":
            out.update(index=self.images[data["role"]], arch="amd64",
                       manifestDigest="sha256:"+"e"*64, configDigest="sha256:"+"d"*64)
        if action == "prepare-node":
            out.update(sha256=self.guard, stdout=f"guard v1 {self.revision} installed; restart K3s and verify before scheduling")
        if action == "handler":
            out.update(handler="loomspan-guard" if self.bad != "handler" else "wrong", backup=self.backup,
                       revision=self.revision, sha256=self.guard, cgroup="systemd", hostCgroup="systemd")
        if action == "snapshot":
            out["resources"] = {"state": "canary"}
        if action == "disconnect-private":
            self.fault = True
        if action == "restore-private":
            self.fault = False
        if action == "start-audit":
            out["cursor"] = 1
        if action == "stop-audit":
            events = [dict(resource="pods", namespace="loomspan-management", uid=self.ids[5],
                           name="loomspan-probe-"+"a"*24, verb=v) for v in ("create", "delete")]
            out.update({"from": 1, "to": 2, "events": events+self.writes, "gaps": []})
            out["starts"] = [dict(uid=self.ids[2], runtime="loomspan-guard", revision=self.revision)]
        if action == "release":
            report, = (Path.home() / ".loomspan-suite/reports").glob("*" + data["run"] + ".json")
            self.assertNotEqual("running", json.loads(report.read_text())["environments"][0]["steps"][-1]["status"])
            if self.fail_cleanup:
                raise RuntimeError("canary")
        return out

    def kube(self, args):
        from suite.cloud import GUARD
        if args[0] == "label":
            self.calls.append("label")
            if args[3].endswith("-"):
                self.labels.pop(GUARD)
            else:
                self.labels[GUARD] = self.revision[:60]
            return {}
        _, kind, _, *opts = args
        name = opts[0] if opts else ""
        meta = dict(uid=self.ids[0], name=name, annotations={"private": "canary",
                    "suite.loomspan.dev/allocation": self.cfg["purpose"]+":"+self.cfg["lease"]})
        ready = dict(conditions=[dict(type="Ready", status="True")])
        if kind == "namespace":
            if name == "loomspan-engine" and self.prepared:
                meta["labels"] = {"pod-security.kubernetes.io/enforce":
                                  "baseline" if self.bad == "admission" else "restricted"}
                return dict(metadata=meta)
            return dict(metadata=meta) if name == "kube-system" else None
        if kind in ("nodes", "node"):
            info = dict(operatingSystem="linux", architecture="amd64", kubeletVersion=self.version,
                        kernelVersion="6.8", containerRuntimeVersion="containerd://2.1")
            items = [dict(metadata=dict(name="server", uid=self.ids[1],
                        labels=self.labels, resourceVersion="1"), status=dict(ready, nodeInfo=info),
                        spec=dict(podCIDRs=["10.42.0.0/24"]))]
            if self.joined:
                items.append(dict(items[0], metadata=dict(name="worker", uid=self.ids[6],
                             labels=getattr(self, "worker_labels", {}), resourceVersion="1")))
            return dict(items=items) if kind == "nodes" else items[-1]
        if kind == "runtimeclass":
            return dict(handler="loomspan-guard") if self.prepared else None
        if kind == "servicecidrs.networking.k8s.io":
            return dict(items=[dict(spec=dict(cidrs=[self.profile["Services"]]))])
        if kind == "service":
            if name == "shared":
                return dict(metadata=meta, spec=dict(type="ClusterIP", clusterIP="10.43.0.20",
                            ports=[dict(protocol="TCP", port=2049)]))
            return dict(spec=dict(clusterIP=self.profile["DNS"]))
        if kind == "networkpolicy":
            if name != "-n":
                return dict(metadata=meta, spec={"egress": [{}] if self.bad == "policy" else []})
            engine = "loomspan-engine" in opts
            names = (["loomspan-engine-workload-egress", "loomspan-engine-api-ingress"] if engine else
                     ["loomspan-management-default-deny", "loomspan-backend-ingress"])
            items = [dict(metadata=dict(meta, name=n), spec={"policyTypes": ["Ingress"]})
                     for n in names]
            if engine:
                items[0]["spec"] = {"egress": [{}] if self.bad == "policy" else []}
            elif self.bad == "changed-ingress":
                items[1]["spec"]["ingress"] = [{}]
            if self.bad == ("extra-engine" if engine else "extra-management"):
                items.append(dict(metadata=dict(meta, name="unexpected"), spec={"ingress": [{}]}))
            if engine and self.bad == "missing-ingress":
                items.pop()
            return dict(items=items)
        if kind == "configmap":
            entries = []
            for key, claim in [("history", "loomspan-history"), ("shared", "loomspan-data"),
                               ("trace", "loomspan-engine-traces")]:
                facts = dict(claimUID=self.ids[0], pvUID=self.ids[0])
                if key != "trace":
                    facts.update(pvName=claim, volumeHandle=key, volumeUID=self.ids[0])
                entries.append(dict(Name=key+" binding", Facts=facts))
            entries.append(dict(Name="NFS share", Facts=dict(host="10.43.0.20",
                        path="/shared/engine-traces", serviceUID=self.ids[0])))
            record = dict(Complete=True, Entries=entries)
            return dict(metadata=meta, data={"bootstrap.json": json.dumps(record)})
        if kind in ("csidriver", "crd", "clusterissuer"):
            if name == self.omit:
                return None
            return dict(metadata=meta, status=ready)
        if kind == "certificates":
            names = (["engine-server", "engine-readiness"] if "loomspan-engine" in opts else
                     ["management-client", "retention-server", "retention-worker"])
            if self.bad == "certificate":
                names.pop()
            return dict(items=[dict(metadata=dict(meta, name="loomspan-"+cert+"-tls"), status=ready,
                                    spec=dict(issuerRef=dict(kind="ClusterIssuer", name="issuer")))
                               for cert in names])
        if kind in ("deployment", "daemonset", "pods"):
            engine = "loomspan-engine" in opts
            role = "engine" if engine else "backend"
            image = {"traefik": "t:v3.8.1", "longhorn-manager": "l:v1.13.1"}.get(name, self.images[role])
            claims = ["loomspan-engine-traces"] if engine else ["loomspan-data", "loomspan-history"]
            env = [dict(name="LOOMSPAN_GUARD", value=self.revision),
                   dict(name="LOOMSPAN_PUBLIC_ORIGIN", value="https://"+self.cfg["hostname"])]
            mounts = ([dict(name=claims[0], mountPath="/var/lib/loomspan/engine-traces")] if engine else
                      [dict(name=claims[0], mountPath="/var/lib/loomspan/"+p, subPath=p)
                       for p in ("packs", "manual-uploads", "engine-traces")] +
                      [dict(name=claims[0], mountPath="/etc/loomspan/config", subPath="config"),
                       dict(name=claims[1], mountPath="/var/lib/loomspan/application-history")])
            if self.bad == "mount":
                mounts[0]["mountPath"] = "/incorrect"
            container = dict(name=name, image=image, env=env, volumeMounts=mounts)
            if engine and self.bad != "launcher":
                container["command"] = ["/app/guard-launch.sh"]
            placement = getattr(self, "engine_node", "server") if engine else "server"
            spec = dict(containers=[container], runtimeClassName="loomspan-guard", nodeName=placement,
                        nodeSelector={GUARD: self.revision[:60]},
                        volumes=[dict(name=c, persistentVolumeClaim=dict(claimName=c)) for c in claims])
            if kind == "pods":
                if self.stopped:
                    if not engine:
                        mount = dict(name="data", readOnly=self.bad != "writer")
                        keeper = dict(name="keepalive", command=["/bin/sleep", "infinity"],
                                      volumeMounts=[mount])
                        return dict(items=[
                            dict(status=dict(phase="Succeeded")),
                            dict(metadata=dict(labels={"app.kubernetes.io/name": "loomspan-storage-keepalive"}),
                                 spec=dict(containers=[keeper]), status=dict(phase="Running"))])
                    return dict(items=[])
                cs = dict(ready=True, imageID=image.split("@")[-1])
                if self.bad in ("platform", "substitution"):
                    cs["imageID"] = "sha256:"+("e" if self.bad == "platform" else "f")*64
                pod = dict(metadata=dict(uid=self.ids[2 if engine else 3]), spec=spec,
                           status=dict(ready, containerStatuses=[cs]))
                return dict(items=[pod]* (2 if self.bad == "extra" else 1))
            return dict(metadata=meta, spec=dict(replicas=1, template=dict(spec=spec)),
                        status=dict(replicas=1, readyReplicas=1, updatedReplicas=1,
                                    availableReplicas=1, numberReady=1))
        if kind == "pvc":
            return dict(metadata=meta, status=dict(phase="Bound"), spec=dict(volumeName=name,
                        accessModes=["ReadWriteOnce", "ReadWriteMany"]))
        if kind == "pv":
            spec = dict(claimRef=meta)
            if name == "loomspan-engine-traces" and self.bad != "trace-csi":
                spec.update(nfs=dict(server="10.43.0.21" if self.bad == "wrong-share" else "10.43.0.20",
                            path="/shared" if self.bad == "root-share" else "/shared/engine-traces"),
                            mountOptions=["nfsvers=4.1", "hard", "noresvport", "proto=tcp"],
                            persistentVolumeReclaimPolicy="Retain")
                if self.bad == "rebound":
                    meta = dict(meta, uid=self.ids[5])
            else:
                spec.update(csi=dict(driver="driver.longhorn.io",
                            volumeHandle="history" if name == "loomspan-history" else "shared"))
            return dict(metadata=meta, spec=spec, status=dict(phase="Bound"))
        if kind == "volumes.longhorn.io":
            return dict(metadata=meta, spec=dict(encrypted=True, accessMode="rwx" if name == "shared" else "rwo"),
                        status=dict(shareEndpoint="nfs://10.43.0.20/shared",
                                    state="attached" if self.bad != "detached" and not self.replacement else "detached"))
        raise AssertionError(kind)

    def process(self, args, env, data=b"", **kwargs):
        from suite.cloud import GUARD
        if args[0] == "kubectl":
            if args[2] == "replacement":
                return self.other.process(args[:2]+["test"]+args[3:], env, data)
            self.assertEqual(args[1:3], ["--context", "test"])
            if args[4:7] == ["label", "node", "worker"]:
                from suite.cloud import GUARD
                self.worker_labels = {GUARD: self.revision[:60]}
                return b""
            obj = self.kube(args[4:])
        elif str(args[0]) == self.cfg["operator"]:
            obj = self.site(args[1], json.loads(data))
        elif "replacement" in args:
            return self.other.process(["test" if a == "replacement" else a for a in args], env, data)
        elif hasattr(self, "other") and str(args[0]) == self.other.cfg["operator"]:
            obj = self.other.site(args[1], json.loads(data))
        else:
            self.calls.append(args[1])
            if args[1] == "render-egress":
                return b'{"spec":{"egress":[]}}'
            if args[1] == "prepare":
                self.prepared = True
            if args[1] == "reconcile" and self.stopped:
                self.stopped = False
                self.ids[2], self.ids[4] = self.ids[4], self.ids[2]
            if args[1] == "verify-nodes":
                if self.bad == "swap":
                    self.ids[1] = self.ids[7]
                return ("Context: "+self.cfg["context"]+"\nVerified candidates. Administrator eligibility label "+GUARD+"="+self.revision[:60]).encode()
            return b"canary"
        return json.dumps(obj).encode() if obj else b""

    def http(self, method, path, body, headers):
        self.assertEqual(headers["Authorization"], "Bearer canary")
        self.calls.append(method)
        if self.bad == "tls":
            raise OSError("canary")
        endpoint = path.split("/")[-1]
        if endpoint == "trace-policy":
            self.assertEqual(method, "PUT")
            self.assertEqual(json.loads(body), {"tracePersistencePolicy": "ALWAYS"})
            self.reply.status = 204
            self.reply.read.return_value = b""
            return
        if endpoint == "publish" and method == "POST":
            self.assertEqual({"selectedRevisionId": "r"}, json.loads(body))
        responses = dict(applications=dict(namespace="u1-test", existing=False),
                         staging=dict(stagedRevisionId="r", validation=dict(status="completed", missingVariables=[],
                                      engineReport=dict(valid=True))),
                         publish=dict(status="succeeded", targetVersion="version", requestId="publish", confirmedAt="now"),
                         status=dict(servingStatus="serving", applicationId="u1-test"),
                         packs=dict(published=[dict(current=True, publicationVersion=
                                   "stale" if self.bad == "stale" else "version")]),
                         invoke=dict(sessionId="canary", result="wrong" if self.bad == "wrong" else "canary"))
        self.reply.status = 201 if endpoint == "applications" else 200
        self.reply.read.return_value = json.dumps(responses[endpoint]).encode()

    def terminal(self, args, env, password):
        if "postgresCAKey" in self.cfg:
            self.assertEqual(args[args.index("--postgres-ca-key")+1], self.cfg["postgresCAKey"])
        if "replacement" in args:
            self.assertIn("--recovered-volume", args)
            self.assertIn("--recovered-history-volume", args)
            return self.other.terminal([args[0], args[1]], env, password)
        self.calls.append(args[1])
        if args[1] == "verify-nodes":
            return 1, b"node server guarded probe: revision check failed"
        if args[1] == "recover" and not self.fault:
            self.replacement = False
        if self.fault:
            self.assertIsNone(password)
            return 1, self.probe or b"node server control probe: private check failed"
        return 0, b"canary"

    def execute(self, case, status=0):
        self.cfg["purpose"] = case
        with patch("subprocess.run") as launch, patch("suite.cloud.process", self.process), \
                patch("suite.cloud.terminal", self.terminal), patch("suite.smoke.HTTPSConnection") as conn:
            launch.return_value.returncode = 0
            launch.return_value.stdout = b"1.0.0\n"
            conn.return_value.request.side_effect = self.http
            self.reply = conn.return_value.getresponse.return_value
            group = self.invoke(self.cfg, case, status)
            if status == 0 and case not in ("install", "attach"):
                # Every successful disposable installer workflow must remain
                # consumable by qualification without weakening its assertions.
                from suite.installer_checks import validate
                conditions = {k: group["identity"][k] for k in ("profile", "policies", "revision")}
                conditions["inventory"] = group["steps"][1]["evidence"]
                validate(dict(run="test", status="pass", environments=[group]), "test",
                         group["identity"]["release"], case, "amd64", conditions)
            return group

    def test_public_control_requires_explicit_matching_opt_in(self):
        for host in (None, True, "another.example", "http://probe.example", "probe.example:443",
                     "a..com", "127.0.0.1", "unused.invalid", "cloud.localhost"):
            self.configure()
            self.cfg["publicControl"] = host
            group = self.execute("install", 1)
            self.assertNotIn("inspect", self.calls)
            self.assertNotIn("initialize", self.calls)
            self.assertEqual(group["steps"][1]["reason"],
                             "public-control-hostname" if host else "public-control-disabled")

    def test_inventory_and_install_order(self):
        for key in ("flannel", "runtime", "auth", "postgres", "DNS", "NFS", "private", "public HTTPS"):
            self.configure()
            self.omit = key
            self.assertEqual(key, self.execute("install", 1)["steps"][1]["reason"])
            self.assertNotIn("claim", self.calls)
        for ingress in ("local", "public"):
            self.configure()
            self.cfg["ingress"] = ingress
            if ingress == "public":
                self.cfg["hostname"] = "cloud.example.com"
            group = self.execute("install")
            self.assertEqual("preserved", group["cleanup"])
            self.assertEqual(["inspect", "claim", "prepare-node", "restart", "handler", "prepare",
                              "snapshot", "check", "snapshot", "verify-nodes", "label", "inputs",
                              "initialize"], self.calls[:13])
        self.configure()
        self.bad = "swap"
        self.execute("install", 1)
        self.assertNotIn("label", self.calls)

    def test_composed_install_and_attach(self):
        self.configure()
        group = self.execute("compose")
        self.assertIn("reconcile", self.calls)
        self.cfg["identity"] = group["identity"]
        self.cfg["smoke"]["publication"] = "version"
        self.calls.clear()
        self.assertEqual("skipped", self.execute("attach")["steps"][-1]["status"])
        for self.bad in ("extra", "detached", "handler", "tls", "stale", "certificate", "mount", "launcher"):
            self.execute("attach", 1)
        self.assertFalse(set(self.calls) - {"inspect", "snapshot", "check", "handler", "GET", "render-egress"})
        self.configure()
        self.bad = "wrong"
        self.execute("install", 1)

    def test_trace_projection(self):
        self.configure()
        self.cfg["identity"] = self.execute("install")["identity"]
        self.cfg["smoke"]["publication"] = "version"
        for self.bad in ("rebound", "wrong-share", "root-share", "trace-csi"):
            with self.subTest(drift=self.bad):
                self.calls.clear()
                self.execute("attach", 1)
                self.assertNotIn("GET", self.calls)

    def test_preflight_failure_order(self):
        for case in ("fault-initialize", "fault-reconcile"):
            self.configure()
            self.execute(case)
            self.assertFalse(self.fault)
            for probe in (b"node wrong control probe: private check failed",
                          b"Saved Longhorn volume passphrase: node server control probe: private check failed"):
                self.configure()
                self.probe = probe
                self.execute(case, 1)
                self.assertFalse(self.fault)
            self.configure()
            self.writes = [dict(resource="routes")]
            self.execute(case, 1)

    def test_deployment_probe_diagnostic(self):
        message = "node server guarded probe: public HTTPS check failed"
        for suffix, expected in [("", message), ("\ncanary", "installer")]:
            self.configure()
            with patch.object(self, "terminal", return_value=(
                    1, ("Context: test\r\n"+message+suffix+"\r\n").encode())):
                group = self.execute("install", 1)
            self.assertEqual(group["steps"][-1]["reason"], expected)
            self.assertNotIn("POST", self.calls)

    def test_attach_rejects_weakened_protection(self):
        self.configure()
        self.cfg["identity"] = self.execute("install")["identity"]
        self.cfg["smoke"]["publication"] = "version"
        for self.bad in ("policy", "admission", "extra-engine", "extra-management",
                         "missing-ingress", "changed-ingress"):
            with self.subTest(drift=self.bad):
                self.calls.clear()
                self.execute("attach", 1)
                self.assertNotIn("GET", self.calls)

    def test_published_platform_validation_and_custom_database_ca(self):
        self.configure()
        self.cfg["postgresCAKey"] = "ca.pem"
        self.bad = "platform"
        self.cfg["identity"] = self.execute("install")["identity"]
        self.cfg["smoke"]["publication"] = "version"
        self.calls.clear()
        self.execute("attach")
        self.assertEqual(2, self.calls.count("image-platform"))
        self.bad = "substitution"
        group = self.execute("attach", 1)
        self.assertEqual("platform-image", group["steps"][2]["reason"])

    def test_safe_evidence_and_cleanup(self):
        self.configure()
        self.fail_cleanup = True
        self.assertEqual("failed", self.execute("compose", 1)["cleanup"])
        for error in (KeyboardInterrupt(), RuntimeError("canary")):
            self.configure()
            with patch.object(self, "terminal", side_effect=error):
                self.assertEqual("released", self.execute("install", 1)["cleanup"])

    def test_hidden_terminal_and_negative_prompt(self):
        import sys
        from suite.cloud import terminal
        from suite.docker import Error
        self.config.write_bytes(b"canary\n")
        args = [sys.executable, "-c", """
import sys, termios
print("Saved Longhorn volume passphrase: ", end="", flush=True)
flags = termios.tcgetattr(0)
flags[3] &= ~termios.ECHO
termios.tcsetattr(0, termios.TCSANOW, flags)
sys.exit(0 if input() == "canary" else 1)
"""]
        code, output = terminal(args, {}, self.config)
        self.assertEqual(0, code)
        self.assertNotIn(b"canary", output)
        with self.assertRaisesRegex(Error, "unexpected-prompt"):
            terminal(args, {}, None)

    def test_dedicated_transitions(self):
        self.configure()
        self.execute("retry")
        for self_bad in ("", "replacement"):
            self.configure()
            self.worker_labels = {}
            self.bad = self_bad
            self.cfg["worker"] = dict(name="worker", profile=str(self.home / "worker"),
                                      arch="amd64", execution="native", version=self.version)
            group = self.execute("worker", int(bool(self.bad)))
            if not self.bad:
                nodes = group["steps"][-1]["evidence"]["inventory"]["nodes"]
                self.assertEqual([(n["name"], n["execution"]) for n in nodes],
                                 [("server", "native"), ("worker", "native")])

    def test_maintenance(self):
        self.configure()
        changed = self.home/"upgrade-profile"
        changed.touch(mode=0o600)
        changed.write_text(json.dumps(dict(self.profile, Routes=["192.0.2.0/24"])))
        self.cfg["upgrade"] = dict(source="published", version="1.0.0", bundles={"amd64": self.bundles["amd64"]},
                                   k3s="v1.38.0+k3s1", profile=str(changed))
        group = self.execute("maintenance", 1)
        self.assertEqual("same-release", group["steps"][1]["reason"])
        self.assertNotIn("claim", self.calls)
        original = self.home
        self.home = original/"upgrade"
        self.home.mkdir()
        self.cfg["upgrade"]["bundles"]["amd64"] = self.bundle("amd64", extra="runbook")
        self.home = original
        self.execute("maintenance")
        self.assertEqual("v1.37.3+k3s1", self.version)
        self.prepared = False
        self.labels.clear()
        self.bad = "rollback"
        group = self.execute("maintenance", 1)
        self.assertEqual("wrong-rollback-guard", group["steps"][-1]["reason"])
        self.assertEqual(self.calls.count("start-audit"), self.calls.count("stop-audit"))

    def test_unmet_before_claim(self):
        self.configure()
        self.omit = "certificates.cert-manager.io"
        self.assertEqual("certificate-api", self.execute("install", 1)["steps"][1]["reason"])
        self.assertNotIn("claim", self.calls)
        self.configure()
        self.cfg.pop("initial")
        self.assertEqual("missing-initial", self.execute("install", 1)["steps"][1]["reason"])
        self.assertNotIn("claim", self.calls)

    def replacement_config(self, case):
        self.configure()
        self.other = CloudTests()
        self.other.home = self.home / "other"
        self.other.home.mkdir(exist_ok=True)
        replacement = self.other.configure()
        replacement.update(lease="f"*64, context="replacement", purpose=case, bundles=self.bundles)
        self.cfg["replacement"] = replacement
        return replacement

    def test_recovery_refuses_incomplete_or_mismatched_restore(self):
        for fault, reason in (("writer", "writers"), ("missing-sidecar", "sqlite-sidecars"),
                              ("wrong-backup", "restore-pair"),
                              ("credential-reuse", "credential-reuse"), ("wrong-trace", "restored-data")):
            with self.subTest(fault=fault):
                self.replacement_config("recover")
                self.bad = self.other.bad = fault
                group = self.execute("recover", 1)
                failed, = [step for step in group["steps"] if step["status"] == "fail"]
                self.assertEqual(failed["reason"], reason)
                if fault in ("missing-sidecar", "wrong-backup"):
                    self.assertNotIn("recover", self.other.calls)

    def test_replacement_recovery(self):
        replacement = self.replacement_config("fault-recover")
        group = self.execute("fault-recover")
        self.assertEqual(self.calls.count("PUT"), 1)
        self.assertLess(self.calls.index("PUT"), self.calls.index("quiesce-backup"))
        self.assertEqual("matched", group["steps"][-1]["evidence"]["trace"])
        self.assertEqual(2, self.other.calls.count("recover"))
        self.calls.clear()
        replacement["cluster"] = self.cfg["cluster"]
        self.execute("fault-recover", 1)
        self.assertFalse(self.calls)

    def test_replacement_cannot_override_release(self):
        replacement = self.replacement_config("recover")
        replacement["version"] = "2.0.0"
        group = self.execute("recover", 1)
        self.assertEqual(group["steps"][1]["reason"], "replacement-release")
        self.assertFalse(self.calls)

    def test_source_selection(self):
        from suite.candidate import candidate_dir
        from suite.release import digest
        self.configure()
        for config in ({}, {"source": "checkout"}, {"source": "published", "candidate": "x"},
                       {"source": "checkout", "version": "1.0.0"},
                       {"source": "published", "checkout": "/canary"}):
            with self.subTest(config=config), patch("subprocess.run") as launch:
                self.invoke(config)
                launch.assert_not_called()
        self.invoke({"source": "published", "version": "1.0.0"}, "build")
        checkout = self.home / "cloud"
        framework = self.home / "framework"
        calls = []

        def command(args, cwd, env, reason=""):
            calls.append(args)
            self.assertEqual("unix:///var/run/docker.sock", env["DOCKER_HOST"])
            self.assertEqual("/dev/null", env["KUBECONFIG"])
            if args[-1] == "cloud-version":
                return b"1.0.0\n"
            if args[0] == "bash":
                return b""
            if args[0] == "docker":
                return b"b"*64
            output = args[args.index("--output")+1]
            output.mkdir()
            if "installer-bundles" in args:
                for pin in self.bundles.values():
                    path = Path(pin["archive"])
                    for file in (path, Path(str(path)+".sha256")):
                        (output / file.name).write_bytes(file.read_bytes())
            else:
                data = dict(frameworkCommit="c"*40, cloudVersion="1.0.0", frameworkVersion="1.0.0")
                for role, image in self.images.items():
                    name = image.split("/")[-1].split("@")[0] + ".oci.tar"
                    (output / name).write_bytes(b"test")
                    reference = args[args.index("--registry")+1] + "/candidate-test/" + image.split("/")[-1]
                    data[role] = dict(reference=reference, archive=name, archiveSha256=digest(b"test"),
                                      indexDigest=image.split("@")[1],
                                      platforms={"linux/"+arch: dict(manifestDigest="sha256:"+"d"*64,
                                                                     configDigest="sha256:"+"e"*64)
                                                 for arch in self.bundles})
                (output / "workload-images.json").write_text(json.dumps(data))

        with patch("suite.candidate.command", command), patch("subprocess.run") as launch, \
                patch("suite.candidate.snapshot", return_value=dict(commit="a"*40, modified=False)):
            launch.return_value.returncode = 0
            launch.return_value.stdout = b"1.0.0\n"
            group = self.invoke(dict(source="checkout", checkout=str(checkout),
                                     framework=str(framework)), "build", 0)
        self.assertTrue(any("installer-bundles" in args for args in calls))
        self.assertTrue(any("workload-images" in args for args in calls))
        self.assertEqual(["docker", "rm", "-fv"], calls[-2][:3])
        run = group["steps"][0]["evidence"]["candidate"]
        self.cfg.pop("bundles")
        self.cfg.pop("version")
        self.cfg.update(source="checkout", candidate=run)
        group = self.execute("compose")
        self.assertEqual(run, group["identity"]["release"]["candidate"])
        self.calls.clear()
        next((candidate_dir(run) / "images").glob("*.tar")).write_bytes(b"substitution")
        self.execute("install", 1)
        self.assertFalse(self.calls)
