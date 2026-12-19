"""A single KVM guest. All guest disks live in its disposable container."""
import io
import json
import os
import shutil
import tarfile
from pathlib import Path

from .docker import ID, LABEL, PAUSE, UID, check, docker, ready, valid, wait
from .environment import Environment, resource, verify_resources
from .release import require

EXEC = ["/usr/bin/python3", "/usr/local/bin/guest"]
GIB = 1024 ** 3


def capacity():
    info = json.loads(docker("info", "--format", "{{json .}}"))
    require(info["Architecture"] == "x86_64" and info["NCPU"] >= 6, "x86-kvm-cpu")
    mem = dict(line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())
    require(min(info["MemTotal"], int(mem["MemAvailable"].split()[0])*1024) >= 9*GIB, "guest-memory")
    mounts = ["/", "/mnt/c"] if "microsoft" in os.uname().release.lower() else ["/"]
    require(all(shutil.disk_usage(path).free >= 36*GIB for path in mounts), "guest-disk")
    require(Path("/dev/kvm").is_char_device(), "kvm-device")


def build_guest(label):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz", format=tarfile.GNU_FORMAT) as context:
        for file in ("Dockerfile.guest", "boot.sh", "guest.py"):
            context.add(Path(__file__).with_name(file), arcname=file)
    result = docker("build", "--quiet", "--label", label, "-f", "Dockerfile.guest", "-",
                    data=raw.getvalue(), timeout=1200)
    return valid(result.decode().strip(), "sha256:" + ID)


class VirtualMachine(Environment):
    def boot_id(self):
        return valid(self.command("cat", "/proc/sys/kernel/random/boot_id", timeout=10).decode().strip(), UID)

    def command(self, *args, data=b"", timeout=60):
        verify_resources(self.state)
        return docker("exec", "-i", self.server, *EXEC, *args, data=data, timeout=timeout)

    def observe_guest(self):
        namespace = json.loads(self.command("kubectl", "get", "namespace", "kube-system", "-ojson"))
        nodes = json.loads(self.command("kubectl", "get", "nodes", "-ojson"))["items"]
        check(len(nodes) == 1 and ready(nodes[0]), "node-unready")
        node = nodes[0]
        name = node["metadata"]["name"]
        version = node["status"]["nodeInfo"]["kubeletVersion"]
        check(name == "loomspan-lab" and version == "v1.37.3+k3s1", "guest-topology")
        return dict(cluster=valid(namespace["metadata"]["uid"], UID),
                    nodes=[dict(name=name, role="server", uid=valid(node["metadata"]["uid"], UID),
                                version=version)])

    def verify(self):
        item, = self.state["resources"]
        check(item["id"] == self.server, "guest-identity")
        info = resource(item, self.state["scope"])
        host = info["HostConfig"]
        check(host["NetworkMode"] == "none" and not host["Privileged"] and not info["Mounts"]
              and not host["PortBindings"] and not host["PublishAllPorts"] and not host["CapAdd"]
              and host["Memory"] == host["MemorySwap"] == 7*GIB and host["NanoCpus"] == 4*10**9
              and host["PidsLimit"] == 256
              and [d["PathOnHost"] for d in host["Devices"]] == ["/dev/kvm"]
              and info["Image"] == self.state["node_image"], "guest-isolation")
        seen = self.observe_guest()
        check(all(self.state[key] == value for key, value in seen.items()), "guest-identity")
        return seen

    def provision(self):
        capacity()
        self.begin()
        scope = self.state["scope"]
        label = LABEL + "=" + scope
        image = self.state["node_image"] = build_guest(label)
        item = dict(kind="container", role="server", name="ls-guest-"+scope)
        self.state["resources"].append(item)
        self.save()
        capacity()
        cid = docker("run", "--pull=never", "-d", "--device=/dev/kvm", "--network=none",
                     "--cpus=4", "--memory=7g", "--memory-swap=7g", "--pids-limit=256",
                     "--log-opt=max-size=4m", "--log-opt=max-file=2",
                     "--name", item["name"], "--label", label, image)
        item["id"] = self.state["server"] = valid(cid.decode().strip(), ID)
        self.save()
        wait(lambda: self.command("kubectl", "get", "node", "loomspan-lab", "-o", "name"),
             "guest-registration")
        self.command("ctr", "-n", "k8s.io", "images", "import", "--local",
                     "--snapshotter", "overlayfs", "-", data=docker("save", PAUSE))
        wait(self.observe_guest, "guest-ready")
        self.state.update(self.observe_guest())
        self.save("partial" if self.retained else "healthy")
        self.verify()
