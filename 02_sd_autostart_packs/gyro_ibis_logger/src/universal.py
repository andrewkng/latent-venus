"""UNIV: stock recording selection, FW 0210. No video mode writes."""

import struct

import layout as L

# The same MOV quality ID can select different sensor windows. Tuples are
# AVC/HEVC, or HEVC only for the high-resolution formats. Keep the existing
# low-rate UHD and 6K page order for diagnostic continuity.
LOW = ("23.98", "29.97", "25", "24")
HIGH = ("47.95", "48", "50", "59.94")
HFR = ("100", "119.88")
RATES = LOW + HIGH + HFR
FORMATS = {
    "UHD": (
        (3840, 2160),
        (
            (0xD2, 0xBC),
            (0xC7, 0xB9),
            (0xC8, 0xBA),
            (0xD5, 0xBB),
            (0xCE, 0xB7),
            (0xCD, 0xB8),
            (0xCC, 0xB6),
            (0xCB, 0xB5),
        ),
    ),
    "6K OG": ((5952, 3968), ((0x13A,), (0x138,), (0x139,), (0x13B,))),
    "6K 17:9": ((5952, 3136), ((0x15D,), (0x15A,), (0x15B,), (0x15C,))),
    "5.9K": ((5888, 3312), ((0x13E,), (0x141,), (0x140,), (0x13F,))),
    "C4K": (
        (4096, 2160),
        (
            (0xAD, 0x97),
            (0xAA, 0x96),
            (0xAC, 0x99),
            (0xB0, 0x98),
            (0xA7, 0x93),
            (0xA6, 0x94),
            (0xA5, 0x92),
            (0xA4, 0x91),
        ),
    ),
    "3.3K": (
        (3328, 2496),
        ((0xE1, 0xEC), (0xDE, 0xE9), (0x21A, 0xEA), (0xE4, 0xEB), (0xE6, 0xDA), (0xE7, 0xDB), (0xE8, 0xD9)),
    ),
    "FHD": (
        (1920, 1080),
        (
            (0x11C, 0x104),
            (0x117, 0x101),
            (0x118, 0x102),
            (0x11F, 0x103),
            (0x114, 0xFF),
            (0x113, 0x100),
            (0xF0, 0xFE),
            (0xEF, 0xFD),
            (0x111, 0xFB),
            (0x176, 0x177),
        ),
    ),
}
MP4, LITE = 5, 11
# Container, raster, rate -> quality IDs sharing the same geometry and timing.
EXTRA = {
    (MP4, "UHD", "23.98"): (0x188, 0x1F),
    (MP4, "UHD", "29.97"): (0x186, 0x1C),
    (MP4, "UHD", "25"): (0x187, 0x1D),
    (MP4, "UHD", "59.94"): (0x184,),
    (MP4, "UHD", "50"): (0x185,),
    (MP4, "FHD", "23.98"): (0x26,),
    (MP4, "FHD", "24"): (0x25,),
    (MP4, "FHD", "29.97"): (0x23,),
    (MP4, "FHD", "25"): (0x24,),
    (MP4, "FHD", "59.94"): (0x21,),
    (MP4, "FHD", "50"): (0x22,),
    (LITE, "3.8K", "29.97"): (0x232,),
    (LITE, "3.8K", "25"): (0x233,),
    (LITE, "UHD", "59.94"): (0x23D,),
    (LITE, "UHD", "50"): (0x23E,),
    (LITE, "FHD", "119.88"): (0x23F,),
    (LITE, "FHD", "100"): (0x240,),
    (LITE, "FHD", "59.94"): (0x241,),
    (LITE, "FHD", "50"): (0x242,),
}
FULL_CROPS = {
    "3.8K": ((5952, 3968), 25.0),
    "UHD": ((5952, 3348), 20.3),
    "6K OG": ((5952, 3968), 25.0),
    "6K 17:9": ((5952, 3136), 19.758),
    "5.9K": ((5888, 3312), 20.867),
    "C4K": ((5952, 3136), 19.758),
    "FHD": ((5952, 3348), 20.3),
}
APSC_CROPS = {
    "3.8K": (3984, 2656),
    "UHD": (3984, 2240),
    "C4K": (4128, 2176),
    "3.3K": (3536, 2656),
    "FHD": (3984, 2240),
}
# Driver, effective timing row -> HMAX. The first clock value is used for
# multi-clock HFR paths. These are nominal estimates pending camera calibration.
CLOCKS = {
    0x0D: {"29.97": 616, "47.95": 616, "48": 625, "50": 600},
    0x0E: {"47.95": 616, "48": 625, "50": 625, "59.94": 616},
    0x11: {"100": 480, "119.88": 455},
    0x17: {"100": 480, "119.88": 455},
    0x18: {"47.95": 857, "48": 851, "50": 854, "59.94": 851},
}
AREA = 0x116AECD57  # FW 0210 getter 0x11CC961D0; 1 selects the pixel/pixel branch
AREA_OFFSET = 27
S_AREA = 0xC8
QUALITY = 0x116528928
FILE_FORMAT = 0x116527E42
MOV = 6
FULL_DRIVERS = (1, 0x11, 0x18)
# Last eight bytes of each per-clip timing entry. The driver occupies bytes 20..23.
QID_OFFSET, FORMAT_OFFSET = 24, 26
S_DRIVER, S_QID, S_FORMAT = 0xBC, 0xC0, 0xC4
PAGES = {}
AUTO = {}
PLAYBACK = {}
# P06 0x11cb9d950 reads these settings before selecting a sensor mode.
SETTINGS = 0x116AECC40
SQ_FLAG = SETTINGS + 0x1B3
SQ_RATE = SETTINGS + 0x1B4
SQ_DOUBLE = SETTINGS + 0x252
S_SQ = 0xCC
RECT_BASE = 0x116834170
RECT_SLOT = 128


