import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from suite.environment import Environment, Error, locked
from tests.fake import Docker


class Lab(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.docker = Docker()
        for p in (patch.dict("os.environ", HOME=home.name, DOCKER_CONTEXT="foreign",
                             KUBECONFIG="/unrelated"), patch("subprocess.run", self.docker)):
            p.start()
            self.addCleanup(p.stop)
        self.env = Environment("lab")


class Lifecycle(Lab):
    def test_default_server(self):
        self.env.provision()
        nodes = self.env.verify()["nodes"]
        self.assertEqual(["server"], [node["role"] for node in nodes])
        self.assertEqual(self.docker.nodes[0]["metadata"]["uid"], nodes[0]["uid"])

    def test_two_nodes(self):
        self.env.provision(2)
        nodes = self.env.verify()["nodes"]
        self.assertEqual(["server", "worker"], [n["role"] for n in nodes])
        self.assertNotEqual(nodes[0]["uid"], nodes[1]["uid"])
        for args in self.docker.calls:
            self.assertFalse(set(args) & {"--publish", "--mount", "-p", "-v", "--volume"})
        for key, value in [("uid", self.docker.nodes[0]["metadata"]["uid"]),
                           ("name", "replacement")]:
            with patch.dict(self.docker.nodes[1]["metadata"], {key: value}):
                with self.assertRaises(Error):
                    self.env.verify()
        self.docker.nodes.pop()
        with self.assertRaises(Error):
            self.env.verify()

    def test_stale_ready_worker(self):
        from suite import fixtures
        self.env.provision(2)
        fixtures.install(self.env)
        state = self.env.state
        alias = Environment("alias")
        alias.attach(self.env.server, state["cluster"], state["marker"])
        worker = self.docker.resources[state["resources"][-1]["id"]]
        for status in ("paused", "exited"):
            worker["State"]["Status"] = status
            for target in (self.env, alias):
                with self.subTest(status=status, name=target.name), self.assertRaisesRegex(
                        Error, "node-unready"):
                    target.verify()
        self.env.destroy()
        self.assertFalse(self.docker.resources)

    def test_invalid_and_busy(self):
        with self.assertRaises(Error):
            Environment("../bad")
        with self.assertRaises(Error):
            self.env.provision(0)
        with locked(), self.assertRaises(Error), locked():
            self.fail()
        self.docker.fail = "image"
        with self.assertRaises(Error):
            self.env.provision()
        self.assertFalse(self.env.path.exists())
        self.docker.fail = None
        self.env.provision()
        with self.assertRaises(Error):
            Environment("lab").provision()
        self.docker.nodes[0]["status"]["conditions"] = []
        with self.assertRaises(Error):
            self.env.verify()

    def test_interrupt_and_retry(self):
        for step in ("create", "run"):
            self.docker.interrupt = step
            with self.assertRaises(KeyboardInterrupt):
                Environment("lab").provision()
            self.docker.interrupt = None
            for fault in ("ls", "rm"):
                self.docker.fail = fault
                with self.assertRaises(Error):
                    Environment("lab").destroy()
                self.assertTrue(self.docker.resources)
            self.docker.fail = None
            Environment("lab").destroy()
            self.assertFalse(self.docker.resources)

    def test_replacement(self):
        self.env.provision()
        container = self.docker.resources[self.env.server]
        for obj, key in [(container["Config"], "Labels"), (container, "Id")]:
            with patch.dict(obj, {key: {} if key == "Labels" else "f"*64}):
                with self.assertRaises(Error):
                    self.env.destroy()
                self.assertEqual(2, len(self.docker.resources))
        del self.docker.resources[self.env.server]
        self.env.destroy()
        self.assertFalse(self.docker.resources)
