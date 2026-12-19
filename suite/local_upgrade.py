"""Rehearse reviewed Cloud image transitions at fixed K3s and guard versions."""
import copy
import json
import tarfile
from pathlib import Path

from .candidate import ARCHES, candidate_dir, file_digest
from .docker import Error, ID, check, valid, wait
from .local import baseline
from .local_images import base_image, guest_release, inputs_for
from .local_maintenance import MaintenanceFixture, ROLES
from .release import digest, private

# Ordered pairs reviewed for both Reconcile directions. Guard SHA-256 pins
# follow ARCHES for each build. Go embeds the revision in both binaries.
REVIEWED = {
    ("ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691", "fc17d8a99f224536555b6143b949c55a05cbfbd7"): (
        ("2564a010abe0eaefed56390c32f4160aedec0c6d2b7c33fd25e87c918317b367",
         "8b5aba3cffac9cb7a37abebf03f6ff1b1d433554a2138086cb8ade9f619b93ab"),
        ("411c28cb641346ad61f0d60e33fb188d6d92c89a7254563958a3a8e80e40d55d",
         "d4f0a2bfd4a21b5f76b2dbbba8a0246b3cc467f9467ce1197f7be985d7a1e7a6")),
}


def validate(cfg):
    check(isinstance(cfg, dict) and set(cfg) == {"source", "candidate", "upgrade"}
          and cfg["source"] == "checkout" and cfg["candidate"] != cfg["upgrade"], "invalid-selection")
    for field in ("candidate", "upgrade"):
        check(isinstance(cfg[field], str), "invalid-selection")
        valid(cfg[field], "[0-9a-f]{32}")


def selection_from(path):
    try:
        cfg = json.loads(private(path).read_bytes())
        validate(cfg)
        return cfg
    except (OSError, ValueError):
        raise Error("upgrade-config") from None


def qualify(release, run):
    ev = release.evidence
    source = ev["checkout"]
    check(ev["candidate"] == run and ev["source"] == "checkout" and ev["host"] == "amd64"
          and source["modified"] is False and source["version"] == ev["version"]
          and set(ev["bundles"]) == set(ARCHES) and set(release.archives) == set(ROLES), "build-identity")
    valid(source["inputs"], ID)
    receipt = (candidate_dir(run)/"images/workload-images.json").read_bytes()
    check(digest(receipt) == ev["receipt"], "receipt-changed")
    data = json.loads(receipt)
    ev["installer"] = file_digest(release.installer)
    for role, image in release.images.items():
        entry = data[role]
        repo = image.split("/")[-1].split("@")[0]
        check(entry["reference"].endswith("/"+image.split("/")[-1])
              and entry["archive"] == Path(release.archives[role]).name == repo+".oci.tar", "role-mismatch")
        platforms = ev["oci"][role]["platforms"]
        check(set(platforms) == set(ARCHES), "build-platform")
        platform = platforms["amd64"]
        with tarfile.open(release.archives[role]) as archive:
            _, _, _, manifest, config = base_image(archive, image, platform)
        layers = config["rootfs"]["diff_ids"]
        check(config["architecture"] == "amd64" and config["os"] == "linux"
              and len(layers) == len(manifest["layers"]) > 0, "build-layers")
        platform.update(layers=[valid(item, "sha256:"+ID) for item in layers],
                        payload=valid(entry["platforms"]["linux/amd64"]["payloadSha256"], ID))


def compatible(a, b):
    guards = tuple(tuple(build["bundles"][arch]["guard"] for arch in ARCHES) for build in (a, b))
    check(REVIEWED.get((a["checkout"]["commit"], b["checkout"]["commit"])) == guards
          and a["checkout"]["inputs"] != b["checkout"]["inputs"]
          and a["framework"] == b["framework"]
          and a["bundles"]["amd64"]["archive"] != b["bundles"]["amd64"]["archive"], "incompatible-builds")
    for role in ROLES:
        old, new = (ev["oci"][role]["platforms"]["amd64"] for ev in (a, b))
        if a["images"][role] != b["images"][role] and all(
                old[key] != new[key] for key in ("manifestDigest", "configDigest", "layers", "payload")):
            return
    raise Error("identical-workloads")


