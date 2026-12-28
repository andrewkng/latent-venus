# arri_va_fix · ARRI LogC3 实时 Log View Assist（DC-S9 MC8259 FW 0210）

> 本包文档以英文为主，欢迎维护者按仓库体例翻译或改写。
> This pack's documentation is written in English; a maintainer is welcome to
> translate or rewrite it to match the repository's house style.

## 摘要（中文）

State 8 底座 + OSD `v1.0.6` 已经能录 ARRI LogC3（Photo Style id `0x25`），但
**Log View Assist 对 ARRI 不生效**：开关会被固件改回关闭，画面始终是平的，而
V-Log 一切正常。本包在 `v1.0.6` 的 `S9AUTO.BIN` 体尾追加一个带前置校验的写入块，
改两个字就让**实时监看**的 View Assist 对 ARRI LogC3 工作，已在真机验证；录制经
ffprobe 对比确认未受影响。

两处写入都先读目标字、与原厂编码比对，不符就整处跳过 —— 最坏情况是空转，不会
把固件写坏。**仅在 FW 0210 上测过。**

**已知限制（未解决）**：回放模式的 View Assist 对 ARRI 片段仍然不生效（V-Log 片段
正常）。详见下文 *Known limitations*。

---

## 1. What this does

The State 8 base plus the `v1.0.6` OSD pack already record **ARRI LogC3**
(Photo Style id `0x25`). What does not work on them is **Log View Assist for
ARRI**: the LUT View Assist toggle does not hold — the firmware writes it back
off — and the monitor preview stays flat. V-Log users get a corrected preview
from the same engine.

This pack adds **two guarded 4-byte writes** that make **live** View Assist
apply to ARRI LogC3. Both were found by disassembling the running firmware and
both are verified on a physical DC-S9.

**Scope: live monitoring only.** See *Known limitations* before using it.

## 2. Delivery (`sd_root/`) — this is an overlay, not a standalone pack

Unlike [`sd_playback_fix`](../sd_playback_fix/README.md), this pack does **not**
ship a self-contained loader. Its `S9AUTO.BIN` **is** the `v1.0.6` OSD loader
with a block appended, so the other six files must still come from the OSD pack:

- [`sd_root/S9AUTO.BIN`](sd_root/S9AUTO.BIN) — replaces the `S9AUTO.BIN` from
  `S9_0210_1.0.6_EN.zip` / `S9_0210_1.0.6_CN.zip`.
- `S9CORE.BIN`, `S9MOD.PKG`, `S9MOD.CFG`, `S9GYRO.DAT`, `S9GYRO.CFG`,
  `S9FONT.BIN` — unchanged, from that same archive.

Exact byte counts, FNV-1a32 and SHA-256 are in
[build_manifest.json](build_manifest.json). The base `S9AUTO.BIN` is
byte-identical in the EN and CN `v1.0.6` archives
(`sha256 068fcbf9…1536`), so either may be used as the build base.

## 3. The two writes

| VA | Stock | Patched | Instruction |
| --- | --- | --- | --- |
| `0x11C56AC84` | `0x540001C1` | `0xD503201F` | `b.ne #0x11C56ACBC` → `nop` |
| `0x11C8D8EC0` | `0x51002800` | `0x14000008` | `sub w0, w0, #0xa` → `b #0x11C8D8EE0` |

### 3.1 `0x11C56AC84` — remove the ARRI early-return in `PRED_A`

`PRED_A @ 0x11C56AC60` is the View Assist applicability predicate that gates
setting byte `state[0x285]`:

