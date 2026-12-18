"""Use the public authenticated API. Never follow redirects with credentials."""
import json
import ssl
import time
from http.client import HTTPSConnection

from .docker import check, valid
from .release import digest, private

ROOT = "/api/cloud/v1/applications"


class Application:
    def __init__(self, target):
        self.target = target
        self.cfg = target.config["smoke"]
        self.namespace = valid(self.cfg["namespace"], r"u[0-9]+-[a-z0-9-]+")
        self.path = ROOT + "/" + self.namespace
        self.version = self.cfg.get("publication")

    def request(self, path, body=None, expected=200, method=None):
        if body is not None:
            self.target.pin(write=True)
        context = ssl.create_default_context(cafile=self.cfg.get("ca"))
        conn = HTTPSConnection(self.target.host, timeout=220, context=context)
        token = private(self.cfg["token"]).read_text().strip()
        check(token and "\n" not in token, "authentication")
        headers = {"Authorization": "Bearer " + token}
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/zip"
        elif body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        try:
            conn.request(method or ("GET" if body is None else "POST"), path, body, headers)
            reply = conn.getresponse()
            check(reply.status == expected, "application-http")
            if expected != 204:
                return json.loads(reply.read())
        finally:
            conn.close()

    def publish(self):
        pack = private(self.cfg["pack"]).read_bytes()
        check(digest(pack) == self.cfg["sha256"], "pack-digest")
        result = self.request(ROOT, {"slug": self.namespace.split("-", 1)[1]}, 201)
        check(result["namespace"] == self.namespace and result["existing"] is False,
              "application-exists")
        if self.target.case in ("recover", "fault-recover"):
            # Cloud defaults to ONERROR. Retain the successful invocation for the backup.
            self.request(self.path + "/settings/trace-policy",
                         {"tracePersistencePolicy": "ALWAYS"}, 204, method="PUT")
        staged = self.request(self.path + "/staging", pack)
        validation = staged["validation"]
        check(validation["status"] == "completed" and validation["engineReport"]["valid"] is True
              and validation["missingVariables"] == [],
              "validation")
        revision = staged["stagedRevisionId"]
        check(revision, "revision")
        receipt = self.request(self.path + "/publish", {"selectedRevisionId": revision})
        request = valid(receipt["requestId"], r"[A-Za-z0-9_-]+")
        check(receipt["status"] == "succeeded" and receipt["confirmedAt"]
              and self.request(self.path + "/requests/" + request) == receipt, "publish")
        self.version = receipt["targetVersion"]
        self.verify()
        return dict(pack=digest(pack), revision=digest(str(revision).encode()),
                    publication=digest(str(self.version).encode()))

    def verify(self, invoke=True):
        for _ in range(30):
            status = self.request(self.path + "/status")
            check(status["applicationId"] == self.namespace, "application")
            if status["servingStatus"] == "serving":
                break
            time.sleep(2)
        else:
            check(False, "not-serving")
        current, = [r for r in self.request(self.path + "/packs")["published"] if r["current"]]
        check(self.version and current["publicationVersion"] == self.version, "publication")
        if invoke:
            response = self.request(self.path + "/invoke", self.cfg["invoke"])
            check(response["sessionId"] and json.dumps(response["result"], sort_keys=True)
                  == json.dumps(self.cfg["expected"], sort_keys=True), "invocation")
            return digest(response["sessionId"].encode())
