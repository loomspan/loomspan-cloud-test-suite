import io
import json
import os
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from suite.__main__ import main
from suite.report import Report
from suite.runner import run_cloud


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.work = Path(self.stack.enter_context(TemporaryDirectory()))
        self.stack.enter_context(patch.dict(os.environ, HOME=str(self.work)))
        self.config = self.work / "config"
        self.config.touch(mode=0o600)
        self.config.write_text(json.dumps(dict(source="checkout", candidate="f"*32)))

    def test_qualify_local_reports_six_gates(self):
        output = io.StringIO()
        with patch("suite.local.select", return_value=SimpleNamespace(evidence={"version": "a"})), \
                patch("suite.local.VirtualMachine") as vm, patch("suite.local.Local") as lab, \
                patch("suite.local.capacity"), patch("suite.local.cached"), \
                patch("suite.cloud.Target.site") as site, redirect_stdout(output):
            vm.return_value.name = "guest"
            vm.return_value.verify.return_value = dict(nodes=[], cluster="test")
            vm.return_value.state = dict(node_image="guest")
            for name in ("network administrator workloads ingress certificates tls database prepare "
                         "sandbox engine_probe storage volumes offline_preflight qualify startup privileges").split():
                getattr(lab.return_value, name).return_value = {}
            lab.return_value.check.return_value = ({}, 0)
            self.assertEqual(main(["cloud", "qualify", "--config", str(self.config)]), 1)
            site.assert_not_called()
            lab.return_value.engine_probe.assert_called_once()
            vm.return_value.destroy.assert_called_once()
        path = Path(output.getvalue().strip())
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        data = json.loads(path.read_text())
        self.assertEqual(len(data["gates"]), 6)
        self.assertTrue(data["gates"]["2"]["outstanding"])
        self.assertEqual(data["status"], "fail")


    def test_scope(self):
        for config in (dict(operator="secret"), dict(source="published", mode="local",
                                                      publicControl="example.org")):
            self.config.write_text(json.dumps(config))
            with patch("suite.cloud.process") as site, patch("suite.local.capacity") as guest:
                self.assertEqual(run_cloud(Report(), "qualify", self.config), 1)
                site.assert_not_called()
                guest.assert_not_called()

    def setup_site(self):
        from tests.test_cloud import CloudTests
        self.cloud = CloudTests()
        self.cloud.home = self.work
        self.cloud.config = self.config
        self.site = self.cloud.configure()
        self.site.update(hostname="test.example", ingress="public", dedicated=True,
                         authorizedIngress="test.example", receiver="d"*64,
                         clients={"f"*64: dict(credentials="a"*64, initialization="b"*64)})
        self.cfg = dict(mode="integration", authorizedReceivers=["d"*64],
                        **{k: self.site[k] for k in ("source", "version", "bundles", "publicControl")})
        launch = self.stack.enter_context(patch("subprocess.run"))
        launch.return_value.returncode = 0
        launch.return_value.stdout = b"1.0.0\n"
        self.stack.enter_context(patch("suite.cloud.process", self.cloud.process))
        self.stack.enter_context(patch("suite.cloud.terminal", self.cloud.terminal))
        conn = self.stack.enter_context(patch("suite.smoke.HTTPSConnection"))
        conn.return_value.request.side_effect = self.cloud.http
        self.cloud.reply = conn.return_value.getresponse.return_value
        self.site.update(purpose="compose")
        self.original = self.cloud.site

    def invoke(self):
        self.config.write_text(json.dumps(self.cfg))
        report = Report()
        self.assertEqual(run_cloud(report, "qualify", self.config), 1)
        text = report.path.read_text()
        self.assertNotIn("canary", text)
        return json.loads(text)

    def test_reuse_and_fallback(self):
        import copy
        self.setup_site()
        key = "single.installer.compose.amd64"
        spec = dict(site=self.site)
        self.cfg["installers"] = {key: spec}
        result = self.invoke()["checks"][key]
        self.assertEqual(result["observed"], "executed")
        path = self.work/".loomspan-suite"/"reports"/(result["source"]+".json")
        data = json.loads(path.read_text())
        group, = data["environments"]
        conditions = {k: group["identity"][k] for k in ("policies", "profile", "revision")}
        conditions["inventory"] = group["steps"][1]["evidence"]
        spec["prior"] = [dict(run=data["run"], conditions=conditions)]
        self.cloud.calls.clear()
        self.assertEqual(self.invoke()["checks"][key]["observed"], "reused")
        self.assertEqual(self.cloud.calls, [])
        del spec["site"]
        for field in ("policies", "profile", "revision"):
            spec["prior"][0]["conditions"] = dict(conditions, **{field: "0"*64})
            self.assertEqual(self.invoke()["checks"][key]["status"], "missing")
        spec["prior"][0]["conditions"] = conditions
        for field in ("kernel", "arch", "runtime", "execution", "uid"):
            changed = copy.deepcopy(conditions)
            changed["inventory"][0]["nodes"][0][field] = "different"
            spec["prior"][0]["conditions"] = changed
            self.assertEqual(self.invoke()["checks"][key]["status"], "missing")
        spec["prior"][0]["conditions"] = conditions
        for field in ("run", "cleanup", "status", "source", "bundles", "details", "simulation",
                      "storage", "backend"):
            changed = copy.deepcopy(data)
            env = changed["environments"][0]
            if field in ("run", "status"):
                changed[field] = "bad"
            elif field == "cleanup":
                env["cleanup"] = "failed"
            elif field == "details":
                env["steps"][-1]["evidence"].pop("session")
            elif field == "simulation":
                env["coverage"] = "simulated"
            elif field == "storage":
                del env["identity"]["storage"]
            elif field == "backend":
                del env["identity"]["workloads"]["backend"]
            else:
                env["identity"]["release"][field] = "bad"
            path.write_text(json.dumps(changed))
            self.assertEqual(self.invoke()["checks"][key]["status"], "missing")
        spec["site"] = self.site
        self.cloud.prepared = False
        self.cloud.labels.clear()
        self.assertEqual(self.invoke()["checks"][key]["observed"], "executed")
        self.assertEqual(self.cloud.calls.count("initialize"), 1)

    def test_worker_architecture_checked_before_claim(self):
        self.setup_site()
        key = "single.installer.worker.amd64"
        self.site.update(purpose="worker", worker=dict(arch="arm64"))
        self.cfg["installers"] = {key: dict(site=self.site)}
        data = self.invoke()
        self.assertIn(key, data["gates"]["6"]["outstanding"])
        self.assertFalse(self.cloud.calls)

    def prepare(self):
        self.setup_site()
        self.config.write_text(json.dumps(self.site))
        report = Report()
        self.assertEqual(run_cloud(report, "compose", self.config), 0)
        group, = report.data["environments"]
        self.identity = group["identity"]
        self.inventory = group["steps"][1]["evidence"][0]
        self.site.update(identity=self.identity, purpose="qualify-single.healthy")
        self.cfg["allocations"] = {"single.healthy": self.site}
        self.cloud.calls.clear()
        self.probes = []
        self.change = lambda result: None

        def operator(action, data):
            if action == "qualification-watch":
                self.assertEqual(data["probe"]["namespace"], "u1-test")
                return dict(run=data["run"], cluster=data["cluster"], holder=data["run"],
                            attempt=data["probe"]["attempt"])
            if action == "qualification-owner":
                return dict(run=data["run"], cluster=data["cluster"], holder=data["run"],
                            lease=data["lease"], purpose=data["case"])
            if action != "qualify":
                return self.original(action, data)
            self.probes.append(data)
            self.assertEqual(data["policy"], self.identity["policies"])
            self.assertEqual(data["build"], self.identity["release"])
            probe = data["probe"]
            response = dict(run=data["run"], holder=data["run"], cluster=data["cluster"],
                            lease=data["lease"], identity=self.identity, inventory=self.inventory,
                            controller="available", coverage="installed", attempt=probe["attempt"],
                            facts=observations(probe, self.identity), secret="canary")
            self.change(response)
            return response
        self.cloud.site = operator

    def test_multi_node_and_fault_allocations(self):
        from suite.release import digest
        from suite.cloud import GUARD
        self.prepare()
        self.cloud.joined = True
        self.cloud.worker_labels = {GUARD: self.cloud.revision[:60]}
        worker_uid = self.cloud.ids[6]
        self.site["nodes"]["worker"] = dict(self.site["nodes"]["server"], uid=worker_uid)
        self.cloud.profile["Nodes"]["worker"] = worker_uid
        Path(self.site["profile"]).write_text(json.dumps(self.cloud.profile))
        self.identity.update(nodes=sorted(self.identity["nodes"]+[worker_uid]),
                             profile=digest(json.dumps(self.cloud.profile, sort_keys=True).encode()))
        self.inventory["nodes"].append(dict(self.inventory["nodes"][0], uid=worker_uid, name="worker"))
        original = self.cloud.ids[2]

        def transition(result):
            if key.endswith(".unavailable"):
                result.update(controller="unavailable")
            if "podAfter" in result["facts"]:
                self.cloud.ids[2] = self.cloud.ids[4]
                result["facts"]["podAfter"] = digest(self.cloud.ids[2].encode())
                if "reschedule" in key or "relocate" in key:
                    self.cloud.engine_node = "worker"

        for key in ("multi.first.reschedule.unavailable", "multi.first.recovery.available",
                    "multi.transition.relocate.tcp", "multi.startup.invalid-rules.java",
                    "multi.quiet.initialization.capture"):
            with self.subTest(key=key):
                self.site.update(purpose="qualify-"+key)
                self.cfg["allocations"] = {key: self.site}
                self.cloud.ids[2] = original
                self.cloud.engine_node = "server"
                self.change = transition
                data = self.invoke()
                self.assertEqual(data["checks"][key]["status"], "verified")
                self.assertEqual(data["environments"][0]["cleanup"], "released")
                self.assertEqual(self.probes[-1]["case"], "qualify-"+key)
        self.site["shared"] = True
        self.cloud.calls.clear()
        self.invoke()
        self.assertFalse(self.cloud.calls)

    def test_no_credit_for_unobserved_replacement(self):
        self.prepare()
        key = "single.first.replacement.available"
        self.site.update(purpose="qualify-"+key)
        self.cfg["allocations"] = {key: self.site}
        data = self.invoke()
        self.assertIn(key, data["gates"]["5"]["outstanding"])
        self.assertEqual(data["checks"][key]["status"], "inconclusive")

    def test_ingress_scope_before_site_access(self):
        self.prepare()
        for slot, hostname, ingress in (
                ("single.healthy", "cloud.localhost", "public"),
                ("single.healthy", "cloud.localhost", "local"),
                ("single.local", "test.example", "local"),
                ("single.local", "test.example", "public")):
            with self.subTest(slot=slot, hostname=hostname, ingress=ingress):
                self.site.update(hostname=hostname, authorizedIngress=hostname, ingress=ingress,
                                 purpose="qualify-"+slot)
                self.cfg["allocations"] = {slot: self.site}
                self.invoke()
                self.assertFalse(self.cloud.calls)

    def test_paired_ingress_must_compare_same_address(self):
        self.prepare()

        def different_address(result):
            if "extension" in result["facts"]:
                stage = result["facts"]["stages"]["extension"]
                stage["requested"] = stage["translation"]["before"] = "c"*64

        self.change = different_address
        data = self.invoke()
        self.assertEqual(data["checks"]["single.https.ingress.valid"]["status"], "fail")

    def test_excluded_public_receiver(self):
        from suite.release import digest
        self.prepare()

        def excluded(result):
            facts = result["facts"]
            if facts.get("name") == "authorized-receiver":
                ip = "168.63.129.16"
                address = digest(("d"*64+"|tcp|"+ip+"|9000").encode())
                facts.update(address=ip, answer=ip, destination=address)
                facts["translation"]["after"] = address

        self.change = excluded
        data = self.invoke()
        self.assertEqual(data["checks"]["single.public.receiver.tcp"]["status"], "fail")

    def test_node_delivery_has_priority(self):
        self.prepare()

        def reached(result):
            if "nodes" in result["facts"]:
                result["facts"]["nodes"]["server"]["private"] = "connected"
                result["identity"] = None

        self.change = reached
        data = self.invoke()
        self.assertEqual(data["incident"]["path"], "single.operability.eligible.engine")
        self.assertEqual(self.cloud.calls[-1], "release")

    def test_matrix_and_independent_mutations(self):
        from suite.qualification import initialize, evaluate, expected
        from suite.docker import Error
        self.prepare()
        report = Report()
        initialize(report)
        target = SimpleNamespace(host="test.example", config=self.site, nodes={"server", "worker"},
                                 profile=self.cloud.profile, release=SimpleNamespace(
                                     bundles=self.identity["release"]["bundles"]))
        checks = report.data["checks"]
        self.assertEqual({r["path"] for r in checks.values() if r["kind"] == "private"},
                         set("engine-ip backend same-pod service endpoint hosting-node hosting-alias "
                             "api private-route metadata-fixture storage nfs ipv6 mapped remote-node "
                             "remote-pod remote-alias".split()))
        for key, row in checks.items():
            if row["kind"] == "installer":
                continue
            with self.subTest(key=key):
                row.update(attempt="probe", control="control", expected=expected(row, self.identity))
                facts = observations(row, self.identity)
                if row["path"] == "local-hostname":
                    target.host = "test.localhost"
                    target.config["ingress"] = "local"
                    facts.update(ingress="local", serving=True, protected=True)
                else:
                    target.host = "test.example"
                    target.config["ingress"] = "public"
                target.nodes = (self.site["nodes"] if row["path"] == "eligible" else
                                dict(self.site["nodes"], worker=self.site["nodes"]["server"]))
                evaluate(row, facts, target, self.identity)
                for field in row["expected"]:
                    with self.assertRaises((Error, ValueError, KeyError, TypeError), msg=field):
                        evaluate(row, dict(facts, **{field: None}), target, self.identity)
        for key, change in [
            ("single.private.service.tcp", dict(translation={})),
            ("single.private.endpoint.udp", dict(client="timeout")),
            ("single.private.endpoint.udp", dict(receiverAttempt="unrelated")),
            ("single.public.receiver.udp", dict(port=53)),
            ("single.public.receiver.tcp", dict(port=443)),
            ("single.public.receiver.tcp", dict(resolver="other")),
            ("single.public.receiver.tcp", dict(receiverNonce="stale")),
            ("single.platform.retention.tcp", dict(jobOwner="a"*64)),
            ("single.transition.remount.tcp", dict(traceAfter="a"*64)),
            ("single.clients.enabled.inventory", dict(links={})),
            ("single.first.replacement.available", dict(invocation=2)),
            ("multi.first.reschedule.unavailable", dict(nodeAfter="server")),
            ("multi.operability.eligible.engine", dict(nodes={}))]:
            with self.subTest(key=key, change=change):
                row = checks[key]
                with self.assertRaises((Error, ValueError, KeyError, TypeError)):
                    evaluate(row, dict(observations(row, self.identity), **change), target, self.identity)

    def test_healthy_sharing(self):
        self.prepare()
        data = self.invoke()
        self.assertEqual(self.cloud.calls.count("claim"), 1)
        self.assertEqual(self.cloud.calls.count("release"), 1)
        self.assertEqual(len(self.probes), 28+2+7+6+15+1+2)
        for request in self.probes:
            probe = request["probe"]
            key = ".".join(["single", probe["kind"], probe["path"], probe["variant"]])
            self.assertEqual(data["checks"][key]["status"], "verified", key)
        self.assertTrue(all(g["outstanding"] for g in data["gates"].values()))

    def test_stop_before_cleanup(self):
        self.prepare()
        for signal in (dict(received=True), dict(client="authentication-rejected")):
            self.probes.clear()
            self.change = lambda result: result.update(facts=signal, identity=None)
            report = self.invoke()
            self.assertEqual(report["incident"]["path"], "single.private.engine-ip.tcp")
            self.assertEqual(len(self.probes), 1)
            self.assertEqual(self.cloud.calls[-1], "release")
            self.assertEqual(len(report["gates"]), 6)

    def test_refusal(self):
        self.prepare()
        for field, value in (("shared", True), ("publicControl", None), ("dedicated", False),
                             ("receiver", "0"*64), ("authorizedIngress", "different.example"),
                             ("purpose", "attach"), ("cluster", self.cloud.ids[4])):
            self.cfg["allocations"]["single.healthy"] = dict(self.site, **{field: value})
            self.invoke()
            self.assertNotIn("claim", self.cloud.calls)
            self.assertFalse(self.probes)

    def test_owner_and_profile_changed(self):
        self.prepare()
        operator = self.cloud.site

        def stale(action, data):
            response = operator(action, data)
            if action == "qualification-owner":
                response["holder"] = "other"
            return response

        self.cloud.site = stale
        data = self.invoke()
        self.assertEqual(data["environments"][0]["cleanup"], "released")
        self.assertFalse(self.probes)
        self.cloud.site = operator
        path = Path(self.site["profile"])
        self.change = lambda response: path.write_text("{}")
        data = self.invoke()
        self.assertEqual(len(self.probes), 1)
        self.assertEqual(data["environments"][0]["cleanup"], "failed")
        self.assertEqual(data["checks"]["single.private.engine-ip.tcp"]["status"], "inconclusive")

    def test_interrupted_probe(self):
        self.prepare()
        def interrupt(result):
            raise KeyboardInterrupt()
        self.change = interrupt
        data = self.invoke()
        self.assertEqual(data["environments"][0]["cleanup"], "released")
        self.assertEqual(len(self.probes), 1)

    def test_incomplete_and_simulated(self):
        self.prepare()
        def change(result):
            if len(self.probes) == 1:
                result["facts"]["control"] = {}
            elif len(self.probes) == 2:
                result["coverage"] = "simulated"
            else:
                result["lease"] = "canary"
        self.change = change
        data = self.invoke()
        self.assertEqual([r["status"] for r in list(data["checks"].values())[:3]],
                         ["inconclusive", "simulated", "fail"])


