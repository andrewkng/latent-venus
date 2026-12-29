# -*- coding: utf-8 -*-
"""仅记录模式需要的代码 / the code only the logging modes need, loaded behind the per-mode pages (never in CHECK mode).

  video   MODE=4KOG60 and 6K65, once at start: every firmware word of the video mode must hold its stock value, or none is written.
          6K65 then also changes the frame size in both 6K pages; without the video mode they stay as for 6KOG.
  page    before a clip is written: selects the JSONL page that fits its measured frame rate.
  status  the same two modes: their lines in A:\\S9GYRO.TXT.
  one     inside the logger's writer, before its first file: a clip that gets a JSONL gets only that; the others GCSV + IBS.
The first three expect x19 = state; page and status also x21 = control page.  one runs with the writer's registers.
"""
from __future__ import annotations

import functools

import layout as L
from s9auto_gyro import _bytes, assemble, mov64

g = L.g

V_APPLIED, V_REFUSED, V_FAILED = 1, 2, 3
LINES = {
    "og60": "4K open gate 59.94p: ",
    "full65": "6K full height 6:5, 4768x3968: ",
    "applied": "applied, %u of %u firmware words in place now\r\n",
    "refused": "NOT applied, nothing changed: %u of %u words are not stock, first 1%08x = %08x%08x\r\n",
    "failed": "NOT applied: %u of %u words did not keep the new value, first 1%08x = %08x%08x; undone\r\n",
    "timing": "4K open gate 59.94p: sensor timing not measured yet, only GCSV and IBS are written, no JSONL\r\n",
}


