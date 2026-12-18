#!/usr/bin/env python3
"""Rebuild the patched BoostDeck, WarmDeck and HybridDeck workers from the official files.

usage: python tools/patch_workers.py <official worker> [<official worker> ...] -o <out dir>

Inputs are the untouched official workers: boostdeck-collector-qnx from ID6 Apps v0.7.6,
warmdeck-collector-qnx and hybriddeck-collector-qnx from iDriveDeck v0.7.20. The script checks each
file's sha256, applies the patches listed in docs/PATCHES.md and checks the result against apps/.
(SportDeck has its own tool, tools/patch_sportdeck.py.)
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# file offset (= address - 0x100000): (official bytes, patched bytes)
PATCHES = {
    "boostdeck-collector-qnx": {
        "app": "BoostDeck",
        "official": "b38a288a887980879318652c69004451b1ff012791bc41d45a4e0db544687acf",
        "bytes": {
            # MOST link: let the gearbox (EGS 0x18) use it too, keep transmission temperature on MOST
            0x1D4C: ("1030c313", "0000a0e1"),
            0x1E46: ("90", "b0"),
            0x6078: ("01e0a0e1", "2010cde5"),
            0x6080: ("12005193", "03005391"),
            0x6104: ("1200a0e3", "2000dde5"),
            0x61DC: ("1200a0e3", "2000dde5"),
            # Speed: live OBD values (RPM, speed, load, MAP, MAF, throttle, accelerator) every 160 ms
            # instead of every 2 s, as iDriveDeck v0.7.20 does. Jump to new code in the demo-only block:
            0x25AC: ("d823cde1", "af0000ea"),                     # b 0x102870
            0x2870: ("fc1800eb" "0030a0e3" "0020a0e3" "283044e3" "0d1800eb" "433e8de2" "0020a0e3" "08c043e2"
                     "e87083e2" "64c08de5" "f801c6e1" "0400a0e1" "0510a0e1" "45faffeb" "332303e3" "333303e3",
                     "d823cde1"    # ldrd r2, r3, [sp, #0x38]   start + 2000 ms
                     "041054e5"    # ldrb r1, [r4, #-4]         this PID
                     "490051e3"    # cmp r1, #0x49              accelerator pedal
                     "0600000a"    # beq live
                     "1f0051e3"    # cmp r1, #0x1f
                     "0600008a"    # bhi store
                     "100803e3"    # movw r0, #0x3810           PIDs 04 0B 0C 0D 10 11
                     "030040e3"    # movt r0, #3
                     "3001a0e1"    # lsr r0, r0, r1
                     "010010e3"    # tst r0, #1
                     "0100000a"    # beq store
                     "732e52e2"    # live: subs r2, r2, #0x730  (start + 160 ms)
                     "0030c3e2"    # sbc r3, r3, #0
                     "f020c7e1"    # store: strd r2, r3, [r7]
                     "130056e3"    # cmp r6, #0x13              as the original code
                     "41ffffea"),  # b 0x1025b8
        },
    },
    "warmdeck-collector-qnx": {
        "app": "WarmDeck",
        "official": "2c2a41fc9d0eb04b2d4ae52b93a959ee3dc917437ae19f0866a487ee28001c15",
        "bytes": {
            # Use only the head unit's internal MOST link, like SportDeck. The official worker tries the
            # gateway over HSFZ first and reconnects every round; on this car that left the gateway
            # refusing every diagnostic connection. --host is still accepted but no longer stored.
            0x18FC: ("60308de5", "00f020e3"),                     # str r3, [sp, #0x60] -> nop
            0x1A50: ("fa2fa0e3", "fa20a0e3"),                     # pause between rounds 1000 ms -> 250 ms
        },
    },
    "hybriddeck-collector-qnx": {
        "app": "HybridDeck",
        "official": "2c15f2c7903c014a5fb7d3927ccbad15cb9162093c043e520e4299a33f238fad",
        "bytes": {
            0x1B58: ("4b2fa0e3", "2820a0e3"),                     # pause after each reading 300 ms -> 40 ms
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
            sys.exit(f"{src}: not the official file")
        for off, (old, new) in spec["bytes"].items():
            old, new = bytes.fromhex(old), bytes.fromhex(new)
            if len(old) != len(new) or data[off:off + len(old)] != old:
                sys.exit(f"{src.name}: unexpected bytes at {off:#x}")
            data[off:off + len(new)] = new
        expected = (ROOT / "apps" / spec["app"] / src.name).read_bytes()
        status = "matches" if bytes(data) == expected else "DOES NOT match"
        (args.out / src.name).write_bytes(data)
        print(f"{src.name}: patched, {status} apps/{spec['app']}/{src.name}")


if __name__ == "__main__":
    main()
