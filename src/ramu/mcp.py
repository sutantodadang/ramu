"""Minimal MCP stdio server: one read-only prompt enhancement tool."""
import json
from typing import TextIO
from ramu.enhance import Enhancer, Request, RamuError, PROFILES
from ramu import __version__

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TOOL = {
    "name": "enhance_prompt",
    "description": "Rewrite a draft prompt using a local model. Does not execute the prompt.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Original user prompt"},
            "context": {"type": "string", "description": "Optional explicit context"},
            "profile": {"type": "string", "enum": list(PROFILES), "default": "coding"},
        },
        "required": ["prompt"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
}

def serve(enhancer: Enhancer, source: TextIO, output: TextIO) -> None:
    def send(data):
        output.write(json.dumps(data, ensure_ascii=False) + "\n")
        output.flush()

    for line in source:
        try:
            message = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}})
            continue
        if "id" not in message:
            continue
        base = {"jsonrpc": "2.0", "id": message["id"]}
        method = message["method"]
        params = message.get("params", {})
        if not isinstance(params, dict):
            send({**base, "error": {"code": -32602, "message": "Invalid params"}})
            continue
        if method == "initialize":
            version = params.get("protocolVersion")
            result = {"protocolVersion": version if version in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}}, "serverInfo": {"name": "ramu", "version": __version__}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [TOOL]}
        elif method == "tools/call":
            if params.get("name") != TOOL["name"]:
                send({**base, "error": {"code": -32602, "message": "Unknown tool"}})
                continue
            args = params.get("arguments", {})
            try:
                if not isinstance(args, dict) or set(args) - {"prompt", "context", "profile"} or not isinstance(args.get("prompt"), str) or not all(isinstance(v, str) for v in args.values()):
                    raise RamuError("Invalid tool arguments.")
                enhanced = enhancer.enhance(Request(**args))
                result = {"content": [{"type": "text", "text": enhanced}], "isError": False}
            except RamuError as exc:
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        else:
            send({**base, "error": {"code": -32601, "message": "Method not found"}})
            continue
        send({**base, "result": result})