def rect_log():
    # Eight per-clip slots and a stable writer diagnostic snapshot.
    return L.VARIANTS - (L.g.QUEUE + 1) * RECT_SLOT


def rect_hook(mov64):
    # x12 points to this timing record. Only x9-x13 are scratch.
    return f"""
    {mov64("x9", L.CLIP_TAB)}
    sub x9,x12,x9
    {mov64("x10", rect_log())}
    add x9,x10,x9,lsl #2
    ldr w10,[x12,#16]
    cmp w10,#1
    b.ne rect_more
    str wzr,[x9,#96]
    {mov64("x10", RECT_BASE)}
    mov w11,#6
rect_first:
    ldr x13,[x10],#8
    str x13,[x9,#48]
    str x13,[x9],#8
    subs w11,w11,#1
    b.ne rect_first
    b v_out
rect_more:
    {mov64("x10", RECT_BASE)}
    mov w11,#6
rect_sample:
    ldr x13,[x10],#8
    ldr x12,[x9,#48]
    cmp x12,x13
    str x13,[x9,#48]
    b.eq rect_same
    orr w11,w11,#256
rect_same:
    add x9,x9,#8
    sub w11,w11,#1
    tst w11,#255
    b.ne rect_sample
    cbz w11,v_out
    ldr w10,[x9,#48]
    add w10,w10,#1
    str w10,[x9,#48]
"""


