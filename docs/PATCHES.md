# Worker patches

**English summary.** The data workers (`*-collector-qnx`) read the car over HSFZ (ENET). When ENET is unplugged they fall back to the head unit's MOST diagnostic tunnel, but the official build only lets the DME (0x12) use it. These patches let the SME (0x07, high-voltage battery) and EGS (0x18, gearbox) use the same tunnel. The read-only requests themselves are unchanged.

**สรุปภาษาไทย** ตัวดึงข้อมูล (`*-collector-qnx`) อ่านค่ารถผ่าน HSFZ (สาย ENET) ถ้าถอดสายจะสลับไปใช้ลิงก์วินิจฉัย MOST ภายในหัวจอ แต่ตัวทางการอนุญาตเฉพาะ DME (0x12) แพตช์นี้เปิดให้ SME (0x07 แบตไฮบริด) และ EGS (0x18 กล่องเกียร์) ใช้ลิงก์เดียวกันได้ ตัวคำสั่งอ่านค่าไม่ได้เปลี่ยน ยังอ่านอย่างเดียวเหมือนเดิม

## Verified replies (parked, read-only)

MOST and HSFZ replies matched byte for byte on the tested car.

| ECU | Request | Reply |
| --- | --- | --- |
| DME 0x12 | `22 4300` | `62 43 00 0C E6` (coolant about 57 °C) |
| SME 0x07 | `22 DDBC` | `62 DD BC 03 88 ...` (HV state of charge 90.4 %) |
| EGS 0x18 | `22 DA12` | `62 DA 12 00 65` (transmission 53 °C) |

## Files

| File | Official v0.7.6 sha256 | Patched sha256 |
| --- | --- | --- |
| hybriddeck-collector-qnx | `5988afa6e4faac0510ceb3dd745acd43ed2bf303b155c3f7a447e54e2c88bc9b` | `396e20b35b1c61e860ee1a6e12a36b63afc986052f776883c0144219f7ca086b` |
| boostdeck-collector-qnx | `b38a288a887980879318652c69004451b1ff012791bc41d45a4e0db544687acf` | `2eece838ad50c5589926883ad6a7a0ed81d7ec1ac7b62bdf99705c548b063a87` |
| warmdeck-collector-qnx | `c49d5accd27029f9b78c698b550349b3b239ba37e13449edd9054e2d3c0d384b` | `a0efb2e977affe1a6efaf8db9651c273e2e2e43d28f1987f26df60361d4bde39` |

Addresses below are virtual addresses. The file offset is the address minus `0x100000`. [`tools/patch_workers.py`](../tools/patch_workers.py) applies exactly these bytes.

## HybridDeck (13 bytes)

| Address | Official | Patched |
| --- | --- | --- |
| 0x107180 (config) | transport 1 (HSFZ only) | 0 (auto: HSFZ, then MOST) |
| 0x104938 | `subs r3, r1, #0x12` | `strb r1, [sp, #0x2c]` (keep the requested ECU) |
| 0x10493c | `movne r3, #1` | `mov r3, #0` (allow any ECU on MOST) |
| 0x104970 | `mov r0, #0x12` | `ldrb r0, [sp, #0x2c]` |
| 0x104a78 | `mov r0, #0x12` | `ldrb r0, [sp, #0x2c]` |

## BoostDeck (18 bytes)

| Address | Official | Patched |
| --- | --- | --- |
| 0x106078 | `mov lr, r1` | `strb r1, [sp, #0x20]` |
| 0x106080 | `cmpls r1, #0x12` | `cmpls r3, r3` |
| 0x106104 | `mov r0, #0x12` | `ldrb r0, [sp, #0x20]` |
| 0x1061dc | `mov r0, #0x12` | `ldrb r0, [sp, #0x20]` |
| 0x101d4c | `bicne r3, r3, #0x10` | `nop` (keep transmission temperature valid on MOST) |
| 0x101e44 | `orrs r3, r0, r3` | `movs r3, r3` (skip DA12 only when transmission reading is turned off) |

## WarmDeck (13 bytes)

| Address | Official | Patched |
| --- | --- | --- |
| 0x104440 | `subs r3, r1, #0x12` | `strb r1, [sp, #0x2c]` |
| 0x104444 | `movne r3, #1` | `mov r3, #0` |
| 0x104478 | `mov r0, #0x12` | `ldrb r0, [sp, #0x2c]` |
| 0x104580 | `mov r0, #0x12` | `ldrb r0, [sp, #0x2c]` |
| 0x101a20 | `beq` (read transmission only off MOST) | `b` (always read transmission) |
