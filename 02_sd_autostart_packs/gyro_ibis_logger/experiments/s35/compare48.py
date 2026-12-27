"""Compare locked-off chart MOVs. Positive dy means the test sees lower sensor rows."""

import argparse
import json
import subprocess
from fractions import Fraction

import numpy as np


def frame(path, test=False):
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,avg_frame_rate,time_base:frame=best_effort_timestamp",
                "-of",
                "json",
                path,
            ]
        )
    )
    stream = meta["streams"][0]
    w, h = stream["width"], stream["height"]
    if test:
        if (w, h) not in ((4096, 3072), (3680, 3072)):
            raise ValueError("expected 4096x3072 or 3680x3072")
        pts = [int(f["best_effort_timestamp"]) for f in meta["frames"]]
        rate = Fraction(stream["avg_frame_rate"])
        if rate not in (Fraction(24000, 1001), 24, 25, Fraction(30000, 1001), Fraction(48000, 1001), 48, 50):
            raise ValueError("unexpected capture rate")
        step = 1 / (rate * Fraction(stream["time_base"]))
        if len(pts) < rate or any(abs(t - pts[0] - i * step) > Fraction(1, 2) for i, t in enumerate(pts)):
            raise ValueError("need at least one second with continuous presentation timestamps")
    elif (w, h) != (5952, 3968):
        raise ValueError("expected a stock 5952x3968 reference")
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-ss",
            "0.5",
            "-i",
            path,
            "-map",
            "0:v:0",
            "-frames:v",
            "1",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    return np.frombuffer(raw, np.uint8).reshape(h, w)


def compare(ref, test):
    h, w = test.shape
    oy, ox = (ref.shape[0] - h) // 2, (ref.shape[1] - w) // 2
    win = np.outer(np.hanning(768), np.hanning(768))
    points = []
    for y in (384, h // 2, h - 384):
        for x in (384, w // 2, w - 384):

            def spectrum(img, cx, cy):
                tile = img[cy - 384 : cy + 384, cx - 384 : cx + 384]
                return np.fft.rfft2((tile - tile.mean()) * win)

            prod = spectrum(ref, x + ox, y + oy) * spectrum(test, x, y).conj()
            corr = np.fft.irfft2(prod / np.maximum(abs(prod), 1e-8))
            iy, ix = np.unravel_index(corr.argmax(), corr.shape)
            dy, dx = (np.array([iy, ix]) + 384) % 768 - 384
            score = float(corr.max())
            print(f"{x:4} {y:4}   dx={dx:4} dy={dy:4} peak={score:.3f}")
            points.append((dx, dy, score))
    if min(v[2] for v in points) < 0.08:
        return "Inconclusive. Use detailed nonrepeating targets and identical focus and exposure."
    if any(max(abs(x), abs(y)) > 2 for x, y, _ in points):
        return "Mismatch. Check for framing shift, resampling, stabilization or camera movement."
    return "All nine regions agree within two pixels. Inspect fine detail for interpolation."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("test")
    args = parser.parse_args()
    print(compare(frame(args.reference), frame(args.test, True)))
