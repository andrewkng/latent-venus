"""Build the shared 1.0.6 CN or EN full-height ProRes package from the upstream archive."""
import argparse
from collections import namedtuple
from functools import cache
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import display_ui
import native_badges
sys.path.insert(0, str(HERE.parents[1] / '01_state8_base'))
from kit.s9mod.card import fnv1a32

BASE = 0x10F000000
PROFILE = struct.Struct('<HH24sIII')
OP = struct.Struct('<IIII')

FIXED_BASE = 0x11E5B4000
CLASSIFIER_SITE = 0x11F0457A4
ISP_ACTIVE_SITE = 0x11CA94F44
OG_LABEL_LIST = 0x11E7D7FA4
OG_LABEL_DETAIL = 0x11E7DC4D4

Mode = namedtuple("Mode", "index qid desc mode row res sid setup width height mbps")
OG_PROFILES = (
    Mode(1, 0x1DB, 0x10FA596D8, 0x3B9, 0x11E00D70C, 0, 0x3009, 0x11D566740, 5952, 3968, 1015),
    Mode(2, 0x1D4, 0x10FA59648, 0x3B5, 0x11E00D61C, 22, 0x3005, 0x11D5667A0, 3840, 3200, 529),
    Mode(3, 0x1D8, 0x10FA59678, 0x464, 0x11E010394, 30, 0x3085, 0x11D567E20, 3840, 2880, 476),
    Mode(4, 0x1D7, 0x10FA596A8, 0x3B7, 0x11E00D694, 22, 0x300B, 0x11D566E00, 4096, 2736, 482),
    Mode(5, 0x1DD, 0x10FA59708, 0x3B3, 0x11E00D5A4, 22, 0x3007, 0x11D566E60, 3840, 2560, 423),
)


def request_kbps(p):
    # The 6K donor retains the original encoder rate of 1,014,727,480 b/s.
    return 1014727 if p.index == 1 else p.mbps * 1000


OG_FMT, OG_LIST, IMAGE_SIZE = 0x1718, 0x1768, 0x2000
CLASSIFIER = 0x3e0
GEOMETRY = 0x490
SELECTOR = 0x4c0
BY_QID = SELECTOR + 44
RATIOS = 0x5d0


