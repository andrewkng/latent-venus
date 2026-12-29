"""Native Panasonic tile UI hooks for ProRes LT (Rec Quality, MENU, Q.MENU, My List).

Routes all five ProRes LT QIDs (0x1DB, 0x1D4, 0x1D8, 0x1D7, 0x1DD) through stock
Panasonic OSD icon/table machinery using synthetic icon_ids 0x48E0..0x48E4 and
empty dummy res_ids 0x35F7..0x35FB, backed by ROM-derived 42x24 3-cell type-11
vectors and native 0x40-byte / 0x20-byte row descriptors in BADGE_ARENA.
"""
import re
import struct
import subprocess
import tempfile
from pathlib import Path
import native_badges as nb

# Stock rq_prores/out.png punctuation style:
#   Apple ProRes,Full-frame
#   4096x2160(17:9),23.98p
#   Apple ProRes 422,LPCM
#   519Mbps
DETAIL_LINES = [
    (0x1DB, ("Apple ProRes LT,Full-frame", "5952x3968(3:2),23.98p", "Apple ProRes 422 LT,LPCM", "1015Mbps")),
    (0x1D4, ("Apple ProRes LT,Full-frame", "3840x3200(6:5),23.98p", "Apple ProRes 422 LT,LPCM", "529Mbps")),
    (0x1D8, ("Apple ProRes LT,Full-frame", "3840x2880(4:3),23.98p", "Apple ProRes 422 LT,LPCM", "476Mbps")),
    (0x1D7, ("Apple ProRes LT,Full-frame", "4096x2736(3:2),23.98p", "Apple ProRes 422 LT,LPCM", "482Mbps")),
    (0x1DD, ("Apple ProRes LT,Full-frame", "3840x2560(3:2),23.98p", "Apple ProRes 422 LT,LPCM", "423Mbps")),
]


def _mov64(reg, val):
    return [
        f"movz {reg},#{val & 0xffff}",
        f"movk {reg},#{(val >> 16) & 0xffff},lsl #16",
        f"movk {reg},#{(val >> 32) & 0xffff},lsl #32",
    ]


