# Worker patches: BoostDeck, WarmDeck, HybridDeck

SportDeck's patch is described in [tools/patch_sportdeck.py](../tools/patch_sportdeck.py). This page covers the other three workers. [`tools/patch_workers.py`](../tools/patch_workers.py) rebuilds all three from the official files and applies exactly the bytes below.

## Faster updates (all three apps)

**English.** The official workers wait a long time between readings. These patches only shorten the waits; the requests stay read-only and the same.

| App | Official | Patched |
| --- | --- | --- |
| BoostDeck | live OBD values (RPM, speed, load, MAP, MAF, throttle, accelerator pedal) every 2 s | every 160 ms, as iDriveDeck v0.7.20 does (150 ms). Temperatures and other slow values stay at 2 s. |
| WarmDeck | 1 s pause after each round of 3 temperatures | 250 ms |
| HybridDeck | 300 ms pause after each of its 7 readings (each value about every 2.1 s) | 40 ms (each value about every 0.5 s on ENET) |

**ภาษาไทย** ตัวดึงข้อมูลทางการรอนานระหว่างการอ่านแต่ละครั้ง แพตช์นี้แค่ลดเวลารอ คำสั่งอ่านเหมือนเดิมและยังอ่านอย่างเดียว

| แอป | ทางการ | หลังแพตช์ |
| --- | --- | --- |
| BoostDeck | ค่าสด (รอบเครื่อง ความเร็ว โหลด MAP MAF ลิ้นปีกผีเสื้อ คันเร่ง) ทุก 2 วินาที | ทุก 160 ms แบบเดียวกับ iDriveDeck v0.7.20 (150 ms) ส่วนอุณหภูมิและค่าที่เปลี่ยนช้ายังเป็น 2 วินาที |
| WarmDeck | พัก 1 วินาทีหลังอ่านอุณหภูมิครบ 3 ค่า | 250 ms |
| HybridDeck | พัก 300 ms หลังอ่านแต่ละค่า (7 ค่า แต่ละค่าอัปเดตราว 2.1 วินาที) | 40 ms (แต่ละค่าราว 0.5 วินาทีเมื่อเสียบ ENET) |

## BoostDeck: gearbox on the MOST link (v0.7.6)

**English summary.** BoostDeck in this pack is ID6 Apps v0.7.6, the last version with its own Gauge color menu. Its data worker (`boostdeck-collector-qnx`) reads the car over HSFZ (ENET). When ENET is unplugged it falls back to the head unit's MOST diagnostic tunnel, but the official v0.7.6 build only lets the engine computer (DME 0x12) use it. This patch lets the gearbox (EGS 0x18) use the same tunnel, so the transmission temperature keeps working without the cable. The read-only requests themselves are unchanged.

**สรุปภาษาไทย** BoostDeck ในชุดนี้เป็น ID6 Apps v0.7.6 ซึ่งเป็นเวอร์ชันสุดท้ายที่มีเมนู Gauge color ในตัวแอป ตัวดึงข้อมูล (`boostdeck-collector-qnx`) อ่านค่ารถผ่าน HSFZ (สาย ENET) ถ้าถอดสายจะสลับไปใช้ลิงก์วินิจฉัย MOST ภายในหัวจอ แต่ตัวทางการ v0.7.6 อนุญาตเฉพาะกล่องเครื่อง (DME 0x12) แพตช์นี้เปิดให้กล่องเกียร์ (EGS 0x18) ใช้ลิงก์เดียวกันได้ อุณหภูมิน้ำมันเกียร์จึงยังขึ้นตอนไม่เสียบสาย ตัวคำสั่งอ่านค่าไม่ได้เปลี่ยน ยังอ่านอย่างเดียวเหมือนเดิม

## Verified reply (parked, read-only)

| ECU | Request | Reply over MOST and HSFZ |
| --- | --- | --- |
| EGS 0x18 | `22 DA12` | `62 DA 12 00 65` (transmission 53 °C) |

## File

| File | Official v0.7.6 sha256 | Patched sha256 |
| --- | --- | --- |
| boostdeck-collector-qnx | `b38a288a887980879318652c69004451b1ff012791bc41d45a4e0db544687acf` | `c45e340b5e3956dcc5f934fbf1333ea05234a507baea7d730418c8d40ef69edd` (with the speed patch) |

