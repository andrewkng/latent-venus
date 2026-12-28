"""Optional independent check of the UNIV IDs against local DC-S9 FW 0210 images."""

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "src"), str(HERE.parents[4] / "lumix-s9-mod" / "tools")]
import fw_locate

import universal as U


def main():
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    p05 = Path(fw_locate.require_partition("p05")).read_bytes()
    p06 = Path(fw_locate.require_partition("p06")).read_bytes()

    def table(blob, offset, fmt, count):
        row = struct.Struct(fmt)
        return row.iter_unpack(blob[offset : offset + count * row.size])

    base = 0x10F925E00
    menu = {r[0]: r for r in table(p05, 0x10FA00FB0 - base, "<III", 142)}
    qualities = {r[0]: r for r in table(p05, 0x10FA54D28 - base, "<12I", 503)}
    modes = {r[0]: r for r in table(p06, 0x1CD1370, "<15I", 661)}
    assert struct.unpack_from("<Q", p06, 0x11CCC5328 - 0x11C336000)[0] + 0x14 == U.L.ACTIVE_DRIVER
    assert struct.unpack_from("<Q", p06, 0x11CC961E0 - 0x11C336000)[0] + 0x117 == U.AREA
    timing = {
        (drv, rate): struct.unpack_from("<IIHHI", p06, ptr - 0x11C336000)
        for drv, rate, ptr in table(p06, 0x11E3F58C0 - 0x11C336000, "<IIQ", 96)
    }
    for driver, by_rate in U.CLOCKS.items():
        for rate, hmax in by_rate.items():
            clock, _, actual, _, vmax = timing[driver, round(float(rate) * 100)]
            assert clock == 96000 and actual == hmax
            assert abs(clock * 1000 / actual / vmax - float(rate)) < 0.1
    rate_ids = {
        "23.98": (0, 0),
        "24": (2, 1),
        "25": (1, 2),
        "29.97": (0, 3),
        "47.95": (0, 4),
        "48": (2, 5),
        "50": (1, 6),
        "59.94": (0, 7),
        "100": (1, 10),
        "119.88": (0, 11),
    }
    raster_ids = {"UHD": 11, "C4K": 7, "6K OG": 0, "6K 17:9": 27, "5.9K": 2, "3.3K": 9, "FHD": 12}
    checked = set()
    for name, (_, groups) in U.FORMATS.items():
        for fps, ids in zip(U.RATES, groups):
            system, rate = rate_ids[fps]
            mbps = (
                (150 if fps in U.HFR else 100)
                if name == "FHD"
                else (150 if len(ids) == 2 and fps in U.LOW else 200)
            )
            for qid, codec in zip(ids, (2, 1) if len(ids) == 2 else (1,), strict=True):
                assert menu[qid] == (qid, 6, system)
                descriptor = qualities[qid]
                encoder = modes[descriptor[10]]
                assert descriptor[1] == 6 and descriptor[3] == rate
                assert encoder[5] == codec and encoder[8] == raster_ids[name]
                assert encoder[6] == mbps * 1000000
                assert qid not in checked
                checked.add(qid)
    assert checked == {key for key, (_, fmt, _) in menu.items() if fmt == 6}
    print(len(checked), "MOV IDs and encoder entries verified")
    raster_ids["3.8K"] = 31
    for (fmt, name, fps), ids in U.EXTRA.items():
        system, rate = rate_ids[fps]
        for qid in ids:
            assert menu[qid] == (qid, fmt, system)
            descriptor = qualities[qid]
            encoder = modes[descriptor[10]]
            assert descriptor[1] == fmt and descriptor[3] == rate
            assert encoder[8] == raster_ids[name] and encoder[5] == int(qid >= 0x184)
            assert qid not in checked
            checked.add(qid)
    assert checked == {key for key, (_, fmt, _) in menu.items() if fmt in (5, 6, 11)}
    print(len(checked), "total MOV, MP4 and Lite IDs verified")
    # Stock P06 mode lookup and crop routine with auxiliary settings disabled.
    sys.path.insert(0, str(HERE.parent / "s35"))
    from verify_ana import crops

    routes = {
        ("UHD", 2): [(0x40000019, 14), (0x40000017, 14), (0x24000000B, 14), (0x14000000F, 14)],
        ("C4K", 4): [(0x4000000F, 14), (0x4000000D, 14), (0x240000006, 14), (0x14000000A, 14)],
        ("3.3K", 0): [(0x40000005, 13), (0x40000007, 13), (0x240000001, 13), (0x140000004, 13)],
        ("FHD", 2): [(0x40000024, 14), (0x40000028, 23), (0x140000018, 23)],
    }
    for (name, aspect), entries in routes.items():
        result = crops(p06, [], {name: [mode for mode, _ in entries]}, aspect)[name]
        assert result == [(driver, *U.APSC_CROPS[name]) for _, driver in entries], (name, result)
    for aspect, ids, frame in [(4, [11, 12], (6000, 3168)), (2, [32, 33], (6000, 3368))]:
        assert crops(p06, [], {"full": [0x40000000 + i for i in ids]}, aspect)["full"] == [(1, *frame)] * 2
    high = crops(p06, [], {"high": [0x4000001F, 0x40000023, 0x140000015, 0x24000000F]}, 2)["high"]
    assert high == [(d, 6000, 3368) for d in [24, 17, 24, 24]]
    for name, aspect, driver, indices in [
        ("3.3K", 0, 13, range(8, 11)),
        ("C4K", 4, 14, range(17, 21)),
        ("UHD", 2, 14, range(27, 31)),
        ("FHD", 2, 14, range(41, 45)),
    ]:
        result = crops(p06, [], {name: [0x40000000 + i for i in indices]}, aspect)[name]
        assert result == [(driver, *U.FORMATS[name][0])] * len(indices), (name, result)
    for first in (0x40000002, 0x140000001):
        result = crops(p06, [], {"lite": [first, first + 1, first + 2]}, 1)["lite"]
        assert result == [(1, 5952, 3968), (13, 3984, 2656), (13, 3840, 2560)], result
    print("APS-C, C4K, FHD, Pixel/Pixel and Lite crop paths verified")


if __name__ == "__main__":
    main()
