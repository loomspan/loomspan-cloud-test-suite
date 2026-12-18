import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from suite.__main__ import main
from suite.environment import Environment
from tests.test_environment import Lab


class Evidence(Lab):
    def invoke(self, expected, *args):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(expected, main(["run", *args]))
        path = Path(output.getvalue().splitlines()[0])
        self.assertFalse(path.stat().st_mode & 0o077)
        self.assertFalse(path.parent.stat().st_mode & 0o077)
        raw = path.read_text()
        for secret in ("canary", "KUBECONFIG", "/unrelated", "K3S_TOKEN"):
            self.assertNotIn(secret, raw + output.getvalue())
        report = json.loads(raw)
        self.assertEqual("fail" if expected else "pass", report["status"])
        self.assertLessEqual(datetime.fromisoformat(report["started"]),
                             datetime.fromisoformat(report["ended"]))
        return report["environments"]

    def test_versions(self):
        group, = self.invoke(0, "--scenario", "same")
        self.assertEqual("v1.37.3+k3s1", group["identity"]["nodes"][0]["version"])
        self.assertEqual("1", group["fixture"])
        self.assertEqual("destroyed", group["cleanup"])
        self.assertEqual(2, len(group["steps"][-1]["placement"]))

    def test_cli_rejection(self):
        self.assertEqual([], self.invoke(1, "--name", "lab", "--all"))
        self.assertFalse(self.docker.calls)
        stream = io.StringIO()
        with redirect_stderr(stream), self.assertRaises(SystemExit):
            main(["run", "--scenario", "canary"])
        self.assertNotIn("canary", stream.getvalue())

    def test_unexpected_metadata(self):
        self.env.provision()
        self.docker.nodes[0]["metadata"]["annotations"] = {"private": "canary"}
        self.invoke(0, "--name", "lab", "--scenario", "same")
        group, = self.invoke(0, "--name", "lab", "--scenario", "data")
        self.assertNotIn("placement", group["identity"])

    def test_interrupt_and_retention(self):
        for extra, expected in [([], "destroyed"), (["--retain-on-failure"], "retained")]:
            with patch("suite.fixtures.exercise", side_effect=KeyboardInterrupt):
                group, = self.invoke(1, "--scenario", "data", *extra)
            self.assertEqual("interrupted", group["steps"][-1]["reason"])
            self.assertEqual(expected, group["cleanup"])
            if extra:
                Environment(group["name"]).destroy()
            self.assertFalse(self.docker.resources)

    def test_error_and_cleanup_failure(self):
        self.docker.fail = "rm"
        with patch("suite.fixtures.exercise", side_effect=RuntimeError("canary")):
            group, = self.invoke(1, "--scenario", "data")
        self.assertEqual("failed", group["cleanup"])
        self.assertEqual("unexpected-error", group["steps"][-1]["reason"])
        self.docker.fail = None
        Environment(group["name"]).destroy()

    def test_missing(self):
        self.docker.fail = "version"
        group, = self.invoke(1, "--scenario", "data")
        self.assertEqual("unmet", group["steps"][0]["status"])
