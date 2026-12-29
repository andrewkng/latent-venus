# S35 via the native 3.3K anamorphic menu · 12-bit sensor only

These experimental SD packs require a DC-S9 on FW 0210 with the State 8 base.
Select one pack per card. Both sensor paths use 12-bit readout settings and
record 10-bit HEVC 4:2:0 MOV files. The normal logger release stays unchanged.

| Pack | Camera selection | Output | Expected status |
| --- | --- | --- | --- |
| B465 | 6K 3:2 FULL | 4768×3968 full-height 6:5 | 118 of 118 |
| B465 | 3.3K 4:3 APS-C | 3680×3072 S35 6:5 | 118 of 118 |
| B443 | 3.3K 4:3 APS-C | 4096×3072 S35 4:3 | 97 of 97 |

B465 installs both 6:5 modes together. Change recording quality and image
area in the camera between clips. No file replacement is needed to switch.
Select the **420/10-L** entry for each rate. The stock menu can still show
5952×3968 or 3328×2496. Use only the indicated modes while the pack is loaded.

| System frequency | 3.3K APS-C menu | 6K FULL menu | Recorded rates |
| --- | --- | --- | --- |
| 59.94 Hz | 24p, 30p, 48p | 24p, 30p | 23.98, 29.97, 47.95 |
| 50.00 Hz | 25p, 50p | 25p | 25, 50 |
| 24.00 Hz | 24p, 48p | 24p | 24, 48 |

The S35 active target is 4160×3072, cropped by 32 or 240 columns on each
side. The 6:5 widths are approximate because of the encoder alignment.
No desqueeze is applied to the recording. Preview framing remains unverified.

## Build

From this directory with Python 3.12, keystone-engine, unicorn and capstone,
run one of the following commands. Each process assembles the pack and runs
emulated startup and recording tests before writing the archive.

```powershell
python build.py B465
python build.py B443
```

The ZIP and manifest are under `dist/<mode>/`. These are local build outputs.
Add `--diagnostic` to include the logger's latest frame count, rate decision,
start and IBIS sample count in S9GYRO.TXT. Diagnostic builds use a separate
output folder.

## Validation status

B443 and B465 have been tested in emulation only. The earlier A443 pack
recorded 4096×3072 at 23.98 and 47.95 on camera. A465 is untested on camera.
These earlier builds only target 23.98, 24, 47.95 and 48, with 82 and 83
changed firmware words respectively. Native 6K65 has separate test history
in the [logger README](../../README.md). Combined mode selection, physical
sensor coverage and the new rates need camera verification.

The logger writes one combined JSONL per synchronized clip. No raw fallback
is written. A443 testing included one missing log and logs with trailing
records beyond the MOV frame count. Check the MOV duration and timestamps
before relying on the sidecar. B builds reserve 138 seconds of ring capacity
for gyro and IBIS. Keep early tests short and wait for card writes to finish.

## Camera test

1. Use a spare card after the [stock memory check](../../README.md). Keep a clean
   card for recovery. First shoot a fixed 6K open-gate reference with a detailed
   flat chart. Lock focus and focal length. Disable electronic stabilization,
   IBIS, digital zoom, S&Q and desqueeze for the geometry comparison.
2. Select **MOV** and the recording quality and image area listed above. See the [Panasonic DC-S9 manual](https://www.help.na.panasonic.com/wp-content/uploads/2024/06/DCS9_DVQP3138ZA_ENG.pdf).
   Avoid Pixel/Pixel, 4:2:2 and other formats while installed. The shared 0x0D
   descriptor and 3.3K geometry can affect untested modes.
3. Power down, remove the battery for 30 seconds and extract all three files
   at the card root. Replace them as a set. Cold start between packs. Wait
   15 seconds for startup. If the image is stable record a short clip, then
   wait for writes to finish. Check S9GYRO.TXT for the mode and count above.
4. Stop on refusal, hangs, torn lines, bad colors or a corrupt recording. Power
   down, remove the battery for 30 seconds and restart without the test card.
   Do not use for irreplaceable recordings.

Run `python compare48.py reference6K.MOV test.MOV` for S35 framing checks
with NumPy, ffmpeg and ffprobe installed. Inspect the edges and fine detail for
resampling and missing lines. For B465, record both image areas at the same
rate and confirm that the JSONL header and crop change with each MOV.

## Firmware findings

The NTSC 3.3K records at 0x11E3CEB28/40 use slot 43. Cinema records at
0x11E3CE4E0/F8 use slot 44. Both select driver 13. The startup code checks
both entries, the pointer to 0x11E3F5098 and its 12-bit field before applying
the transaction. The descriptor height parameters change from 2800/2814/2772/2848
to 3100/3114/3072/3148. Driver 13's own vertical start at 0x11CCC3C10 changes
from 693 to 543 to preserve the inferred midpoint. Neither LUT entry changes.

The reduced blanking margin is the main open issue. Stock HMAX/VMAX remains
616/3250 for 47.95 and 625/3200 for 48. Relative to the inferred 3148-line
minimum, only 102 or 52 lines remain. The stock timing parameter ws5 is 220.
Its hardware constraint is unresolved. The scan estimates assume a 96 MHz
clock and that low recording rates retain the high-rate scan. A successful
RAM status cannot prove the sensor transmitted all rows.

The B builds also cover 29.97 and PAL using slots 41 and 42. Estimated
S35 readouts are 19.712 ms at 23.98/29.97/47.95, 20 ms at 24/48, and
19.2 ms at 25/50. Full height uses the existing 25 ms estimate.

B465 snapshots the active sensor driver at the first frame in each queue
entry. P06 copies the sensor record to 0x10FA6DB28, with the driver at
offset 0x14. The logger combines the sampled driver (13 or 1) with measured
cadence. An unknown driver or unsupported rate skips the sidecar. The full
height tile columns occupy a separate cache line at 0x11E675F80.

## Optional firmware verification

The build uses checked-in plans. Regeneration and deeper verification also
require a sibling `lumix-s9-mod` checkout at
`26bce1250795d84c7d5a0e91645408ca80737c23` with local FW 0210 P05, P06 and
P09 images. Run `python plan_ana.py` and `python plan_ana.py --extra` to
compare stdout with plans_ana.json and extra_rates.json. Build A443, A465,
B443 and B465 separately, then run `python verify_ana.py`. This checks the
crop paths, register queues, UHD isolation, word lists and ZIP contents.
It cannot verify physical sensor transfers or hardware encoding.
