import io
import json
import os
import subprocess
import sys
import threading
import unittest
from contextlib import redirect_stdout, redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from ramu.agent import command_for
from ramu.cli import main
from ramu.enhance import Enhancer, Request, RamuError, build_messages
from ramu.local import Config, LocalModel
from ramu.mcp import serve

class FakeModel:
    def complete(self, system, user):
        self.system, self.user = system, user
        return "Improved prompt"

class CoreTests(unittest.TestCase):
    def test_preserves_input_as_data(self):
        model = FakeModel()
        self.assertEqual(Enhancer(model).enhance(Request("perbaiki bug", context="Go")), "Improved prompt")
        self.assertEqual(json.loads(model.user), {"prompt": "perbaiki bug", "context": "Go"})

    def test_invalid_input(self):
        for request in (Request(" "), Request("x", "unknown"), Request("x" * 100001)):
            with self.assertRaises(RamuError):
                build_messages(request)

    def test_agent_argument_is_not_split(self):
        prompt = "x; echo unsafe\n$HOME"
        self.assertEqual(command_for("codex", [], prompt), ["codex", "--", prompt])
        self.assertEqual(command_for(None, ["my-agent", "--input", "{prompt}"], prompt), ["my-agent", "--input", prompt])
        with self.assertRaises(RamuError):
            command_for(None, ["{prompt}"], prompt)

    def test_local_only(self):
        for url in ("https://example.com", "http://localhost:11434", "http://127.0.0.1@evil.com", "http://127.0.0.1/?x=y"):
            with self.assertRaises(RamuError):
                Config(url=url).endpoint()

    def test_mcp(self):
        requests = [
            {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26"}},
            {"jsonrpc":"2.0","method":"notifications/initialized"},
            {"jsonrpc":"2.0","id":2,"method":"tools/list"},
            {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"enhance_prompt","arguments":{"prompt":"fix"}}},
            {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"enhance_prompt","arguments":{"prompt":3}}},
        ]
        output = io.StringIO()
        serve(Enhancer(FakeModel()), io.StringIO("\n".join(map(json.dumps, requests))), output)
        result = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(result), 4)
        self.assertEqual(result[0]["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(result[1]["result"]["tools"][0]["name"], "enhance_prompt")
        self.assertEqual(result[2]["result"]["content"][0]["text"], "Improved prompt")
        self.assertTrue(result[3]["result"]["isError"])

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.last = (self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        if self.path == "/redirect/api/chat":
            self.send_response(302)
            self.send_header("Location", "http://example.com")
            self.end_headers()
            return
        response = {"message": {"content": "Improved prompt"}} if self.path == "/api/chat" else {"choices":[{"message":{"content":"Improved prompt"}}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())

    def log_message(self, *args):
        pass

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_ollama_and_openai(self):
        for provider, url, path in (("ollama", self.url, "/api/chat"), ("openai", self.url + "/v1", "/v1/chat/completions")):
            model = LocalModel(Config(provider=provider, url=url))
            self.assertEqual(Enhancer(model).enhance(Request("test")), "Improved prompt")
            actual_path, payload = self.server.last
            self.assertEqual(actual_path, path)
            self.assertFalse(payload["stream"])

    def test_redirect_blocked(self):
        with self.assertRaises(RamuError):
            LocalModel(Config(url=self.url + "/redirect")).complete("system", "user")

    def test_cli_dry_run(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout), patch.dict(os.environ, {"RAMU_PROVIDER": "ollama", "RAMU_MODEL": "qwen2.5-coder:3b", "RAMU_TIMEOUT": "120"}), patch("ramu.cli.subprocess.run") as launch:
            result = main(["run", "--url", self.url, "-p", "fix", "--agent", "codex", "--dry-run"])
        self.assertEqual(result, 0)
        self.assertEqual(stdout.getvalue().strip(), "Improved prompt")
        launch.assert_not_called()

    def test_preview_requires_approval(self):
        for user_response, expected in (("n\n", False), ("y\n", True)):
            stdin, stderr = io.StringIO(user_response), io.StringIO()
            with patch.object(stdin, "isatty", return_value=True), patch("sys.stdin", stdin), redirect_stderr(stderr), patch.dict(os.environ, {"RAMU_PROVIDER": "ollama", "RAMU_MODEL": "qwen2.5-coder:3b", "RAMU_TIMEOUT": "120"}), patch("ramu.cli.shutil.which", return_value="/path/codex"), patch("ramu.cli.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as launch:
                result = main(["run", "--url", self.url, "-p", "fix", "--agent", "codex"])
                self.assertEqual(result, 0)
                self.assertIn("Original prompt:\nfix", stderr.getvalue())
                self.assertIn("Improved prompt", stderr.getvalue())
                self.assertEqual(launch.called, expected)
                if expected:
                    launch.assert_called_once_with(["/path/codex", "--", "Improved prompt"], shell=False, check=False)

    def test_cli_json(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout), patch.dict(os.environ, {"RAMU_PROVIDER": "ollama", "RAMU_MODEL": "qwen2.5-coder:3b", "RAMU_TIMEOUT": "120"}):
            self.assertEqual(main(["enhance", "--url", self.url, "-p", "test", "--json"]), 0)
        self.assertEqual(json.loads(stdout.getvalue()), {"prompt": "Improved prompt"})

if __name__ == "__main__":
    unittest.main()
