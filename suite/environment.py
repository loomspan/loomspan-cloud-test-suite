import fcntl
import ipaddress
import json
import os
from contextlib import contextmanager
from pathlib import Path
from secrets import token_hex
from tempfile import NamedTemporaryFile

from .docker import (ID, K3S, LABEL, PAUSE, UID, Error, check, docker, kube,
                     observe, preflight, valid, wait)
from .release import private


def root():
    path = Path.home() / ".loomspan-suite"
    path.mkdir(mode=0o700, exist_ok=True)
    check(not path.is_symlink() and path.stat().st_uid == os.getuid()
          and not path.stat().st_mode & 0o077, "unsafe-directory")
    return path


@contextmanager
def locked():
    with (root() / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Error("suite-busy") from None
        yield


def save(path, data, directory=None):
    with NamedTemporaryFile("w", dir=directory or path.parent, delete=False) as temp:
        json.dump(data, temp, indent=2)
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name, path)


def resource(item, scope):
    kind = item["kind"]
    info, = json.loads(docker(kind, "inspect", item.get("id", item["name"])))
    labels = info["Config"]["Labels"] if kind == "container" else info["Labels"]
    check(info["Name"].lstrip("/") == item["name"] and labels.get(LABEL) == scope)
    check("id" not in item or item["id"] == info["Id"])
    item["id"] = valid(info["Id"], ID)
    return info


def verify_resources(state):
    for item in state["resources"]:
        info = resource(item, state["scope"])
        # A stopped worker may still have a cached Ready condition in Kubernetes.
        if item["kind"] == "container":
            check(info["State"]["Status"] == "running", "node-unready")


