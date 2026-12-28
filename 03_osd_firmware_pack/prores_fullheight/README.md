# ProRes LT for DC-S9 firmware 2.1

Optional build for State 8 and OSD 1.0.6. It adds a separate QUALITY toggle
and updates gyro AUTO metadata on the SD card. The release archives and boot
installer stay unchanged.

**ProRes LT is off by default.** At 59.94 Hz, leave VIDEO on stock.
From live view, hold **Back** and tap **Q** (the default wake shortcut).
Under **QUALITY**, enable **ProRes & All-I** and **ProRes LT** directly below it.
Use a shutter half-press to commit each pending change and reopen the menu
with the wake shortcut. The first switch provides the ProRes menu and the
second adds LT. Keep both on for LT recording.

Choose **ProRes LT** under **Rec. File Format**, then select a full-height
23.98p mode in **Rec Quality**.
Live view pairs ProRes LT with the Rec Quality badge (e.g. 6:5).
Time estimates use the original rates. Regular ProRes retains Standard and HQ.

| Badge | Recorded pixels | Estimated video Mbps |
| --- | ---: | ---: |
| 6K | 5952 × 3968 | 942 |
| 6:5 | 3840 × 3200 | 490 |
| C4K | 4096 × 2736 | 447 |
| 4:3 | 3840 × 2880 | 441 |
| UHD | 3840 × 2560 | 392 |

C4K and 6:5 recorded on camera. The other three modes still need camera
tests. Rates scale from a 6:5 clip by pixel count. The 6K estimate exceeds
the V90 minimum. Test it last.

For gyro logging, set `MODE=AUTO` in `S9GYRO.CFG`. A 6:5 test produced
continuous 500 Hz samples with a 4768 × 3968 crop. The 25 ms readout
is estimated. Precise sync remains unverified.

## Build and test

Requires Python 3.10+, Clang for AArch64, llvm-readobj, llvm-objcopy
and Unicorn 2 for tests. Run from this directory. The builder verifies
the release archive and writes seven files to a new directory.

```sh
python -B test_package.py
python -B build.py out --language EN  # or CN
```

Back up the card’s mod files. Select MOV before changing packages.
On 1.0.6 with the same language, copy `S9MOD.PKG`, `S9GYRO.DAT` and the
fresh `S9MOD.CFG`. QUALITY settings are stored by row position, so an old
config could enable the wrong features. Reapply your settings after a cold
boot with USB disconnected. Keep your existing `S9GYRO.CFG`.
Wait 15 seconds, record a short clip and wait 30 seconds before USB.
Verify LT (`apcs`), dimensions, audio, gyro and framing after restart.
Stop on errors. Return to MOV and disable ProRes LT before S2 or S21.
To roll back, power down, restore the backup and cold boot.
