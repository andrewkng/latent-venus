# Latent Venus — LUMIX DC-S9 (FW 0210) · State 8 Base + SD Autostart Packs + Universal Multi-Language OSD Menu

[中文总览 (README.md)](README.md) · **English Edition** · [v1.0.9 Release Notes (CN/EN)](03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md)

![Latent Venus Banner](03_osd_firmware_pack/previews/promo_stable10_beta_zh_16x9.png)

> **Latent Venus** is a LUMIX DC-S9 (FW 0210) / Venus Engine firmware research project. The name comes from the photographic **latent image** — capabilities already present inside the camera, waiting to be developed.

> **Sibling project**: [lumix-s9-mod](https://github.com/wlxz-v/lumix-s9-mod) focuses on **100% RAM-only runtime firmware modulation** (ProRes / All-Intra unlocks, true 0% noise reduction and sharpening, custom sensor readout modes). **latent-venus** provides the **persistent State 8 flash base**, **standalone SD-card autostart packs**, and the **universal 5-tab multi-language extended OSD firmware pack** (**Latest official: `v1.0.9` — 7 files incl. external `S9FONT.BIN`, fixes T43 post-switch Live View ratio, adds second-boot Layer0 wake guard, cold-boot `S9LOG_PREV.BIN` black box and a toggleable real-status `HEX BADGE` (default OFF), while retaining the `0x0118/0x011B` NTSC safe-carrier behavior**).

> ⚠️ **Important: requires a full-featured Type-C or USB 3.0 port and a data cable; otherwise flashing will fail.**

## Latest Release: `v1.0.9` (`EN` & `CN`) — 22 Visible (23 PKG) · 5 Tabs · **7 Files**

| Edition | Archive | `S9CORE.BIN` | Zip SHA-256 |
| --- | --- | ---: | --- |
| **English UI · Latest (`v1.0.9`)** | [`03_osd_firmware_pack/S9_0210_1.0.9_EN.zip`](03_osd_firmware_pack/S9_0210_1.0.9_EN.zip) (`54,636 B`) | `41,276 B` (**`17,092 B`** soft free) | `41596c26f681b364f9947174114e49f3d8606d606d24506d9b70153ba77109b8` |
| **Chinese UI · Latest (`v1.0.9`)** | [`03_osd_firmware_pack/S9_0210_1.0.9_CN.zip`](03_osd_firmware_pack/S9_0210_1.0.9_CN.zip) (`54,489 B`) | `41,228 B` (**`17,140 B`** soft free) | `b242b2a6f9f0ffa514d902571f5a00a71d7171b8aee215797b0ee9a430aecd7e` |
| **Previous Archive (`v1.0.6`, 7 files)** | [`EN`](03_osd_firmware_pack/S9_0210_1.0.6_EN.zip) / [`CN`](03_osd_firmware_pack/S9_0210_1.0.6_CN.zip) | `38.3 KB` | Real-camera verified `0x0118/0x011B` NTSC `119.88p` carrier fix |
| **Android Base Flasher App (`v2.2.1`, Bilingual CN/EN)** | [`05_android_base_flasher/LatentVenus-BaseFlasher-2.2.1.apk`](05_android_base_flasher/LatentVenus-BaseFlasher-2.2.1.apk) (`117,967 B`) | Embedded `lv-plan/1` + 17 sectors | `f762d3eec30b01b22fe66f83276c5f05212db1c4307e48a733494d7920e202f5` |

### What Changed (`v1.0.6 → v1.0.9`, including `v1.0.7` / `v1.0.8`)
- **OSD menu title fix**: `text.title` is now **`S9 1.0.9`** (the earlier preview zip mistakenly displayed `S9 1.0.7`).
- **T43 Live View ratio fix (from `1.0.8`)**: `__ca_commit_one` invokes native `mode_reload` (`0x11C95D990`) after descriptor refresh, so switching hidden modes updates Live View geometry immediately instead of requiring a test recording.
- **Second-boot Layer0 wake guard & telemetry (from `1.0.8`)**: In-menu Layer0 ownership/attribute re-assertion, warm-replay display sync and 16 ms fake-open re-check, logging new event **`0x2E OSD_GUARD`**.
- **Cold-boot black box (`A:\S9LOG_PREV.BIN`)**: On cold boot (`boot_cnt==1`), idle-only (never while recording, menu open, or wake busy), the prior `S9LOG.BIN` is archived to `S9LOG_PREV.BIN` before overwrite, emitting RAM event **`0x07 BLACKBOX_PREV`**. Updated [`decode_s9log.py`](03_osd_firmware_pack/decode_s9log.py) decodes both files.
- **Real-status hex badge made toggleable (default OFF)**: New row 8 in `SETUP` (**`HEX BADGE`**, `OFF`/`ON`; CN `模式状态码`) draws `active:C5928:kind` at `x=684..828` (clear of `x=840` page number). Stored in `M3_EXT_FLAGS` bit8 (`0x100`), persisted to `S9MOD.CFG` (`+0x0C` 32-bit word, fully compatible with existing 28 B configs where bit8 defaults 0); auto-paged 6 rows per page.
- **Retained `v1.0.6` real-camera verified `0x0118/0x011B` NTSC fix** (`0x00FB` safe carrier, `FHD 100p` HUD, actual `119.88p` clips). Full details: [`RELEASE_NOTES_1.0.9.md`](03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md).

### What Changed (`v1.0.3 → v1.0.5`)
- **External font container `S9F1` (`v1.0.4`)**: Moves CJK glyphs to shared `A:\S9FONT.BIN` (`20,088 B`, 193 glyphs, FNV-1a validated; 256 KiB / 2,520-glyph buffer in `S9OSDP01` tail), freeing **19.1 KiB** in `S9CORE.BIN` (`20+ KiB` soft free). Silent ASCII fallback if missing or corrupted. `S9AUTO.BIN` and State 8 are unchanged.
- **Wake pipeline hardening & ~10× speedup (`v1.0.5`, 8 fixes)**: Fixed `plane 6 → 2 → 6` false reset loop during `OSD_REFRESH` (Hesperus wake **`72` ticks / ~900ms → `11` ticks / ~84ms**), added `M3_PLANE_SENT_AT` 6-tick grace timer, stopped idle 5-slot writes in single-`Q` mode, added explicit `FW_REC_FLAG_VA` recording gate, 6/12/20ms adaptive backoff, background `S9FONT.BIN` retry (`24 × ~96ms`), 2× faster 64B `stp` FB clear, and `0x06/0x2B/0x2C` events in `decode_s9log.py`.

### Included from `v1.0.1 → v1.0.3`
- **Photo electronic shutter `1/16000s` (`0x011C SS16K`, 17-site root-cause fix)**: Added standalone toggle on `QUALITY` row 6. Expands the 4 BetterS9 getter stubs to **17 verified P06 sites** including `UpdateTVLimit@0x11C8D1C20` (`0x11C8D1C78/CC0`) which actually writes photo cap global `0x10FA773B4`, plus `GetMaxTV_clamp`, AE solver, and TV range helpers. Verified `M 8000 → M 16000` in Hesperus v0.8.1 (real-camera capture `PENDING_CAPTURE`; switch mode dial or reboot after enabling).
- **UHS-I SDR104 enabled by default (`v1.0.2+`)**: Integrated into `S9CORE.BIN`'s SDFIX path with dual signature preflight (`dfs 0x421598` / `0x4276D0`). Hesperus returned `sdfix_done=1, sdfix_flags=0x103`.
- **Menu & font cleanup**: `PROFILES` updated `21 → 22` (16 visible video + 6 unlocks; 23 PKG payloads incl. hidden `S12`), title `S9 1.0.3`, CN 0 missing glyphs, EN pure ASCII.

### Included from `v1.0-beta → v1.0.1`
- **Power-save wake fix & wild-pointer bug fix**: Fixed `str w10, [x8, #0x3EC]` → `[x28, #0x3EC]` in `__hw_osd_display_gate`, fixed inverted `__hm_req_open` error unwinding, added 16-retry transient hook tolerance, and aligned `2xBACK`/`2xQ` watchdog state.
- **Cold/warm-boot mode inheritance**: Extended sync SD retry to `96 ms` + background retry (`32×96 ms`), queued warm-RAM fallback replay, enabled Live-View-safe warm carrier sync, and protected `M3_CARRIER_TARGET` during boot replay.
- **NTSC HFR carrier note (fixed in `v1.0.6`)**: `v1.0.1` changed `0x0118`/`0x011B` NTSC carrier to `0x0177`, which missed `0x11E3F5910` and fell back to `vmax=1760` (cannot record). **`v1.0.6` reverts both to `0x00FB`** (`FHD 100p` HUD in NTSC is expected safe-carrier behavior; actual clips record `119.88p`).
- **Toggleable binary SD ring logger**: `SETUP → SD LOG` (`OFF` by default, persisted in `S9MOD.CFG`) writes fixed `2,064 B` `A:\S9LOG.BIN` only when idle; decode with [`03_osd_firmware_pack/decode_s9log.py`](03_osd_firmware_pack/decode_s9log.py).

### Inherited Highlights (`RC37 → v1.0-beta`)
- **`RC38`**: Battery-pull-free soft-power-off wake recovery (3-hook `S9A2` self-heal + watchdogs + one-shot error backoff); C1/C2/C3 immunity via `SetRecQuality@0x11C8B65B0` hook + same-carrier bounce; full 16-slot `LUT_DRV_BASE` (`0x0C`) and `ISP_CROP` columns for true-crop `S4`/`S5`; hardware Plane `0x15` per-pixel Alpha translucent UI themes.
- **`RC39`**: Strict `[0x110000000, 0x120000000)` hook bounds, symmetric `__hm_wait` self-heal, warm-reboot stale-CB guard; P05 table-driven manual fps retention, automatic `NTSC/PAL/24Hz` & `MP4 → MOV` reconfigure, atomic rollback on carrier failure; **3.81× faster OSD draw** (`__osd_fill` `5.28×`, zero pixel diff).
- **`TEST1–TEST4`**: Rebuilt 3K/2.3K (`S6/S7/S9/S10/S22`) on the UHD 24–60p carrier family with full low-fps HEVC descriptors and `S22` 16:9→6:5 LV remap; hid duplicate `S12` (`0x010C`, kept dormant); added bit-7 force-refresh marker for manual fps changes; power-save wake button latch fix.
- **`TEST5`**: Fixed real-camera low-fps 16:9 stretch/squeeze bug (`P1058165.MOV` vs `P1058166.MOV` measured `ay/ax = 1.1812` vs `1.1877`) by NOPing **`0x11CBEA9C0`** (`b.ne → nop`, `FLAG_CODE`) in `calc_crop_wh@0x11CBE9F20` across all 6 UHD profiles; cleanly restores stock `6000×3368` on exit.
- **`RC51–RC52 → Public Beta 1.0`**: Added **4 independent HFR 100/120p modes** (`0x0118 HFR_OG`, `0x0119 HFR_CS`, `0x011A HFR_US`, `0x011B HFR_65`, IPC 834 `0x10AD/0x10AE` swap eliminating artifacts, donor carriers `251/251/251` & `375/251/251`), `__carrier_set_qual_hook` HFR isolation, `24Hz` refusal (`ST_M3_PRECHECK`, 0 writes), **resolution-sorted 3-page video menu** (`16` visible video paired regular-before-HFR + `5` unlocks = **`21` selectable items**), and kept stable refresh logic.

### Quick Start (`v1.0.9`)
1. Ensure the camera runs **FW 0210** with the **State 8** base installed (`01_state8_base/` on PC, or [`05_android_base_flasher/`](05_android_base_flasher/README.md) on Android via USB OTG).
2. Extract **one** archive: `S9_0210_1.0.9_EN.zip` (English) **or** `S9_0210_1.0.9_CN.zip` (Chinese).
3. Copy all **7 files** (`S9AUTO.BIN`, `S9CORE.BIN`, `S9MOD.PKG`, `S9MOD.CFG`, `S9GYRO.DAT`, `S9GYRO.CFG`, **`S9FONT.BIN`**) to the SD card root. Never mix with older versions or standalone `S9AUTO.BIN` packs.
4. Power off, **remove the battery for 30 seconds**, reinstall, and boot normally.
5. Default wake: **`BACK + Q`** (`SETUP → WAKE KEY` supports `BACK+Q` / `Q` / `2xBACK` / `2xQ`).
6. **Rollback**: delete the 7 SD-card files → pull the battery for 30 seconds → boot normally.

### Usage Notice: Recovering If the Menu Fails to Wake After Power Cycle

- **Likely cause**: A stock camera setting may be taking priority over / intercepting the OSD menu wake trigger. The exact conflicting setting has not yet been identified.
- **Most reliable recovery steps**:
  1. **Reset the camera to factory default settings** in the stock menu;
  2. Power off, **disconnect the USB cable**, **remove the SD card**, and **remove the battery** (wait ~30 seconds for full discharge);
  3. Reinsert the battery and **boot once without the SD card**;
  4. Power off, reinsert the SD card, switch the mode dial to **Video M mode**, and power on — the menu should wake normally.
- **Feedback welcome**: If you identify the specific stock setting or mode that causes wake failure after a power cycle, please report it via an Issue.

### Components Summary
| Directory | Purpose | Status |
| --- | --- | --- |
| `01_state8_base/` | Persistent State 8 flash base (8-step install, full rollback to State 0) | Offline 270/270 + 62/62; deployed on body |
| `02_sd_autostart_packs/prores_alli/` | Two-file SD autostart pack (ProRes & 43 All-Intra modes) | Offline 11/11 rehearsal |
| `02_sd_autostart_packs/sd_playback_fix/` | Single-file SD autostart pack fixing V60/UHS-II playback stalls (`@JimiZhou`, PR #2) | **Real-device verified 2026-12-20** |
| `02_sd_autostart_packs/arri_va_fix/` | `v1.0.6` overlay (`S9AUTO.BIN` 1,280 B, two guarded writes) enabling **live** Log View Assist for ARRI LogC3 (`@andrewkng`) | **Real-device verified 2026-12-28 (live monitoring; recording unaffected; playback still not applied)** |
| `02_sd_autostart_packs/gyro_ibis_logger/` | Standalone gyro + IBIS logger v1.7 (`@yshui1`, PR #5, MIT) | Camera-tested; co-packaged default `OFF` |
| `03_osd_firmware_pack/` | Universal 5-tab multi-language OSD (**`v1.0.9`**, **7 files** incl. `S9FONT.BIN`, 22 visible / 23 PKG, T43 LV fix, Layer0 wake guard, `S9LOG_PREV.BIN` black box, toggleable `HEX BADGE`, 4 HFR, SDR104, 17-site `1/16000s`) | **Offline suites PASS / `0x0118/0x011B` real-camera PASS / v1.0.9 real-camera PENDING** |
| `04_osd_developer_docs/` | 12 mirrored upstream manuals (2026-12-16 baseline) | Reference mirror |
| `05_android_base_flasher/` | Standalone Android USB OTG base flasher & RAM `0x9340` serial switch (`v2.2.1`) | Offline verified; real-phone OTG ongoing |

### Contributors & Acknowledgements
- **`@yshui1`** (`PR #5`, `gyro_ibis_logger` v1.7, MIT) · **`@blink1xxxx1`** (`lumix-s9-mod` PR #4, true 14-bit RAW photo `S18`) · **`@JimiZhou`** (`PR #2`, `sd_playback_fix`, merged by `@scope-mobile`) · **BetterS9 `fw_0210.h`** (4 original `1/16000s` getter stub refs; expanded to 17 sites in `v1.0.3`) · **`hesperus-emulator`** (`v0.8.1`, `GPL-3.0-or-later`) · **`@wlxz-v`** (maintainer).

### Portability
Zero absolute paths are used anywhere in this repository. All links and commands are relative to the repository root.
