"""External editor adapter: improve a draft before the agent receives it."""
import argparse
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import TextIO

from ramu.enhance import Enhancer, MAX_INPUT, PROFILES, Request, RamuError
from ramu.local import Config, LocalModel
from ramu.terminal import safe_preview


def read_draft(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise RamuError("Expected a regular prompt file from your CLI agent.")
    with path.open("rb") as file:
        raw = file.read(4 * MAX_INPUT + 1)
    if len(raw) > 4 * MAX_INPUT:
        raise RamuError("Prompt file exceeds size limit.")
    return raw


def replace_draft(path: Path, original: bytes, enhanced: str) -> None:
    # Atomic replacement leaves the original intact if writing fails.
    mode = stat.S_IMODE(path.stat().st_mode)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(enhanced.encode("utf-8"))
        temporary.chmod(mode)
        if read_draft(path) != original:
            raise RamuError("Draft changed while enhancing; no changes applied.")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def edit_draft(path: Path, enhancer: Enhancer, source: TextIO, output: TextIO,
               profile: str = "coding") -> bool:
    """Return True only when the user explicitly approves a changed draft."""
    if not source.isatty():
        raise RamuError("Ramu requires an interactive terminal to approve changes.")
    original = read_draft(path)
    prompt = original.decode("utf-8")
    if not prompt.strip():
        print("Ramu: empty draft; nothing to enhance.", file=output, flush=True)
        return False
    if prompt.lstrip().startswith(("/", "!")):
        print("Ramu: slash commands and shell commands are left unchanged.", file=output, flush=True)
        return False
    print("Ramu · Enhancing draft with your local model…", file=output, flush=True)
    enhanced = enhancer.enhance(Request(prompt, profile))
    print("\nOriginal draft:\n" + safe_preview(prompt), file=output)
    print("\nEnhanced draft:\n" + safe_preview(enhanced), file=output)
    print("\nReplace draft? [y/N] ", end="", file=output, flush=True)
    if source.readline().strip().lower() not in ("y", "yes"):
        print("Draft unchanged.", file=output, flush=True)
        return False
    replace_draft(path, original, enhanced)
    print("Draft updated. Review or edit it in the agent, then press Enter to send.",
          file=output, flush=True)
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ramu-editor", description="Enhance an agent's draft without submitting it."
    )
    parser.add_argument("file", type=Path, help="Draft file supplied by the CLI agent")
    parser.add_argument("--profile", choices=PROFILES, default=os.getenv("RAMU_PROFILE", "coding"))
    args = parser.parse_args(argv)
    try:
        edit_draft(args.file, Enhancer(LocalModel(Config.from_env())),
                   sys.stdin, sys.stderr, args.profile)
        return 0
    except (RamuError, OSError, UnicodeError) as exc:
        print(f"ramu-editor: {exc}; original draft not replaced.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nramu-editor: cancelled.", file=sys.stderr)
        return 130