class Environment:
    retained = False

    def __init__(self, name):
        self.name = valid(name, "[a-z][a-z0-9-]{0,47}")
        self.path = root() / (name + ".json")
        check(not self.path.is_symlink(), "unsafe-journal")
        self.state = json.loads(private(self.path).read_text()) if self.path.exists() else {}
        check(self.retained or "guest" not in self.state, "use-guest-command")
        self.created = False

    def save(self, status=None, *, directory=None):
        if status:
            self.state["status"] = status
        save(self.path, self.state, directory)

    def begin(self, external=False, **metadata):
        check(not self.path.exists(), "name-in-use")
        self.state = dict(scope=token_hex(16), resources=[], external=external,
                          objects=[], placement={}, **metadata)
        self.save("partial")
        self.created = True

    @property
    def server(self):
        return self.state["server"]

    def check_aliases(self):
        # The CLI holds the per-user lock across these reads and subsequent writes.
        for path in self.path.parent.glob("*.json"):
            if path != self.path:
                other = json.loads(path.read_text())
                if other.get("cluster") == self.state["cluster"]:
                    check(other["status"] == "healthy", "cluster-unavailable")
                    verify_resources(other)

    def attach(self, server, cluster, marker):
        check(not self.path.exists(), "name-in-use")
        observation = observe(valid(server, ID))
        check(observation["cluster"] == valid(cluster, UID))
        self.state = dict(observation, server=server, marker=valid(marker, UID))
        self.check_aliases()
        from .fixtures import verify_marker
        verify_marker(self)
        identity = self.state
        self.begin(external=True)
        self.state.update(identity)
        self.save("healthy")

    def provision(self, nodes=1):
        check(nodes > 0, "invalid-count")
        preflight()
        self.begin()
        scope = self.state["scope"]
        label = LABEL + "=" + scope
        bridge = "ls-" + scope
        items = self.state["resources"]
        items.append(dict(kind="network", name=bridge))
        for index in range(nodes):
            role = "worker" if index else "server"
            items.append(dict(kind="container", role=role,
                              name=f"{bridge}-{role}-{index}"))
        self.save()
        items[0]["id"] = valid(docker("network", "create", "--internal", "--label",
                                      label, bridge).decode().strip(), ID)
        self.save()
        network = resource(items[0], scope)
        gateway = ipaddress.IPv4Address(network["IPAM"]["Config"][0]["Gateway"])
        token = token_hex(32)
        for item in items[1:]:
            flags = (["server", "--disable=traefik,servicelb,coredns,metrics-server,local-storage"]
                     if item["role"] == "server" else ["agent", "--server=https://" + address + ":6443"])
            name = item["name"]
            cid = docker("run", "--pull=never", "-d", "--privileged", "--network",
                         items[0]["id"], "--hostname", name, "--name", name, "--label",
                         label, "--env", "K3S_TOKEN", "--entrypoint", "/bin/sh", K3S,
                         "-ec", f'ip route add default via {gateway} || true; exec k3s "$@"',
                         "node", *flags, "--flannel-iface=eth0", "--snapshotter=overlayfs",
                         "--pause-image=docker.io/" + PAUSE,
                         "--disable-default-registry-endpoint", token=token)
            item["id"] = valid(cid.decode().strip(), ID)
            self.save()
            info = resource(item, scope)
            if item["role"] == "server":
                self.state["server"] = item["id"]
                address = str(ipaddress.IPv4Address(
                    info["NetworkSettings"]["Networks"][bridge]["IPAddress"]))
                self.save()
            wait(lambda: kube(self.server, "get", "node", name, "-ojson"), "registration")
            docker("exec", "-i", item["id"], "ctr", "-n", "k8s.io", "images",
                   "import", "--snapshotter", "overlayfs", "-", data=docker("save", PAUSE))

        expected = {i["name"]: i["role"] for i in items[1:]}

        def registered():
            seen = observe(self.server)
            if {n["name"]: n["role"] for n in seen["nodes"]} == expected:
                self.state.update(seen)
                return True

        wait(registered, "topology")
        self.save("healthy")

    def verify(self, recovery=False):
        state = self.state
        check(state.get("status") == "healthy" or recovery and state.get("status")
              in ("busy", "dirty"), "environment-unavailable")
        if not recovery:
            self.check_aliases()
        verify_resources(state)
        if not state["external"]:
            check(self.server == state["resources"][1]["id"])
        seen = observe(self.server)
        check(all(state[k] == seen[k] for k in seen))
        if "marker" in state:
            from .fixtures import verify_marker
            verify_marker(self)
        return dict(seen, server=self.server, marker=state.get("marker"),
                    external=state["external"], placement=state["placement"])

    def destroy(self):
        check(self.state and not self.state["external"], "not-owned")
        self.save("cleanup-pending")
        for item in reversed(self.state["resources"]):
            kind = item["kind"]
            listing = docker(kind, "ls", *(["-a"] if kind == "container" else []),
                             "--no-trunc", "--format", "{{.ID}} {{.Names}}" if
                             kind == "container" else "{{.ID}} {{.Name}}")
            rows = [line.split() for line in listing.decode().splitlines()]
            if not any(item["name"] in row or item.get("id") in row for row in rows):
                continue
            info = resource(item, self.state["scope"])
            if self.retained:
                check(info["Image"] == self.state["node_image"], "guest-image")
                self.state["server"] = item["id"]
            self.save()
            if kind == "container":
                docker("container", "rm", "-fv", item["id"])
            else:
                docker("network", "rm", item["id"])
        if "node_image" in self.state and self.owned_image():
            docker("image", "rm", "--no-prune", self.state["node_image"])
        self.forget()

    def forget(self):
        self.path.unlink()
        self.state = {}

    def owned_image(self):
        image = valid(self.state["node_image"], "sha256:" + ID)
        images = docker("image", "ls", "-a", "--no-trunc", "--quiet").decode().splitlines()
        if image not in images:
            return False
        info, = json.loads(docker("image", "inspect", image))
        check((not self.retained or info["Id"] == image)
              and info["Config"]["Labels"].get(LABEL) == self.state["scope"]
              and not info["RepoTags"] and not info["RepoDigests"], "image-ownership")
        return True
