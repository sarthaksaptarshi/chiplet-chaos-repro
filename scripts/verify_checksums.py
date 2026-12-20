#!/usr/bin/env python3
"""
Verify a SHA256SUMS manifest (sha256sum-compatible format).

    python scripts/verify_checksums.py runs/<dir>/SHA256SUMS
    python scripts/verify_checksums.py data/checksums/SHA256SUMS

Exit code 0 => all files present and hashes match; non-zero otherwise.
Use this to prove raw data / results were never silently altered.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: verify_checksums.py <path/to/SHA256SUMS>", file=sys.stderr)
        return 2
    manifest = Path(argv[1])
    base = manifest.parent
    ok = bad = missing = 0
    for line in manifest.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected, _, rel = line.partition("  ")
        target = base / rel.strip()
        if not target.exists():
            print(f"MISSING  {rel}")
            missing += 1
            continue
        actual = sha256(target)
        if actual == expected:
            ok += 1
        else:
            print(f"MISMATCH {rel}\n  expected {expected}\n  actual   {actual}")
            bad += 1
    print(f"[verify] ok={ok} mismatch={bad} missing={missing} ({manifest})")
    return 0 if (bad == 0 and missing == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
