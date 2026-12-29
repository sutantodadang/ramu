"""Command line interface; IO and process launch are kept at the boundary."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import shutil
import unicodedata
import sys
from ramu import __version__
from ramu.agent import command_for, PRESETS
from ramu.enhance import Enhancer, Request, RamuError, MAX_INPUT, PROFILES
from ramu.local import Config, LocalModel
from ramu.mcp import serve

def parser():
    p = argparse.ArgumentParser(prog="ramu", description="Local-first prompt enhancement for coding agents.")
    p.add_argument("--version", action="version", version=__version__)
    subs = p.add_subparsers(dest="action", required=True)
    for name in ("enhance", "run", "mcp"):
        sub = subs.add_parser(name, help={"enhance": "Rewrite and print a prompt", "run": "Rewrite, preview and launch an agent", "mcp": "Serve the enhancement tool over MCP stdio"}[name])
        sub.add_argument("--provider", choices=("ollama", "openai"))
        sub.add_argument("--model")
        sub.add_argument("--url")
        sub.add_argument("--timeout", type=float)
        if name != "mcp":
            sub.add_argument("--prompt", "-p", help="Prompt text; otherwise read stdin")
            sub.add_argument("--profile", choices=PROFILES, default="coding")
            sub.add_argument("--context-file", type=Path, help="Explicit UTF-8 context file")
        if name == "enhance":
            sub.add_argument("--json", action="store_true")
        if name == "run":
            sub.add_argument("--agent", choices=PRESETS)
            sub.add_argument("--yes", action="store_true", help="Skip interactive preview confirmation")
            sub.add_argument("--dry-run", action="store_true", help="Print improved prompt without launching")
            sub.add_argument("command", nargs=argparse.REMAINDER, help="Custom command after -- with {prompt}")
    return p

def read_limited(stream):
    data = stream.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise RamuError("Input exceeded size limit.")
    return data

def safe_preview(text):
    return "".join(c if unicodedata.category(c) != "Cc" or c in "\n\t" else repr(c)[1:-1] for c in text)

def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    try:
        config = Config.from_env()
        overrides = {key: getattr(args, key) for key in ("provider", "model", "url", "timeout") if getattr(args, key) is not None}
        if args.provider and args.provider != config.provider and not args.url:
            overrides["url"] = "http://127.0.0.1:11434" if args.provider == "ollama" else "http://127.0.0.1:1234/v1"
        model = LocalModel(replace(config, **overrides))
        enhancer = Enhancer(model)
        if args.action == "mcp":
            serve(enhancer, sys.stdin, sys.stdout)
            return 0
        if args.prompt is None and sys.stdin.isatty():
            raise RamuError("Provide --prompt or pipe a prompt through stdin.")
        prompt = args.prompt if args.prompt is not None else read_limited(sys.stdin)
        context = ""
        if args.context_file:
            with args.context_file.open(encoding="utf-8") as file:
                context = read_limited(file)
        if args.action == "run":
            custom = args.command[1:] if args.command[:1] == ["--"] else args.command
            command_for(args.agent, custom, "placeholder")
            if not args.dry_run and not args.yes and not sys.stdin.isatty():
                raise RamuError("Non-interactive execution requires --yes (or use --dry-run).")
        output = enhancer.enhance(Request(prompt, args.profile, context))
        if args.action == "enhance":
            print(json.dumps({"prompt": output}, ensure_ascii=False) if args.json else output)
            return 0
        if args.dry_run:
            print(output)
            return 0
        print("Original prompt:\n" + safe_preview(prompt) + "\n\nEnhanced prompt (review before sending):\n" + safe_preview(output), file=sys.stderr)
        if not args.yes:
            print("\nLaunch agent? [y/N] ", end="", file=sys.stderr, flush=True)
            if sys.stdin.readline().strip().lower() not in ("y", "yes"):
                return 0
        command = command_for(args.agent, custom, output)
        executable = shutil.which(command[0])
        if executable is None:
            raise RamuError("Agent executable not found on PATH.")
        if executable.lower().endswith((".bat", ".cmd")):
            raise RamuError("Use a native executable for launch; batch wrappers can interpret shell syntax.")
        return subprocess.run([executable, *command[1:]], shell=False, check=False).returncode
    except (RamuError, OSError, UnicodeError) as exc:
        print(f"ramu: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("ramu: interrupted", file=sys.stderr)
        return 130
