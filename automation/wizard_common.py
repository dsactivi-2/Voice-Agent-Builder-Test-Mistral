"""Gemeinsame Bedienung und privates Statusprotokoll (Python 3.11+)."""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def event(message):
    directory = Path(os.getenv("DS_WIZARD_LOG_DIR", str(Path.home() / ".ds-wizard")))
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "events.jsonl"
    with os.fdopen(
        os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600), "a"
    ) as f:
        print(
            json.dumps(
                {"time": datetime.now(timezone.utc).isoformat(), "event": message},
                ensure_ascii=False,
            ),
            file=f,
        )
    print(message, flush=True)


def run(args, *, cwd=None, payload=None, capture=False):
    # CLI diagnostics remain visible on the terminal. Never log secret arguments or output.
    result = subprocess.run(
        args,
        cwd=cwd,
        input=payload,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    if result.returncode:
        raise ValueError(
            f"{args[0]} {args[1]} meldet Status {result.returncode}. Siehe Diagnose oben."
        )
    return (result.stdout or "").strip()


def ask(value, label, default=""):
    if value:
        return value
    if not sys.stdin.isatty():
        raise ValueError(f"Eingabe fehlt: {label}")
    result = (
        input(label + (f" [{default}]" if default else "") + ": ").strip() or default
    )
    if not result:
        raise ValueError(f"Eingabe fehlt: {label}")
    return result


def execute(main):
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        EOFError,
        KeyboardInterrupt,
    ) as exc:
        message = f"Abbruch: {exc or 'Eingabe abgebrochen'}"
        print(message, file=sys.stderr)
        try:
            event(message)
        except OSError:
            print("Protokoll konnte nicht geschrieben werden.", file=sys.stderr)
        sys.exit(1)