Addresses are virtual addresses; the file offset is the address minus `0x100000`.

| Address | Official | Patched |
| --- | --- | --- |
| 0x106078 | `mov lr, r1` | `strb r1, [sp, #0x20]` (keep the requested ECU) |
| 0x106080 | `cmpls r1, #0x12` | `cmpls r3, r3` (allow any ECU on MOST) |
| 0x106104 | `mov r0, #0x12` | `ldrb r0, [sp, #0x20]` |
| 0x1061dc | `mov r0, #0x12` | `ldrb r0, [sp, #0x20]` |
| 0x101d4c | `bicne r3, r3, #0x10` | `nop` (keep transmission temperature valid on MOST) |
| 0x101e44 | `orrs r3, r0, r3` | `movs r3, r3` (skip DA12 only when the transmission reading is turned off) |

## BoostDeck: faster live OBD values

In the OBD loop the official code stores `obd_due[i] = start + 2000` (0x1025ac–0x1025b4). The patch jumps to new code placed in the `--demo` sine-wave block (0x102870), which the app never runs because it always starts the worker with `--host`. Nothing else jumps into that block.

| Address | Official | Patched |
| --- | --- | --- |
| 0x1025ac | `ldrd r2, r3, [sp, #0x38]` | `b 0x102870` |
| 0x102870–0x1028ac | demo sine values | `ldrd r2, r3, [sp, #0x38]` (start + 2000); if the PID is 04, 0B, 0C, 0D, 10, 11 or 49, subtract 1840 (start + 160); `strd r2, r3, [r7]`; `cmp r6, #0x13`; `b 0x1025b8` |

## WarmDeck (v0.7.20)

| File | Official sha256 | Patched sha256 |
| --- | --- | --- |
| warmdeck-collector-qnx | `2c2a41fc9d0eb04b2d4ae52b93a959ee3dc917437ae19f0866a487ee28001c15` | `d8e944ac8dabe47477da69140ce6af6eb47987f57dd08fa29bcc44eb0e6a7155` |

| Address | Official | Patched |
| --- | --- | --- |
| 0x1018fc | `str r3, [sp, #0x60]` (keep the `--host` value) | `nop`: the worker never uses the gateway and goes straight to the head unit's internal MOST link, as SportDeck does |
| 0x101a50 | `mov r2, #1000` (poll wait) | `mov r2, #250` |

**Why MOST only (English).** On this car the official WarmDeck worker showed values for a moment and then lost them, and while it ran the gateway started refusing every diagnostic connection (ENET tools and the other apps too) until the car slept. The worker tries the gateway over HSFZ first and reconnects every round; SportDeck, which never reaches the gateway, kept working. With the `--host` value ignored, WarmDeck reads only over MOST.

**ทำไมใช้แค่ลิงก์ภายใน (ไทย)** บนรถคันนี้ตัวดึงข้อมูลทางการของ WarmDeck แสดงค่าแป๊บเดียวแล้วหาย และระหว่างที่มันทำงาน เกตเวย์เริ่มปฏิเสธการเชื่อมต่อวินิจฉัยทั้งหมด (ทั้งเครื่องมือผ่านสาย ENET และแอปอื่น) จนกว่ารถจะหลับ ตัวทางการพยายามต่อเกตเวย์ก่อนและต่อใหม่ทุกรอบ ส่วน SportDeck ที่ไม่เคยแตะเกตเวย์ใช้ได้ตลอด แพตช์นี้ทำให้ WarmDeck ไม่สนค่า `--host` และอ่านผ่านลิงก์ภายใน (MOST) อย่างเดียว

## HybridDeck (v0.7.20)

| File | Official sha256 | Patched sha256 |
| --- | --- | --- |
| hybriddeck-collector-qnx | `2c15f2c7903c014a5fb7d3927ccbad15cb9162093c043e520e4299a33f238fad` | `7f466a5464010a1c98af4a55d9062d8deef7657ef7d176e7519b503c599505a1` |

| Address | Official | Patched |
| --- | --- | --- |
| 0x101b58 | `mov r2, #300` (poll wait) | `mov r2, #40` |