```asm
0x11C56AC60: stp   x19, x30, [sp, #-0x10]!
0x11C56AC64: adrp  x0, #0x11C56A000
0x11C56AC68: ldr   x19, [x0, #0xcd8]
0x11C56AC6C: add   x19, x19, #4, lsl #12
0x11C56AC70: ldrb  w0, [x19, #0x274]      ; ps_id
0x11C56AC74: cmp   w0, #9
0x11C56AC78: b.eq  #0x11C56ACBC           ; ps 9        -> return 0
0x11C56AC7C: bl    #0x11C8D8F50           ; is_ARRI(ps_id)
0x11C56AC80: tst   w0, #0xff
0x11C56AC84: b.ne  #0x11C56ACBC           ; *** ARRI     -> return 0  <-- patched ***
0x11C56AC88: ldrb  w1, [x19, #0x274]
0x11C56AC8C: cmp   w1, #0xa
0x11C56AC90: cset  w0, eq
0x11C56AC94: cmp   w1, #0x23
0x11C56AC98: csinc w0, w0, wzr, ne
0x11C56AC9C: cbz   w0, #0x11C56ACC8       ; not 0x0A / 0x23 -> return 1
0x11C56ACA0: ldrb  w1, [x19, #0x29b]      ; 0x0A / 0x23: honour only if a
0x11C56ACA4: cmp   w1, #0x29              ;   LUT slot is actually assigned
0x11C56ACA8: b.ne  #0x11C56ACC0           ;   (0x29 = "none assigned")
0x11C56ACAC: ldrb  w0, [x19, #0x29c]
0x11C56ACB0: cmp   w0, #0x29
0x11C56ACB4: cset  w0, ne
0x11C56ACB8: b     #0x11C56ACC0
0x11C56ACBC: mov   w0, #0                 ; return 0
0x11C56ACC0: ldp   x19, x30, [sp], #0x10
0x11C56ACC4: ret
0x11C56ACC8: mov   w0, #1                 ; return 1
0x11C56ACCC: ldp   x19, x30, [sp], #0x10
0x11C56ACD0: ret
```

**Polarity, read off the callers rather than assumed.** At `0x11C56C0DC`:

```asm
0x11C56C0D8: ldrb  w21, [x20, #0x11]   ; the user's stored setting
0x11C56C0DC: bl    #0x11C56AC60        ; PRED_A
0x11C56C0E0: tst   w0, #0xff
0x11C56C0E4: csel  w21, w21, w22, ne   ; TRUE -> keep the user's setting
                                       ; FALSE -> override with the default
0x11C56C0E8: strb  w21, [x19, #0x285]
```

and at `0x11C56F978`:

```asm
0x11C56F978: bl    #0x11C56AC60        ; PRED_A
0x11C56F97C: tst   w0, #0xff
0x11C56F980: b.eq  #0x11C56F948        ; FALSE -> skip the action
```

So **TRUE = honour / enable, FALSE = force off**. Returning 0 for ARRI is
exactly why the toggle would not hold: the stored setting was overwritten with
the default on every pass. With the `b.ne` NOPed, ARRI falls through; it is
neither `0x0A` nor `0x23`, so `cbz w0` routes it to `0x11C56ACC8`
(`mov w0, #1`) and it returns TRUE like any ordinary photo style. **The `0x23`
special case is preserved** — no second word is needed for it.

### 3.2 `0x11C8D8EC0` — repoint `isVLogPair` at `isLogOrARRI`

`isVLogPair` is a four-instruction leaf that is true only for `0x0A` / `0x0B`,
and `isLogOrARRI`, 0x20 bytes later, already covers ARRI:

```asm
; isVLogPair @ 0x11C8D8EC0  -- true for 0x0A, 0x0B
0x11C8D8EC0: sub   w0, w0, #0xa        ; <-- patched to b #0x11C8D8EE0
0x11C8D8EC4: cmp   w0, #2
0x11C8D8EC8: cset  w0, lo
0x11C8D8ECC: ret

; isLogOrARRI @ 0x11C8D8EE0 -- true for 0x0A, 0x0B, 0x25 (ARRI), 0x30
0x11C8D8EE0: and   w1, w0, #0xff
0x11C8D8EE4: sub   w0, w1, #0xa
0x11C8D8EE8: cmp   w0, #1
0x11C8D8EEC: mov   w0, #1
0x11C8D8EF0: b.ls  #0x11C8D8F04
0x11C8D8EF4: cmp   w1, #0x25           ; ARRI LogC3
0x11C8D8EF8: b.eq  #0x11C8D8F04
0x11C8D8EFC: cmp   w1, #0x30           ; Mono HLG
0x11C8D8F00: cset  w0, eq
0x11C8D8F04: ret
```

