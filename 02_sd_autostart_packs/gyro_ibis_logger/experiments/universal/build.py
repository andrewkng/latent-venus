"""Build and emulate the expanded stock JSONL-only UNIV package."""

import argparse
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import layout as L
import universal as U


def select(cam, qid, driver=1, fmt=6, area=0):
    cam.uc.mem_write(L.ACTIVE_DRIVER, struct.pack("<I", driver))
    cam.uc.mem_write(U.QUALITY, struct.pack("<H", qid))
    cam.uc.mem_write(U.FILE_FORMAT, bytes([fmt, 0xFF]))
    cam.uc.mem_write(U.SQ_FLAG, b"\0" * 3)
    cam.uc.mem_write(U.SQ_DOUBLE, b"\0" * 2)
    cam.uc.mem_write(U.AREA, bytes([area, 0xFF]))


def verify(model):
    cam = model.Camera(None)
    for address in (L.ACTIVE_DRIVER, U.QUALITY, U.FILE_FORMAT, U.AREA, U.RECT_BASE):
        cam.uc.mem_map(address & ~4095, 4096)
    cam.boot()
    cam.tick(20)
    assert cam.state(L.S_MODE) == L.M_UNIV
    assert cam.state(L.S_VID) == 0
    assert cam.sites() == ["armed"] * 3
    for mode in L.VIDEO_SPECS:
        assert cam.video(mode) == (len(L.video_words(mode)), 0)
    cases = [
        (qid, driver, fmt, 1 if pixel else 0 if driver in U.FULL_DRIVERS else 2, L.frame_ticks(page), page)
        for (fmt, qid, driver, pixel), page in U.PAGES.items()
    ]
    if L.UNIV_SQ:
        q, d, f, a, t, page = cases[0]
        num, den = L.g.FRAME_RATES[L.UNIV_SQ[1]]
        cases.extend(
            [(q, d, f, a, L.g.COUNTER_HZ * den // num, 0), (q, d, 5, a, t, 0), (65535, d, f, a, t, 0)]
        )
    else:
        cases.extend(
            [
                (0xBB, 14, 6, 0, 1000000, U.PAGES[6, 0xBB, 14, False]),  # automatic APS-C
                (0xBB, 1, 6, 1, 1000000, 0),
                (0xBB, 14, 6, 4, 1000000, 0),
                (0xBB, 142, 6, 0, 1000000, 0),
                (0x60BB, 14, 6, 0, 1000000, 0),
                (0x232, 13, 5, 1, 800800, 0),
                (0x23F, 23, 11, 1, 200200, 0),
                (0xBB, 1, 6, 2, 1000000, 0),  # inconsistent area
                (0xBB, 1, 5, 0, 1000000, 0),  # MP4
                (0xBB, 1, 6, 0, 800800, 0),
                (0xBB, 1, 6, 0, 1001000, 0),
                (0xBC, 1, 6, 0, 1000000, 0),
                (0xB8, 14, 6, 2, 500500, 0),
                (0xB7, 14, 6, 2, 500000, 0),
                (0xB8, 1, 6, 0, 500000, 0),
                (0xE7, 14, 6, 2, 500000, 0),
                (0xFFFF, 1, 6, 0, 1000000, 0),
                (0xBB, 1, 6, 0, 1000000, 4),
            ]
        )
    cases = [(*case, 0, 0, 0) for case in cases]
    if not L.UNIV_SQ:
        cases.extend(
            (
                qid,
                d,
                f,
                1 if pixel else 0 if d in U.FULL_DRIVERS else 2,
                L.frame_ticks(page),
                page,
                1,
                rate,
                0,
            )
            for (f, qid, d, pixel, rate), page in U.AUTO.items()
        )
        page = U.AUTO[6, 188, 14, False, 60]
        cases.extend(
            [
                (188, 14, 6, 2, 400400, page, 0, 30, 1),
                (188, 14, 6, 2, 400400, page, 0, 30, 256),
                (188, 14, 6, 2, 400400, 0, 1, 0, 0),
                (188, 14, 6, 2, 400400, 0, 1, 48, 0),
                (188, 14, 6, 2, 1001000, 0, 1, 60, 0),
                (188, 14, 6, 2, 1001000, 0, 1, 180, 0),
                (188, 14, 6, 2, 1001000, 0, 2, 60, 0),
                (188, 14, 6, 2, 1001000, U.PAGES[6, 188, 14, False], 0, 60, 0),
            ]
        )
    # Simulate a moving scaled crop, then verify slot reuse on the next clip.
    original = cam.hook
    changes = 0

    def moving(index, resume, free):
        nonlocal changes
        if index == 2:
            changes += 1
            cam.uc.mem_write(U.RECT_BASE + 32, struct.pack("<4I", changes, 8, 3840, 2160))
        return original(index, resume, free)

    cam.hook = moving
    for file, (qid, driver, fmt, area, ticks, page, flag, speed, double) in enumerate(cases, 8001):
        select(cam, qid, driver, fmt, area)
        cam.uc.mem_write(U.SQ_FLAG, struct.pack("<BH", flag, speed))
        cam.uc.mem_write(U.SQ_DOUBLE, struct.pack("<H", double))
        gyro, ibis, lag = cam.record(file, 950, ticks, first_ms=350)
        # A different setting while the writer is pending must not affect the clip.
        select(cam, 0x13A if qid != 0x13A else 0xBB)
        cam.tick(16)
        if file == 8001:
            cam.hook = original
            assert "rect 2: 1 8 3840 2160" in cam.status(), cam.status()
            assert f"rect 5: {changes} 8 3840 2160 changes {changes - 1}" in cam.status(), cam.status()
            cam.uc.mem_write(U.RECT_BASE, bytes(48))
        else:
            assert "rect 5: 0 0 0 0 changes 0" in cam.status()
        assert (
            f"SQ flags {flag + 256 * ((double & 255) | ((double >> 8) << 4))} rate {speed}," in cam.status()
        )
        filename = L.g.expected_path(103, file, "JSONL")
        outputs = {k for k in cam.out if k.startswith(filename.rsplit(".", 1)[0] + ".")}
        if page:
            fps, frame, crop, ro = L.VIDEO[page]
            assert outputs == {filename}, (qid, outputs, cam.status())
            expected = L.g.expected_jsonl(
                gyro, ibis[::2], 2, lag_ms=lag, fps=fps, frame=frame, crop=crop, readout_ms=ro
            )
            actual = cam.out[filename]
            if L.UNIV_SQ or page in U.PLAYBACK:
                num, den = L.g.FRAME_RATES[L.UNIV_SQ[1] if L.UNIV_SQ else U.PLAYBACK[page]]
                clip = json.loads(actual.splitlines()[0])["header"]["clip"]
                assert clip["fileFrameRate"] == num / den
                assert clip["sensorFrameRate"] == clip["recordFrameRate"] != num / den
                expected = expected.replace(
                    f'"fileFrameRate":{clip["sensorFrameRate"]}'.encode(),
                    f'"fileFrameRate":{num / den}'.encode(),
                    1,
                )
            assert actual == expected, hex(qid)
        else:
            assert not outputs, outputs
        assert f"quality ID {qid}, driver {driver}" in cam.status(), cam.status()
    assert f"not logged {sum(c[5] == 0 for c in cases)}," in cam.status()
    assert cam.state(L.S_VAR) == cases[-1][5]
    # Failed synchronization must not fall through to the legacy raw writer.
    select(cam, *cases[0][:4])
    for number, (samples, first) in enumerate(((240, 350), (950, None), (1200, 1700)), 8501):
        cam.record(number, samples, cases[0][4], first_ms=first)
        cam.tick(16)
        prefix = L.g.expected_path(103, number, "JSONL").rsplit(".", 1)[0] + "."
        assert not any(path.startswith(prefix) for path in cam.out), cam.status()
    assert f"not logged {sum(c[5] == 0 for c in cases) + 3}," in cam.status()
    assert cam.state(L.S_JSONL) == 0
    assert {a for a, _, _ in cam.stray if not 0x11E5AA000 <= a < 0x11E5AB000} <= {a for _, a, _, _ in L.SITES}
    assert model.Camera("6K65").boot().state(L.S_MODE) == L.M_CHECK
    print(cam.status())


def main():
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--sq", nargs=2, metavar=("CAPTURE", "PLAYBACK"))
    sq = parser.parse_args().sq
    U.configure(sq)
    import camera_model as model

    if sq:
        assert U.PAGES and all(key[0] == U.MOV for key in U.PAGES)
        assert all(v[0] == sq[0] for v in L.VIDEO.values())
    else:
        assert len(U.PAGES) == 236 and len(L.VIDEO) == 179 and len(U.AUTO) == 158
        assert len({qid for _, qid, _, _ in U.PAGES}) == 100
        assert {(fmt, qid) for fmt, qid, _, _ in U.PAGES if fmt != U.MOV} == {
            (fmt, qid) for (fmt, _, _), ids in U.EXTRA.items() for qid in ids
        }
    for (fmt, qid, driver, pixel), page in U.PAGES.items():
        assert 0 <= fmt < 16 and 0 <= qid < 4096 and 0 <= driver < 128 and 0 < page < 256
        if pixel:
            _, frame, crop, _ = L.VIDEO[page]
            assert frame == crop and page != U.PAGES[fmt, qid, driver, False]
    assert L.ibis_layout()["end"] <= U.rect_log()
    assert L.VARIANTS + L.VARIANT_COUNT * L.VARIANT_SIZE == L.EXT_CODE
    assert all(len(L.variant_page(i)) == L.VARIANT_SIZE for i in range(L.VARIANT_COUNT))
    verify(model)
    manifest = model.MANIFEST
    for name in ("video_4KOG60", "video_6K65", "camera_tested_before"):
        del manifest[name]
    manifest.update(
        pack="experimental_stock_UNIV",
        camera_tested=False,
        camera_tested_modes=[],
        modes={"CHECK": 0, "UNIV": 8},
        format="MOV S&Q" if sq else "MOV / MP4 / MP4 Lite FULL / APS-C / Pixel",
        crop_observation_address=hex(U.RECT_BASE),
        sq_addresses=[hex(a) for a in (U.SQ_FLAG, U.SQ_RATE, U.SQ_DOUBLE)],
        area_address=hex(U.AREA),
        quality_address=hex(U.QUALITY),
        driver_address=hex(L.ACTIVE_DRIVER),
        scope=f"Experimental MOV S&Q {sq[0]} to {sq[1]}"
        if sq
        else "Stock real-time and experimental automatic MOV S&Q, no dynamic crops",
        sensor_timing_measured=False,
        jsonl_only=True,
        profiles=[
            {
                "format": fmt,
                "qid": qid,
                "driver": driver,
                "area": "Pixel/Pixel" if pixel else "FULL" if driver in U.FULL_DRIVERS else "APS-C",
                "page": page,
                "file_rate": sq[1] if sq else U.PLAYBACK.get(page, L.VIDEO[page][0]),
                "auto_sq_rate": speed,
                "rate": L.VIDEO[page][0],
                "frame": L.VIDEO[page][1],
                "crop": L.VIDEO[page][2],
                "estimated_readout_ms": L.VIDEO[page][3],
            }
            for (fmt, qid, driver, pixel, speed), page in (
                {(*k, 0): v for k, v in U.PAGES.items()} | U.AUTO
            ).items()
        ],
    )
    manifest["memory"]["capacity_seconds"].pop("gcsv_only")
    manifest["logger_change"]["effect"] = "Combined JSONL only for recognized profiles with valid timing."
    dest = HERE / "dist"
    if sq:
        dest = dest / ("SQ-" + "-".join(sq))
    dest.mkdir(exist_ok=True)
    (dest / "manifest.json").write_bytes(model.build_pack.manifest_bytes(manifest))
    with zipfile.ZipFile(dest / "UNIV.zip", "w") as z:
        for name, data in model.FILES.items():
            z.writestr(zipfile.ZipInfo(name), data)
    with zipfile.ZipFile(dest / "UNIV.zip") as z:
        assert set(z.namelist()) == {"S9GYRO.CFG", "S9GYRO.DAT", "S9AUTO.BIN"}
        for name, info in manifest["sd_root_files"].items():
            assert hashlib.sha256(z.read(name)).hexdigest() == info["sha256"]


if __name__ == "__main__":
    main()