def profiles():
    areas = ("FULL", "APS-C", "Pixel/Pixel")
    # Append Lite-only geometry after the MOV pages to keep existing page IDs.
    mov = {name: (frame, dict(zip(RATES, groups))) for name, (frame, groups) in FORMATS.items()}
    lite = {"3.8K": ((3840, 2560), {rate: () for fmt, name, rate in EXTRA if name == "3.8K"})}
    for formats in (mov, lite):
        for area in areas:
            for name, (frame, by_rate) in formats.items():
                for rate, ids in by_rate.items():
                    if area != "FULL":
                        if name not in APSC_CROPS:
                            continue
                        if area == "Pixel/Pixel" and rate in HFR:
                            continue
                        crop = frame if area == "Pixel/Pixel" else APSC_CROPS[name]
                        driver = 0x0D if name in ("3.3K", "3.8K") else (0x17 if rate in HFR else 0x0E)
                    elif name in FULL_CROPS and rate in LOW:
                        crop, ro = FULL_CROPS[name]
                        yield area, name, ids, 1, (rate, frame, crop, ro)
                        continue
                    elif name == "FHD":
                        crop = FULL_CROPS[name][0]
                        driver = 0x11 if rate in HFR else 0x18
                    else:
                        continue
                    timing = {"23.98": "47.95", "24": "48", "25": "50", "29.97": "59.94"}.get(rate, rate)
                    if driver == 0x0D and rate == "29.97":
                        timing = rate
                    divisor = {0x11: 3, 0x17: 2, 0x18: 3}.get(driver, 1)
                    # Use physical rows for HFR, with the normalized full-frame
                    # crop kept in the 5952x3968 coordinates used by Gyroflow.
                    rows = 3368 if driver in (0x11, 0x18) else crop[1]
                    ro = round(rows * CLOCKS[driver][timing] / (96000 * divisor), 3)
                    yield area, name, ids, driver, (rate, frame, crop, ro)


SQ_PAIRS = {
    "50": ("25",),
    "100": ("25", "50"),
    "59.94": ("23.98", "29.97"),
    "119.88": ("23.98", "29.97", "59.94"),
    "48": ("24",),
    "47.95": ("23.98", "29.97"),
    "25": ("50",),
    "29.97": ("59.94",),
    "24": ("48",),
}


def sq_page(page, capture, playback):
    """Keep sensor time for sample grouping. Only file playback changes."""
    g = L.g
    n, d = g.FRAME_RATES[playback]
    a, b = g.FRAME_RATES[capture]
    buf = bytearray(page)
    size = struct.unpack_from("<I", buf, g.J_HEAD_LEN - g.J)[0]
    key = b'"fileFrameRate":'
    old = key + str(a / b).encode()
    head = page[:size]
    if head.count(old) != 1:
        raise ValueError("unexpected JSONL rate fields")
    head = head.replace(old, key + str(n / d).encode())
    limit = g.J_PRE - g.J
    if len(head) >= limit:
        raise ValueError("S&Q header too long")
    buf[:limit] = head.ljust(limit, b"\0")
    struct.pack_into("<I", buf, g.J_HEAD_LEN - g.J, len(head))
    return bytes(buf)


def configure(sq=None):
    """Run in a fresh process before importing the assemblers."""
    if L.S35 or L.UNIV:
        raise RuntimeError("UNIV must be built separately")
    L.UNIV = L.DIAGNOSTIC = True
    L.DAT_MAGIC = int.from_bytes(b"UNIV", "little")
    L.MODES["UNIV"] = L.M_UNIV
    L.g.FRAME_RATES.update({"100": (100, 1), "119.88": (120000, 1001)})
    if sq:
        capture_rate, playback = sq
        if playback not in SQ_PAIRS.get(capture_rate, ()):
            raise ValueError("unsupported S&Q capture/playback pair")
        L.UNIV_SQ = sq
    L.VIDEO.clear()
    for area, name, ids, driver, video in profiles():
        if sq:
            if name not in ("UHD", "C4K", "FHD") or video[0] != capture_rate:
                continue
            # The menu describes the file. The active driver and measured
            # cadence must match the capture profile independently.
            ids = FORMATS[name][1][RATES.index(playback)]
        page = len(L.VIDEO) + 1
        L.VIDEO[page] = video
        for fmt in (MOV,) if sq else (MOV, MP4, LITE):
            for qid in ids if fmt == MOV else EXTRA.get((fmt, name, video[0]), ()):
                key = (fmt, qid, driver, area == "Pixel/Pixel")
                if key in PAGES:
                    raise ValueError(f"duplicate profile key {key}")
                PAGES[key] = page
    if not sq:
        for area, name, _, driver, video in profiles():
            if name not in ("UHD", "C4K", "FHD"):
                continue
            for file_rate in SQ_PAIRS.get(video[0], ()):
                page = len(L.VIDEO) + 1
                L.VIDEO[page] = video
                PLAYBACK[page] = file_rate
                for qid in FORMATS[name][1][RATES.index(file_rate)]:
                    key = (MOV, qid, driver, area == "Pixel/Pixel", round(float(video[0])))
                    if key in AUTO:
                        raise ValueError(f"ambiguous S&Q selector {key}")
                    AUTO[key] = page
    # JSONL-only packs never use the per-profile 1 KiB GCSV header.
    L.VARIANT_SIZE = L.g.JSON_PAGE_SIZE
    L.VARIANT_COUNT = len(L.VIDEO) + 1
    L.VARIANTS = L.EXT_CODE - L.VARIANT_COUNT * L.VARIANT_SIZE
    L.IBIS_SECONDS = 105 if sq else 80
    if L.ibis_layout()["end"] > rect_log() or L.g.QUEUE * 32 > L.SUMS - L.CLIP_TAB:
        raise ValueError("logger buffers overlap UNIV pages")