Overwriting the first instruction of `isVLogPair` with a tail jump into
`isLogOrARRI` routes ARRI down the V-Log path at **all 103 `isVLogPair` call
sites** at once, which is what actually engages the View Assist LUT engine.

**Both writes are required.** With `0x11C56AC84` alone the toggle holds but the
preview stays flat; the LUT engine is only reached once ARRI is classified as
log at the call sites.

## 4. Safety

- **Guarded writes.** Each write reads its target word and compares it against
  the expected stock encoding first; on mismatch that write is skipped
  entirely. A firmware whose words differ is left untouched — the worst case is
  a silent no-op, never a half-applied patch. This also makes re-running on an
  already-patched image a no-op.
- **No relocation.** The block is appended at body offset `0x46C` and reached by
  retargeting the single `b #0x400` at body offset `0x354`; it rejoins with its
  own `b #0x400`. The stock body is byte-identical apart from that one branch,
  so none of the loader's 269 original instructions move and no PC-relative
  operand is re-encoded. (An earlier insert-at-offset-`4` technique that
  relocated the whole body clobbered the loader's own `x0`/`x1` boot parameters
  and regressed the camera; this one was exercised on the body repeatedly
  without a single technique-caused fault.)
- **Cache maintenance.** Every applied write is followed by
  `dc cvac` / `dsb sy` / `ic ivau` / `dsb sy` / `isb`.
- **RAM only.** Nothing is written to flash or EEPROM. Removing the card's
  `S9AUTO.BIN` stops the patch being re-applied.
- **Photo Style list is not disturbed.** Earlier menu-visibility experiments
  reached a firmware path at `0x11C570640` that overwrites the active Photo
  Style id when both LUT slots read `0x29` ("none assigned"), which removed ARRI
  LogC3 from the list. Neither of these two writes touches it, and ARRI LogC3
  stayed in the list throughout testing.

## 5. SD card use and rollback

1. Confirm the body is on **FW 0210** with the **State 8** base installed.
2. Copy all seven files from `S9_0210_1.0.6_EN.zip` (or `_CN.zip`) to the card
   root, then **replace `S9AUTO.BIN`** with [`sd_root/S9AUTO.BIN`](sd_root/S9AUTO.BIN).
3. Power off, **remove the battery for 30 seconds**, reinstall, boot normally.
4. Set Photo Style to **ARRI LogC3**, select a LUT under Log View Assist — either
   `Vlog_709` or one you have loaded; see limitation 1 on the built-in `ARRI 709`
   profile — and turn **LUT View Assist (Monitor) = ON**.
5. **Rollback**: restore the stock `S9AUTO.BIN` from the archive (or delete the
   seven files) → pull the battery for 30 seconds → boot normally.

> **Testing note.** A RAM-resident patch **survives a normal power-off**. A
> battery pull of roughly 10 seconds is required between builds; otherwise the
> previous build is still live and any "clean baseline" reading is contaminated.
> Several earlier conclusions in this investigation had to be thrown out for
> exactly this reason.

## 6. Build and verify

```powershell
# Deterministically rebuild sd_root/S9AUTO.BIN and build_manifest.json
python -X utf8 "./02_sd_autostart_packs/arri_va_fix/src/build_pack.py"

# Run the 8 offline contract + ARM64 rehearsal tests
python -X utf8 "./02_sd_autostart_packs/arri_va_fix/tests/test_arri_va_fix_pack.py"
```

