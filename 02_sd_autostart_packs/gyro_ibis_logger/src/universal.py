"""UNIV: stock MOV selection, FW 0210. No video mode writes."""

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
FULL_CROPS = {
    "UHD": ((5952, 3348), 20.3),
    "6K OG": ((5952, 3968), 25.0),
    "6K 17:9": ((5952, 3136), 19.758),
    "5.9K": ((5888, 3312), 20.867),
    "C4K": ((5952, 3136), 19.758),
    "FHD": ((5952, 3348), 20.3),
}
APSC_CROPS = {"UHD": (3984, 2240), "C4K": (4128, 2176), "3.3K": (3536, 2656), "FHD": (3984, 2240)}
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


def profiles():
    for apsc in (False, True):
        for name, (frame, groups) in FORMATS.items():
            for rate, ids in zip(RATES, groups):
                if apsc:
                    if name not in APSC_CROPS:
                        continue
                    crop = APSC_CROPS[name]
                    driver = 0x0D if name == "3.3K" else (0x17 if rate in HFR else 0x0E)
                elif name in FULL_CROPS and rate in LOW:
                    crop, ro = FULL_CROPS[name]
                    yield name, ids, 1, (rate, frame, crop, ro)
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
                yield name, ids, driver, (rate, frame, crop, ro)


def configure():
    """Run in a fresh process before importing the assemblers."""
    if L.S35 or L.UNIV:
        raise RuntimeError("UNIV must be built separately")
    L.UNIV = L.DIAGNOSTIC = True
    L.DAT_MAGIC = int.from_bytes(b"UNIV", "little")
    L.MODES["UNIV"] = L.M_UNIV
    L.g.FRAME_RATES.update({"100": (100, 1), "119.88": (120000, 1001)})
    L.VIDEO.clear()
    for _, ids, driver, video in profiles():
        page = len(L.VIDEO) + 1
        L.VIDEO[page] = video
        for qid in ids:
            key = (qid, driver)
            if key in PAGES:
                raise ValueError(f"duplicate quality and driver {key}")
            PAGES[key] = page
    # JSONL-only packs never use the per-profile 1 KiB GCSV header.
    L.VARIANT_SIZE = L.g.JSON_PAGE_SIZE
    L.VARIANT_COUNT = len(L.VIDEO) + 1
    L.VARIANTS = L.EXT_CODE - L.VARIANT_COUNT * L.VARIANT_SIZE
    L.IBIS_SECONDS = 120
    if L.ibis_layout()["end"] > L.VARIANTS or L.g.QUEUE * 32 > L.SUMS - L.CLIP_TAB:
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
"""


def selection(mov64):
    # Never infer geometry from cadence alone. Validate the QID-selected rate
    # against frame timestamps. Keep x10/x11 intact for the writer diagnostics.
    return f"""
    ldrb w0, [x11, #{FORMAT_OFFSET}]
    cmp w0, #{MOV}
    b.ne p_have
    ldrb w4, [x11, #{AREA_OFFSET}]
    cmp w4, #1
    b.eq p_have
    cmp w4, #3
    b.hi p_have
    ldr w5, [x11, #{L.DRIVER_OFFSET}]
    cmp w5, #255
    b.hi p_have
    ldrh w0, [x11, #{QID_OFFSET}]
    adr x2, u_profiles
    mov w3, #{len(PAGES)}
u_find:
    ldrh w1, [x2]
    cmp w0, w1
    b.ne u_next
    ldrb w1, [x2, #2]
    cmp w5, w1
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
        f"    .short {qid}\n    .byte {driver}, {page}\n    .word {L.frame_ticks(page)}\n"
        for (qid, driver), page in PAGES.items()
    )


def snapshot():
    return f"""
    ldr w0, [x11, #{L.DRIVER_OFFSET}]
    str w0, [x19, #{S_DRIVER}]
    ldrh w0, [x11, #{QID_OFFSET}]
    str w0, [x19, #{S_QID}]
    ldrb w0, [x11, #{AREA_OFFSET}]
    str w0, [x19, #{S_AREA}]
    ldrb w0, [x11, #{FORMAT_OFFSET}]
    str w0, [x19, #{S_FORMAT}]
"""


def status():
    return f"""
    adr x1, t_univ
    ldr w2, [x19, #{S_FORMAT}]
    ldr w3, [x19, #{S_QID}]
    ldr w4, [x19, #{S_DRIVER}]
    ldr w5, [x19, #{S_AREA}]
    bl #{L.E_PUT:#x}
"""
