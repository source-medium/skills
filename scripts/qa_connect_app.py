#!/usr/bin/env python3
"""Run connect_cloudflare_app.mjs against a stand-in SourceMedium. Uses no network."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "sm-dashboard-builder" / "scripts" / "connect_cloudflare_app.mjs"
ACCOUNT, OTHER_ACCOUNT, WORKER, CODE = "a" * 32, "d" * 32, "b" * 32, "c" * 43
ANSWER = {
    "federatedCredential": {"binding": "SM_WAREHOUSE", "provider": "gcp", "service_account": "app@example.iam.gserviceaccount.com"},
    "vars": {"BIGQUERY_JOB_PROJECT_ID": "example"},
}


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def find_node() -> str:
    """Node itself. A version manager puts a shell script on PATH, which cannot run with the empty PATH used here."""
    command = shutil.which("node")
    if not command:
        raise SystemExit("Install Node to check connect_cloudflare_app.mjs.")
    return subprocess.run([command, "-p", "process.execPath"], capture_output=True, text=True, check=True).stdout.strip()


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
    # An empty PATH leaves no browser for the script to open. The ids given skip Cloudflare.
    process = subprocess.Popen(
        [find_node(), str(SCRIPT), "--name", "my-app", "--account", ACCOUNT, "--worker-id", WORKER],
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
        expect(visit(f"http://127.0.0.1:{asked['port']}//") == 404, "A malformed address must not stop the script")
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


def look_up(
    tools: dict[str, dict[str, object]],
    api: dict[str, tuple[int, object]] | None = None,
    *arguments: str,
    env: dict[str, str] | None = None,
) -> str:
    """Run the script without a Worker id, and return its messages up to the link or its failure.

    `tools` are stand-ins for wrangler and cf: the JSON each prints for its arguments. Anything
    else makes it fail, as a signed-out or older one does. `api` is Cloudflare's own answers.
    """

    class Cloudflare(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, result = (api or {}).get(self.path, (404, None))
            if self.headers["authorization"] != "Bearer good":
                status, result = 401, None
            body = json.dumps({"result": result}).encode()
            self.send_response(status)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Cloudflare)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    node = find_node()
    with tempfile.TemporaryDirectory() as folder:
        for name, answers in tools.items():
            program = Path(folder) / name
            program.write_text(
                f"#!{node}\nconst answer = {json.dumps(answers)}[process.argv.slice(2).join(' ')];\n"
                "if (answer === undefined) process.exit(1);\n"
                "console.log('A notice first\\n' + JSON.stringify(answer));\n"
            )
            program.chmod(0o755)
        process = subprocess.Popen(
            [node, str(SCRIPT), "--name", "my-app", *arguments],
            cwd=folder,
            env={
                "PATH": folder,
                "SOURCEMEDIUM_URL": "http://127.0.0.1:9",
                "CLOUDFLARE_API_BASE_URL": f"http://127.0.0.1:{server.server_port}/v4",
                **(env or {}),
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            said = ""
            for line in process.stderr:
                said += line
                if "/apps/connect?" in line:
                    return said
            expect(process.wait(timeout=30) == 1, "A failed look-up must fail the script")
            return said
        finally:
            process.kill()
            process.communicate()
            server.shutdown()


def check_look_ups() -> None:
    """The Worker is found with any sign-in, and every way it is not found says what to do."""
    one = [{"id": ACCOUNT, "name": "Example"}]
    several = [*one, {"id": OTHER_ACCOUNT, "name": "Another"}]
    path = f"/v4/accounts/{ACCOUNT}/workers/workers/my-app"
    api = {"/v4/accounts": (200, one), path: (200, {"id": WORKER})}
    wrangler = {"wrangler": {"auth token --json": {"type": "oauth", "token": "good"}}}
    cf = {"cf": {"auth whoami": {"authenticated": True, "accounts": one}, "workers get my-app": {"id": WORKER}}}
    found = f"account={ACCOUNT}&worker={WORKER}"

    for label, said in {
        "Wrangler's sign-in": look_up(wrangler, api),
        "cf's sign-in": look_up(cf),
        "cf after a signed-out Wrangler": look_up({"wrangler": {}, **cf}),
        "a token": look_up({}, api, env={"CLOUDFLARE_API_TOKEN": "good"}),
        "an empty account variable": look_up(wrangler, api, env={"CLOUDFLARE_ACCOUNT_ID": ""}),
        "a chosen account": look_up(wrangler, {path: api[path]}, "--account", ACCOUNT),
    }.items():
        expect(found in said, f"The Worker was not found with {label}: {said}")
        expect("good" not in said, f"The token was printed with {label}")

    for message, said in (
        ("Add --account with the one", look_up(wrangler, {"/v4/accounts": (200, several)})),
        (OTHER_ACCOUNT, look_up({"cf": {"auth whoami": {"authenticated": True, "accounts": several}}})),
        ("did not find a Worker named", look_up(wrangler, {"/v4/accounts": (200, one)})),
        ("did not find a Worker named", look_up({"cf": {"auth whoami": cf["cf"]["auth whoami"]}})),
        ("read its accounts (HTTP 401)", look_up({}, api, env={"CLOUDFLARE_API_TOKEN": "bad"})),
        ("read the Worker (HTTP 403)", look_up(wrangler, {**api, path: (403, None)})),
        ("Run `npx wrangler login`", look_up({"wrangler": {}})),
        ("Run `npx cf auth login`", look_up({"cf": {"auth whoami": {"authenticated": False}}})),
        ("Could not find Wrangler or cf", look_up({})),
        ("must be an https:// address", look_up(wrangler, env={"CLOUDFLARE_API_BASE_URL": "http://example.com"})),
    ):
        expect(message in said, f"Expected {message!r}, got: {said}")


def main() -> int:
    code, output, errors = connect(200, ANSWER)
    expect(code == 0, errors)
    expect(json.loads(output) == {"vars": ANSWER["vars"], "federated_credentials": [ANSWER["federatedCredential"]]}, output)
    code, output, errors = connect(403, {"error": {"code": "ACCESS_DENIED", "message": "You no longer have access."}})
    expect(code == 1 and output == "", "A refusal must fail and print no settings")
    expect("You no longer have access." in errors, "A refusal must say why")
    check_look_ups()
    print("connect script ok: approval, PKCE proof, settings, refusal, finding the Worker")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