def source() -> str:
    guards = ""
    if L.S35:
        LINES["full65"] = f"{L.S35} 3.3K 12-bit sensor {L.ANA[L.S35][0]}x3072 JSONL only, timing estimated: "
        for address, value in L.ANA_GUARDS:
            guards += f"""
    {mov64('x1',address)}
    ldr w2, [x1]
    {mov64('x3',value)}
    cmp w2, w3
    b.ne v_guard_refused"""
        guards += f"""
    b v_ready
v_guard_refused:
    mov w0, #1
    mov w5, #{V_REFUSED}
    b v_note
v_ready:"""
    if L.S35 in L.ALL_RATES:
        labels = {"B443":"S35 4096x3072", "B465":"S35 3680x3072 + FULL 4768x3968"}
        LINES["full65"] = f"{L.S35} {labels[L.S35]} 12-bit sensor JSONL only, timing estimated: "
    if L.DIAGNOSTIC:
        LINES["decision"] = "decision: file %u, frame events %u, fps x1000 %u, page %u\r\n"
        LINES["sync"] = "sync: edge %u, first frame ticks %u, IBIS samples %u, start usable %u\r\n"
    if L.UNIV:
        LINES["rect"] = "rect %u: %u %u %u %u changes %u\r\n"
        LINES["univ"] = "UNIV: format %u, quality ID %u, driver %u, area %u, SQ flags %u rate %u, timing estimated\r\n"
    strings = "\n".join("t_%s:\n    %s" % (k, _bytes(v.encode() + b"\0")) for k, v in LINES.items())
    words, words65 = L.video_words(), L.video_words(L.M_6K65)
    table, table65 = ("\n".join("    .quad %#x, %#x, %#x" % w for w in ws) for ws in (words, words65))
    if L.S35 in L.ALL_RATES:
        # Only slot 7 can enter the patcher in these dedicated builds.
        table = ""
    def pick(count: str) -> str:
        """count = this mode's number of words, x3 = its table.  Uses x10, x11."""
        if L.S35 in L.ALL_RATES:
            return f"adr x3, v_table65\n    mov {count}, #{len(words65)}"
        return f"""{ld('w10', L.S_MODE)}
    cmp w10, #{L.M_6K65}
    adr x3, v_table
    adr x11, v_table65
    csel x3, x11, x3, eq
    mov {count}, #{len(words)}
    mov w11, #{len(words65)}
    csel {count}, w11, {count}, eq"""
    S = L.STATE

    def ld(reg: str, off: int) -> str:
        return "ldr %s, [x19, #%#x]" % (reg, off)

    def st(reg: str, off: int) -> str:
        return "str %s, [x19, #%#x]" % (reg, off)

    rates = f"""    mov w15, #{L.frame_ticks(1) & 0xFFFF:#x}
    movk w15, #{L.frame_ticks(1) >> 16:#x}, lsl #16
    {ld('w9', L.S_MODE)}
    cmp w9, #{L.M_4KOG60}
    b.eq p_have                        // not measured: never a JSONL
    bl rate_fits
    {ld('w9', L.S_MODE)}
    cmp w9, #{L.M_4K24}
    ccmp w0, #0, #4, ne                // 6K30, AUTO, 6KOG and 6K65 accept 29.97p
    b.eq p_24
    mov w8, #1
    b p_have
p_24:
    mov w15, #{L.frame_ticks(2) & 0xFFFF:#x}
    movk w15, #{L.frame_ticks(2) >> 16:#x}, lsl #16
    bl rate_fits
    cbz w0, p_have
    {ld('w9', L.S_MODE)}
    cmp w9, #{L.M_4K24}                // 4K24 and AUTO accept 23.98p as 4K UHD, 6KOG and 6K65 as 6K
    b.lo p_have
    mov w8, #2
    mov w12, #{L.VARIANT_6K24}
    cmp w9, #{L.M_6KOG}
    csel w8, w12, w8, hs
"""
    fallback = f"""ldr w4, [x20, #{g.D_NUM:#x}]       // displaced instruction
    b #{L.W_GCSV + 4:#x}"""
    if L.S35:
        extra = route = ""
        if L.S35 in L.ALL_RATES:
            for page in (5, 6, 7):
                extra += f"""
    mov w8, #{page}
    {mov64("x15", L.frame_ticks(page))}
    bl rate_fits
    cbnz w0, p_matched
"""
        if L.S35 == "B465":
            # The driver was captured with this clip, not sampled at write time.
            route = f"""
    ldr w0, [x11, #{L.DRIVER_OFFSET}]
    cmp w0, #13
    b.eq p_have
    cmp w0, #1
    b.ne p_unknown
    sub w0, w8, #3
    cmp w0, #3
    b.hi p_unknown
    add w8, w8, #5
    b p_have
"""
        # Pick the nearest cadence within each pair, then check the measured span.
        rates = f"""
    {ld('w9', L.S_VID)}
    cmp w9, #{V_APPLIED}
    b.ne p_have
{extra}    {mov64('x15', (L.frame_ticks(1)+L.frame_ticks(2))//2)}
    umull x0, w14, w15
    {mov64('x1', 36000)}
    cmp w7, w1
    b.lo p_slow
    mov w8, #1
    b p_pair
p_slow:
    lsl x0, x0, #1
    mov w8, #3
p_pair:
    cmp x12, x0
    b.eq p_unknown
    cinc w8, w8, hi
    {mov64('x15', L.frame_ticks(1))}
    {mov64('x1', L.frame_ticks(2))}
    csel w15, w1, w15, hi
    cmp w8, #3
    b.lo p_validate
    lsl w15, w15, #1
p_validate:
    bl rate_fits
    {"cbz w0, p_unknown" if extra else "cbnz w0, p_have"}
{"p_matched:" if extra else ""}
{route if route else ("    b p_have" if extra else "")}
p_unknown:
    mov w8, #0
"""
    if L.S35 or L.UNIV:
        # Unknown rate, missing first frame or failed patch: count as skipped.
        fallback = f"""ldr w0, [x19, #{g.C_SKIPPED:#x}]
    add w0, w0, #1
    str w0, [x19, #{g.C_SKIPPED:#x}]
    b #{L.W_RELEASE:#x}"""
    snapshot = report = writer_diag = ""
    if L.DIAGNOSTIC:
        snapshot = f"""
    ldr w0, [x11, #16]
    {st("w0", L.S_DIAG_COUNT)}
    {st("w8", L.S_DIAG_PAGE)}
    ldr w0, [x10, #{g.D_EDGE_OK}]
    {st("w0", L.S_DIAG_EDGE)}
    ldr w0, [x10, #{g.D_I_N}]
    {st("w0", L.S_DIAG_IBIS)}
    ldr x0, [x10, #{g.D_FRAME}]
    ldr x1, [x10, #{g.D_T_FIRST}]
    subs x0, x0, x1
    csel x0, x0, xzr, hs
    {st("w0", L.S_DIAG_LAG)}
"""
        writer_diag = f"""
    ldr w0, [x20, #{g.D_NUM}]
    lsr w0, w0, #16
    str w0, [x9, #{L.S_DIAG_FILE}]
    cmp w21, #0
    cset w0, ne
    str w0, [x9, #{L.S_DIAG_START}]
"""
        report = f"""
    adr x1, t_decision
    {ld("w2", L.S_DIAG_FILE)}
    {ld("w3", L.S_DIAG_COUNT)}
    {ld("w4", L.S_FPS)}
    {ld("w5", L.S_DIAG_PAGE)}
    bl #{L.E_PUT:#x}
    adr x1, t_sync
    {ld("w2", L.S_DIAG_EDGE)}
    {ld("w3", L.S_DIAG_LAG)}
    {ld("w4", L.S_DIAG_IBIS)}
    {ld("w5", L.S_DIAG_START)}
    bl #{L.E_PUT:#x}
"""
    if L.UNIV:
        import universal
        rates = universal.selection(mov64)
        snapshot += universal.snapshot(mov64)
        report += universal.status(mov64)
        table = table65 = ""
    # The dedicated S35 packs select complete pages instead of editing JSON.
    apply_pages = copy_parts = data65 = ""
    if not (L.S35 or L.UNIV):
        parts65 = L.pages_65()
        data65 = "\n".join("t_part%d:\n    %s" % (i, _bytes(d)) for i, (_o, d) in enumerate(parts65))

        apply_pages = f"""    {ld('w10', L.S_MODE)}
    cmp w10, #{L.M_6K65}
    b.ne v_plain
    {mov64('x7', L.VARIANTS + L.VARIANT_SIZE)}
    bl v_page
    {mov64('x7', L.VARIANTS + L.VARIANT_6K24 * L.VARIANT_SIZE)}
    bl v_page
    mov w0, #0
    mov x1, #0
    mov x2, #0
"""
        copy_parts = f"""v_page:                                // x7 page of a 6K rate: new frame width and crop
    adr x8, t_part0
    add x9, x7, #{parts65[0][0]:#x}
    mov w6, #{len(parts65[0][1])}
v_p_one:
    ldrb w10, [x8], #1
    strb w10, [x9], #1
    subs w6, w6, #1
    b.ne v_p_one
    adr x8, t_part1
    add x9, x7, #{parts65[1][0]:#x}
    mov w6, #{len(parts65[1][1])}
v_p_two:
    ldrb w10, [x8], #1
    strb w10, [x9], #1
    subs w6, w6, #1
    b.ne v_p_two
    ret
"""
    copy_header = "" if L.UNIV else f"""    add x10, x21, #{g.C_HEADER:#x}
    add x11, x21, #{g.C_QUEUE:#x}
p_header:
    ldp x12, x13, [x9], #16
    stp x12, x13, [x10], #16
    cmp x10, x11
    b.lo p_header
"""
    copy_lengths = "" if L.UNIV else f"""    ldr x12, [x9]
    str x12, [x21, #{g.C_HDR_LEN:#x}]
"""
    video_code = f"""
    // ==== MODE=4KOG60, 6K65.  Uses x0-x11, x15 ====
video:
    mov x15, x30{guards}
    mov w4, #16                        // all new already?  (warm restart)
    bl v_compare
    cbz w0, v_applied
    mov w4, #8                         // all stock?
    bl v_compare
    mov w5, #{V_REFUSED}
    cbnz w0, v_note
    mov w4, #16
    bl v_write
    bl v_compare
    cbz w0, v_applied
    mov w5, #{V_FAILED}
    bl v_store                         // keep what was found, then put the stock values back
    mov w4, #8
    bl v_write
    ret x15
v_applied:
{apply_pages}v_plain:
    mov w5, #{V_APPLIED}
v_note:
    bl v_store
    ret x15
{copy_parts}v_store:                               // w5 result, w0 how many differ, x1 address and x2 value of the first
    {st('w5', L.S_VID)}
    {st('w0', L.S_VN)}
    {st('w1', L.S_VADDR)}
    {st('w2', L.S_VLO)}
    lsr x2, x2, #32
    {st('w2', L.S_VHI)}
    ret
v_compare:                             // w4 column (8 stock, 16 new) -> w0 how many differ, x1 first address, x2 its value
    {pick('w6')}
    mov w0, #0
    mov x1, #0
    mov x2, #0
v_c_loop:
    ldr x7, [x3]
    ldr x8, [x7]
    ldr x9, [x3, w4, uxtw]
    add x3, x3, #24
    cmp x8, x9
    b.eq v_c_next
    cbnz w0, v_c_count
    mov x1, x7
    mov x2, x8
v_c_count:
    add w0, w0, #1
v_c_next:
    subs w6, w6, #1
    b.ne v_c_loop
    ret
v_write:                               // w4 column; one word is code, so both caches
    {pick('w6')}
v_w_loop:
    ldr x7, [x3]
    ldr x9, [x3, w4, uxtw]
    add x3, x3, #24
    str x9, [x7]
    dc civac, x7
    dsb ish
    ic ivau, x7
    subs w6, w6, #1
    b.ne v_w_loop
    dsb sy
    isb
    ret

    // ==== status lines.  x20 end of the text, as everywhere in the job ====
status:
    stp x29, x30, [sp, #-0x10]!
    {ld('w9', L.S_VID)}
    cbz w9, x_out
    {ld('w10', L.S_MODE)}
    cmp w10, #{L.M_6K65}
    adr x1, t_og60
    adr x2, t_full65
    csel x1, x2, x1, eq
    bl #{L.E_PUT:#x}
    {ld('w9', L.S_VID)}
    cmp w9, #{V_APPLIED}
    b.ne x_refused
    mov w4, #16
    bl v_compare
    mov w12, w0
    {pick('w9')}
    sub w2, w9, w12
    adr x1, t_applied
    b x_line
x_refused:
    adr x1, t_refused
    adr x2, t_failed
    cmp w9, #{V_REFUSED}
    csel x1, x1, x2, eq
    {ld('w2', L.S_VN)}
x_line:
    mov x12, x1
    {pick('w9')}
    mov x1, x12
    mov w3, w9
    {ld('w4', L.S_VADDR)}
    {ld('w5', L.S_VHI)}
    {ld('w6', L.S_VLO)}
    bl #{L.E_PUT:#x}
    {ld('w9', L.S_MODE)}
    cmp w9, #{L.M_4KOG60}
    b.ne x_out
    adr x1, t_timing
    bl #{L.E_PUT:#x}
x_out:
"""
    if L.UNIV:
        video_code = """
video:
    ret
status:
    stp x29, x30, [sp, #-0x10]!
"""
    return f"""
    b video
    b choose_page
    b status
    b one_file
{video_code}{report}    ldp x29, x30, [sp], #0x10
    ret

    // ==== in the writer: x19 control page, x20 clip, w21 samples before frame 1.  Uses x4, x9 ====
one_file:                              // S_JSONL was set for this clip by choose_page, just before the writer was posted
    {mov64('x9', S)}
{writer_diag}    ldr w9, [x9, #{L.S_JSONL:#x}]
    cbz w9, o_all
    cbz w21, o_all                     // the writer makes no JSONL without a known start
    b #{L.W_JSONL:#x}
o_all:
    {fallback}

    // ---- before a clip is written: does its measured frame rate fit the declared mode? ----
choose_page:
    stp x29, x30, [sp, #-0x10]!
    ldr w9, [x21, #{g.C_BUSY:#x}]
    cbnz w9, p_ret
    ldr w9, [x21, #{g.C_TAIL:#x}]
    ldr w10, [x21, #{g.C_HEAD:#x}]
    cmp w9, w10
    b.eq p_ret
    and w9, w9, #{g.QUEUE - 1}
    add x10, x21, #{g.C_QUEUE:#x}
    add x10, x10, x9, lsl #6          // the logger's clip entry
    add x11, x19, #{L.CLIP_TAB - S:#x}
    add x11, x11, x9, lsl #5          // our frame times
    ldr w9, [x10]
    cmp w9, #3
    b.ne p_ret
    mov w8, #0                         // page
    mov x7, #0                         // frame rate x 1000
    ldr x12, [x10, #{g.D_FRAME:#x}]
    cbz x12, p_have
    ldr x13, [x10, #{g.D_T_FIRST:#x}]
    sub x12, x12, x13
    {mov64('x13', g.FRAME_MAX_TICKS)}
    cmp x12, x13
    b.hi p_have
    ldp x12, x13, [x11]
    ldr w14, [x11, #16]
    cmp w14, #24                       // too few frames to tell
    b.lo p_have
    sub x12, x13, x12                  // ticks between the first and the last frame
    cbz x12, p_have
    sub w14, w14, #1                   // frame intervals
    {mov64('x7', g.COUNTER_HZ * 1000)}
    mul x7, x7, x14
    udiv x7, x7, x12
{rates}p_have:
{snapshot}    {st('w7', L.S_FPS)}
    ldr w9, [x10, #{g.D_I_N:#x}]       // no IBIS log, no JSONL
    cmp w9, #2
    csel w9, w8, wzr, hs
    cmp w9, #0
    cset w9, ne
    ldr w12, [x10, #{g.D_EDGE_OK:#x}]
    and w9, w9, w12
    {st('w9', L.S_JSONL)}
    {ld('w9', L.S_MODE)}
    mov w12, #{L.VARIANT_4KOG60}
    cmp w9, #{L.M_4KOG60}
    csel w8, w12, w8, eq
    {ld('w9', L.S_VAR)}
    cmp w9, w8
    b.eq p_ret
    {st('w8', L.S_VAR)}
    {mov64('x9', L.VARIANTS)}
    mov w12, #{L.VARIANT_SIZE:#x}
    umaddl x9, w8, w12, x9
{copy_header}    add x10, x21, #{g.JSON_PAGE - g.CTRL_ADDR:#x}
    add x11, x10, #{g.JSON_PAGE_SIZE:#x}
p_json:
    ldp x12, x13, [x9], #16
    stp x12, x13, [x10], #16
    cmp x10, x11
    b.lo p_json
{copy_lengths}    dmb ish
p_ret:
    ldp x29, x30, [sp], #0x10
    ret
rate_fits:                             // x12 ticks, w14 intervals, w15 ticks per frame -> w0.  Uses x0, x1
    umull x0, w14, w15
    subs x0, x12, x0
    cneg x0, x0, mi
    {mov64('x1', 72_000)}              // 3 ms + 0.05 %: 23.98 and 24.00 differ by 0.1 %
    add x1, x1, x12, lsr #11
    cmp x0, x1
    cset w0, ls
    ret
    .balign 8
v_table:
{table}
v_table65:
{table65}
{data65}
{strings}
    .balign 4
"""

@functools.lru_cache(maxsize=1)
def code() -> bytes:
    blob = assemble(source(), L.EXT_CODE)
    if len(blob) > L.EXT_CODE_MAX:
        raise RuntimeError("extension is %d bytes, %d too many" % (len(blob), len(blob) - L.EXT_CODE_MAX))
    return blob
