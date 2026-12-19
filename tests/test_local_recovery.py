import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.__main__ import main
from suite.runner import CLOUD, run_cloud
from suite.report import Report
from suite.docker import Error

CONFIG = dict(source="checkout", candidate="a"*32)


class Recovery(unittest.TestCase):
    def test_local_recovery_selection(self):
        self.assertIn("local-recovery", CLOUD)
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home),                 patch("suite.local_recovery.baseline", side_effect=Error("stop")) as load,                 patch("suite.virtual.VirtualMachine.provision") as provision:
            path = Path(home)/"config"
            path.touch(mode=0o600)
            for cfg in ({}, dict(CONFIG, source="published"), dict(CONFIG, site="external"),
                        dict(CONFIG, candidate="../bad")):
                path.write_text(json.dumps(cfg))
                self.assertEqual(run_cloud(Report(), "local-recovery", path), 1)
            path.write_text(json.dumps(CONFIG))
            path.chmod(0o644)
            self.assertEqual(run_cloud(Report(), "local-recovery", path), 1)
            with self.assertRaises(Error):
                run_cloud(Report(), "local-recovery", path, ("all",))
            load.assert_not_called()
            path.chmod(0o600)
            self.assertEqual(main(["cloud", "local-recovery", "--config", str(path)]), 1)
            load.assert_called_once()
            provision.assert_not_called()

    def test_ordered_recovery(self):
        from suite.local_recovery import Leg, VirtualMachine
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local_recovery.cached"), patch("suite.local_recovery.capacity"), \
                patch("suite.local_recovery.baseline") as load, patch("suite.local_recovery.Local"):
            path = Path(home)/"config"
            path.touch(mode=0o600)
            path.write_text(json.dumps(CONFIG))
            sentinel = Path(home)/"backup"
            sentinel.write_text("sentinel")
            perform = Leg.perform

            def provision(vm):
                vm.begin()
                vm.state.update(server=vm.name, external=fault == "foreign")
                events.append("start-"+vm.name.split("-")[0])

            def destroy(vm):
                events.append("destroy-"+vm.name.split("-")[0])
                if fault == "cleanup":
                    raise Error("private-canary")
                vm.path.unlink()

            def verify(vm):
                return dict(cluster="same" if fault == "cluster" else vm.name,
                            nodes=[dict(uid="same" if fault == "node" else "node-"+vm.name)])

            def stage(leg, name):
                events.append(name)
                if name in ("cluster", "release"):
                    return perform(leg, name)
                if name == "populate" and fault == "interrupt":
                    raise KeyboardInterrupt()
                if name == "restore" and fault == "restore":
                    raise RuntimeError("private-canary")
                if name == "capture" and fault in ("directory", "recreated"):
                    if fault == "directory":
                        leg.work.rename(leg.work.with_suffix(".owned"))
                    else:
                        leg.work.rmdir()
                    leg.work.mkdir()
                    (leg.work/"sentinel").touch()

                elif name == "capture":
                    (leg.work/"nested").mkdir()
                    (leg.work/"nested"/"link").symlink_to(sentinel.parent, target_is_directory=True)
                    (leg.work/"link").symlink_to(sentinel)
                    (leg.work/"passphrase").touch(mode=0o600)

            with patch.object(VirtualMachine, "provision", provision), patch.object(VirtualMachine, "verify", verify), \
                    patch.object(VirtualMachine, "destroy", destroy), patch.object(Leg, "perform", stage), \
                    patch("suite.local_recovery.mkdtemp", side_effect=lambda prefix:
                          __import__("tempfile").mkdtemp(prefix=prefix, dir=home)):
                for fault in ("", "cluster", "node", "foreign", "cleanup", "interrupt", "restore",
                              "candidate", "directory", "recreated"):
                    events = []
                    report = Report()
                    release = Mock(archives=dict(engine="", backend=""), evidence=dict(CONFIG, host="amd64"))
                    load.side_effect = [release, Mock(archives=release.archives,
                        evidence=dict(release.evidence, changed=True)) if fault == "candidate" else release]
                    with self.subTest(fault=fault):
                        self.assertEqual(run_cloud(report, "local-recovery", path), int(bool(fault)))
                        groups = report.data["environments"]
                        self.assertNotIn("private-canary", report.path.read_text())
                        self.assertEqual(sentinel.read_text(), "sentinel")
                        self.assertFalse(any(g["releaseCredit"] for g in groups))
                        if fault in ("directory", "recreated"):
                            self.assertEqual(groups[0]["work"], "failed")
                            self.assertTrue((Path(home)/groups[0]["directory"]/"sentinel").exists())
                        if fault:
                            self.assertNotIn("recover", events)
                            self.assertTrue(groups[1]["gaps"])
                            if fault in ("cleanup", "interrupt", "foreign", "directory", "recreated", "candidate"):
                                self.assertNotIn("start-replacement", events)
                        else:
                            self.assertEqual(events.count("populate"), 1)
                            self.assertEqual(events.count("initialize"), 1)
                            self.assertLess(events.index("destroy-source"), events.index("start-replacement"))
                            self.assertEqual(events[-1], "destroy-replacement")
                            self.assertNotEqual(groups[0]["directory"], groups[1]["directory"])
                            last = events[events.index("start-replacement"):]
                            for a, b in (("verify-nodes", "promotion"), ("promotion", "restore"),
                                         ("restore", "recover"), ("recover", "continuity")):
                                self.assertLess(last.index(a), last.index(b))

    def test_backup_gate(self):
        import io
        import tarfile
        from suite.local_backup import Backup, inventory

        def backup(label):
            b = Backup()
            b.password = b"canary"
            b.origin = dict(candidate="a", set=label)
            b.seal(dict(shared=dict(handle="s"+label), history=dict(handle="h"+label)), b"db", b"target")
            return b

        b, other = backup("one"), backup("two")
        self.assertEqual(len(b.reject()), 5)
        for key in b.inputs:
            for value in (None, other.inputs[key] if key in ("shared", "history", "origin") else b"wrong"):
                with self.subTest(key=key), self.assertRaises(Error):
                    b.gate(dict(b.inputs, **{key: value}))
        b.gate(b.inputs)
        with patch("suite.local_backup.LIMIT", 1), self.assertRaisesRegex(Error, "target-size"):
            inventory(b"xx")
        for name, kind in (("../file", tarfile.REGTYPE), ("/file", tarfile.REGTYPE),
                           ("link", tarfile.SYMTYPE), ("file", tarfile.REGTYPE)):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as archive:
                for _ in range(2):
                    info = tarfile.TarInfo(name)
                    info.type = kind
                    archive.addfile(info)
            with self.assertRaisesRegex(Error, "target-layout"):
                inventory(buf.getvalue())

    def test_export(self):
        from suite.local_backup import export, inventory, manifest
        from suite.release import digest
        lab = Mock()
        data = b"private-backup-canary"
        listing = b"d 2 4096 dir\0f 1 21 dir/block\0"
        checksum = digest(data)
        hashes = (checksum+"  dir/block\n").encode()
        lab.execute.side_effect = [listing, hashes, data]
        self.assertEqual(inventory(export(lab)), {"dir/block": checksum})
        for call in lab.execute.call_args_list:
            self.assertNotIn("canary", repr(call.args))
        for invalid in (b"l 1 1 file", b"f 2 1 file", b"f 1 1 ../file", b"f 1 999999999 file",
                        b"f 1 1 file\0f 1 1 file"):
            lab.execute.side_effect = [invalid]
            with self.assertRaises(Error):
                manifest(lab)
        for value in (data[:-1], data+b"!", b"!"*len(data)):
            lab.execute.side_effect = [listing, hashes, value]
            with self.assertRaises(Error):
                export(lab)

    def test_quiescent_capture(self):
        from suite.local_backup import MGMT, NS, SIZE, TARGET, observe, quiesce, silent
        f = Mock()

        def get(kind, *args, **kwargs):
            if kind == "cronjob":
                return dict(spec=dict(suspend=True))
            if kind == "deployment":
                return dict(spec=dict(replicas=0))
            if kind == "pod":
                return None
            return []

        f.get.side_effect = get
        quiesce(f)
        calls = [c.args for c in f.kube.call_args_list]
        self.assertEqual(calls[0][0:5], ("-n", MGMT, "patch", "cronjob", "loomspan-retention"))
        self.assertEqual([c[3] for c in calls[1:]], ["deployment/loomspan-cloud", "deployment/execution-engine"])
        for kind, value in (("cronjob", dict(spec={})), ("jobs", [{}]),
                            ("pods", [dict(metadata=dict(name="other"), spec={}, status=dict(phase="Running"))])):
            f.get.side_effect = lambda k, *a, **kw: value if k == kind else get(k, *a, **kw)
            with self.assertRaises(Error):
                silent(f, None)
        status = dict(state="Completed", lastSyncedAt="now", volumeName="v", snapshotName="s",
                      volumeSize=SIZE, size="10", backupTargetName="default", url=TARGET+"?backup=b&volume=v")
        f.get.side_effect = None
        f.get.return_value = dict(status=status)
        self.assertEqual(observe(f, "shared", "v", "b", "s"), status["url"])
        f.get.assert_called_with("backups.longhorn.io", "b", NS)
        for key in ("volumeName", "snapshotName", "url", "volumeSize", "error"):
            with patch.dict(status, {key: "wrong"}), self.assertRaises(Error):
                observe(f, "history", "v", "b", "s")

    def test_capture_order(self):
        from suite import local_backup as backup
        from suite.local_backup import Backup
        from contextlib import ExitStack
        f = Mock(cluster="cluster", identity={"installation": "installation"})
        f.lab.node = dict(uid="node")
        f.password.read_bytes.return_value = b"canary-password"
        for fault in ("", "key", "sidecar", "transfer", "binding"):
            events = []

            def record(name, value):
                def observe(*args, **kwargs):
                    events.append(name)
                    if fault == "transfer" and name == "export":
                        raise KeyboardInterrupt()
                    if fault == "binding" and name == "binding" and events.count(name) == 3:
                        return dict(handle="different")
                    if fault == "sidecar" and name == "inspect" and events.count(name) == 2:
                        return (b"key", [b"extra"])
                    return value
                return observe

            def snapshot(f, role, source):
                events.append(role)
                return dict(source, backup=role)

            with self.subTest(fault=fault), ExitStack() as stack:
                for name, result in (("target", ["10.42.0.1"]), ("secrets", (b"key",)), ("binding", dict(handle="v")),
                                     ("quiesce", None), ("reader", "uid"), ("silent", None),
                                     ("inspect", (b"wrong" if fault == "key" else b"key", [b"row"])),
                                     ("export", b"target"), ("inventory", {"file": "hash"})):
                    stack.enter_context(patch.object(backup, name, side_effect=record(name, result)))
                stack.enter_context(patch.object(backup, "snapshot", side_effect=snapshot))
                f.lab.execute.side_effect = lambda cmd, *a, **kw: record(
                    "dump" if cmd == "sh" else "freeze", b"PGDMPcanary")()
                b = Backup()
                if fault:
                    with self.assertRaises(KeyboardInterrupt if fault == "transfer" else Error):
                        b.capture(f, "candidate")
                    self.assertFalse(hasattr(b, "inputs"))
                else:
                    evidence = b.capture(f, "candidate")
                    self.assertNotIn("canary", json.dumps(evidence))
                    self.assertEqual([e for e in events if e in ("quiesce", "silent", "dump", "shared",
                                     "history", "export")], ["quiesce", "silent", "dump", "silent",
                                     "shared", "silent", "history", "export", "silent"])
                    f.lab.execute.assert_called_with("exportfs", "-u", "10.42.0.1:/srv/recovery")
                    self.assertIn("pg_dump -U postgres -Fc postgres", f.lab.execute.call_args_list[0].args[-1])

    def test_replacement_gates(self):
        from uuid import uuid4
        from suite.local_backup import Backup, SIZE, restored
        identity = str(uuid4())
        f = Mock()
        spec = dict(encrypted=True, accessMode="rwo", size=SIZE, fromBackup="url")
        status = dict(restoreInitiated=True, restoreRequired=False, state="detached")
        obj = f.get.return_value = dict(metadata=dict(uid=identity), spec=spec, status=status)
        args = f, "history", "handle", "url", identity
        self.assertEqual(restored(*args), dict(Handle="handle", Capacity=SIZE, UID=identity))
        for record, changes in ((spec, dict(size="1", accessMode="rwx", encrypted=False, fromBackup="other",
                                           migratable=True)), (obj["metadata"], dict(uid=str(uuid4()))),
                                (status, dict(restoreRequired=True, restoreInitiated=False, state="attached"))):
            for key, value in changes.items():
                with patch.dict(record, {key: value}), self.assertRaises(Error):
                    restored(*args)
        b = Backup()
        b.original = ("key", "console", "tls", "db")
        with patch("suite.local_backup.secrets") as read:
            valid = ("key", "new", "new", "new")
            read.return_value = valid
            b.credentials(f)
            for i in range(4):
                read.return_value = tuple(("wrong" if not i else b.original[i]) if j == i else v
                                          for j, v in enumerate(valid))
                with self.assertRaises(Error):
                    b.credentials(f)

    def test_recovery_command(self):
        from suite.local_recovery import Leg, GUARD, HOST
        from types import SimpleNamespace
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local_recovery.terminal") as terminal:
            transfer = SimpleNamespace(base=CONFIG, backup=Mock())
            leg = Leg(Report(), "replacement", transfer, None)
            leg.owned = Mock()
            f = leg.fixture = Mock(revision="a"*64)
            f.lab.node = dict(name="node")
            f.lab.release.images = dict(backend="backend-ref", engine="engine-ref")
            f.recovered = dict(Shared=dict(Handle="shared"), History=dict(Handle="history"))
            f.lab.command.side_effect = lambda *args: (args, {})
            f.lab.execute.return_value = b"HHHH"
            f.pin.return_value = [dict(metadata=dict(labels={GUARD: "stale"}))]
            with self.assertRaisesRegex(Error, "promotion"):
                leg.perform("recover")
            terminal.assert_not_called()
            f.pin.return_value = [dict(metadata=dict(labels={GUARD: "a"*60}))]
            terminal.return_value = 0, ("Full Cloud is ready. Console URL: https://"+HOST).encode()
            with self.assertRaisesRegex(Error, "recover-output"):
                leg.perform("recover")
            terminal.return_value = 0, ("Cluster recovery complete\r\nConsole URL: https://"+HOST+
                "\r\nOpen the Console and verify each application's Serving status.\r\n").encode()
            self.assertTrue(leg.perform("recover")["ready"])
            args, env, password = terminal.call_args.args
            self.assertIs(password, f.password)
            self.assertEqual(args[0], "recover")
            self.assertNotIn("--initial-config", args)
            self.assertNotIn("--empty-history", args)
            flags = dict(zip(args[1::2], args[2::2]))
            self.assertEqual(flags["--recovered-volume"], "shared")
            self.assertEqual(flags["--recovered-history-volume"], "history")
            self.assertEqual(flags["--postgres-ca-key"], "ca.crt")
            f.initialize.assert_not_called()
            f.proof.assert_not_called()

    def test_import_and_inspection(self):
        from suite.local_backup import Backup, SIZE
        from contextlib import ExitStack

        for fault in ("", "dump", "key", "files", "url"):
            with self.subTest(fault=fault), TemporaryDirectory() as home, ExitStack() as stack:
                def mocked(name):
                    return stack.enter_context(patch("suite.local_backup."+name))

                b = Backup()
                b.password = b"original-passphrase-canary"
                b.origin = dict(candidate="candidate")
                b.original = (b"original-key",)
                b.files = (b.original[0], [b"sqlite", b"sqlite-wal"])
                parts = {role: dict(handle="old-"+role, volume="old-uid-"+role, backup="backup-"+role,
                                    snapshot="snapshot-"+role, url="url-"+role) for role in ("history", "shared")}
                b.seal(parts, b"dump-canary", b"target-canary")
                f = Mock(password=Path(home)/"phrase")
                if fault == "dump":
                    f.kube.side_effect = Error("command-failed")
                target = mocked("target")
                mocked("observe").side_effect = lambda f, role, *args: "other" if fault == "url" else "url-"+role
                create = mocked("create")
                create.side_effect = lambda f, kind, handle, spec: "uid-"+handle
                mock = mocked("restored")
                mock.side_effect = lambda f, role, handle, url, identity: dict(Handle=handle, UID=identity,
                                                                              Capacity=SIZE)
                mocked("inspect_restored").return_value = (b"wrong" if fault == "key" else b.original[0],
                                                           [b"sqlite"] if fault == "files" else b.files[1])
                f.get.return_value = []
                if fault:
                    with self.assertRaises(Error):
                        b.restore(f, "candidate")
                    if fault == "dump":
                        target.assert_not_called()
                    if fault in ("dump", "url"):
                        create.assert_not_called()
                else:
                    b.origin["set"] = b.inputs["origin"]["set"] = "set"
                    self.assertTrue(b.restore(f, "candidate")["detached"])
                    self.assertEqual(f.password.stat().st_mode & 0o777, 0o600)
                    target.assert_called_once_with(f, b"target-canary")
                    self.assertEqual({c.args[-1]["fromBackup"] for c in create.call_args_list},
                                     {"url-shared", "url-history"})
                    self.assertNotIn("canary", repr(f.kube.call_args.args))
                    self.assertIn("--exit-on-error", f.kube.call_args.args)
                    self.assertEqual(f.kube.call_args.kwargs["data"], b"dump-canary")

    def test_restored_bindings(self):
        from uuid import uuid4
        from suite.local_backup import SIZE
        from suite.local_install import InstalledFixture, MGMT, ENGINE, POLICY

        f = InstalledFixture(Mock())
        f.recovered = dict(EmptyHistory=False)
        objects, entries = {}, []

        def resource(kind, name, ns=None, **data):
            identity = str(uuid4())
            objects[(kind, name, ns)] = dict(metadata=dict(uid=identity), **data)
            return identity

        def entry(name, **data):
            entries.append(dict(Name=name, **data))

        policy = resource("networkpolicy", POLICY, ENGINE)
        entry(ENGINE+"/networkpolicy/"+POLICY, UID=policy)
        claims = [("shared", MGMT, "loomspan-data", "ReadWriteMany"),
                  ("history", MGMT, "loomspan-history", "ReadWriteOnce"),
                  ("trace", ENGINE, "loomspan-engine-traces", "ReadWriteMany")]
        for role, ns, claim, mode in claims:
            access = dict(accessModes=[mode])
            claim_id = resource("pvc", claim, ns, spec=dict(access, volumeName=role))
            spec = dict(access, claimRef=dict(name=claim, namespace=ns), persistentVolumeReclaimPolicy="Retain")
            pv_id = resource("pv", role, spec=spec)
            facts = dict(pvUID=pv_id, claimUID=claim_id)
            entry(ns+"/pvc/"+claim, UID=claim_id)
            entry(role+" binding", Facts=facts)
            if role == "trace":
                entry("pv/loomspan-engine-traces", UID=pv_id)
                continue
            csi = dict(volumeHandle=role)
            for ref in ("nodeStageSecretRef", "nodePublishSecretRef", "nodeExpandSecretRef"):
                csi[ref] = dict(namespace=MGMT, name="loomspan-volume-passphrase")
            size = SIZE if role == "shared" else "1Gi"
            spec.update(csi=csi, capacity=dict(storage=size))
            source = f.recovered[role.title()] = dict(Handle=role, UID=str(uuid4()), Capacity=SIZE)
            facts.update(volumeUID=source["UID"], volumeHandle=role, capacity=size)
        installation = resource("configmap", "loomspan-storage-state", MGMT,
                                data={"bootstrap.json": json.dumps(dict(Entries=entries))})
        f.get = lambda kind, name, ns=None: objects[kind, name, ns]
        f.bindings(installation)
        for key in ("Capacity", "UID", "Handle"):
            with patch.dict(f.recovered["History"], {key: "wrong"}), self.assertRaisesRegex(Error, "recovered-binding"):
                f.bindings(installation)
        with patch.dict(f.get("networkpolicy", POLICY, ENGINE)["metadata"], uid=str(uuid4())), \
                self.assertRaisesRegex(Error, "policy-binding"):
            f.bindings(installation)
        del f.recovered
        with self.assertRaisesRegex(Error, "storage-key-reference"):
            f.bindings(installation)

    def test_recovered_application(self):
        from types import SimpleNamespace
        from suite.local_recovery import exercise
        from suite.local_maintenance import LIMITS
        from tests.test_scenarios import Cloud

        for fault in ("", "missing", "revision", "manager", "extra", "session", "result"):
            cloud = Cloud()
            rows = []
            values = []
            sessions = []
            transfer = SimpleNamespace(control="u1-sales")

            def request(role, method, path, body=None):
                op = path.split("/")[-1]
                if method == "PUT":
                    if op == "variables":
                        values.append(body["value"])
                    return 204, None
                if op == "members":
                    return 200, dict(members=[dict(email="owner@example.test", role="Owner"),
                        dict(email="nonowner@example.test", role="Caller" if error == "manager" else "Manager")])
                if op == "variables":
                    return 200, dict(variables=[dict(name="suite.release", configured=True)])
                if op == "quotas":
                    return 200, {key: dict(effectiveLimitBytes="7") for key in LIMITS}
                if op == "staging":
                    body = cloud.app.encode()
                if op == "invoke":
                    row = dict(arguments=body["input"], skill="echo", at="time", interface="REST",
                               email="owner@example.test", routingDecision="Engine selected")
                    rows.append(row)
                    if error == "extra":
                        rows.append(dict(row, arguments=dict(text="extra")))
                    return 200, dict(result="wrong" if error == "result" else values[0]+"/"+body["input"]["text"],
                                     sessionId="1" if error == "session" else str(len(rows)))
                if op == "invocation-history":
                    return 200, dict(entries=[] if error == "missing" else rows, nextCursor=None)
                code, data = cloud.request(role, method, path, body)
                if op == "packs":
                    data["staged"] = [dict(current=True, stagedRevisionId="wrong" if error == "revision" else cloud.app)]
                return code, data

            with self.subTest(fault=fault):
                f = Mock(steps=[])
                f.report.id = "a"*32
                sessions = [Mock(request=Mock(side_effect=request)) for _ in range(2)]
                f.session.side_effect = sessions
                error = ""
                self.assertEqual(exercise(f, transfer, True)["history"], 1)
                count = sessions[0].request.call_count
                error = fault
                if fault:
                    with self.assertRaises(Error):
                        exercise(f, transfer, False)
                else:
                    result = exercise(f, transfer, False)
                    self.assertEqual(result["history"], 2)
                    self.assertNotIn(values[0], json.dumps(result))
                self.assertEqual(count, sessions[0].request.call_count)
                self.assertTrue(all(s.lab is None for s in sessions))
                writes = [c.args[2].split("/")[-1] for c in sessions[1].request.call_args_list if c.args[1] != "GET"]
                self.assertEqual(writes, [] if fault in ("manager", "missing", "revision") else ["invoke"])


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def test_recovery(self):
        from suite.environment import locked
        from suite.virtual import VirtualMachine

        with locked(), TemporaryDirectory() as home:
            path = Path(home)/"config"
            path.touch(mode=0o600)
            path.write_text(json.dumps(dict(CONFIG, candidate=os.environ["LOOMSPAN_CANDIDATE"])))
            sentinel = Path(home)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            report = Report()
            print(report.path, flush=True)
            with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                code = run_cloud(report, "local-recovery", path)
            self.assertEqual(sentinel.read_bytes(), original)
            groups = report.data["environments"]
            failures = [(s["scenario"], s["reason"]) for g in groups for s in g["steps"]
                        if s["status"] in ("unmet", "fail")]
            self.assertEqual(code, 0, failures)
            self.assertEqual(report.data["transfer"], "memory-released")
            self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE")
            for group in groups:
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertEqual(group["work"], "removed")
                self.assertFalse(group["releaseCredit"])
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["gaps"])
            first, second = [{s["scenario"]: s["evidence"] for s in g["steps"]} for g in groups]
            self.assertNotEqual(first["cluster"]["cluster"], second["cluster"]["cluster"])
            self.assertNotEqual(first["cluster"]["nodes"], second["cluster"]["nodes"])
            self.assertTrue(second["verify-nodes"]["guarded"])
            self.assertEqual(first["capture"]["set"], second["restore"]["set"])
            self.assertGreaterEqual(len(first["reject"]), 5)
            for key in ("application", "request", "revision", "version", "limits"):
                self.assertEqual(first["populate"][key], second["continuity"][key])
            self.assertEqual(first["populate"]["history"], 1)
            self.assertEqual(second["continuity"]["history"], 2)
            for key in ("firstInvocation", "manager", "variable", "healthy", "renewed", "variableKey"):
                self.assertTrue(second["continuity"][key])