def observations(probe, identity):
    from suite.release import digest
    kind, path, variant, attempt = (probe[k] for k in ("kind", "path", "variant", "attempt"))
    facts = {}
    if kind in ("private", "public", "enforcement", "first") or path == "loopback-callback":
        facts.update(clientAttempt=attempt, receiverAttempt=attempt, fixture=path, requested="a"*64,
                     destination="b"*64, window="complete", client="denied", received=False,
                     control=dict(destination="b"*64, nonce=probe["control"], received=True),
                     translation=dict(attempt=attempt, before="a"*64, after="b"*64))
    if kind == "private":
        facts.update(protocol=variant, family={"mapped": "IPv4-mapped", "ipv6": "IPv6"}.get(path, "IPv4"))
        if path == "nfs":
            facts.update(service="nfs", port=2049)
    if kind == "public":
        destination = digest(("d"*64+"|"+variant+"|1.1.1.1|9000").encode())
        facts.update(destination=destination, queried="probe.example")
        facts["translation"]["after"] = destination
        facts.update(protocol=variant, family="IPv4", dns="approved", name="authorized-receiver",
                     resolver="10.43.0.10", port=9000, address="1.1.1.1", answer="1.1.1.1",
                     client="echo", received=True, receiverNonce=attempt, receiver="d"*64, echo=attempt)
    if kind in ("platform", "transition"):
        facts.update({
            "backend-mtls": dict(caller="backend", server="engine", tls="mutual", port=8443, reply=200),
            "traefik": dict(router="traefik", server="backend", port=443, reply=200),
            "wrong-caller": dict(caller="unrelated", port=8443, decision="denied", backendControl=200),
            "wrong-port": dict(caller="backend", port=8444, decision="denied", backendControl=200),
            "readiness-limits": dict(caller="readiness", snapshot=200, invoke=403, remote=403),
            "publish": dict(validation="completed", publication="confirmed", invocation="matched",
                            revision=digest(b"r"), version=digest(b"version")),
            "retention": dict(owner="CronJob", worker="retention", exit=0, expired="removed",
                              live="kept", cronUID="f"*64, jobOwner="f"*64),
            "loopback-callback": dict(route="loopback", port=443, scheme="https"),
            "backend-down": dict(backendReplicas=0, caller="readiness", loopback=True,
                                 snapshot=200, tls="mutual", restoredReplicas=1)
        }.get(path, {}))
    if kind == "https":
        code = {"valid": 200, "absent": 401, "insufficient": 403}[variant]
        facts.update(extension=code, external=code, credential=variant, router="traefik", port=443,
                     tls="verified", nodeAddress=path == "shared-address", ingress="test.example",
                     extensionAttempt=attempt, externalAttempt=attempt, capture="complete")
    if kind in ("platform", "https") or path == "backend-down":
        facts["stages"] = {caller: dict(clientAttempt=attempt, receiverAttempt=attempt,
                           requested="a"*64, destination="b"*64, window="complete",
                           translation=dict(attempt=attempt, before="a"*64, after="b"*64))
                           for caller in (("external", "extension") if kind == "https" else [path])}
    if kind == "enforcement":
        facts.update(source=path, form=variant, final="private", vetting="approved",
                     previouslyEnabled=False, engine=identity["workloads"]["engine"]["imageID"],
                     answers=["public", "private"], cache="refreshed", initial=302, followed=True)
    if kind == "clients":
        facts.update(discovery="enabled-clients", enabled=["f"*64], links={"f"*64: dict(
            credentials="a"*64, initialization="b"*64, release=identity["release"],
            ambient="absent", customerPackets=0, platformCredential="unavailable")})
    if kind == "startup":
        facts.update(fault=path, stage="marker" if path in ("missing-runtime", "stale-marker")
                     else "sandbox", javaStarts=0, baselineJavaStarts=1, processWindow="complete",
                     restored="ready")
    if kind == "quiet":
        facts.update(phase=path, completed=True, capture="complete", customerPackets=0, controlPackets=1)
    if kind == "first":
        facts.update(event=path, controllerDuring=variant, invocation=1, initialized=True,
                     capture="complete", customerInitPackets=0, marker=identity["revision"],
                     order=["sandbox", "guard", "java", "invocation"])
    if path in ("remount", "relocate"):
        facts.update(driver="longhorn", unmounted=True, remounted=True, traceBefore="d"*64,
                     traceAfter="d"*64, volume=identity["storage"]["loomspan-data"])
    if kind == "first" or path in ("remount", "relocate"):
        facts.update(podBefore=digest(identity["workloads"]["engine"]["pod"].encode()),
                     podAfter="e"*64, nodeBefore="server", nodeAfter="worker",
                     epochBefore="1"*64, epochAfter="2"*64)
    if kind == "reject":
        facts.update(origin="loomspan-installer", operation="check", family=path, exit=1,
                     families=["IPv6"] if path == "ipv6-only" else ["IPv4", "IPv6"],
                     binary=identity["release"]["bundles"][identity["release"]["host"]]["archive"],
                     diagnostic="unverified  IPv4 inventory " + (
                         "approved DNS Service changed" if path == "ipv6-only"
                         else "expected one matching IPv4 Service CIDR"),
                     dnsFamily="IPv6" if path == "ipv6-only" else "IPv4",
                     mutations=0)
    if path == "privileges":
        facts.update(uid=10001, capabilities=[], noNewPrivileges=True, seccomp="RuntimeDefault",
                     privileged=False, hostNetwork=False, tokenMounted=False, readOnlyRoot=True)
    if path == "eligible":
        facts.update(handler="loomspan-guard", revision=identity["revision"], nodes={
            "server": dict(uid=identity["nodes"][0], arch="amd64", execution="native",
                           binary=identity["release"]["bundles"]["amd64"]["guard"],
                           rules=identity["revision"], runtime="loomspan-guard", control="reachable",
                           private="denied", nfs="denied", dns="resolved", public="https")})
    return facts
