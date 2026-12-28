# UNIV · stock video gyro and IBIS logger

Experimental DC-S9 FW 0210 State 8 SD pack. **Offline verification only.**
It uses the camera's stock video modes and writes one combined gyro + IBIS
JSONL per recognized, synchronized clip. It does not change the recorded image
or install OSD, S35 or full-height 6:5 modifications.

## Recording settings

Use normal MOV, MP4 or MP4 Lite video as listed below. Turn off electronic
stabilization, Live Cropping, digital zoom and S&Q. Mechanical IBIS can stay on.
S&Q, dynamic crops and modded video modes are outside
this build's scope. A matching rate or file extension alone cannot identify
every unsupported setting.

### MOV

| Recording quality | Area | Rates (fps) | Driver (decimal) | JSONL crop | Estimated scan (ms) |
|---|---|---|---|---|---|
| 6K 3:2 | FULL | L | 1 | 5952×3968 | 25 |
| 6K 17:9 | FULL | L | 1 | 5952×3136 | 19.758 |
| 5.9K 16:9 | FULL | L | 1 | 5888×3312 | 20.867 |
| UHD 3840×2160 | FULL | L | 1 | 5952×3348 | 20.3 |
| UHD 3840×2160 | APS-C | L + H | 14 | 3984×2240 | 14.373–14.583 |
| C4K 4096×2160 | FULL | L | 1 | 5952×3136 | 19.758 |
| C4K 4096×2160 | APS-C | L + H | 14 | 4128×2176 | 13.963–14.167 |
| 3.3K 3328×2496 | APS-C | L + 47.95, 48, 50 | 13 | 3536×2656 | 16.6–17.292 |
| FHD 1920×1080 | FULL | L | 1 | 5952×3348 | 20.3 |
| FHD 1920×1080 | FULL | H | 24 | 5952×3348 | 9.952–10.022 |
| FHD 1920×1080 | FULL | 100, 119.88 | 17 | 5952×3348 | 5.321–5.613 |
| FHD 1920×1080 | APS-C | L + H | 14 | 3984×2240 | 14.373–14.583 |
| FHD 1920×1080 | APS-C | 100, 119.88 | 23 | 3984×2240 | 5.308–5.600 |

