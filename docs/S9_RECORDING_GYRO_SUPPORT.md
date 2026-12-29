# LUMIX DC-S9 recording formats and gyro support

**Baseline:** FW 0210, latent-venus `8ee4dc0`, standalone logger 1.7, S35 experiments and RC37. This is the inventory before UNIV. See the [UNIV prototype](../02_sd_autostart_packs/gyro_ibis_logger/experiments/universal/README.md) for subsequent work.

**Camera** means a recording and a combined gyro/IBIS JSONL were observed. **Offline** means the code path exists and was exercised in emulation. **Raw** means GCSV or separate files only. **Open** means no dedicated combined profile. A dash means the camera does not offer that combination. No status guarantees calibrated rolling shutter or synchronization.

## UNIV experimental update

The baseline below predates UNIV. The [expanded stock video build](../02_sd_autostart_packs/gyro_ibis_logger/experiments/universal/README.md) has offline coverage for 100 quality IDs (78 MOV, 14 MP4, 8 MP4 Lite), 236 format/ID/driver/area combinations and 100 capture profiles. It includes FULL and APS-C UHD, C4K and FHD, APS-C 3.3K, full-frame 6K and 5.9K, Lite 3840×2560 and Pixel/Pixel where mapped through 59.94p. Only synchronized combined JSONL is written. The same UNIV package now detects 14 experimental MOV S&Q capture/playback pairs (158 additional combinations) in simulation and monitors three firmware rectangles per frame. The offline geometry tool accepts measured per-frame rectangles or a linear Live Cropping approximation. Automatic EIS and Live Cropping correction and modified video modes remain outside the default pack. No UNIV mode has camera validation yet.

## Stock MOV

