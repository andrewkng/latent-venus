"""Build and emulate the expanded stock MOV-only UNIV package."""

import hashlib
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
    cam.uc.mem_write(U.AREA, bytes([area, 0xFF]))


def verify(model):
    cam = model.Camera(None)
    for address in (L.ACTIVE_DRIVER, U.QUALITY, U.FILE_FORMAT, U.AREA):
        cam.uc.mem_map(address & ~4095, 4096)
    cam.boot()
    cam.tick(20)
    assert cam.state(L.S_MODE) == L.M_UNIV
    assert cam.state(L.S_VID) == 0
    assert cam.sites() == ["armed"] * 3
    for mode in L.VIDEO_SPECS:
        assert cam.video(mode) == (len(L.video_words(mode)), 0)
    cases = [
        (qid, driver, 6, 0 if driver in U.FULL_DRIVERS else 2, L.frame_ticks(page), page)
        for (qid, driver), page in U.PAGES.items()
    ]
    cases.extend(
        [
            (0xBB, 14, 6, 0, 1000000, U.PAGES[0xBB, 14]),  # automatic APS-C
            (0xBB, 14, 6, 1, 1000000, 0),  # pixel/pixel
            (0xBB, 1, 6, 2, 1000000, 0),  # inconsistent area
            (0xBB, 1, 4, 0, 1000000, 0),  # MP4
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
    for file, (qid, driver, fmt, area, ticks, page) in enumerate(cases, 8001):
        select(cam, qid, driver, fmt, area)
        gyro, ibis, lag = cam.record(file, 950, ticks, first_ms=350)
        # A different setting while the writer is pending must not affect the clip.
        select(cam, 0x13A if qid != 0x13A else 0xBB)
        cam.tick(16)
        filename = L.g.expected_path(103, file, "JSONL")
        outputs = {k for k in cam.out if k.startswith(filename.rsplit(".", 1)[0] + ".")}
        if page:
            fps, frame, crop, ro = L.VIDEO[page]
            assert outputs == {filename}, (qid, outputs, cam.status())
            assert cam.out[filename] == L.g.expected_jsonl(
                gyro, ibis[::2], 2, lag_ms=lag, fps=fps, frame=frame, crop=crop, readout_ms=ro
            ), hex(qid)
        else:
            assert not outputs, outputs
        assert f"quality ID {qid}, driver {driver}" in cam.status(), cam.status()
    assert f"not logged {sum(c[-1] == 0 for c in cases)}," in cam.status()
    assert cam.state(L.S_VAR) == 4
    # Failed synchronization must not fall through to the legacy raw writer.
    select(cam, 0xBB)
    for number, (samples, first) in enumerate(((450, 350), (950, None), (1200, 1700)), 8501):
        cam.record(number, samples, 1000000, first_ms=first)
        cam.tick(16)
        prefix = L.g.expected_path(103, number, "JSONL").rsplit(".", 1)[0] + "."
        assert not any(path.startswith(prefix) for path in cam.out), cam.status()
    assert f"not logged {sum(c[-1] == 0 for c in cases) + 3}," in cam.status()
    assert cam.state(L.S_JSONL) == 0
    assert {a for a, _, _ in cam.stray if not 0x11E5AA000 <= a < 0x11E5AB000} <= {a for _, a, _, _ in L.SITES}
    assert model.Camera("6K65").boot().state(L.S_MODE) == L.M_CHECK
    print(cam.status())


def main():
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    U.configure()
    import camera_model as model

    assert len(U.PAGES) == 114 and len(L.VIDEO) == 63
    assert len({qid for qid, _ in U.PAGES}) == 78
    assert L.ibis_layout()["end"] <= L.VARIANTS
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
        format="MOV FULL / APS-C",
        area_address=hex(U.AREA),
        quality_address=hex(U.QUALITY),
        driver_address=hex(L.ACTIVE_DRIVER),
        scope="Stock real-time MOV only, no Pixel/Pixel or S&Q",
        sensor_timing_measured=False,
        jsonl_only=True,
        profiles=[
            {
                "qid": qid,
                "driver": driver,
                "area": "FULL" if driver in U.FULL_DRIVERS else "APS-C",
                "page": page,
                "rate": L.VIDEO[page][0],
                "frame": L.VIDEO[page][1],
                "crop": L.VIDEO[page][2],
                "estimated_readout_ms": L.VIDEO[page][3],
            }
            for (qid, driver), page in U.PAGES.items()
        ],
    )
    manifest["memory"]["capacity_seconds"].pop("gcsv_only")
    manifest["logger_change"]["effect"] = "Combined JSONL only for recognized profiles with valid timing."
    dest = HERE / "dist"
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