**L** includes 23.98, 24.00, 25 and 29.97. **H** includes 47.95, 48.00,
50 and 59.94. Both 422/10-L AVC and 420/10-L HEVC are included where offered.
6K and 5.9K use HEVC. The 100/119.88 profiles expect native high-frame-rate clips,
not slow-motion playback. See the [Panasonic manual, pp. 127–130](https://www.help.na.panasonic.com/wp-content/uploads/2024/06/DCS9_DVQP3138ZA_ENG.pdf#page=127).

### MP4 and MP4 Lite

| Format | Raster | Rates (fps) | Areas to test |
|---|---|---|---|
| MP4 | UHD | 23.98, 25, 29.97 | FULL, APS-C, Pixel/Pixel |
| MP4 | UHD | 50, 59.94 | APS-C, Pixel/Pixel |
| MP4 | FHD | L, 50, 59.94 | FULL, APS-C, Pixel/Pixel |
| Lite | 3840×2560 | 25, 29.97 | FULL, APS-C, Pixel/Pixel |
| Lite | UHD | 50, 59.94 | APS-C, Pixel/Pixel |
| Lite | FHD | 50, 59.94 | FULL, APS-C, Pixel/Pixel |
| Lite | FHD | 100, 119.88 | FULL, APS-C |

These are selector combinations. The camera may restrict the available areas
or hide entries such as MP4 FHD Cinema 24 (ID 37). UHD and FHD reuse MOV
geometry at the same rate and area. Lite 3840×2560 uses 5952×3968 on
driver 1 or 3984×2656 on APS-C driver 13. See the
[Panasonic firmware history](https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/ff/dl/s9.html)
for the additional Lite rates.

### Pixel/Pixel

The JSONL crop equals the output raster. Driver 14 covers UHD, C4K and
FHD through 59.94p. Driver 13 covers 3.3K through 50p and Lite 3840×2560.
Use only the rates listed for each format. Pixel/Pixel at 100/119.88p
is rejected. S&Q needs separate capture and playback clocks. Electronic
stabilization and Live Cropping need per-frame crop data. These settings
may share recognized IDs and produce incorrect metadata if left enabled.

## Camera checks

1. Use a spare card and complete the [standard memory check](../../README.md).
   Power off, remove the battery for 30 seconds and extract the three files
   from UNIV.zip together at the card root. Do not mix packs. Verify MODE=UNIV.
2. Boot and wait 15 seconds. Record 10–15 seconds of motion at each setting.
   Wait for card activity to finish. Save the video, matching JSONL and root
   S9GYRO.TXT after each test. The status file is overwritten.
3. First compare FULL and APS-C at UHD Cinema 24.00p with the same lens.
   The quality ID should stay the same while the driver and profile change.
   Then try the other rows below. The IDs and drivers in the log are decimal.
4. Check video frame rate and timestamps, gyro alignment in Gyroflow and crop
   against a locked-off reference. Check fast pans for rolling-shutter errors.
   The writer can produce excess tail records. It does not read the final video
   to count encoded frames.
5. Stop on freezes, wrong geometry or recording errors. Power off, remove the
   battery for 30 seconds and boot without the test card to unload the pack.

| Test setting (MOV 420/10-L unless indicated) | Quality ID | Driver | Page |
|---|---:|---:|---:|
| UHD 24.00 FULL | 187 | 1 | 4 |
| UHD 24.00 APS-C | 187 | 14 | 34 |
| UHD 24.00 Pixel/Pixel | 187 | 14 | 67 |
| MP4 UHD 29.97 HEVC FULL | 390 | 1 | 2 |
| Lite 3840×2560 29.97 FULL | 562 | 1 | 95 |
| Lite 3840×2560 29.97 APS-C | 562 | 13 | 97 |
| Lite 3840×2560 29.97 Pixel/Pixel | 562 | 13 | 99 |
| C4K 24.00 FULL | 152 | 1 | 20 |
| C4K 48.00 APS-C | 148 | 14 | 44 |
| UHD 59.94 APS-C | 181 | 14 | 38 |
| 3.3K 47.95 APS-C | 218 | 13 | 51 |
| FHD 119.88 FULL | 375 | 17 | 30 |
| FHD 119.88 APS-C | 375 | 23 | 63 |

Page zero means no accepted profile. Missing synchronization or IBIS data
also prevents a sidecar. No GCSV, IBS or per-clip TXT fallback is created.
The separate root status file records the most recent decision and the
last successfully written file, which can refer to different clips.

## Detection and limits

The first accepted frame snapshots the quality ID (0x116528928), format byte
(0x116527E42), image area (0x116AECD57) and driver (0x10FA6DB3C) per queue
entry. The format byte (5 MP4, 6 MOV, 11 Lite), quality ID, driver and area
select the profile. Area 1 selects Pixel/Pixel. Unknown areas and contradictory
full-frame combinations are rejected. The writer checks cadence and rejects mismatches
across both 23.98/24 and 47.95/48 boundaries.

APS-C crop sizes come from the emulated ISP path. Full-frame metadata uses
the logger's 5952×3968 reference system. The firmware uses 6000×3368 or
6000×3168 on some full-frame paths. Confirm the normalization on camera.
Scan times are provisional. The new estimates assume stock HMAX values, a
96 MHz clock, the indicated sensor binning and shared low/high-rate scan
timing where applicable. Multi-clock FHD uses the first HMAX. Physical
sensor timing, mode fields and high-speed frame hook cadence remain unverified.

## Build and verification

Run `python build.py` here with Python 3.12, keystone-engine, unicorn and
capstone. Outputs are `dist/UNIV.zip` and `dist/manifest.json`. That manifest
lists all 236 format/quality/driver/area combinations. The 100 video templates omit the
unused GCSV headers. The shared sample ring holds 105 seconds of unwritten
gyro and IBIS data. Keep test clips well below that limit.

Run `python verify_ids.py` with a sibling lumix-s9-mod checkout and local
FW 0210 P05/P06 images to check all 100 MOV, MP4 and Lite menu and encoder records,
timing rows, and representative crop paths. The local ARM64 tests use
simulated camera inputs and do not establish physical camera support.