def capture(mov64):
    # x12 points to this clip's timing entry. Capture before mode changes on stop.
    return f"""
    {mov64("x11", L.ACTIVE_DRIVER)}
    ldr w11, [x11]
    str w11, [x12, #{L.DRIVER_OFFSET}]
    {mov64("x11", QUALITY)}
    ldrh w11, [x11]
    strh w11, [x12, #{QID_OFFSET}]
    {mov64("x11", FILE_FORMAT)}
    ldrb w11, [x11]
    strb w11, [x12, #{FORMAT_OFFSET}]
    {mov64("x11", AREA)}
    ldrb w11, [x11]
    strb w11, [x12, #{AREA_OFFSET}]
    {mov64("x11", SQ_FLAG)}
    ldrb w10, [x11]
    strb w10, [x12, #28]
    ldurh w10, [x11, #1]
    strh w10, [x12, #30]
    ldrb w10, [x11, #159]
    ldrb w11, [x11, #160]
    cmp w11,#1
    b.hi bad_double
    cmp w10,#1
    b.ls valid_double
bad_double:
    mov w10,#255
valid_double:
    orr w10,w10,w11,lsl #4
    strb w10,[x12,#29]
"""


def selection(mov64):
    # Only the default multi-mode build requires the live S&Q fields.
    auto = (
        ""
        if L.UNIV_SQ
        else """
    ldrb w9,[x11,#28]
    cmp w9,#1
    b.hi p_have
    ldrb w1,[x11,#29]
    cbz w1,u_single
    mov w9,#17
    bic w9,w1,w9
    cbnz w9,p_have
    ldrh w9,[x11,#30]
    lsl w9,w9,#1
    b u_check_sq
u_single:
    cbz w9,u_find
    ldrh w9,[x11,#30]
u_check_sq:
    cbz w9,p_have
    cmp w9,#180
    b.hi p_have
"""
    )
    # Pack format:quality into 4:12 bits and pixel:driver into 1:7 bits.
    # Never infer geometry from cadence alone. Validate the QID-selected rate
    # against frame timestamps. Keep x10/x11 intact for the writer diagnostics.
    return f"""
    ldrb w6, [x11, #{FORMAT_OFFSET}]
    cmp w6, #15
    b.hi p_have
    ldrb w4, [x11, #{AREA_OFFSET}]
    cmp w4, #3
    b.hi p_have
    ldr w5, [x11, #{L.DRIVER_OFFSET}]
    cmp w5, #127
    b.hi p_have
    ldrh w0, [x11, #{QID_OFFSET}]
    cmp w0, #4095
    b.hi p_have
    orr w0, w0, w6, lsl #12
    cmp w4, #1
    b.ne u_normal
    orr w5, w5, #128
u_normal:
    adr x2, u_profiles
    mov w3, #{len(PAGES) + len(AUTO)}
    mov w9,#0
{auto}
u_find:
    ldrh w1, [x2]
    cmp w0, w1
    b.ne u_next
    ldrb w1, [x2, #2]
    cmp w5, w1
    b.ne u_next
    ldrb w1,[x2,#7]
    cmp w9,w1
    b.eq u_match
u_next:
    add x2, x2, #8
    subs w3, w3, #1
    b.ne u_find
    b p_have
u_match:
    // Never accept an explicit crop setting with a full-frame readout.
    cbz w4, u_rate
    cmp w5, #1
    b.eq p_have
    cmp w5, #17
    b.eq p_have
    cmp w5, #24
    b.eq p_have
u_rate:
    ldr w15, [x2, #4]
    and w15,w15,#0xffffff
    // Reject stale 23.98/24 and 47.95/48 IDs even on short clips. Compare
    // the measured span with the midpoint of the appropriate pair.
    {mov64("x1", 500250)}
    {mov64("x3", 750000)}
    cmp w15, w3
    b.lo u_boundary
    lsl w1, w1, #1
u_boundary:
    umull x0, w14, w1
    cmp x12, x0
    b.eq p_have
    cset w0, hi
    cmp w15, w1
    cset w1, hi
    cmp w0, w1
    b.ne p_have
    bl rate_fits
    cbz w0, p_have
    ldrb w8, [x2, #3]
    b p_have
    .balign 4
u_profiles:
""" + "".join(
        f"    .short {(fmt << 12) | qid}\n    .byte {driver | (pixel << 7)}, {page}\n    .word {L.frame_ticks(page) | (speed << 24)}\n"
        for (fmt, qid, driver, pixel, speed), page in ({(*k, 0): v for k, v in PAGES.items()} | AUTO).items()
    )


