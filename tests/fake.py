"""Stateful local daemon model. No calls escape to Docker."""
import json
from secrets import token_hex
from types import SimpleNamespace
from uuid import uuid4

from suite.docker import LABEL


def ready():
    return {"conditions": [{"type": "Ready", "status": "True"}],
            "nodeInfo": {"kubeletVersion": "v1.37.3+k3s1"}}


class Docker:
    def __init__(self):
        self.resources = {}
        self.calls = []
        self.nodes = []
        self.cluster = str(uuid4())
        self.objects = {}
        self.fail = self.interrupt = self.alter = None

    def __call__(self, cmd, input, env, **kwargs):
        assert cmd[:2] == ["docker", "--host=unix:///var/run/docker.sock"]
        assert "DOCKER_CONTEXT" not in env
        args = cmd[2:]
        self.calls.append(args)
        if self.fail and self.fail in args:
            return SimpleNamespace(returncode=1, stderr=b"canary", stdout=b"canary")
        value = self.dispatch(args, input)
        if self.interrupt and self.interrupt in args:
            raise KeyboardInterrupt()
        if not isinstance(value, str):
            value = json.dumps(value)
        return SimpleNamespace(returncode=0, stdout=value.encode(), stderr=b"canary")

    def dispatch(self, args, data):
        first, action = args[:2] if len(args) > 1 else (args[0], None)
        if first == "run" or action == "create":
            scope = args[args.index("--label")+1].split("=")[1]
            name = args[-1] if first == "network" else args[args.index("--name")+1]
            rid = token_hex(32)
            labels = {LABEL: scope}
            if first == "network":
                self.nodes = []
                self.objects = {}
                self.cluster = str(uuid4())
                self.resources[rid] = dict(Id=rid, Name=name, Labels=labels,
                                           IPAM={"Config": [{"Gateway": "10.0.0.1"}]})
            else:
                role = {"node-role.kubernetes.io/control-plane": "true"} if "server" in args else {}
                self.nodes.append(dict(metadata=dict(name=name, uid=str(uuid4()), labels=role),
                                       status=ready()))
                net = {"ls-"+scope: {"IPAddress": "10.0.0.2"}}
                self.resources[rid] = dict(Id=rid, Name=name, Config=dict(Labels=labels),
                                           State={"Status": "running"},
                                           NetworkSettings=dict(Networks=net))
            return rid
        if first in ("network", "container"):
            if action == "ls":
                return "\n".join(k+" "+v["Name"] for k, v in self.resources.items()
                                 if ("Config" in v) == (first == "container"))
            if action == "inspect":
                return [v for k, v in self.resources.items() if args[-1] in (v["Name"], k)]
            if action == "rm":
                del self.resources[args[-1]]
                return ""
        if first == "exec" and "kubectl" in args:
            assert args[2] in self.resources
            return self.kube(args[args.index("default")+1:], data)
        assert first in ("version", "image", "save", "exec")
        return ""

    def kube(self, args, data):
        if args[1] == "namespace":
            return dict(metadata=dict(uid=self.cluster))
        if args[1] == "nodes":
            return dict(items=self.nodes)
        if args[1] == "node":
            return self.nodes[-1]
        if args[1] == "ServiceAccount":
            return True
        if args[0] == "create":
            obj = json.loads(data)
            name = obj["metadata"]["name"]
            assert name not in self.objects
            obj["metadata"]["uid"] = str(uuid4())
            obj["status"] = ready()
            self.objects[name] = obj
            return obj
        if args[0] == "get":
            obj = self.objects.get(args[2])
            if obj and self.alter:
                self.alter(obj)
            return obj or ""
        assert args[:2] == ["delete", "--raw"]
        name = args[2].split("/")[-1]
        assert self.objects[name]["metadata"]["uid"] == json.loads(data)["preconditions"]["uid"]
        del self.objects[name]
        return {}
