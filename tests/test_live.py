"""Opt in only on a trusted local Docker test daemon."""
import hashlib
import os
import unittest
from pathlib import Path
from secrets import token_hex
from unittest.mock import patch

from suite import fixtures
from suite.docker import Error, docker
from suite.environment import Environment, locked
from suite.report import Report
from suite.runner import run, select


def fingerprint():
    config = Path.home() / ".kube/config"
    if config.exists():
        return hashlib.sha256(config.read_bytes()).digest()


@unittest.skipUnless(os.getenv("LOOMSPAN_LIVE") == "1", "requires disposable Docker opt-in")
class Live(unittest.TestCase):
    def setUp(self):
        lock = locked()
        lock.__enter__()
        self.addCleanup(lock.__exit__, None, None, None)
        before = fingerprint()
        self.addCleanup(lambda: self.assertEqual(before, fingerprint()))
        self.name = "live-" + token_hex(12)
        print(self.name, flush=True)
        self.env = Environment(self.name)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        if self.env.created and self.env.path.exists():
            Environment(self.name).destroy()

    def test_default_interrupted_cleanup(self):
        self.env.provision()
        self.assertEqual(1, len(self.env.verify()["nodes"]))
        items = self.env.state["resources"]
        with patch("suite.environment.docker", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.env.destroy()
        Environment(self.name).destroy()
        for item in items:
            self.assertNotIn(item["id"], docker(item["kind"], "ls", "-q", "--no-trunc",
                                                *(["-a"] if item["kind"] == "container" else []))
                             .decode().splitlines())

    def test_reuse(self):
        env = self.env
        env.provision(2)
        fixtures.install(env)
        original = env.verify()
        a, b = original["nodes"]
        self.assertNotEqual(a["uid"], b["uid"])
        sentinel = fixtures.create(env, "ConfigMap", "sentinel", {}, data={"foreign": "keep"})
        for cases in (select(group="basic"), select("data"), select("cross")):
            self.assertEqual(0, run(Report(), cases, self.name))
            fixtures.reset(Environment(self.name))
        seen = Environment(self.name).verify()
        self.assertEqual(original["marker"], seen["marker"])
        for key, expected in [("same", [a, a]), ("cross", [a, a, b])]:
            self.assertEqual([n["name"] for n in expected],
                             [p["node"] for p in seen["placement"][key]])
        other = Environment(self.name + "-alias")
        other.attach(env.server, seen["cluster"], seen["marker"])
        try:
            report = Report()
            self.assertEqual(0, run(report, select("data"), other.name))
            self.assertEqual("skipped", report.data["environments"][0]["steps"][0]["status"])
            with self.assertRaises(Error):
                run(report, select("disrupt"), other.name)
            self.assertEqual(sentinel, fixtures.get(env, "ConfigMap", "sentinel")["metadata"]["uid"])
        finally:
            other.path.unlink()

    def test_disposable(self):
        report = Report()
        print(report.path, flush=True)
        self.assertEqual(0, run(report, select()))
        groups = report.data["environments"]
        self.assertEqual(2, len({g["identity"]["cluster"] for g in groups}))
        self.assertTrue(all(g["cleanup"] == "destroyed" for g in groups))
        self.assertTrue(report.path.exists())

    def test_setup_failure(self):
        report = Report()
        with patch("suite.fixtures.install", side_effect=RuntimeError):
            self.assertEqual(1, run(report, select("data")))
        group, = report.data["environments"]
        self.assertEqual("destroyed", group["cleanup"])
        self.assertEqual("skipped", group["steps"][1]["status"])