def snapshot(mov64):
    return f"""
    ldr w0, [x11, #{L.DRIVER_OFFSET}]
    str w0, [x19, #{S_DRIVER}]
    ldrh w0, [x11, #{QID_OFFSET}]
    str w0, [x19, #{S_QID}]
    ldrb w0, [x11, #{AREA_OFFSET}]
    str w0, [x19, #{S_AREA}]
    ldrb w0, [x11, #{FORMAT_OFFSET}]
    str w0, [x19, #{S_FORMAT}]
    ldr w0,[x11,#28]
    str w0,[x19,#{S_SQ}]
    {mov64("x0", L.CLIP_TAB)}
    sub x0,x11,x0
    {mov64("x1", rect_log())}
    add x0,x1,x0,lsl #2
    add x1,x1,#{L.g.QUEUE * RECT_SLOT}
    ldr w5,[x11,#16]
    mov w2,#7
u_rect_copy:
    ldp x3,x4,[x0],#16
    cmp w5,#0
    csel x3,x3,xzr,ne
    csel x4,x4,xzr,ne
    stp x3,x4,[x1],#16
    subs w2,w2,#1
    b.ne u_rect_copy
"""


def status(mov64):
    return f"""
    adr x1, t_univ
    ldr w2, [x19, #{S_FORMAT}]
    ldr w3, [x19, #{S_QID}]
    ldr w4, [x19, #{S_DRIVER}]
    ldr w5, [x19, #{S_AREA}]
    ldrh w6,[x19,#{S_SQ}]
    ldrh w7,[x19,#{S_SQ + 2}]
    bl #{L.E_PUT:#x}
    stp x22,x23,[sp,#-16]!
    {mov64("x22", rect_log() + L.g.QUEUE * RECT_SLOT)}
    mov w23,#0
u_rect_print:
    adr x1,t_rect
    mov w2,w23
    add x7,x22,x23,lsl #4
    ldp w3,w4,[x7]
    ldp w5,w6,[x7,#8]
    ldr w7,[x22,#96]
    bl #{L.E_PUT:#x}
    add w23,w23,#1
    cmp w23,#6
    b.lo u_rect_print
    ldp x22,x23,[sp],#16
"""