def load_pair(cfg, work):
    validate(cfg)
    pair = {}
    for key, run in (("A", cfg["candidate"]), ("B", cfg["upgrade"])):
        directory = work/key
        directory.mkdir(mode=0o700)
        pair[key] = baseline(dict(source="checkout", candidate=run), directory)
        qualify(pair[key], run)
    compatible(pair["A"].evidence, pair["B"].evidence)
    return pair


def compare_transition(old, new):
    check(old["boot"] == new["boot"], "boot-drift")
    check((old["instance"] != new["instance"]) ==
          (old["images"]["engine"] != new["images"]["engine"]), "instance-drift")
    for role in ROLES:
        before, after = old[role], new[role]
        if old["images"][role] == new["images"][role]:
            check(before == after, "unexpected-restart")
        else:
            check(all(before[k] != after[k] for k in ("pod", "container", "imageID", "controller"))
                  and before["deployment"] == after["deployment"] and before["node"] == after["node"],
                  "stale-process")


class UpgradeFixture(MaintenanceFixture):
    def handler(self, name):
        super().handler(name)
        # Reconcile changes Cloud images. The node keeps its original CNI helper.
        path = "/var/lib/rancher/k3s/data/cni/loomspan-guard"
        pin = self.builds["A"].bundles["amd64"]["guard"]
        check(self.lab.execute("sha256sum", path).split() == [pin.encode(), path.encode()], "guard-changed")

    def workloads(self):
        lab = self.lab
        inputs = inputs_for(lab)
        self.targets, self.profiles, self.pins = {}, {}, {}
        profile = json.loads(lab.profile.read_bytes())
        for key, build in self.builds.items():
            target = guest_release(build, build.root, *inputs)
            self.targets[key] = lab.release = target
            self.pins[key] = copy.deepcopy(target.evidence)
            self.profiles[key] = json.dumps(dict(profile, ProbeImage=target.images["backend"])).encode()
            lab.workloads()
        check(self.targets["A"].images != self.targets["B"].images, "identical-workloads")
        self.bootstrap_image = self.targets["A"].images["backend"]
        self.activate("A")
        return self.pins

    def verify_target(self, key):
        target = self.targets[key]
        build = self.builds[key]
        check(target.images == self.pins[key]["images"] and target.evidence == self.pins[key]
              and target.installer == build.installer and file_digest(target.installer) == build.evidence["installer"],
              "mixed-target")

    def activate(self, key):
        self.verify_target(key)
        self.active = key
        self.lab.release = self.release = self.targets[key]
        self.lab.profile.write_bytes(self.profiles[key])
        self.profile = json.loads(self.profiles[key])

    def verify_active(self):
        self.verify_target(self.active)
        check(self.lab.release is self.release is self.targets[self.active]
              and self.lab.profile.read_bytes() == self.profiles[self.active]
              and self.profile == json.loads(self.profiles[self.active]), "mixed-target")

    def initialize(self):
        self.verify_active()
        return super().initialize()

    def transition(self, action, app):
        app.operation = "preconditions"
        self.verify_active()
        if action != "baseline":
            self.disposable(action)
            self.health()
            self.settings_file(action)
            self.verify_target({"upgrade": "B", "rollback": "A"}[action])
        self.action = action
        super().transition(action, app)

    def reconcile(self):
        self.disposable(self.action)
        self.activate({"upgrade": "B", "rollback": "A"}[self.action])
        self.verify_active()
        super().reconcile()
        self.original = (*self.original[:-1], self.profiles[self.active])

    def snapshot(self, action):
        self.verify_active()
        current = self.inspect()
        # Target.health verifies the Deployment, Pod and CRI against this release.
        # compare_transition checks the changed and unchanged process identities.
        expected = dict(self.identity, release=self.pins[self.active], workloads=current["workloads"],
                        profile=digest(json.dumps(self.profile, sort_keys=True).encode()))
        check(current == expected, "installation-drift")
        previous = self.previous
        if action == "baseline":
            previous = dict(previous, images=self.release.images, **self.identity["workloads"])
        self.identity = current
        wait(self.observe, "connection-timeout")
        self.instance = self.observe()
        check(self.jwks() == self.fingerprint, "issuer-changed")
        runtime = dict(build=self.active, images=self.release.images, instance=self.instance,
                       boot=self.lab.env.boot_id(), installation=current["installation"],
                       policies=current["policies"], guard=current["revision"], **current["workloads"])
        compare_transition(previous, runtime)
        check(self.private_state() == self.original, "credentials-or-storage")
        self.settings_file(action)
        return runtime