def branch(src, dst):
    delta = dst - src
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise RuntimeError("branch out of range")
    return 0x14000000 | ((delta // 4) & 0x3FFFFFF)


# Assemble each section at its final RAM address. Each has its own labels.
SECTIONS = dict(part.split("\n", 1) for part in
                (HERE / "lt.s").read_text().split(".section .text.")[1:])


def section(name, base, **symbols):
    return SECTIONS[name].format(base=base, **symbols)


def assemble(source):
    """Require a closed .text section with no unresolved external references."""
    with tempfile.TemporaryDirectory() as td:
        obj = Path(td) / "module.o"
        cmd = ["clang", "--target=aarch64-none-elf", "-x", "assembler", "-c", "-", "-o", obj]
        subprocess.run(cmd, input=source.encode(), check=True)
        if b"R_AARCH64" in subprocess.check_output(["llvm-readobj", "--relocations", obj]):
            raise RuntimeError("unresolved relocation")
        return subprocess.check_output(["llvm-objcopy", "-O", "binary", "--only-section=.text", obj, "-"])


def recording(base):
    save = ["stp x9,x10,[sp,#-48]!", "stp x11,x12,[sp,#16]", "str x30,[sp,#32]", "mrs x12,nzcv"]
    restore = ["msr nzcv,x12", "ldr x30,[sp,#32]", "ldp x11,x12,[sp,#16]", "ldp x9,x10,[sp],#48"]
    lines = [
        ".text", "og_base:", *save, "and w9,w0,#0xffff", "bl og_by_qid",
        "cbz w9,og_aspect_stock", "mov w0,#0x200", *restore, "ret",
        "og_aspect_stock:", *restore, ".inst 0xa9be53f3", f"b og_base + {0x11C99C894 - base}",
    ]
    entries = (
        (0x11C99C890, 0xA9BE53F3, base),
        (0x11C784368, 0x5282CC00, base + 0x50),
        (0x11C7842C8, 0x5282D200, base + 0xD0),
        (0x11CA8E054, 0x5281F000, base + 0x120),
        (ISP_ACTIVE_SITE, 0x97FFA9C3, base + 0x1C0),
        (CLASSIFIER_SITE, 0x34FFDE01, base + CLASSIFIER),
    )
    for (site, _, target), (name, res_id, width, height) in zip(entries[1:4], (
        ("enc22", 22, 5728, 3024), ("enc30", 30, 5776, 3056), ("isp_size", None, 5952, 3968)
    ), strict=True):
        choices = [(p.index, p.width, p.height) for p in OG_PROFILES if p.index != 1 and (res_id is None or p.res == res_id)]
        lines += [f".org {target - base}", f"og_{name}:"] + save + ["bl og_selected"]
        for index, w, h in choices:
            lines += [f"cmp w9,#{index}", f"b.eq og_{name}_{index}"]
        for index, w, h in [(0, width, height), *choices]:
            lines += [f"og_{name}_{index}:", f"mov w0,#{w}", "str w0,[x1]", f"mov w0,#{h}"]
            if name == "isp_size" and index in (2, 3):
                lines.append(f"b og_base + {RATIOS}")
            else:
                lines.append(f"b og_{name}_done")
        # ISP intercepts the height load after the width store. Both encoder
        # hooks replace the full three-instruction size sequence.
        resume = site + (4 if name == "isp_size" else 12)
        lines += [f"og_{name}_done:"] + restore + [f"b og_base + {resume - base}", ".ltorg"]
    # Active output setter. Check the call site, arguments, caller frame
    # and recording state before changing w3. SP moved by 48 bytes.
    lines += [".org 0x1C0", "og_422:"] + save

    def require(reg, value):
        lines.extend([f"cmp {reg},{value}", "b.ne og_422_done"])

    lines.append("ldr x9,=0x11ca94f48")
    require("x30", "x9")
    require("w1", "#1")
    require("w2", "#1")
    lines.append("cbnz x3,og_422_done")
    require("w4", "#2")
    lines.append("ldr x9,=0x200000003")
    require("x5", "x9")
    for offset in (0x984, 0x778):
        lines += [f"ldr w9,[sp,#{offset}]", "cbnz w9,og_422_done"]
    lines.append("ldr w9,[sp,#0x930]")
    require("w9", "#16")
    lines += [
        "ldr x9,=0x121606810", "ldr x9,[x9]", "cbz x9,og_422_done",
        "ldr x9,=0x10f818bc6", "ldrh w9,[x9]", "cbnz w9,og_422_done",
        "bl og_selected",
    ]
    # x3 is zero on this path. Use it as the table cursor until the
    # common checks, restoring it on every mismatch.
    lines += [
        "cbz w9,og_422_done", f"sub w9,w9,#{OG_PROFILES[0].index}", "adr x3,expected",
        "add x3,x3,x9,lsl #5", "add x3,x3,x9,lsl #3",
        "ldr x11,[x3]", "ldr x9,=0x121692dc0", "ldr w9,[x9]",
        "ldr w10,[x3,#8]", "cmp w9,w10", "b.ne mismatch",
    ]
    for src, offset in [("sp,#0x100",32), ("x11",8), ("x11,#32",16), ("x11,#44",24)]:
        lines += [f"ldr x9,[{src}]", f"ldr x10,[x3,#{offset}]", "cmp x9,x10", "b.ne mismatch"]
    lines += ["mov x3,xzr", "b og_422_common", "mismatch:", "mov x3,xzr", "b og_422_done",
              ".balign 8", "expected:"]
    for p in OG_PROFILES:
        lines += [f".quad {p.row}", f".word {p.mode},9,{p.res},1,{p.sid},{p.sid},{p.width},{p.height}"]
    lines.append("og_422_common:")
    for offset, value in ((8, 0x1000000000), (16, 0x200000003)):
        lines += [f"ldr x9,[x11,#{offset}]", f"ldr x10,={value}"]
        require("x9", "x10")
    lines.append("mov w3,#1")
    lines += ["og_422_done:"] + restore + [f"b og_base + {0x11CA7F650 - base}", ".ltorg"]
    lines += [f".org {CLASSIFIER}", "og_classifier:"] + save + ["cbnz w1,og_class_stock"]
    for off, value in [(0x30, 22), (0x34, 1), (0x50, 3), (0x5C, 2)]:
        lines += [f"ldr w9,[x0,#{off}]", f"cmp w9,#{value}", "b.ne og_class_done"]
    lines += [
        "ldr w9,[x0,#0x2c]", "adr x10,geometry", "class_loop:",
        "ldr w11,[x10],#8", "cbz w11,og_class_done", "cmp w9,w11", "b.ne class_loop",
        "ldr w9,[x0,#0x180]", "ldr w11,[x10,#-4]", "cmp w9,w11",
        "b.ne og_class_done", "b og_class_new",
    ]
    # New exact geometry/rate tuples enter the existing class-1/cache writer.
    # Stock recognized geometries still traverse their original bitrate ranges.
    for label, resume in (("done", 0x11F045364), ("stock", CLASSIFIER_SITE + 4), ("new", 0x11F0455D0)):
        lines += [f"og_class_{label}:", *restore, f"b og_base + {resume - base}"]
    lines.append(".ltorg")
    lines += [f".org {GEOMETRY}", "geometry:"]
    for p in OG_PROFILES:
        lines.append(f".word {(p.height << 16) | p.width},{request_kbps(p)}")
    lines.append(".word 0")
    # Read the same active-format/QID fields as the captured 11C96D630 getter.
    # Both entries preserve x10/x11. Callers preserve LR, NZCV and x9.
    lines += [
        f".org {SELECTOR}", "og_selected:", "stp x10,x11,[sp,#-16]!",
        "ldr x10,=0x11652999a", "ldrb w9,[x10]", "cbnz w9,og_select_none",
        "ldr x10,=0x116527e42", "ldrb w9,[x10]", "cmp w9,#9", "b.ne og_select_none",
        "ldr x10,=0x11652892a", "ldrh w9,[x10]", "b og_qid_body",
        f".org {BY_QID}", "og_by_qid:", "stp x10,x11,[sp,#-16]!", "og_qid_body:",
        "adr x10,descriptors", "lookup:", "ldr w11,[x10,#8]",
        "cbz w11,og_select_none", "cmp w11,w9", "b.eq validate",
        "add x10,x10,#16", "b lookup", "validate:",
        "stp x12,x13,[sp,#-16]!", "ldr w11,[x10]", "movk x11,#1,lsl #32", "ldp x12,x13,[x11]",
        "ldr x9,[x10,#8]", "cmp x12,x9", "ccmp x13,#10,#0,eq",
        "ldr w12,[x11,#32]", "ccmp w12,#1,#0,eq",
        "ldr w12,[x11,#40]", "ldrh w13,[x10,#4]", "ldrh w9,[x10,#6]", "ccmp w12,w13,#0,eq",
        "ldp x12,x13,[sp],#16", "b.eq og_select_return",
        "og_select_none:", "mov w9,#0", "og_select_return:",
        "ldp x10,x11,[sp],#16", "ret", ".ltorg", ".balign 8", "descriptors:",
    ]
    for index, qid, desc, mode, *_ in OG_PROFILES:
        # All FW 0210 descriptors share address bits 63:32.
        if desc >> 32 != 1:
            raise ValueError("Unexpected descriptor address")
        lines += [f".word {desc & 0xffffffff}", f".hword {mode},{index}", f".word {qid},9"]
    lines += [".word 0,0,0"]
    code = assemble("\n".join(lines) + "\n")
    return code + bytes(-len(code) % 16), entries


BADGES = {0x1DB: "6K", 0x1D7: "C4K", 0x1DD: "UHD", 0x1D4: "6:5", 0x1D8: "4:3"}


def badges(arena):
    """Build five type-11 vectors with a shared rate and coverage strip."""
    glyphs = {
        ":": "21 31 32 22/24 34 35 25",
        "3": "00 30 41 42 33 44 45 36 06 05 35 34 14 12 32 31 01",
        "5": "00 40 41 11 12 32 43 45 36 06 05 35 33 03",
        "C": "40 10 01 05 16 46 45 15 11 41",
        "4": "20 30 33 43 44 34 36 26 24 04 03/13 23 22",
        "K": "00 10 12 30 40 13 46 36 14 16 06",
        "U": "00 10 15 35 30 40 45 36 16 05",
        "H": "00 10 12 32 30 40 46 36 33 13 16 06",
        "D": "00 30 41 45 36 06/11 15 35 31",
        "6": "40 10 01 05 16 36 45 43 32 12 11 41/13 33 35 15",
        "L": "00 10 15 45 46 06",
        "T": "00 40 41 31 36 16 11 01",
        "F": "00 40 41 11 12 32 33 13 16 06",
    }

    def outlines(text, cx, cy, width):
        span = sum(3 if c == " " else 5 for c in text) - 1
        scale = min(1, width / span)
        x = cx - span * scale / 2
        for c in text:
            if c == " ":
                x += 3 * scale
                continue
            for line in glyphs[c].split("/"):
                yield [(x + int(i) * scale, cy + int(j) - 3) for i, j in line.split()]
            x += 5 * scale

    def path(contours):
        ops = bytearray()
        coords = []
        for contour in contours:
            px = py = None
            for i, (x, y) in enumerate(contour):
                if not (0 <= x <= 42 and 0 <= y <= 24):
                    raise ValueError("badge outside frame")
                if i and x == px:
                    ops.append(8)
                    coords.append(y)
                elif i and y == py:
                    ops.append(6)
                    coords.append(x)
                else:
                    ops.append(4 if i else 2)
                    coords.extend([x, y])
                px, py = x, y
            ops.append(0)
        data = ops + bytes(-len(ops) % 8) + struct.pack(f"<{len(coords)}f", *coords)
        data += bytes(-len(data) % 8)
        return data, len(ops)

    def rect(x, y, X, Y):
        return [(x, y), (X, y), (X, Y), (x, Y)]

    frame = [rect(1, 1, 41, 23)] + [
        r[::-1] for r in (rect(2, 2, 40, 11.5), rect(2, 12.5, 40, 22))
    ]
    data = bytearray()

    @cache
    def vector(text, cx, cy, width):
        contours = list(outlines(text, cx, cy, width))
        payload, count = path(frame + contours if text == "FF LT" else contours)
        address = arena + len(data)
        desc = address + len(payload)
        data.extend(payload + struct.pack("<5Q", count, address, address + ((count + 7) & ~7), 7, desc))
        return desc + 24

    # Each badge shares the frame and LT label.
    parts = {qid: (vector(size, 21, 6.75, 34),
                   vector("FF LT", 21, 17.25, 35.5)) for qid, size in BADGES.items()}
    headers = {}
    for qid, pointers in parts.items():
        addr = arena + len(data)
        headers[qid] = addr
        data.extend(struct.pack("<4HI4x3Q", 11, 42, 24, 0, 2, addr + 24, *pointers))
    return headers, bytes(data)


def display(base, headers):
    """Keep named qualities on the firmware path. Fill only our five missing labels."""
    # The list BL passes layout, rectangle, menu kind (w3), row (x4),
    # node (x5), colour state (w7) and layer ([sp]). Preserve the stock
    # call for every other kind, found row and unknown node.
    src = section("display", base, detail=OG_LABEL_DETAIL + 4)
    pool = bytearray()
    offsets = {}
    rows = bytearray()
    for p in OG_PROFILES:
        badge = BADGES[p.qid]
        aspect = badge if ":" in badge else "OG"
        strings = ("", f"{p.width}x{p.height} ({aspect})", "Apple ProRes 422 LT", "23.98p")
        for value in strings:
            if value not in offsets:
                offsets[value] = 10 * len(OG_PROFILES) + 2 + len(pool)
                pool.extend((value + "\0").encode("utf-16le"))
        rows.extend(struct.pack("<5H", p.qid, *(offsets[v] for v in strings)))
    src += ".byte " + ",".join(map(str, rows + bytes(2) + pool)) + "\n.balign 16,0\n"
    src += "icons: .quad " + ",".join(str(headers[p.qid]) for p in OG_PROFILES) + "\n.balign 16,0\n"
    return assemble(src)


def quality_list(raw):
    """Retain all 43 All-Intra rows and the original terminator."""
    row = struct.Struct("<III")
    rows = list(row.iter_unpack(raw[: 186 * row.size]))
    # Hide unused blank donors without changing their firmware records.
    for qid in (0x1E2, 0x1E0, 0x1E5):
        rows.remove((qid, 9, 0))
    slots = sorted(rows.index((p.qid, 9, 0)) for p in OG_PROFILES)
    for slot, profile in zip(slots, sorted(OG_PROFILES, key=lambda p: -p.width*p.height)):
        rows[slot] = (profile.qid, 9, 0)
    return b"".join(row.pack(*entry) for entry in rows)


def mode_records():
    """Expected 0210 fields for the five donor modes. All changes are RAM only."""

    def encoder(x, y, p, b, k, fast=False):
        return (
            0, x, y, 19 if fast else 22, 2, p, 10, 0, 15 if fast else 12, 0, 1, b, k, 0, 1001, 1, y // 16, 0, 0, 0, 0, 0, 0, 0
        )

    # Original mode and encoder fields, keyed by the donor quality ID.
    donors = {
        0x1DB: (22, 2, 1015, 5194834, 68, 5728, 3024, 7, 1014727480),
        0x1D4: (22, 3, 1522, 4932690, 67, 5728, 3024, 8, 1522451628),
        0x1D8: (30, 2, 1034, 4672082, 82, 5776, 3056, 7, 1034172228),
        0x1D7: (22, 2, 1268, 0x4D4452, 68, 5728, 3024, 7, 1268409350),
        0x1DD: (22, 3, 1903, 0x494452, 67, 5728, 3024, 8, 1903064535),
    }
    for idx, qid, desc, mode, row, res, sid, addr, w, h, rate in OG_PROFILES:
        kbps = rate * 1000
        source_res, profile, mbps, tag, layout, sw, sh, preset, bps = donors[qid]
        original = (
            mode, 9, 3 if idx >= 4 else 0, 16, 3, profile, mbps * 1000000, 2, source_res, 1, 0, sid, sid, tag, layout
        )
        updated = (mode, 9, 0, 16, 3, 2, rate * 1000000, 2, res, 1, 0, sid, sid, 0x424F50, 68)
        yield row, original, updated
        yield addr, encoder(sw, sh, preset, bps, mbps * 1000, idx >= 4), encoder(w, h, 7, bps if idx == 1 else kbps * 1000, kbps)
        donor = (qid, 9, 8 if idx == 5 else 11, 0 if idx in (1, 4) else 3,
                 1, 0, 1, 2, 1 if idx in (1, 3) else 2, 1, 0x467 if idx == 5 else 0x264, 0)
        yield desc, donor, (qid, 9, 10, 0, 1, rate, 1, 2, 1, 1, mode, 0)


CAPTURE, PAGE = 0x11e5bfeb0, 0x11e6756c0


def patch_gyro(data):
    """Fit AUTO metadata into the two existing gyro 1.7 sectors."""
    if hashlib.sha256(data).hexdigest() != '88c685ce8fb43d7a4313fbf2094ee15f6c5aa2b532b662599ddf9eb479e07028':
        raise ValueError('Expected upstream S9GYRO.DAT 1.7')
    result = bytearray(data)
    rows = '\n'.join(f'.hword {p.qid},{p.mode}\n.word {p.desc & 0xffffffff}\n.ascii "{p.width}{p.height}"'
                     for p in OG_PROFILES)
    capture = assemble(section("gyro", CAPTURE, rows=rows))
    code = assemble(section("gyro_page", PAGE, rows=CAPTURE + 128))
    finish, = struct.unpack('<I', code[-4:])
    additions = {CAPTURE: capture, PAGE: code[:-4]}
    redirects = {0x11e5bf630: (0xb900118b, CAPTURE), 0x11e674fbc: (0xb9404e69, PAGE),
                 0x11e675018: (0xd5033bbf, PAGE+finish)}
    for sector in range(512, len(data), 512):
        addr, size = struct.unpack_from('<QI', data, sector)
        start = sector + 16
        for site, (old, target) in tuple(redirects.items()):
            if addr <= site < addr + size:
                pos = start + site - addr
                if struct.unpack_from('<I', data, pos)[0] != old:
                    raise ValueError(hex(site))
                struct.pack_into('<I', result, pos, branch(site, target))
                del redirects[site]
        extra = additions.pop(addr+size, None)
        if extra:
            length = (len(extra)+15) & ~15
            if size+length > 496 or any(data[start+size:sector+512]):
                raise ValueError('Gyro sector overflow')
            result[start+size:start+size+len(extra)] = extra
            struct.pack_into('<I', result, sector+8, size+length)
    if additions or redirects:
        raise ValueError('Missing gyro sites')
    struct.pack_into('<I', result, 8, fnv1a32(result[16:]))
    return bytes(result)


def release(language):
    path = HERE.parent / f'S9_0210_1.0.6_{language}.zip'
    manifest = json.loads(path.with_suffix('.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest.pop(path.name):
        raise ValueError(f'Unexpected archive: {path.name}')
    with zipfile.ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    if {name: hashlib.sha256(data).hexdigest() for name, data in files.items()} != manifest:
        raise ValueError('Release manifest mismatch')
    pkg = files['S9MOD.PKG']
    if hashlib.sha256(pkg).hexdigest() != '18a25e63ea55616cb1cd2e0b05cab9df451c8bb42e76ee2b68597795883d7bd4':
        raise ValueError('Unexpected 1.0.6 package')
    return files


def profiles(pkg):
    count = struct.unpack_from('<H', pkg, 18)[0]
    table = struct.unpack_from('<I', pkg, 24)[0]
    for index in range(count):
        pos = table + index * PROFILE.size
        key, _, _, start, length, _ = PROFILE.unpack_from(pkg, pos)
        yield pos, key, list(OP.iter_unpack(pkg[start:start + length * OP.size]))


def layout(quality, formats):
    base = FIXED_BASE
    record, entries = recording(base)
    if len(record) != RATIOS:
        raise ValueError('Unexpected recording section size')
    image = bytearray(record)
    words = [(0x101, addr + 4*i - BASE, old, new)
             for addr, before, after in mode_records()
             for i, (old, new) in enumerate(zip(before, after, strict=True)) if old != new]

    def hook(site, old, target, link=False):
        op = branch(site, target) | (int(link) << 31)
        words.append((0x101, site - BASE, old, op))

    for site, old, target in entries:
        hook(site, old, target, site == ISP_ACTIVE_SITE)

    def append_module(name, count, **symbols):
        """Assembly modules end in a table of relative entry points."""
        start = base + len(image)
        selector = SELECTOR - len(image)
        code = assemble(section(name, start, selector=selector, by_qid=BY_QID - len(image), **symbols))
        table = struct.Struct(f'<{count}I')
        image.extend(code[:-table.size])
        return (start, *(start + offset for offset in table.unpack_from(code, -table.size)))

    _, ratio, crop, plain, scaled, guide, refresh = append_module('preview', 6)

    def redirect(site, original, target, link=True):
        hook(site, branch(site, original) | (int(link) << 31), target, link)

    for site in (0x11cb97b00, 0x11cb97c44):
        redirect(site, 0x11cc85d30, ratio)
    hook(0x11cbea984, 0xb9000280, crop)
    redirect(0x11ca83b24, 0x11cc5fb10, plain, False)
    for site in (0x11ca7f568, 0x11ca883e4, 0x11ca89428, 0x11ca9730c):
        redirect(site, 0x11cc5fb10, scaled)
    redirect(0x11e7962a8, 0x11e783870, guide)
    # Use condensed HUD labels matching stock 'ProRes C4K 422' order & style.
    labels = b''.join((BADGES[p.qid] + ' 422LT').encode('utf-16le').ljust(20, b'\0')
                      for p in OG_PROFILES)
    hud, draw, suffix = append_module('live', 2, labels=','.join(map(str, labels)))
    hook(0x11E8ACB1C, 0x363001E0, hud)
    hook(0x11E8ACE84, 0x34FFFD74, draw)
    hook(0x11E8ACF10, 0x35000978, suffix)
    headers, rows40_va, rows20_va, rows6_va, badge_blob = native_badges.build_badge_arena()
    ui = base + len(image)
    _ui_code, _ui_syms = display_ui.build_display(assemble, ui, headers, rows40_va, rows20_va, rows6_va)
    image.extend(_ui_code)
    hook(OG_LABEL_LIST, 0x97ffef8b, ui + _ui_syms['list_hook'], True)
    hook(OG_LABEL_DETAIL, 0xb940abe1, ui + _ui_syms['detail_hook'])
    hook(0x11E7D3680, 0x12003c00, ui + _ui_syms['subtable_hook'])
    hook(0x11E7EB130, 0xa9be53f3, ui + _ui_syms['icon_id_hook'])
    hook(0x11E7EB480, 0xa9bf7bf3, ui + _ui_syms['res_hdr_hook'])
    hook(0x11E870B80, 0x12003c04, ui + _ui_syms['qmenu_icon_hook'])
    hook(0x11E8787A0, 0x12003c05, ui + _ui_syms['master_col_hook'])
    hook(0x11E7D8B00, 0x12003c00, ui + _ui_syms['rows6_hook'])
    redirect(0x11c9e75d4, 0x11c8c5650, refresh)
    # Reuse the classifier geometry table for both LT decisions, plus P09 apcs playback passthrough.
    image.extend(bytes(-len(image) % 8))
    lt, metadata, ring, pb_stsd1, pb_qual, pb_stsd2 = append_module('lt', 5, geometry=GEOMETRY - len(image))
    hook(0x11ee86370, 0x34000e20, lt)
    hook(0x11f03d878, 0xaa1503e0, metadata)
    hook(0x11f0ed824, 0x52a1fc00, ring)
    hook(0x11f03f59c, 0x350014e0, pb_stsd1)
    hook(0x11f04196c, 0x35000080, pb_qual)
    hook(0x11f05385c, 0x350001c0, pb_stsd2)
    image.extend(bytes(-len(image) % 8))
    menu, confirm, yes, apply, select, text, restore, scratch, tail = append_module(
        'format', 8,
        title=','.join(map(str, 'ProRes LT\0'.encode('utf-16le'))))
    # Both the initial and re-entry paths open Panasonic screen 1036.
    redirect(0x11c52b8b0, 0x11c52a8b0, menu, False)
    redirect(0x11c58f678, 0x11c52a8b0, menu)
    hook(0x11c5312e4, 0x7100241f, confirm)
    hook(0x11c52a5f8, 0x940e2f9e, yes, True)
    hook(0x11c531324, 0x940e1453, apply, True)
    for site in (0x11c93efc4, 0x11c93f050):
        redirect(site, 0x11c9734e0, restore)
    hook(0x11c44ba0c, 0x790002e0, select)
    hook(0x11e7eb200, 0xa9be53f3, text)
    # Repurpose the unreachable format-1 list and help rows in menu 1036.
    for addr, old, new in (
        (0x11ea0fc60, 1, 10), (0x11ea0fc80, 0x401a0, 0x4218a),
        (0x11ea20b38, 0x01a00001, 0x218a000a), (0x11ea20b3c, 0x24c504e1, 0x24c50f94),
    ):
        words.append((1, addr - BASE, old, new))
    rows = quality_list(quality)
    if len(image) > OG_FMT or len(formats) != OG_LIST - OG_FMT:
        raise ValueError(f'Image overflow at {len(image):#x}')
    image.extend(bytes(OG_FMT - len(image)) + formats + rows)
    if len(image) > IMAGE_SIZE or image[-12:] != struct.pack('<III', 0xffff, 0, 0):
        raise ValueError('Invalid quality list')
    return bytes(image), words, scratch - base, tail - base, badge_blob


LT_KEY = 0x11D


def combine(pkg):
    directory = list(profiles(pkg))
    ops = next(ops for _, key, ops in directory if key == 11)
    image, words, scratch, tail, badge_blob = layout(*(pkg[start:start+size] for _, _, start, size in ops[:2]))
    # Retain native checks and redirect the two menu tables inside the same arena.
    regular = []
    for kind, delta, old, new in ops[2:]:
        if BASE + delta in (0x11C99E7D0, 0x11C99E7F8):
            new = 0x7100281F
        elif new in (0x1e5b4000, 0x1e5b5f00):
            new = 0x1e5b4000 + (OG_LIST if new == 0x1e5b4000 else OG_FMT)
        regular.append((kind, delta, old, new))
    # S2 and S21 must collide only on the checked height instruction.
    # Native preflight rejects either activation order before any writes.
    targets = {delta for _, delta, _, _ in words + regular}
    if len(targets) != len(words) + len(regular):
        raise ValueError('Duplicate target')
    arena = FIXED_BASE - BASE
    badge_off = native_badges.BADGE_ARENA - BASE
    targets.update(range(arena, arena + IMAGE_SIZE, 4))
    targets.update(range(badge_off, badge_off + len(badge_blob), 4))
    allowed = {258: 0x52813A00, 277: 0x5281E000}
    for _, key, other in directory:
        if key == 11:
            continue
        overlaps = []
        for kind, delta, old, new in other:
            if not targets.isdisjoint(range(delta, delta + (new if kind == 2 else 4), 4)):
                overlaps.append((kind, delta, old, new))
        expected = [(0x101, 0x11CA8E054 - BASE, 0x5281F000, allowed[key])] if key in allowed else []
        if overlaps != expected:
            raise ValueError(f'Unexpected overlap with profile {key}: {overlaps}')
    # The base switch owns both native tables. LT owns only the code
    # before them and its own sites, so either switch can be undone first.
    # Skip the mutable picker rows when Q compares the installed bytes.
    table = directory[0][0]
    result = bytearray(pkg[:table + len(directory) * PROFILE.size])
    at = next(pos for pos, key, _ in directory if key == 11) + PROFILE.size
    result[at:at] = PROFILE.pack(LT_KEY, 1, b'ProRes LT', 0, 0, 0)
    struct.pack_into('<H', result, 18, len(directory) + 1)
    payload = bytearray()

    def blob(offset, data):
        op = (2, offset, len(payload), len(data))
        payload.extend(data)
        return op

    records = []
    for _, key, other in directory:
        if key == 11:
            records.append([blob(arena + OG_FMT, image[OG_FMT:]), *regular])
            records.append([blob(arena, image[:scratch]),
                            blob(arena + tail, image[tail:OG_FMT]),
                            blob(badge_off, badge_blob), *words])
        else:
            records.append([blob(delta, pkg[old:old+new]) if kind == 2 else (kind, delta, old, new)
                            for kind, delta, old, new in other])
    offset = len(result) + OP.size * sum(map(len, records))
    struct.pack_into('<I', result, 28, offset)
    for i, other in enumerate(records):
        struct.pack_into('<II', result, table + i * PROFILE.size + 28,
                         len(result), len(other))
        for kind, delta, old, new in other:
            result.extend(OP.pack(kind, delta, old + offset if kind == 2 else old, new))
    result.extend(payload)
    struct.pack_into('<II', result, 8, len(result), fnv1a32(result[32:]))
    return bytes(result)


def build(language):
    files = release(language)
    files['S9MOD.PKG'] = combine(files['S9MOD.PKG'])
    files['S9GYRO.DAT'] = patch_gyro(files['S9GYRO.DAT'])
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--language', choices=('EN', 'CN'), default='EN')
    args = parser.parse_args()
    files = build(args.language)
    args.directory.mkdir(parents=True)
    for name, data in files.items():
        (args.directory / name).write_bytes(data)