def build_display(asm, base, headers, rows40_va, rows20_va, rows6_va):
    """Assemble all 8 OSD UI hooks cleanly for placement at `base` inside FIXED_BASE."""
    off_base = 5 * 10 + 2
    cache = {}
    pool = bytearray()
    row_offsets = []
    for qid, strs in DETAIL_LINES:
        ro = []
        for s in strs:
            if s not in cache:
                cache[s] = off_base + len(pool)
                pool.extend((s + "\0").encode("utf-16le"))
            ro.append(cache[s])
        row_offsets.append(ro)

    icon_base = nb.ICON_BASE
    res_base = nb.RES_BASE

    L = [".text"]

    # 1. list_hook (replaces BL 0x11E7D3DD0 at OG_LABEL_LIST = 0x11E7D7FA4):
    #    For kind=0x1b, missing row ([x4]==0xffff), and LT QID in [x5], swap x4
    #    to our native 0x40-byte row descriptor and tail-branch to stock 0x11E7D3DD0.
    L += [
        "list_hook:",
        "cmp w3,#0x1b",
        "b.ne 9f",
        "ldrh w8,[x4]",
        "mov w9,#0xffff",
        "cmp w8,w9",
        "b.ne 9f",
        "ldrh w8,[x5]",
        "adr x9,qid_tab",
        "mov w10,#0",
        "1: ldrh w11,[x9],#2",
        "cbz w11,9f",
        "cmp w11,w8",
        "b.eq 2f",
        "add w10,w10,#1",
        "b 1b",
        "2:",
        *_mov64("x4", rows40_va),
        "add x4,x4,x10,lsl #6",
        "9:",
        f"b list_hook + ({0x11E7D3DD0} - {base})",
    ]

    # 2. subtable_hook (at 0x11E7D3680; displaced: and w0, w0, #0xffff):
    #    Covers MENU -> Image Format -> Rec Quality right value, real Q.MENU top tile,
    #    Q.MENU bottom strip, and any other screen querying subtable 0x120AC8CB0.
    L += [
        ".balign 4",
        "subtable_hook:",
        "and w8,w0,#0xffff",
        *_mov64("x9", 0x120AC8CB0),
        "cmp x1,x9",
        "b.ne 3f",
        "adr x9,qid_tab",
        "mov w10,#0",
        "1: ldrh w11,[x9],#2",
        "cbz w11,3f",
        "cmp w11,w8",
        "b.eq 2f",
        "add w10,w10,#1",
        "b 1b",
        "2:",
        *_mov64("x0", rows20_va),
        "add x0,x0,x10,lsl #5",
        "ret",
        "3:",
        "and w0,w0,#0xffff",
        f"b list_hook + ({0x11E7D3684} - {base})",
    ]

    # 3. icon_id_hook (at 0x11E7EB130; displaced: stp x19, x20, [sp, #-0x20]!):
    #    Maps synthetic icon_ids 0x48E0..0x48E4 -> dummy res_ids 0x35F7..0x35FB.
    L += [
        ".balign 4",
        "icon_id_hook:",
        "and w8,w0,#0xffff",
        f"mov w9,#{icon_base}",
        "sub w8,w8,w9",
        "cmp w8,#5",
        "b.hs 1f",
        f"mov w9,#{res_base}",
        "add w0,w8,w9",
        "ret",
        "1:",
        "stp x19,x20,[sp,#-0x20]!",
        f"b list_hook + ({0x11E7EB134} - {base})",
    ]

    # 4. res_hdr_hook (at 0x11E7EB480; displaced: stp x19, x30, [sp, #-0x10]!):
    #    Maps dummy res_ids 0x35F7..0x35FB (mode != 3) -> our 42x24 type-11 headers.
    L += [
        ".balign 4",
        "res_hdr_hook:",
        "and w8,w1,#0xff",
        "cmp w8,#3",
        "b.eq 1f",
        "and w8,w0,#0xffff",
        f"mov w9,#{res_base}",
        "sub w8,w8,w9",
        "cmp w8,#5",
        "b.hs 1f",
        "adr x9,hdr_tab",
        "ldr x0,[x9,w8,uxtw #3]",
        "ret",
        "1:",
        "stp x19,x30,[sp,#-0x10]!",
        f"b list_hook + ({0x11E7EB484} - {base})",
    ]

    # 5. qmenu_icon_hook (at 0x11E870B80; displaced: and w4, w0, #0xffff):
    #    Covers real Video Q.MENU top-right Rec Quality tile & bottom 5-tile strip
    #    querying 4-byte table 0x120BFA240.
    L += [
        ".balign 4",
        "qmenu_icon_hook:",
        "and w8,w0,#0xffff",
        *_mov64("x9", 0x120BFA240),
        "cmp x1,x9",
        "b.ne 3f",
        "adr x9,qid_tab",
        "mov w10,#0",
        "1: ldrh w11,[x9],#2",
        "cbz w11,3f",
        "cmp w11,w8",
        "b.eq 2f",
        "add w10,w10,#1",
        "b 1b",
        "2:",
        f"mov w9,#{icon_base}",
        "add w0,w10,w9",
        "ret",
        "3:",
        "and w4,w0,#0xffff",
        f"b list_hook + ({0x11E870B84} - {base})",
    ]

    # 6. master_col_hook (at 0x11E8787A0; displaced: and w5, w0, #0xffff):
    #    Covers col 6 (42x24 tile icon_id) queries on master table 0x120AC3940
    #    (used by 0x11E8EC1F0 to populate 0x120ACEDC0 for Q.MENU / My List).
    L += [
        ".balign 4",
        "master_col_hook:",
        "and w8,w2,#0xffff",
        "cmp w8,#6",
        "b.ne 3f",
        *_mov64("x9", 0x120AC3940),
        "cmp x1,x9",
        "b.ne 3f",
        "and w8,w0,#0xffff",
        "adr x9,qid_tab",
        "mov w10,#0",
        "1: ldrh w11,[x9],#2",
        "cbz w11,3f",
        "cmp w11,w8",
        "b.eq 2f",
        "add w10,w10,#1",
        "b 1b",
        "2:",
        f"mov w9,#{icon_base}",
        "add w0,w10,w9",
        "ret",
        "3:",
        "and w5,w0,#0xffff",
        f"b list_hook + ({0x11E8787A4} - {base})",
    ]

    # 7. rows6_hook (at 0x11E7D8B00; displaced: and w0, w0, #0xffff):
    #    Covers 6-byte lookup table 0x120BF3F78 (used by 0x11E879D80 -> 0x120ACDC08).
    L += [
        ".balign 4",
        "rows6_hook:",
        "and w8,w0,#0xffff",
        *_mov64("x9", 0x120BF3F78),
        "cmp x1,x9",
        "b.ne 3f",
        "adr x9,qid_tab",
        "mov w10,#0",
        "1: ldrh w11,[x9],#2",
        "cbz w11,3f",
        "cmp w11,w8",
        "b.eq 2f",
        "add w10,w10,#1",
        "b 1b",
        "2:",
        *_mov64("x0", rows6_va),
        "add x10,x10,x10,lsl #1",
        "add x0,x0,x10,lsl #1",
        "ret",
        "3:",
        "and w0,w0,#0xffff",
        f"b list_hook + ({0x11E7D8B04} - {base})",
    ]

    # 8. detail_hook (at OG_LABEL_DETAIL = 0x11E7DC4D4; displaced: ldr w1, [sp, #0xa8]):
    #    Draws 4 native-font (w3=5) left-detail lines at stock rq_prores coordinates.
    L += [
        ".balign 4",
        "detail_hook:",
        "cmp w21,#0x1b",
        "b.ne resume_detail",
        "mov w1,#0xffff",
        "cmp w27,w1",
        "ccmp w25,w1,#0,eq",
        "ccmp w26,w1,#0,eq",
        "b.ne resume_detail",
        "ldr w0,[sp,#0x78]",
        "adr x9,rec_rows",
        "d_l: ldrh w1,[x9]",
        "cbz w1,resume_detail",
        "cmp w1,w0",
        "b.eq d_hit",
        "add x9,x9,#10",
        "b d_l",
        "d_hit:",
        "sub sp,sp,#0x40",
        "stp x19,x20,[sp,#0]",
        "stp x22,x24,[sp,#16]",
        "str x30,[sp,#32]",
        "add x19,x9,#2",
        "add x20,x19,#8",
        "adr x24,y_tab",
        "d_loop:",
        "mov w0,#27",
        "ldrh w1,[x24],#2",
        "mov w2,#0x48d2",
        "mov w3,#5",
        "mov w4,#0xec",
        "ldrh w5,[x19],#2",
        "adr x9,rec_rows",
        "add x5,x9,x5",
        "mov w6,#0",
        f"bl list_hook + ({0x11E805B50} - {base})",
        "cmp x19,x20",
        "b.ne d_loop",
        "mov w21,#205",
        "ldr x30,[sp,#32]",
        "ldp x22,x24,[sp,#16]",
        "ldp x19,x20,[sp,#0]",
        "add sp,sp,#0x40",
        f"b list_hook + ({0x11E7DC830} - {base})",
        "resume_detail:",
        "ldr w1,[sp,#0xa8]",
        f"b list_hook + ({0x11E7DC4D8} - {base})",
    ]

    # Tables & string pool
    L += [
        ".balign 2",
        "qid_tab: .hword " + ",".join(hex(q) for q in nb.QID_ORDER) + ",0",
        "y_tab: .hword 73,114,157,199",
        ".balign 8",
        "hdr_tab: .quad " + ",".join(hex(headers[q]) for q in nb.QID_ORDER),
        ".balign 2",
        "rec_rows:",
    ]
    rows_by = bytearray()
    for i in range(5):
        rows_by += struct.pack("<5H", DETAIL_LINES[i][0], *row_offsets[i])
    rows_by += struct.pack("<H", 0)
    L.append(".byte " + ",".join(map(str, bytes(rows_by + pool))))
    L.append(".balign 8,0")
    src = "\n".join(L) + "\n"

    code = asm(src)
    with tempfile.TemporaryDirectory() as td:
        obj = Path(td) / "m.o"
        subprocess.run(
            ["clang", "--target=aarch64-none-elf", "-x", "assembler", "-c", "-", "-o", str(obj)],
            input=src.encode(),
            check=True,
        )
        out = subprocess.check_output(["llvm-readobj", "--symbols", str(obj)], text=True)
    syms = {}
    for name in ("list_hook", "subtable_hook", "icon_id_hook", "res_hdr_hook",
                 "qmenu_icon_hook", "master_col_hook", "rows6_hook", "detail_hook"):
        m = re.search(r"Name:\s+" + name + r"\b.*?Value:\s+(0x[0-9a-fA-F]+)", out, re.S)
        if not m:
            raise RuntimeError(f"Missing symbol {name}")
        syms[name] = int(m.group(1), 16)
    return code, syms
