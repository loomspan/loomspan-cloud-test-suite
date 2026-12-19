"""Append a guest-only OCI layer without unpacking or modifying the checkout."""
import copy
import io
import json
import ssl
import tarfile

from .docker import ID, check, valid
from .regressions import WRAPPER, compile_fixture
from .release import digest

MEDIA = "application/vnd.oci.image."


def put(archive, name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.mode, info.size = mode, len(data)
    archive.addfile(info, io.BytesIO(data))


def additions(role, inputs):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as layer:
        if role == "engine":
            check(inputs, "missing-executor")
            put(layer, "suite/java", WRAPPER.encode(), 0o755)
            put(layer, "suite/fixture.jar", inputs)
        else:
            check(len(inputs) == 2, "trust-input")
            for name, pem in zip(("issuer", "control"), inputs):
                check(pem.count(b"-----BEGIN") == 1 and b"PRIVATE KEY" not in pem, "trust-input")
                ssl.PEM_cert_to_DER_cert(pem.decode())
                put(layer, "etc/ssl/certs/suite-"+name+".pem", pem)
    return buf.getvalue()


def read(source, desc):
    key = valid(desc["digest"], "sha256:"+ID)
    data = source.extractfile("blobs/sha256/"+key[7:]).read()
    check(len(data) == desc["size"] and key == "sha256:"+digest(data), "base-blob")
    return data


def base_image(source, reference, platform):
    layout = json.load(source.extractfile("index.json"))
    index, = layout["manifests"]
    check(index["digest"] == reference.split("@")[1], "base-index")
    base = json.loads(read(source, index))
    desc, = [m for m in base["manifests"] if m["platform"]["architecture"] == "amd64"
             and m["platform"]["os"] == "linux"]
    manifest = json.loads(read(source, desc))
    check(desc["digest"] == platform["manifestDigest"] and
          manifest["config"]["digest"] == platform["configDigest"], "base-platform")
    config = json.loads(read(source, manifest["config"]))
    return layout, base, desc, manifest, config


def derive(archive, destination, reference, platform, layer, overrides):
    with tarfile.open(archive) as source, tarfile.open(destination, "w") as out:

        def write(kind, obj):
            data = obj if isinstance(obj, bytes) else json.dumps(obj, sort_keys=True).encode()
            key = digest(data)
            put(out, "blobs/sha256/"+key, data)
            return dict(mediaType=MEDIA+kind, digest="sha256:"+key, size=len(data))

        layout, base, desc, manifest, config = base_image(source, reference, platform)
        for item in manifest["layers"]:
            put(out, "blobs/sha256/"+item["digest"][7:], read(source, item))
        extra = write("layer.v1.tar", layer)
        manifest["layers"].append(extra)
        config["rootfs"]["diff_ids"].append(extra["digest"])
        env = config["config"].get("Env", [])
        config["config"]["Env"] = ([v for v in env if v.partition("=")[0] not in overrides] +
                                   [k+"="+v for k, v in overrides.items()])
        manifest["config"] = write("config.v1+json", config)
        effective = write("manifest.v1+json", manifest)
        base["manifests"] = [dict(effective, platform=desc["platform"])]
        updated = write("index.v1+json", base)
        layout["manifests"] = [updated]
        put(out, "index.json", json.dumps(layout).encode())
        put(out, "oci-layout", b'{"imageLayoutVersion":"1.0.0"}')
    return (reference.split("@")[0]+"@"+updated["digest"],
            dict(manifestDigest=effective["digest"], configDigest=manifest["config"]["digest"],
                 layer=extra["digest"], overrides=overrides))


def inputs_for(lab):
    work = lab.work/"executor"
    work.mkdir(mode=0o700)
    jar = compile_fixture(work, lab.release.evidence["framework"])
    roots = [lab.execute("cat", "/run/"+name+".pem") for name in ("issuer", "control")]
    return jar, roots


def guest_release(base, directory, jar, roots):
    release = copy.copy(base)
    release.images, release.archives = {}, {}
    oci = {}
    for role, inputs, overrides in [
            ("backend", roots, {}),
            ("engine", jar, dict(PATH="/suite:/usr/local/bin:/usr/bin:/bin",
                                 LOOMSPAN_OBSERVABILITY_COMPLETIONGRACETTL="5s"))]:
        platform = base.evidence["oci"][role]["platforms"]["amd64"]
        archive = release.archives[role] = directory/(role+".tar")
        release.images[role], result = derive(base.archives[role], archive,
            base.images[role], platform, additions(role, inputs), overrides)
        oci[role] = dict(platforms=dict(amd64=result))
    release.evidence = dict(images=release.images, oci=oci, executor=digest(jar),
                            wrapper=digest(WRAPPER.encode()), roots=list(map(digest, roots)),
                            source="guest-only", base=base.images)
    return release


def workloads(lab):
    lab.release = release = guest_release(lab.release, lab.work, *inputs_for(lab))
    lab.workloads()
    profile = json.loads(lab.profile.read_text())
    profile["ProbeImage"] = release.images["backend"]
    lab.profile.write_text(json.dumps(profile))
    return release.evidence
