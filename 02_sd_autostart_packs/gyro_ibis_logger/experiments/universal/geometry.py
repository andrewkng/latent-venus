"""Apply measured sensor rectangles to a combined UNIV JSONL, retaining sample bytes."""

import argparse
import json
import os
import re
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

FIELDS = ("cropX", "cropY", "cropWidth", "cropHeight")
RECT = re.compile(rb'"cropX":\d+,"cropY":\d+,"cropWidth":\d+,"cropHeight":\d+')


def linear(first, last, count):
    if count < 2:
        raise ValueError("linear motion requires two or more frames")
    for i in range(count):
        yield tuple(round(a + (b - a) * i / (count - 1)) for a, b in zip(first, last, strict=True))


def measured(lines):
    for i, line in enumerate(lines, 1):
        row = json.loads(line)
        if set(row) != {"frameNumber", *FIELDS} or row["frameNumber"] != i:
            raise ValueError(f"expected one sensor rectangle for frame {i}")
        yield tuple(row[k] for k in FIELDS)


def transform(lines, rectangles):
    bounds = None
    for i, (line, rect) in enumerate(zip(lines, rectangles, strict=True), 1):
        row = json.loads(line)
        frame = row["frame"]
        if (
            row["magicString"] != "GyroflowProtobuf"
            or frame["frameNumber"] != i
            or not frame["imu"]
            or not frame["ibis"]
        ):
            raise ValueError(f"invalid combined frame {i}")
        if i == 1:
            camera = row["header"]["camera"]
            if camera["cameraModel"] != "DC-S9" or (
                camera["sensorPixelWidth"],
                camera["sensorPixelHeight"],
            ) != (5952, 3968):
                raise ValueError("expected UNIV sensor coordinates")
            bounds = tuple(frame[k] for k in FIELDS)
        if tuple(frame[k] for k in FIELDS) != bounds:
            raise ValueError("input already has moving geometry")
        left, top, width, height = bounds
        x, y, w, h = rect
        if (
            any(type(v) != int for v in rect)
            or min(w, h) <= 0
            or x < left
            or y < top
            or x + w > left + width
            or y + h > top + height
        ):
            raise ValueError(f"rectangle outside source crop at frame {i}")
        replacement = ",".join(f'"{key}":{value}' for key, value in zip(FIELDS, rect, strict=True))
        result, n = RECT.subn(replacement.encode(), line)
        if n != 1:
            raise ValueError("expected original UNIV frame layout")
        yield result
    if bounds is None:
        raise ValueError("empty clip")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--frames", type=int, help="trim excess tail records to a confirmed video frame count"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--measured", type=Path, help="one measured EIS or Live Cropping rectangle per frame")
    group.add_argument(
        "--linear",
        type=int,
        nargs=9,
        metavar="N",
        help="frame count, start x y w h, end x y w h (approximation)",
    )
    args = parser.parse_args()
    if args.output.suffix.lower() != ".jsonl" or args.output.exists():
        parser.error("choose a new .JSONL destination")
    with TemporaryDirectory(dir=args.output.parent) as work, args.source.open("rb") as source:

        def confirmed():
            if args.frames is None:
                yield from source
                return
            if args.frames <= 0:
                raise ValueError("invalid video frame count")
            count = 0
            for count, line in enumerate(islice(source, args.frames), 1):
                yield line
            if count != args.frames:
                raise ValueError("fewer combined frames than video frames")

        temp = Path(work) / "combined.JSONL"
        with temp.open("wb") as out:
            if args.measured:
                with args.measured.open("rb") as rows:
                    out.writelines(transform(confirmed(), measured(rows)))
            else:
                count, *coords = args.linear
                out.writelines(transform(confirmed(), linear(coords[:4], coords[4:], count)))
        # Publish only a completely validated stream and never replace another clip.
        if os.name == "nt":
            temp.rename(args.output)
        else:
            os.link(temp, args.output)


if __name__ == "__main__":
    main()
