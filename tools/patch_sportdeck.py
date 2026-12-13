#!/usr/bin/env python3
"""Patch the SportDeck v0.7.20 worker for engine computers without OBD torque support, and make it faster.

Some engine computers, for example the B48 in the F30 330e, reject the generic OBD requests SportDeck uses for
torque (mode 01 PID 0x62 actual torque %, PID 0x63 reference torque), so power and torque stay at "--". They do
report the actual crankshaft torque (the value the car's own Sport Display shows) as BMW data identifier 0x58BA,
and they answer several identifiers in one request. This patch changes the worker's main loop so that:

  * torque, boost and oil pressure come from ONE request to the engine computer (0x12):
        22 58BA 4205 586F  ->  62 58BA tt tt 4205 bb bb 586F oo oo
    torque = signed 16-bit / 10 Nm (below 0 shown as 0); boost and oil pressure are decoded exactly as before;
  * power is still torque x RPM / 7127, and RPM is still OBD PID 0x0C;
  * the reference torque request (PID 0x63) is no longer made;
  * G-force is read every 600 ms instead of 120 ms, and the pause between loops is 20 ms instead of 60 ms.

Without the ENET cable every request goes over the head unit's slower internal MOST link, so fewer requests per
loop means much faster updates. Usage:
    python tools/patch_sportdeck.py <official sportdeck-collector-qnx> <output file>
"""
import hashlib
import struct
import sys

OFFICIAL = "8f41f158fb4dd86d3fd30b3adc0e18cb685f2dd204769ed29fd5f76fa6960c6f"
BASE = 0x100000                      # file offset = address - BASE in this executable

DIAG_LINK_REQUEST, BD_DECODE_DID, BD_MONO_MS = 0x104cb8, 0x10269c, 0x10264c
DROP, OIL_STORE, AFTER_OIL, TORQUE, AFTER_RPM_REF = 0x102074, 0x1022f8, 0x101eec, 0x102274, 0x101e0c
REQ, ACK, OIL = 0x101d9c, 0x101da4, 0x101da8

COND = {"al": 0xE, "eq": 0x0, "ne": 0x1, "lt": 0xB}
REG = {f"r{i}": i for i in range(13)} | {"sb": 9, "sp": 13, "pc": 15}


def imm12(v):
    for rot in range(16):
        x = ((v << (2 * rot)) | (v >> (32 - 2 * rot))) & 0xFFFFFFFF
        if x < 256:
            return rot << 8 | x
    raise ValueError(hex(v))


def dp(op, rd, rn, imm, s=0, cond="al"):    # data processing, immediate operand
    code = {"and": 0, "sub": 2, "add": 4, "orr": 12, "mov": 13, "cmp": 10, "cmn": 11}[op]
    if op in ("cmp", "cmn"):
        s = 1
    return COND[cond] << 28 | 1 << 25 | code << 21 | s << 20 | REG[rn] << 16 | REG[rd] << 12 | imm12(imm)


def movw(rd, v):
    return 0xE3000000 | (v >> 12) << 16 | REG[rd] << 12 | (v & 0xFFF)


def ls(op, rt, rn, off):                    # ldr/str/ldrb with positive 12-bit offset
    l, b = {"ldr": (1, 0), "str": (0, 0), "ldrb": (1, 1)}[op]
    return 0xE5800000 | b << 22 | l << 20 | REG[rn] << 16 | REG[rt] << 12 | off


def branch(at, to, link=False, cond="al"):
    return COND[cond] << 28 | 0b101 << 25 | link << 24 | (((to - at - 8) >> 2) & 0xFFFFFF)


def vldr_pc(dd, at, target):                # vldr dN, [pc, #-off]
    off = at + 8 - target
    assert off > 0 and off % 4 == 0 and off <= 1020
    return 0xED1F0B00 | dd << 12 | off // 4


def raw(h):
    return int.from_bytes(bytes.fromhex(h), "little")


def block(start, words):
    return [(start + 4 * i, w) for i, w in enumerate(words)]


A = 0x101e30
PATCH = []
# 1. Skip the reference torque block, keep the two pointers it set up for the RPM read
PATCH += block(0x101d90, [dp("add", "sb", "sp", 0x78), dp("add", "r8", "sp", 0x6c), branch(0x101d98, AFTER_RPM_REF)])
# 2. Request and expected reply prefix
PATCH += [(REQ, int.from_bytes(bytes.fromhex("2258ba42"), "little")),
          (REQ + 4, int.from_bytes(bytes.fromhex("05586f00"), "little")),
          (ACK, int.from_bytes(bytes.fromhex("6258ba00"), "little"))]