The base `S9AUTO.BIN` is read out of the repository's own `v1.0.6` archive and
its SHA-256 is checked, so the build needs no external input and the output is
asserted byte-identical to the binary that was tested on the camera
(`sha256 9fb5bcfd…0f61b`, FNV-1a32 `0x55FAB0EE`, 1280 B / body 1264 B).

### Verification record

- **Offline (8/8 pass)**: deterministic rebuild matches the shipped binary and
  the manifest hashes; `S9C1` header self-consistent and body within the
  `0x7E0` budget; the stock body differs only inside the 4-byte hook (data
  region `0x434..0x46C` included in the check); the appended block contains no
  `svc` and no `adrp`, one `str` and one `ic ivau` per write, and ends in a
  branch; `kit.s9mod.a64sim` rehearsal of the block shows both writes applied
  when the stock words match, **zero writes for a site whose word does not
  match** (without affecting the other site), and a no-op re-run against an
  already-patched image.
- **Real camera, DC-S9 FW 0210, 2026-12-28**: with Photo Style = ARRI LogC3, a
  LUT selected under Log View Assist, and LUT View Assist (Monitor) ON, **the
  preview is corrected**. With neither write the toggle reverts to off; with only
  `0x11C56AC84` the toggle holds but the preview stays flat.
- **Recording unaffected**: clips shot either side of the deploy were compared
  with `ffprobe` and are identical — `P1020730` (pre-patch) and `P1020736` /
  `P1020738` (post-patch) all report `bt2020nc` / `arib-std-b67` / `bt2020`.
  ARRI `.MOV` clips still carry `<CaptureGamma>ARRI LogC3</CaptureGamma>`. No
  LUT is baked in; View Assist stays monitor-only.
  (`.MP4` recordings carry no Panasonic metadata XML at all — that is inherent
  to the format on this body and predates any patching.)

## 7. Known limitations

All of these are **open** and stated here rather than worked around.

1. **The built-in `ARRI 709` LUT profile does not hold** — selecting it reverts
   to `Vlog_709`. This is **pre-existing stock behaviour**: it was observed on
   clean unpatched firmware, and again on this two-write build (card MD5
   `3f6d7133`, after a battery pull). These two writes **neither cause nor fix
   it**, and built-in LUT profile selection is out of scope for this patch. Live
   View Assist works on ARRI LogC3 with whichever LUT *does* hold — `Vlog_709`
   or a user-loaded LUT.
2. **Playback-mode View Assist is still not applied to ARRI clips**, although it
   is for V-Log clips. This pack covers **live monitoring only**. The cause has
   been **identified**, and it is in the clip rather than in the firmware:
   playback decides from the Photo Style tag recorded in each clip's MakerNote,
   tag `0x89` — V-Log `0x11` gets the LUT, ARRI `0x17` does not. That is why no
   firmware-side playback gate was locatable over CDC. Evidence: a clip with
   **only** that tag changed (`P1020745`) applies the LUT in playback, while a
   clip carrying all the candidate edits (`P1020743`) does **not** — so the tag
   alone is determinative, and at least one of the other edits independently
   breaks playback. Identified, not fully characterised.
   Editing recorded clips is **not** a recommended workaround: it rewrites
   footage and leaves the file self-contradictory, since the MOV
   `CaptureGamma` field would still read `ARRI LogC3` while the MakerNote
   claimed V-Log. It is given here as the mechanism, not as a fix.
3. **FW 0210 only.** The expected-value guards mean the writes no-op on any
   firmware whose words differ, but no other firmware has been tried.
4. **Mono HLG (`0x30`) is also routed down the V-Log path** by the second write,
   since `isLogOrARRI` covers it too. Narrowing this would mean retargeting only
   the individual display-path `bl isVLogPair` sites instead of the function
   itself (103 sites in total).
