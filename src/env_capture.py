#!/usr/bin/env python3
"""Capture run metadata for reproducibility (git, time, hardware, versions)."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL,
                                       text=True).strip()
    except Exception:
        return ""


def git_info() -> Dict[str, Any]:
    commit = _git("rev-parse", "HEAD")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    status = _git("status", "--porcelain")
    return {"commit": commit or None,
            "branch": branch or None,
            "dirty": bool(status),            # True => uncommitted changes present
            "describe": _git("describe", "--tags", "--always", "--dirty") or None}


def hardware_info() -> Dict[str, Any]:
    try:
        cpu_count = os.cpu_count()
    except Exception:
        cpu_count = None
    return {"hostname": socket.gethostname(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor() or None,
            "cpu_count": cpu_count}


def software_info() -> Dict[str, Any]:
    import numpy as np
    return {"python": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "numpy": np.__version__,
            "executable": sys.executable}


def collect(extra: Dict[str, Any] | None = None) -> Dict[str, Any]:
    meta = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "argv": sys.argv,
        "git": git_info(),
        "hardware": hardware_info(),
        "software": software_info(),
    }
    if extra:
        meta.update(extra)
    return meta


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_sha256sums(files: List[Path], out: Path) -> None:
    """Write a `sha256sum`-compatible SHA256SUMS file (paths relative to out.parent)."""
    base = out.parent
    lines = []
    for f in sorted(files):
        rel = os.path.relpath(f, base)
        lines.append(f"{sha256_file(f)}  {rel}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