# 3. Oil pressure from the combined reply (reply at sp+0xb8: 62 58 ba t t 42 05 b b 58 6f o o)
PATCH += block(OIL, [movw("r0", 0x586F), dp("add", "r1", "sp", 0xC3), dp("mov", "r2", "r0", 2),
                     dp("add", "r3", "sp", 0x70), branch(OIL + 16, BD_DECODE_DID, True), dp("cmp", "r0", "r0", 1),
                     branch(OIL + 24, OIL_STORE, cond="eq"), branch(OIL + 28, AFTER_OIL)])
# 4. After RPM: one combined request, then boost (as the original code did it), then torque
w = [dp("sub", "r3", "pc", A + 8 - ACK), ls("str", "r3", "sp", 0), dp("mov", "r3", "r0", 3), ls("str", "r3", "sp", 4),
     dp("add", "r3", "sp", 0xB8), ls("str", "r3", "sp", 8), dp("mov", "r3", "r0", 0x20), ls("str", "r3", "sp", 0xC),
     movw("r3", 350), ls("str", "r3", "sp", 0x10), dp("add", "r3", "sp", 0x90), ls("str", "r3", "sp", 0x14),
     dp("add", "r0", "sp", 0xD8), dp("mov", "r1", "r0", 0x12), dp("sub", "r2", "pc", A + 0x38 + 8 - REQ),
     dp("mov", "r3", "r0", 7)]
w += [branch(A + 4 * len(w), DIAG_LINK_REQUEST, True)]
w += [dp("cmn", "r0", "r0", 1)]
w += [branch(A + 4 * len(w), DROP, cond="eq")]
w += [dp("cmp", "r0", "r0", 13)]
w += [branch(A + 4 * len(w), AFTER_OIL, cond="ne")]
SKIP = 0x101ee8
w += [ls("ldr", "r2", "sp", 0x50), dp("cmp", "r0", "r2", 0)]
w += [branch(A + 4 * len(w), SKIP, cond="eq")]
w += [movw("r0", 0x4205), dp("add", "r1", "sp", 0xBF), dp("mov", "r2", "r0", 2), dp("add", "r3", "sp", 0x70)]
w += [branch(A + 4 * len(w), BD_DECODE_DID, True)]
w += [dp("cmp", "r0", "r0", 1)]
w += [branch(A + 4 * len(w), SKIP, cond="ne")]
w += [raw("1c6b9ded"), raw("4f6b36ee")]                       # vldr d6,[sp,#0x70]; vsub.f64 d6,d6,d15 (ambient)
w += [vldr_pc(7, A + 4 * len(w), 0x101ce0)]                  # d7 = 100.0
w += [vldr_pc(5, A + 4 * len(w), 0x101ce8)]                  # d5 = 0.0
w += [raw("077b86ee"), raw("c57bb4ee"), raw("10faf1ee"), raw("457bb04e"), raw("507b8ded")]
w += [branch(A + 4 * len(w), BD_MONO_MS, True)]
w += [ls("ldr", "r3", "sp", 0x138), dp("orr", "r3", "r3", 2), ls("str", "r3", "sp", 0x138),
      dp("add", "r3", "sp", 0x188), raw("f000c3e1")]          # strd r0, r1, [r3]
assert A + 4 * len(w) == SKIP, hex(A + 4 * len(w))
w += [branch(SKIP, TORQUE)]
PATCH += block(A, w)
# 5. Torque handler reads the combined reply and returns to the oil pressure code
PATCH += [(0x102274, ls("ldrb", "r3", "sp", 0xBB)), (0x102278, ls("ldrb", "r1", "sp", 0xBC))]
PATCH += block(0x10227c, [raw("033481e1"), raw("7330bfe6"), dp("cmp", "r0", "r3", 0), dp("mov", "r3", "r0", 0, cond="lt"),
                          raw("903a07ee"), raw("e76bb8ee"), raw("047bb2ee"), raw("076b86ee"),
                          ls("ldr", "r3", "sp", 0x13C), 0xE1A00000, 0xE1A00000, 0xE1A00000])
PATCH += [(0x1022f4, branch(0x1022f4, OIL))]
# 6. G-force every 600 ms (was 120 ms); 20 ms pause between loops (was 60 ms)
PATCH += [(0x102024, 0xE2900000 | REG["r8"] << 12 | imm12(600)), (0x101c48, 0x03A02014)]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = bytearray(open(sys.argv[1], "rb").read())
    if hashlib.sha256(data).hexdigest() != OFFICIAL:
        sys.exit("This is not the official SportDeck v0.7.20 worker. Nothing was written.")
    for addr, word in PATCH:
        struct.pack_into("<I", data, addr - BASE, word)
    open(sys.argv[2], "wb").write(data)
    print("patched:", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
