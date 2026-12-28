#!/usr/bin/env python3
"""Decode LUMIX DC-S9 STABLE 1.0 TEST8 binary ring log (A:\\S9LOG.BIN, 2,064 B).

Usage:
    python -X utf8 decode_s9log.py S9LOG.BIN
"""
from __future__ import annotations

import pathlib
import struct
import sys

MAGIC = b"S9LG"
HDR_FMT = "<4sHHII"
ENT_FMT = "<BBHI"

EVENT_NAMES = {
    0x01: "BOOT",
    0x02: "PERSIST_STATUS",
    0x05: "SD_BG_OK",
    0x06: "FONT_RETRY",
    0x07: "BLACKBOX_PREV",
    0x10: "REPLAY_WARM_OK",
    0x11: "REPLAY_BUSY",
    0x12: "REPLAY_24HZ_DROP",
    0x13: "REPLAY_ERR",
    0x20: "WAKE_REQ",
    0x21: "WAKE_OPEN_OK",
    0x22: "WAKE_OPEN_FAIL",
    0x23: "WAKE_CLOSE",
    0x24: "HOOK_RETRY",
    0x25: "HOOK_FOREIGN",
    0x26: "WAKE_PIN_DROP",
    0x27: "WAKE_DRAIN_WD",
    0x28: "WAKE_REQ_WD",
    0x29: "HOOK_ALIVE",
    0x2A: "WAKE_GATE_SAMPLE",
    0x2B: "WAKE_GATE_CHG",
    0x2C: "WAKE_PLANE_ACT",
    0x2D: "WAKE_DROP_SNAP",
    0x2E: "OSD_GUARD",
    0x30: "SWITCH",
    0x31: "SWITCH_OK",
    0x40: "REC_EDGE",
    0x41: "REC_FLAG_CHG",
}


def fmt_flags(f: int) -> str:
    bits = []
    if f & 0x01:
        bits.append("OPEN")
    if f & 0x02:
        bits.append("DRAIN")
    bits.append(f"HK={((f >> 2) & 3)}")
    bits.append(f"WA={((f >> 4) & 3)}")
    if f & 0x40:
        bits.append("REC")
    if f & 0x80:
        bits.append("BUSY")
    return ",".join(bits)


