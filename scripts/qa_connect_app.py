#!/usr/bin/env python3
"""Run connect_cloudflare_app.mjs against a stand-in SourceMedium. Uses no network."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "sm-dashboard-builder" / "scripts" / "connect_cloudflare_app.mjs"
ACCOUNT, WORKER, CODE = "a" * 32, "b" * 32, "c" * 43
ANSWER = {
    "federatedCredential": {"binding": "SM_WAREHOUSE", "provider": "gcp", "service_account": "app@example.iam.gserviceaccount.com"},
    "vars": {"BIGQUERY_JOB_PROJECT_ID": "example"},
}


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def visit(url: str) -> int:
    try:
        return urllib.request.urlopen(url, timeout=10).status
    except urllib.error.HTTPError as error:
        return error.code


def connect(status: int, answer: dict) -> tuple[int, str, str]:
    """Start the script, choose Allow for it, and return its exit code, output and messages."""
    sent: dict = {}

    class SourceMedium(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            sent.update(json.loads(self.rfile.read(int(self.headers["content-length"]))), path=self.path)
            body = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), SourceMedium)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # An empty PATH leaves no browser for the script to open.
    process = subprocess.Popen(
        [shutil.which("node"), str(SCRIPT), "--name", "my-app", "--account", ACCOUNT, "--worker-id", WORKER],
        env={"PATH": "", "SOURCEMEDIUM_URL": f"http://127.0.0.1:{server.server_port}"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        link = next(line.strip() for line in process.stderr if "/apps/connect?" in line)
        asked = {key: value[0] for key, value in parse_qs(urlsplit(link).query).items()}
        expect(asked["account"] == ACCOUNT and asked["worker"] == WORKER and asked["name"] == "my-app", "The link names another Worker")
        expect(asked["code_challenge_method"] == "S256", "The link must use S256")
        expect(re.fullmatch(r"[A-Za-z0-9_-]{43}", asked["code_challenge"]) is not None, "Bad code challenge")
        callback = f"http://127.0.0.1:{asked['port']}/callback?code={CODE}&state="
        expect(visit(callback + "another-try") == 400, "A reply to another try must be refused")
        expect(process.poll() is None, "A reply to another try must not end this one")
        expect(visit(callback + asked["state"]) == 200, "The right reply must be accepted")
        output, errors = process.communicate(timeout=30)
    finally:
        process.kill()
        server.shutdown()
    proof = base64.urlsafe_b64encode(hashlib.sha256(sent["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    expect(sent["path"] == "/api/app-dev/v1/connect" and sent["code"] == CODE, "The code went to the wrong place")
    expect(proof == asked["code_challenge"], "The verifier does not match the challenge")
    expect(sent["code_verifier"] not in output + errors, "The verifier was printed")
    return process.returncode, output, errors


def main() -> int:
    if not shutil.which("node"):
        raise SystemExit("Install Node to check connect_cloudflare_app.mjs.")
    code, output, errors = connect(200, ANSWER)
    expect(code == 0, errors)
    expect(json.loads(output) == {"vars": ANSWER["vars"], "federated_credentials": [ANSWER["federatedCredential"]]}, output)
    code, output, errors = connect(403, {"error": {"code": "ACCESS_DENIED", "message": "You no longer have access."}})
    expect(code == 1 and output == "", "A refusal must fail and print no settings")
    expect("You no longer have access." in errors, "A refusal must say why")
    print("connect script ok: approval, PKCE proof, settings, refusal")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
