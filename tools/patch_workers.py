#!/usr/bin/env python3
"""Rebuild the patched workers from the official ID6 Apps v0.7.6 workers.

usage: python tools/patch_workers.py <official worker> [<official worker> ...] -o <out dir>

Each input must be the untouched v0.7.6 file. The script checks its sha256, applies the
byte patches listed in docs/PATCHES.md and checks the result against apps/.
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# file offset: (original bytes, patched bytes)
PATCHES = {
    "hybriddeck-collector-qnx": {
        "app": "HybridDeck",
        "official": "5988afa6e4faac0510ceb3dd745acd43ed2bf303b155c3f7a447e54e2c88bc9b",
        "bytes": {
            0x4938: ("123051e201", "2c10cde500"),
            0x493F: ("13", "e3"),
            0x4970: ("1200a0e3", "2c00dde5"),
            0x4A78: ("1200a0e3", "2c00dde5"),
            0x7180: ("01", "00"),
        },
    },
    "boostdeck-collector-qnx": {
        "app": "BoostDeck",
        "official": "b38a288a887980879318652c69004451b1ff012791bc41d45a4e0db544687acf",
        "bytes": {
            0x1D4C: ("1030c313", "0000a0e1"),
            0x1E46: ("90", "b0"),
            0x6078: ("01e0a0e1", "2010cde5"),
            0x6080: ("12005193", "03005391"),
            0x6104: ("1200a0e3", "2000dde5"),
            0x61DC: ("1200a0e3", "2000dde5"),
        },
    },
    "warmdeck-collector-qnx": {
        "app": "WarmDeck",
        "official": "c49d5accd27029f9b78c698b550349b3b239ba37e13449edd9054e2d3c0d384b",
        "bytes": {
            0x1A23: ("0a", "ea"),
            0x4440: ("123051e201", "2c10cde500"),
            0x4447: ("13", "e3"),
            0x4478: ("1200a0e3", "2c00dde5"),
            0x4580: ("1200a0e3", "2c00dde5"),
        },
    },
}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("workers", nargs="+", type=Path)
    p.add_argument("-o", "--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for src in args.workers:
        spec = PATCHES.get(src.name)
        if not spec:
            sys.exit(f"{src.name}: unknown worker name")
        data = bytearray(src.read_bytes())
        if hashlib.sha256(data).hexdigest() != spec["official"]:
            sys.exit(f"{src}: not the official v0.7.6 file")
        for off, (old, new) in spec["bytes"].items():
            old, new = bytes.fromhex(old), bytes.fromhex(new)
            if data[off:off + len(old)] != old:
                sys.exit(f"{src.name}: unexpected bytes at {off:#x}")
            data[off:off + len(new)] = new
        expected = (ROOT / "apps" / spec["app"] / src.name).read_bytes()
        status = "matches" if bytes(data) == expected else "DOES NOT match"
        (args.out / src.name).write_bytes(data)
        print(f"{src.name}: patched, {status} apps/{spec['app']}/{src.name}")


if __name__ == "__main__":
    main()