def fmt_detail(ev: int, arg0: int, arg1: int) -> str:
    lo, hi = arg1 & 0xFFFF, (arg1 >> 16) & 0xFFFF
    if ev == 0x01:
        return f"wake_or_mode=0x{arg0:04X} boot_or_qual=0x{arg1:08X}"
    if ev == 0x02:
        src = arg1 & 0xFF
        sdr = (arg1 >> 8) & 0xFF
        ext = (arg1 >> 16) & 0xFFFF
        return f"cfg_mode=0x{arg0:04X} cfg_src={src} sd_retry={sdr} ext=0x{ext:04X}"
    if ev == 0x05:
        return f"cfg_mode=0x{arg0:04X} wake={lo} ext=0x{hi:04X}"
    if ev == 0x06:
        return f"font_status={arg0} retries={lo} glyphs={hi}"
    if ev == 0x07:
        return f"archived prev_boot={arg0} prev_seq={arg1}"
    if ev == 0x10:
        return f"active=0x{arg0:04X} C5928=0x{lo:04X} target=0x{hi:04X}"
    if ev == 0x11:
        return f"cfg_mode=0x{arg0:04X} mov_kind={lo} replay_pend={hi}"
    if ev == 0x12:
        return f"cfg_mode=0x{arg0:04X} sys_freq={arg1}"
    if ev == 0x13:
        return f"cfg_mode=0x{arg0:04X} err=0x{arg1:08X}"
    if ev == 0x20:
        wk = arg0 & 0xFF
        hc = (arg0 >> 8) & 1
        ho = (arg0 >> 9) & 1
        return f"wake={wk} hook_seen={hc} open={ho} boot_gest=0x{lo:04X} armed={hi}"
    if ev == 0x21:
        return f"active=0x{arg0:04X} diag={arg1}"
    if ev == 0x22:
        return f"open={arg0} saved_ok={lo} wait_ticks={hi}"
    if ev == 0x23:
        return f"close_reason={arg0} restore_err={arg1}"
    if ev in (0x24, 0x25):
        return f"retry_cnt={arg0} insn=0x{arg1:08X}"
    if ev == 0x26:
        return f"diag={arg0} plane_last={lo} wait_ticks={hi}"
    if ev == 0x27:
        return f"drain0=0x{arg0:04X} drain1=0x{lo:04X} drain2=0x{hi:04X}"
    if ev == 0x28:
        return f"wait_key={arg0} req_tick={arg1}"
    if ev == 0x29:
        dr = arg1 & 0xFF
        wa = (arg1 >> 8) & 0xFF
        hk = (arg1 >> 16) & 0xFF
        idn = (arg1 >> 24) & 0xFF
        return f"hook_calls={arg0} drain={dr} armed={wa} hook_on={hk} init_done={idn}"
    if ev == 0x2A:
        dg = arg0 & 0xFF
        pl = (arg0 >> 8) & 0xFF
        u0 = arg1 & 0xFF
        u10 = (arg1 >> 8) & 0xFF
        u1c = (arg1 >> 16) & 0xFF
        mb = (arg1 >> 24) & 1
        return f"diag={dg} plane_last={pl} ui0={u0} ui10={u10} ui1c={u1c} mode_busy={mb}"
    if ev == 0x2B:
        dg = arg0 & 0xFF
        pl = (arg0 >> 8) & 0xFF
        return f"diag={dg} plane_last={pl} wait_ticks={lo} plane_sent={hi}"
    if ev == 0x2C:
        _acts = {1: "OSD_REFRESH", 2: "P06_PLANE_END", 3: "OSD_REFRESH_UNCOND", 4: "P06_PLANE_END_T2"}
        act = _acts.get(arg0, str(arg0))
        return f"act={act} wait_ticks={lo} sent_at={hi}"
    if ev == 0x2D:
        ac30 = arg1 & 0xF
        dirty = [n for b, n in ((4, "AC40"), (5, "AC42"), (6, "AC43"), (7, "AC45"), (8, "AC28")) if arg1 & (1 << b)]
        flg = [n for b, n in ((9, "1CCE"), (10, "1706=4"), (11, "1223"), (12, "1269"), (13, "BB6F"), (14, "BB70"), (15, "REC")) if arg1 & (1 << b)]
        raw0 = (arg1 >> 16) & 0xFFFF
        return f"C512=0x{arg0:04X} ac30=0x{ac30:X} dirty=[{','.join(dirty)}] flags=[{','.join(flg)}] raw0=0x{raw0:04X}"
    if ev == 0x2E:
        kind = arg0 & 0xFF
        plane = (arg0 >> 8) & 0xFF
        b0 = arg1 & 0xFF
        b1 = (arg1 >> 8) & 0xFF
        b2 = (arg1 >> 16) & 0xFF
        b3 = (arg1 >> 24) & 0xFF
        names = {0: "HB", 1: "REASSERT", 2: "SETTLE_DROP", 3: "WARM_RELOAD", 4: "GUARD_CLOSE"}
        kn = names.get(kind, str(kind))
        if kind == 0:
            return f"kind=HB plane={plane} attr0A={b0} attr9=0x{b1:02X} present_err={b2} recover={b3}"
        if kind in (1, 4):
            return f"kind={kn} plane={plane} attr0A={b0} attr9=0x{b1:02X} loss_checks={b2} recover={b3}"
        if kind == 2:
            return f"kind=SETTLE_DROP plane={plane} attr0A={b0} present_err={b2} b2_retry={b3}"
        if kind == 3:
            return f"kind=WARM_RELOAD mode_ret=0x{arg1:08X}"
        return f"kind={kind} plane={plane} arg1=0x{arg1:08X}"
    if ev == 0x30:
        return f"active=0x{arg0:04X} ret=0x{lo:04X} target=0x{hi:04X}"
    if ev == 0x31:
        return f"active=0x{arg0:04X} C5928=0x{lo:04X} target=0x{hi:04X}"
    if ev == 0x40:
        return f"active=0x{arg0:04X} C5928=0x{lo:04X} target=0x{hi:04X}"
    if ev == 0x41:
        return f"rec_flag={arg0} C5928=0x{lo:04X} active=0x{hi:04X}"
    return f"arg0=0x{arg0:04X} arg1=0x{arg1:08X}"


def decode(data: bytes) -> str:
    if len(data) < 16:
        raise ValueError(f"file too short: {len(data)} bytes")
    magic, ver, cap, seq, boot_cnt = struct.unpack_from(HDR_FMT, data, 0)
    if magic != MAGIC:
        raise ValueError(f"bad magic: {magic!r}")
    lines = [
        f"S9LOG v{ver} | capacity={cap} | total_seq={seq} | boot_cnt={boot_cnt} | bytes={len(data)}",
        "-" * 88,
    ]
    count = min(seq, cap)
    start_seq = seq - count
    for i in range(count):
        s = start_seq + i
        idx = s % cap
        off = 16 + idx * 8
        if off + 8 > len(data):
            break
        ev, flags, arg0, arg1 = struct.unpack_from(ENT_FMT, data, off)
        name = EVENT_NAMES.get(ev, f"EV_0x{ev:02X}")
        lines.append(f"#{s:05d} [{fmt_flags(flags):30s}] {name:14s} {fmt_detail(ev, arg0, arg1)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -X utf8 decode_s9log.py <S9LOG.BIN>", file=sys.stderr)
        return 2
    path = pathlib.Path(sys.argv[1])
    print(decode(path.read_bytes()), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
