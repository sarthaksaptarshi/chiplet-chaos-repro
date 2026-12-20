#!/usr/bin/env python3
"""
Dataset acquisition + provenance template  (OPTIONAL — NOT USED BY THIS PAPER).

This study uses NO external dataset: the evaluation is a fully synthetic,
deterministic simulation (see ../src/simulator.py), so there is nothing to
download and no third-party licence to clear. This script is included only as
a reusable, auditable pattern for a FUTURE extension that ingests a public
dataset. It:

  1. refuses to proceed unless you record an explicit, acceptable licence;
  2. downloads over HTTPS to data/raw/ WITHOUT modifying the bytes;
  3. computes a SHA-256 and checks it against an expected value (pinned
     provenance), then appends it to data/checksums/SHA256SUMS.

Licence policy (edit to taste): a dataset is acceptable for an IEEE artifact
only if it carries a clear, redistribution-permitting licence or public-domain
status. "No licence stated" is NOT open — treat it as all-rights-reserved.

    python scripts/fetch_data.py \
        --url https://example.org/data.csv \
        --license CC-BY-4.0 \
        --sha256 <expected_hex> \
        --source-url https://example.org/dataset-page
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CHECKS = ROOT / "data" / "checksums"

# Licences generally safe for redistribution in a public artifact. Extend as needed.
ACCEPTABLE = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "ODbL-1.0", "MIT", "BSD-3-Clause",
    "Apache-2.0", "PDDL-1.0", "US-PUBLIC-DOMAIN", "OGL-3.0",
}
# Flag (do not silently accept) licences that restrict commercial/derivative use.
RESTRICTED = {"CC-BY-NC-4.0", "CC-BY-ND-4.0", "CC-BY-NC-SA-4.0", "RESEARCH-ONLY", "UNKNOWN", "NONE"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Acquire + verify a public dataset (optional).")
    ap.add_argument("--url", required=True, help="direct HTTPS download URL")
    ap.add_argument("--license", required=True, help="SPDX-style id, e.g. CC-BY-4.0")
    ap.add_argument("--source-url", required=True, help="human-readable dataset/landing page")
    ap.add_argument("--sha256", default=None, help="expected SHA-256 (pins provenance)")
    ap.add_argument("--name", default=None, help="output filename (default: basename of URL)")
    ap.add_argument("--allow-restricted", action="store_true",
                    help="proceed even if the licence is restricted (records a warning)")
    args = ap.parse_args()

    lic = args.license.strip().upper().replace("_", "-")
    if lic in RESTRICTED and not args.allow_restricted:
        print(f"REFUSED: licence {lic!r} is non-permissive / unclear. "
              f"'No licence' is not open source. Use --allow-restricted only if you are "
              f"certain redistribution in the artifact is permitted.", file=sys.stderr)
        return 2
    if lic not in ACCEPTABLE and lic not in RESTRICTED:
        print(f"WARNING: licence {lic!r} is not in the known-acceptable list; "
              f"verify redistribution rights manually before publishing.", file=sys.stderr)

    RAW.mkdir(parents=True, exist_ok=True)
    CHECKS.mkdir(parents=True, exist_ok=True)
    name = args.name or args.url.split("/")[-1] or "download.bin"
    dest = RAW / name

    if not args.url.lower().startswith("https://"):
        print("REFUSED: only HTTPS URLs are allowed.", file=sys.stderr)
        return 2
    print(f"[fetch] downloading {args.url} -> {dest}")
    urllib.request.urlretrieve(args.url, dest)      # bytes are not modified

    digest = sha256(dest)
    if args.sha256 and digest.lower() != args.sha256.lower():
        print(f"CHECKSUM MISMATCH\n  expected {args.sha256}\n  actual   {digest}", file=sys.stderr)
        dest.unlink(missing_ok=True)
        return 1

    # Append to the manifest and write a sidecar provenance record.
    with open(CHECKS / "SHA256SUMS", "a", encoding="utf-8") as fh:
        fh.write(f"{digest}  ../raw/{name}\n")
    prov = {"name": name, "url": args.url, "source_url": args.source_url,
            "license": lic, "sha256": digest,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (CHECKS / f"{name}.provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(f"[fetch] ok sha256={digest}")
    print(f"[fetch] recorded provenance -> data/checksums/{name}.provenance.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