Rates are actual progressive recording rates, rounded as in the menu. In 59.94 Hz mode, 24/30/48/60 mean 23.98/29.97/47.95/59.94. In Cinema mode, 24 and 48 are exact. See [Panasonic's operating instructions, pp. 125–130](https://www.help.na.panasonic.com/wp-content/uploads/2024/06/DCS9_DVQP3138ZA_ENG.pdf#page=125).

| Raster | Aspect | 23.98 | 24 | 25 | 29.97 | 47.95 | 48 | 50 | 59.94 | 100 | 119.88 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6K OG 5952×3968 | 3:2 | Camera | Open | Open | Camera | — | — | — | — | — | — |
| 6K 5952×3136 | 17:9 | Open | Open | Open | Open | — | — | — | — | — | — |
| 5.9K 5888×3312 | 16:9 | Open | Open | Open | Open | — | — | — | — | — | — |
| 3.3K 3328×2496 | 4:3 | Open | Open | Open | Open | Open | Open | Open | — | — | — |
| C4K 4096×2160 | 17:9 | Open | Open | Open | Open | Open | Open | Open | Open | — | — |
| UHD 3840×2160 | 16:9 | Offline¹ | Open | Open | Open | Open | Open | Open | Open | — | — |
| FHD 1920×1080 | 16:9 | Open | Open | Open | Open | Open | Open | Open | Open | Open | Open |

¹ `4K24` assumes a 5952×3348 full-area crop and 20.3 ms at 23.98p. The 6000×3368 firmware crop observed on another path is in a different geometry context. Verify the active field of view before reusing either value. The existing `AUTO` selector uses cadence alone and can mislabel another size. FULL, APS-C and pixel/pixel can have the same output raster but need different metadata.

| MOV quality | Codec and sampling, all 10-bit Long GOP | Nominal Mbps |
|---|---|---|
| Both 6K sizes and 5.9K | HEVC 4:2:0 | 200 |
| 3.3K, C4K and UHD up to 29.97 | AVC 4:2:2 or HEVC 4:2:0 | 150 |
| 3.3K, C4K and UHD from 47.95 | AVC 4:2:2 or HEVC 4:2:0 | 200 |
| FHD up to 59.94 | AVC 4:2:2 or HEVC 4:2:0 | 100 |
| FHD 100/119.88 | AVC 4:2:2 or HEVC 4:2:0 | 150 |

## Stock MP4, MP4 Lite and special recording

These entries were **Open** before UNIV. See the experimental update above for offline coverage. All MP4 entries use 4:2:0.

| Format | Raster | Rates | Codec | Mbps |
|---|---|---|---|---|
| MP4 Lite | 3840×2560 | 25, 29.97 | HEVC 10-bit | 50 |
| MP4 Lite | 3840×2160 | 50, 59.94 | HEVC 10-bit | 50 |
| MP4 Lite | 1920×1080 | 100, 119.88 | HEVC 10-bit | 24 |
| MP4 Lite | 1920×1080 | 50, 59.94 | HEVC 10-bit | 16 |
| MP4 UHD | 3840×2160 | 50, 59.94 | HEVC 10-bit | 100 |
| MP4 UHD | 3840×2160 | 23.98, 25, 29.97 | HEVC 10-bit | 72 |
| MP4 UHD | 3840×2160 | 23.98, 25, 29.97 | AVC 8-bit | 100 |
| MP4 FHD | 1920×1080 | 50, 59.94 | AVC 8-bit | 28 |
| MP4 FHD | 1920×1080 | 25, 29.97 | AVC 8-bit | 20 |
| MP4 FHD | 1920×1080 | 23.98 | AVC 8-bit | 24 |

Slow & Quick can capture up to 60 fps for C4K/UHD and 180 fps for FHD. Capture and playback clocks must be tracked separately. Live Cropping and electronic stabilization need dynamic geometry. See [Panasonic, pp. 395–398 and 428 onward](https://www.help.na.panasonic.com/wp-content/uploads/2024/06/DCS9_DVQP3138ZA_ENG.pdf#page=395).

## Standalone modified formats

| Mode | Output | Combined JSONL observed on camera | Additional implemented rates, offline |
|---|---|---|---|
| 6K65 | 4768×3968 | 29.97 | 23.98 |
| A443 | 4096×3072 | 23.98, 47.95 | 24, 48 |
| A465 | 3680×3072 | — | 23.98, 24, 47.95, 48 |
| B443 | 4096×3072 | — | 23.98, 24, 25, 29.97, 47.95, 48, 50 |
| B465, S35 | 3680×3072 | — | 23.98, 24, 25, 29.97, 47.95, 48, 50 |
| B465, full height | 4768×3968 | — | 23.98, 24, 25, 29.97 |
| 4KOG60 | 3840×2160 AVC 4:2:2 | — | Raw GCSV + IBS at 59.94 |

The [S35 builds](../02_sd_autostart_packs/gyro_ibis_logger/experiments/s35/README.md) use the native 3.3K APS-C HEVC menu. B465 also accepts 6K 3:2 FULL. Both are 12-bit sensor paths into 10-bit MOVs. A443 has produced both a skipped log and excess tail records. A successful patch check alone does not verify 1:1 sampling. Earlier 11-bit and 6K-derived prototypes were superseded.

| Readout | Target area, approximate | Readout estimate |
|---|---|---|
| 6K 3:2 | 35.6×23.7 mm | 25 ms |
| Full-height 6:5 | 28.5×23.7 mm | 25 ms |
| S35 4:3 | 24.5×18.4 mm | 19.2–20 ms |
| S35 6:5 | 22.0×18.4 mm | 19.2–20 ms |

The S35 estimate uses 3072 lines and a 96 MHz clock. HMAX 616 gives 19.712 ms at 23.98/29.97/47.95, 625 gives 20 ms at 24/48, and 600 gives 19.2 ms at 25/50. These assume the low-rate output retains the corresponding sensor scan timing.

## RC37 OSD and codec extensions

The following are **Raw** gyro profiles advertised in the [RC37 package](../03_osd_firmware_pack/S9_0210_B_RC37_EN.zip). Rate labels are nominal and do not imply testing of every combination. See [release notes](../03_osd_firmware_pack/RELEASE_NOTES_B_RC37.md).

| Profile | Raster | Aspect | Advertised rates |
|---|---|---|---|
| S2 CinemaScope | 5952×2512 | 2.37:1 | 24–30 |
| S4 CinemaScope | 3840×1600 or 4096×1728 | 2.40:1 or 2.37:1 | 24–60 |
| S5 XPan | 3840×1440 | 8:3 | 48–60 |
| S6 Open Gate | 2880×1920 | 3:2 | 48–60 |
| S7 Open Gate | 2976×1984 | 3:2 | 48–60 |
| S8 Open Gate | 1920×1280 | 3:2 | 100/120 |
| S9 CinemaScope | 2880×1152 | 5:2 | 100/120 |
| S10 UltraScope | 2880×960 | 3:1 | 100/120 |
| S12 Open Gate | 2880×1920 | 3:2 | 100 |
| S14 full-width AVC 4:2:2 | 3840×2160 | 16:9 | 50/60 |
| S21 full height | 4608×3840 | 6:5 | 24–30 |
| S22 binned | 2304×1920 | 6:5 | 100 PAL |
| S23 binned | 1536×1280 | 6:5 | 100/120 |

The [ProRes and 43-entry All-Intra unlock](../02_sd_autostart_packs/prores_alli/README.md) is a separate experimental package with no dedicated combined JSONL profile. Do not mix standalone loaders with the OSD pack.

## Detection and validation plan

| Driver | Active dimensions | ADC | Typical use |
|---|---|---|---|
| 0x01 | 6064×4040 | 12 | Full-frame high-resolution and low-rate UHD |
| 0x0C | 6064×2360 | 11 | Full-width widescreen |
| 0x0D | 4160×2772 or modified 4160×3072 | 12 | Anamorphic / S35 |
| 0x0E | 4160×2320 | 12 | High-rate cropped UHD/C4K |
| 0x0F | 4160×2772 | 11 | Earlier high-speed experiments |
| 0x08 / 0x09 | 3032×2012 | 12 / 11 | Binned readouts |

The [standard logger](../02_sd_autostart_packs/gyro_ibis_logger/README.md) offers CHECK, GCSV, 6K30, 4K24, AUTO, 6KOG, 6K65 and 4KOG60. CHECK records nothing. GCSV is gyro-only. AUTO covers two fixed profiles. The other modes are described above.

1. Verify full-area UHD Cinema 24, UHD NTSC and 6K OG at identical cadences. Test area changes, missed starts and MOV/JSONL length.
2. Add APS-C UHD, C4K, 3.3K, 5.9K, 6K 17:9 and MP4 Lite after checking crop and timing.
3. Validate FHD, MP4, custom crops, high-speed readouts and codec unlocks separately.
4. Treat S&Q and dynamic stabilization as separate timing and geometry problems.
