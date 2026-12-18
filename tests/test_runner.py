from unittest.mock import patch
from uuid import uuid4

from suite import fixtures
from suite.environment import Environment, Error
from suite.report import Report
from suite.runner import run, select
from tests.test_environment import Lab


class Runner(Lab):
    def run_cases(self, chosen, expected=0, name="lab", retain=False):
        report = Report()
        self.assertEqual(expected, run(report, chosen, name, retain), report.data)
        return report.data["environments"]

    def test_selection(self):
        with self.assertRaises(Error):
            select("unknown")
        self.env.provision()
        basic, = self.run_cases(select(group="basic"))
        self.assertEqual(["fresh", "data", "same"], [s["scenario"] for s in basic["steps"]])
        self.assertTrue(all(s["status"] == "pass" for s in basic["steps"]))
        self.assertEqual({fixtures.MARKER}, set(self.docker.objects))
        rerun, = self.run_cases(select("data"))
        self.assertEqual(basic["identity"]["marker"], rerun["identity"]["marker"])
        self.assertEqual("skipped", rerun["steps"][0]["status"])
        cross, = self.run_cases(select("cross"), 1)
        self.assertEqual("unmet", cross["steps"][-1]["status"])

    def test_fresh_and_dedicated(self):
        shared, disruptive = self.run_cases(select(), name=None, retain=True)
        self.assertEqual(2, len(shared["identity"]["nodes"]))
        self.assertNotEqual(shared["identity"]["cluster"], disruptive["identity"]["cluster"])
        self.assertEqual(["fresh", "data", "same", "cross"], [s["scenario"] for s in shared["steps"]])
        self.assertEqual("disrupt", disruptive["steps"][-1]["scenario"])
        self.assertFalse(self.docker.resources)

    def test_failed_setup(self):
        def fail_shared(env):
            if len(env.state["nodes"]) > 1:
                raise RuntimeError()
            install(env)

        install = fixtures.install
        with patch("suite.fixtures.install", side_effect=fail_shared):
            group, dedicated = self.run_cases(select(), 1, None)
        self.assertEqual(["fail", "skipped", "skipped", "skipped"],
                         [s["status"] for s in group["steps"]])
        self.assertEqual("pass", dedicated["steps"][-1]["status"])
        self.assertFalse(self.docker.resources)
        self.docker.fail = "image"
        group, = self.run_cases(select("same"), 1, None)
        self.assertEqual(["unmet", "skipped", "skipped"], [s["status"] for s in group["steps"]])
        self.assertEqual("k3s-image", group["steps"][0]["reason"])

    def test_stale_and_wrong_placement(self):
        self.env.provision(2)
        self.run_cases(select("data"))

        def stale(obj):
            if "challenge" in obj.get("data", {}):
                obj["data"]["challenge"] = "old"

        self.docker.alter = stale
        shared, = self.run_cases(select("same"), 1)
        self.assertEqual("stale-data", shared["steps"][1]["reason"])
        self.assertEqual("skipped", shared["steps"][2]["status"])
        self.docker.alter = lambda obj: obj.get("spec", {}).update(nodeName="wrong")
        shared, = self.run_cases(select("same"), 1)
        self.assertEqual("wrong-placement", shared["steps"][2]["reason"])

    def test_attach(self):
        self.env.provision()
        fixtures.install(self.env)
        identity = self.env.verify()
        alias = Environment("alias")
        with self.assertRaises(Error):
            alias.attach(self.env.server, str(uuid4()), identity["marker"])
        self.docker.objects["foreign"] = {"unchanged": True}
        self.docker.calls.clear()
        alias.attach(self.env.server, identity["cluster"], identity["marker"])
        group, = self.run_cases(select("data"), name="alias")
        self.assertEqual("skipped", group["steps"][0]["status"])
        with self.assertRaises(Error):
            run(Report(), select("disrupt"), "alias")
        with self.assertRaises(Error):
            alias.destroy()
        with self.assertRaises(Error):
            fixtures.install(alias)
        self.assertFalse(any(c[0] == "run" or "rm" in c for c in self.docker.calls))
        self.assertEqual({"unchanged": True}, self.docker.objects["foreign"])
        self.docker.objects[fixtures.MARKER]["data"]["version"] = "stale"
        with self.assertRaises(Error):
            alias.verify()

    def test_dirty_alias_blocks_cluster_reuse(self):
        self.env.provision()
        fixtures.install(self.env)
        target = self.env.server, self.env.state["cluster"], self.env.state["marker"]
        Environment("alias").attach(*target)
        self.docker.fail = "delete"
        self.run_cases(select("data"), 1, name="alias")
        self.docker.fail = None
        with self.assertRaisesRegex(Error, "cluster-unavailable"):
            Environment("lab").verify()
        with self.assertRaisesRegex(Error, "cluster-unavailable"):
            Environment("another").attach(*target)
        fixtures.reset(Environment("alias"))
        self.run_cases(select("data"))

    def test_dirty_until_verified_reset(self):
        self.env.provision()
        self.docker.fail = "delete"
        group, = self.run_cases(select("same"), 1)
        self.assertEqual("failed", group["cleanup"])
        self.assertEqual("skipped", group["steps"][2]["status"])
        self.docker.fail = None
        env = Environment("lab")
        with self.assertRaises(Error):
            env.verify()
        entry, = env.state["objects"]
        meta = self.docker.objects[entry["name"]]["metadata"]
        for key, value in [("uid", str(uuid4())), ("labels", {})]:
            with patch.dict(meta, {key: value}), self.assertRaises(Error):
                fixtures.reset(env)
        self.assertIn(entry["name"], self.docker.objects)
        fixtures.reset(env)
        Environment("lab").verify()
        self.assertEqual({fixtures.MARKER}, set(self.docker.objects))
