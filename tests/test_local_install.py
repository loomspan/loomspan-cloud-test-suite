import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.__main__ import main
from suite.regressions import CASES


class Installer(unittest.TestCase):
    @patch("suite.__main__.locked")
    @patch("suite.__main__.Report")
    @patch("suite.local.run_local", return_value=0)
    def test_local_install_dispatch(self, run, report, lock):
        with TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            cfg.write_text(json.dumps(dict(source="checkout", candidate="a"*32)))
            self.assertEqual(main(["cloud", "local-install", "--config", str(cfg)]), 0)
            run.assert_called_once_with(report.return_value, str(cfg), installed=True,
                                        authenticated=True, scenario_grace=True, regressions=CASES)

    def test_stage_dependencies(self):
        from suite.local_install import InstalledFixture, STAGES
        from suite.runner import run_cloud
        from suite.report import Report
        from suite.docker import Error

        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local.VirtualMachine") as vm, patch("suite.local.Local"), \
                patch("suite.local.capacity"), patch("suite.local.cached"), \
                patch("suite.local.baseline") as baseline:
            cfg = Path(home)/"cfg"
            cfg.touch(mode=0o600)
            baseline.return_value.evidence = dict(host="amd64")
            vm.return_value.name = "guest"
            baseline.return_value.archives = {}
            for data in ["{", '{"source":"published"}',
                         '{"source":"checkout","candidate":"x","operator":"foreign"}',
                         '{"source":"checkout","candidate":"x"}']:
                cfg.write_text(data)
                vm.return_value.created = False
                self.assertEqual(run_cloud(Report(), "local-install", cfg), 1)
                vm.return_value.provision.assert_not_called()
            vm.return_value.created = True
            vm.return_value.state = dict(node_image="image")
            vm.return_value.verify.return_value = dict(nodes=[], cluster="local")
            baseline.return_value.archives = dict(backend="a", engine="b")
            for failure in ["control", "administrator", "check", "verify-nodes", "promotion",
                            "initialize", "interrupt", "cleanup"]:
                seen = []

                def run(fixture, stage):
                    seen.append(stage)
                    if stage == "check":
                        return {"test":"verified"}, int(failure == "check")
                    if stage == "verify-nodes" and failure == "interrupt":
                        raise KeyboardInterrupt()
                    if failure == stage:
                        raise RuntimeError("secret-canary")
                    if stage == "followup":
                        for result in fixture.checks.values():
                            result.update(status="pass")

                def actions(fixture, consumer):
                    for stage in STAGES:
                        yield stage, lambda: run(fixture, stage)

                vm.return_value.destroy.side_effect = Error("cleanup") if failure == "cleanup" else None
                with self.subTest(failure=failure), patch.object(InstalledFixture, "actions", actions):
                    report = Report()
                    self.assertEqual(run_cloud(report, "local-install", cfg), 1)
                    self.assertNotIn("secret-canary", report.path.read_text())
                    group, = report.data["environments"]
                    if failure == "cleanup":
                        self.assertEqual(group["cleanup"], "failed")
                    else:
                        self.assertEqual(group["cleanup"], "destroyed")
                        blocker = "verify-nodes" if failure == "interrupt" else failure
                        self.assertEqual(tuple(seen), STAGES[:STAGES.index(blocker)+1])
                        self.assertEqual(group["gaps"][0], blocker)
                        self.assertTrue(all(s["reason"] == "blocked-by-"+blocker
                                            for s in group["steps"][len(seen)+2:]))

    def test_boundaries(self):
        from suite.local_install import InstalledFixture, STAGES
        from suite.docker import Error
        lab = Mock(node=dict(name="node", uid="original"))
        fixture = InstalledFixture(lab)
        self.assertEqual(tuple(dict(fixture.actions(None))), STAGES)
        lab.check.return_value = ({i:"verified" for i in range(9)}, 0)
        self.assertEqual(fixture.check()[1], 0)
        lab.check.return_value[0][0] = "unverified"
        self.assertNotEqual(fixture.check()[1], 0)
        fixture.revision = "a"*64
        lab.installer.return_value.returncode = 0
        lab.installer.return_value.stdout = b"Context: default\nVerified candidates. Administrator eligibility label wrong"
        with self.assertRaisesRegex(Error, "eligibility"):
            fixture.verify()
        lab.installer.return_value.returncode = 1
        lab.installer.return_value.stderr = b"node node control probe: DNS check failed"
        with self.assertRaisesRegex(Error, "DNS check failed"):
            fixture.verify()
        lab.get.return_value = dict(metadata=dict(uid="a"*8+"-aaaa-aaaa-aaaa-"+"a"*12))
        with self.assertRaisesRegex(Error, "node-identity"):
            fixture.pin()
        lab.command.return_value = ([], {})
        lab.release.images = dict(backend="b", engine="e")
        fixture.password = fixture.config = "test"
        with patch("suite.local_install.terminal", return_value=(0, b"bootstrap complete")):
            with self.assertRaisesRegex(Error, "deployment-incomplete"):
                fixture.initialize()

    def test_fixture_identity(self):
        import tarfile
        from io import BytesIO
        from suite.docker import Error
        from suite.local_images import additions, derive, digest, put
        from suite.regressions import WRAPPER
        layer = additions("engine", b"executor")
        with tarfile.open(fileobj=BytesIO(layer)) as t:
            self.assertEqual(t.getnames(), ["suite/java", "suite/fixture.jar"])
            self.assertEqual(t.extractfile("suite/java").read(), WRAPPER.encode())
        with self.assertRaises(Error):
            additions("backend", [b"PRIVATE KEY", b"anything"])
        with self.assertRaises(Error):
            additions("engine", b"")

        with TemporaryDirectory() as home:
            source, out = Path(home)/"source", Path(home)/"out"
            with tarfile.open(source, "w") as t:
                def store(obj):
                    data = json.dumps(obj).encode()
                    put(t, "blobs/sha256/"+digest(data), data)
                    return dict(size=len(data), digest="sha256:"+digest(data))

                config = store(dict(rootfs=dict(diff_ids=[]), config=dict(Env=["PATH=/bin"])))
                manifest = store(dict(config=config, layers=[]))
                index = store(dict(manifests=[dict(manifest, platform=dict(os="linux", architecture="amd64"))]))
                put(t, "index.json", json.dumps(dict(manifests=[index])).encode())
            before = digest(source.read_bytes())
            receipt = dict(manifestDigest=manifest["digest"], configDigest=config["digest"])
            base = "image@"+index["digest"]
            ref, obs = derive(source, out, base, receipt, layer, dict(PATH="/suite"))
            self.assertEqual(before, digest(source.read_bytes()))
            self.assertNotEqual(base, ref)
            with tarfile.open(out) as t:
                def read(key):
                    data = t.extractfile("blobs/sha256/"+key[7:]).read()
                    self.assertEqual("sha256:"+digest(data), key)
                    return data

                self.assertEqual(json.loads(read(ref.split("@")[1]))["manifests"][0]["digest"],
                                 obs["manifestDigest"])
                self.assertEqual(json.loads(read(obs["manifestDigest"]))["config"]["digest"],
                                 obs["configDigest"])
                effective = json.loads(read(obs["configDigest"]))
                self.assertEqual(effective["config"]["Env"], ["PATH=/suite"])
                self.assertEqual(effective["rootfs"]["diff_ids"], [obs["layer"]])
                self.assertEqual(read(obs["layer"]), layer)
            source.write_bytes(source.read_bytes().replace(b"/bin", b"/bad"))
            with self.assertRaisesRegex(Error, "base-blob"):
                derive(source, out, base, receipt, layer, {})


    def test_cri_drift(self):
        from suite.docker import Error
        from suite.local import Local

        index, manifest, config, other = ["sha256:"+letter*64 for letter in "abcd"]
        ref = "guest@"+index
        with TemporaryDirectory() as home, patch("suite.local.subprocess.run") as run:
            lab = object.__new__(Local)
            lab.server, lab.work, lab.arch, lab.env = "guest", Path(home), "amd64", Mock()
            archive = lab.work/"archive"
            archive.touch()
            platform = dict(manifestDigest=manifest, configDigest=config)
            lab.release = Mock(images=dict(backend=ref), archives=dict(backend=archive),
                               evidence=dict(oci=dict(backend=dict(platforms=dict(amd64=platform)))))
            run.return_value.returncode = 0
            lab.execute = Mock(side_effect=[
                (ref+" type "+index).encode(),
                json.dumps(dict(status=dict(id=other))),
                json.dumps(dict(manifests=[dict(platform=dict(architecture="amd64", os="linux"),
                                                digest=manifest)])),
                json.dumps(dict(config=dict(digest=config)))])
            with self.assertRaisesRegex(Error, "oci-platform"):
                lab.workloads()

    def test_installed_health(self):
        from tests.test_cloud import CloudTests
        from suite.cloud import GUARD, Target
        from suite.local_install import InstalledFixture
        from suite.docker import Error

        model = CloudTests()
        model.setUp()
        self.addCleanup(model.doCleanups)
        model.configure()
        model.cfg["purpose"] = "local-install"
        model.prepared = True
        model.labels[GUARD] = model.revision[:60]
        fixture = InstalledFixture(Mock())
        fixture.cluster, fixture.nodes = model.ids[0], model.cfg["nodes"]
        fixture.profile, fixture.revision = model.profile, model.revision
        fixture.host, fixture.issuer = model.cfg["hostname"], model.cfg["issuer"]
        fixture.release = Mock(images=model.images, evidence={"oci":{
            role:dict(platforms=dict(amd64=dict(manifestDigest="a",configDigest="b")))
            for role in model.images}})
        fixture.pin = lambda: [model.kube(["get","node","-ojson","server"])]
        fixture.handler = Mock()
        fixture.installer = Mock(return_value=b'{"spec":{"egress":[]}}')

        def kube(*args):
            obj = model.kube(args)
            if model.bad == "unencrypted" and args[1] == "volumes.longhorn.io":
                obj["spec"]["encrypted"] = False
            if model.bad == "swap" and args[1] == "pv":
                obj["spec"]["csi"]["volumeHandle"] = "history"
            return json.dumps(obj).encode()

        fixture.kube = kube
        with self.assertRaisesRegex(Error, "ingress-policy"):
            fixture.network_policies()
        # The connected fake models policy names but lacks actual ingress rules.
        fixture.network_policies = lambda: Target.network_policies(fixture)
        self.assertEqual(Target.health(fixture)["installation"], model.ids[0])
        for model.bad in ["launcher","admission","certificate","mount","root-share","wrong-share",
                          "extra-engine","extra-management","policy","substitution","detached",
                          "rebound","unencrypted","swap"]:
            with self.subTest(drift=model.bad), self.assertRaises(Error):
                Target.health(fixture)
        model.bad = ""
        fixture.host = "other"
        with self.assertRaisesRegex(Error, "origin"):
            Target.health(fixture)
        fixture.lab.kube.return_value = b"0|f|"
        with self.assertRaisesRegex(Error, "migration-schema"):
            fixture.migrations()

    def test_credentials(self):
        from base64 import b64encode
        from uuid import uuid4
        from suite.local_install import InstalledFixture, CONFIG, ENGINE, MGMT, HOST, ISSUER, digest
        from suite.docker import Error

        fixture = InstalledFixture(Mock())
        fixture.release = Mock(images=dict(backend="backend"))
        fixture.password = Mock()
        fixture.password.read_bytes.return_value = b"private-canary"
        installation = str(uuid4())
        ns_uids = {ns:str(uuid4()) for ns in [MGMT, ENGINE]}
        inputs = dict(Namespaces=ns_uids, ConfigDigest=digest(CONFIG.encode()), Issuer=ISSUER,
                      Hostname=HOST, Image="backend", IngressSecret="ingress", PostgresSecret="postgres",
                      PasswordKey="password", CAKey="ca.crt", Capacity="1Gi", HistoryCapacity="1Gi")
        record = dict(Complete=True, Version=1, Inputs=inputs, Entries=[])
        resources = {("namespace",ns):dict(metadata=dict(uid=value)) for ns,value in ns_uids.items()}
        def owned(kind, name, data, ns=MGMT):
            meta = dict(uid=str(uuid4()), annotations={"loomspan.io/storage-bootstrap":installation})
            if kind == "secret":
                data = {k:b64encode(v).decode() for k,v in data.items()}
            record["Entries"].append(dict(Name=ns+"/"+kind+"/"+name, UID=meta["uid"]))
            resources[kind,name,ns] = obj = dict(metadata=meta, immutable=True, type="Opaque", data=data)
            return obj

        key = b"a"*64
        volume = owned("secret", "loomspan-volume-passphrase",
                       dict(CRYPTO_KEY_VALUE=b"private-canary", CRYPTO_KEY_PROVIDER=b"secret"))
        variable = owned("secret", "loomspan-variable-encryption-key", dict(key=b64encode(b"x"*32)))
        owned("secret", "loomspan-console-api-key", {"api-key":key})
        console = owned("secret", "loomspan-console-api-key", {"api-key":key}, ENGINE)
        marker = owned("configmap", "loomspan-console-key-initialized", dict(version="1", keySHA256=digest(key)))
        resources["configmap","loomspan-storage-state",MGMT] = dict(immutable=True,
            metadata=dict(uid=installation), data={"bootstrap.json":json.dumps(record)})
        fixture.get = lambda *args: resources[args]
        self.assertIsNone(fixture.credentials(installation))
        with patch.dict(fixture.release.images, backend="new-backend"):
            with self.assertRaisesRegex(Error, "bootstrap-record"):
                fixture.credentials(installation)
            with patch.object(fixture, "bootstrap_image", "backend", create=True):
                self.assertIsNone(fixture.credentials(installation))
                with patch.dict(record["Inputs"], Image="new-backend"), patch.dict(
                        resources["configmap","loomspan-storage-state",MGMT]["data"],
                        {"bootstrap.json": json.dumps(record)}), self.assertRaisesRegex(Error, "bootstrap-record"):
                    fixture.credentials(installation)
        for obj, field, value in [(volume,"immutable",False), (variable,"immutable",False),
                                  (console["metadata"],"uid",str(uuid4())), (console,"immutable",False),
                                  (console["data"],"api-key",b64encode(b"b"*64).decode()),
                                  (marker["data"],"keySHA256","wrong"),
                                  (volume["data"],"CRYPTO_KEY_VALUE",b64encode(b"wrong").decode()),
                                  (variable["data"],"key",b64encode(b"eA==").decode())]:
            with patch.dict(obj, {field:value}), self.assertRaises(Error):
                fixture.credentials(installation)

    def test_controller_recovery(self):
        from suite.local_install import InstalledFixture
        from suite.docker import Error
        uid = "a"*8+"-aaaa-aaaa-aaaa-"+"a"*12
        ref = dict(kind="ReplicaSet", name="rs", uid=uid, apiVersion="apps/v1", controller=True)
        parent = dict(ref, kind="Deployment", name="execution-engine", uid="deployment")
        fixture = InstalledFixture(Mock())
        fixture.get = Mock(return_value=dict(metadata=dict(uid=uid, ownerReferences=[parent])))
        pod = dict(metadata=dict(ownerReferences=[ref]))
        self.assertEqual(fixture.controller(pod, "deployment"), uid)
        for target, field, wrong in [(ref,"uid","stale"), (parent,"uid","other"),
                                     (parent,"name","wrong"), (ref,"kind","Job")]:
            with patch.dict(target, {field:wrong}), self.assertRaises(Error):
                fixture.controller(pod, "deployment")
        fixture.identity = dict(backend="original", storage="bound")
        fixture.instance, fixture.fingerprint = "jvm", "issuer"
        fixture.inspect = Mock(return_value=fixture.identity)
        fixture.observe = Mock(return_value="jvm")
        fixture.jwks = Mock(return_value="issuer")
        fixture.health()
        for name in ("backend", "storage"):
            fixture.inspect.return_value = dict(fixture.identity, **{name:"changed"})
            with self.assertRaises(Error):
                fixture.health()

    @patch("suite.local_install.wait")
    def test_delete_precondition(self, wait):
        from uuid import uuid4
        from suite.local_install import InstalledFixture
        from suite.virtual import VirtualMachine
        from suite.docker import Error

        env = object.__new__(VirtualMachine)
        env.created, env.name, env.verify = True, "cloud-run", Mock()
        env.state = dict(server="owned", external=False)
        fixture = InstalledFixture(Mock(env=env, server="owned"))
        fixture.report = Mock(id="run")
        fixture.checks = dict(recovery=dict(status="running"))
        fixture.controller = Mock(return_value="rs")
        fixture.health = Mock()
        original, replacement = str(uuid4()), str(uuid4())
        old = dict(metadata=dict(uid=original, name="execution-engine-abc"))
        new = dict(metadata=dict(uid=replacement))
        for stale in (False, True):
            fixture.instance = "old"
            fixture.identity = dict(workloads=dict(engine=dict(pod=original, deployment="dep", controller="rs")))
            fixture.engine = Mock(side_effect=[old, new])
            fixture.observe = Mock(return_value="old" if stale else "new")
            if stale:
                with self.assertRaisesRegex(Error, "replacement-identity"):
                    fixture.replace()
            else:
                result = fixture.replace()
                self.assertEqual(result["after"], dict(pod=replacement, instance="new"))
            args, kwargs = fixture.lab.kube.call_args
            self.assertEqual(args, ("delete", "--raw=/api/v1/namespaces/loomspan-engine/pods/execution-engine-abc",
                                    "-f", "-"))
            self.assertEqual(json.loads(kwargs["data"])["preconditions"], dict(uid=original))
            fixture.lab.start_engine.assert_not_called()


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def test_installer(self):
        from suite.environment import locked
        from suite.report import Report
        from suite.runner import run_cloud
        from suite.local_install import InstalledFixture
        from suite.virtual import VirtualMachine

        verify = InstalledFixture.verify

        def missing(fixture):
            fixture.lab.execute("systemctl", "stop", "suite-control")
            return verify(fixture)

        with locked(), TemporaryDirectory() as home:
            cfg = Path(home)/"selection"
            cfg.touch(mode=0o600)
            candidate = os.environ["LOOMSPAN_CANDIDATE"]
            cfg.write_text(json.dumps(dict(source="checkout", candidate=candidate)))
            sentinel = Path(home)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            identities, apps = [], set()
            for negative in [False, False, True]:
                report = Report()
                print(report.path, flush=True)
                with patch.dict(os.environ, KUBECONFIG=str(sentinel)), \
                        patch.object(InstalledFixture, "verify", missing if negative else verify):
                    code = run_cloud(report, "local-install", cfg)
                group, = report.data["environments"]
                self.assertEqual(sentinel.read_bytes(), original)
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["releaseCredit"])
                self.assertEqual(group["connectedGaps"], ["public-control", "supabase", "email"])
                self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |nonowner@|sessionId|CRYPTO_KEY_VALUE")
                stages = {s["scenario"]: s for s in group["steps"]}
                if negative:
                    self.assertEqual(code, 1)
                    self.assertEqual(group["gaps"][0], "verify-nodes")
                    self.assertEqual(stages["verify-nodes"]["reason"],
                                     "node loomspan-lab control probe: public HTTPS check failed")
                    for stage in ["promotion","initialize","installed","proof","followup"]:
                        self.assertEqual(stages[stage]["reason"], "blocked-by-verify-nodes")
                    continue
                self.assertEqual(code, 0, group["gaps"])
                self.assertEqual(group["gaps"], [])
                evidence = {k:v.get("evidence") for k,v in stages.items()}
                self.assertEqual(evidence["release"]["candidate"], candidate)
                self.assertEqual(evidence["release"]["images"], evidence["workloads"]["base"])
                self.assertNotEqual(evidence["release"]["images"], evidence["workloads"]["images"])
                self.assertEqual(list(evidence["check"].values()), ["verified"]*9)
                self.assertEqual(evidence["verify-nodes"]["heads"], 2)
                self.assertTrue(evidence["initialize"]["ready"])
                self.assertEqual(evidence["proof"]["invalid"], 401)
                self.assertEqual(evidence["proof"]["owner"], 201)
                self.assertEqual(evidence["connection"]["probe"], "console-mtls")
                self.assertGreater(evidence["migrations"]["goose"], 0)
                health = evidence["installed"]
                identities.append((health["cluster"], health["installation"], health["storage"]["bindings"],
                                   evidence["issuer"]["signingKeyFingerprint"]))
                self.assertEqual(tuple(group["checks"]), CASES)
                self.assertTrue(all(c["status"] == "pass" for c in group["checks"].values()))
                self.assertEqual([a["capture"] for a in report.data["fixture"]["attempts"]], ["complete"]*4)
                for step in group["steps"][-3:]:
                    self.assertEqual(step["reset"], "complete")
                    apps.add(step["application"])
                for count, step in enumerate(group["steps"][-2:], 3):
                    self.assertEqual([o["matched"] for o in step["operations"] if o["operation"] == "invoke"],
                                     ["A"]+["B"]*(count-1))
                    self.assertEqual([p["outcome"] for p in step["publications"]],
                                     ["succeeded", "succeeded", "failed"])
                transition = group["steps"][-1]["replacement"]
                for key in ("pod", "instance"):
                    self.assertNotEqual(transition["before"][key], transition["after"][key])
            self.assertTrue(all(a != b for a,b in zip(*identities)))
            self.assertEqual(len(apps), 6)
