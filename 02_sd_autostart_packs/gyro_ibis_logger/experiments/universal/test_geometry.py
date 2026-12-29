import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "src")]
import geometry as G

import layout as L


class Geometry(unittest.TestCase):
    def setUp(self):
        samples = [(51, -25, 102)] * 500
        self.lines = L.g.expected_jsonl(samples, samples[::2], 2, lag_ms=200).splitlines(True)[:3]
        self.path = list(G.linear((0, 0, 3840, 2160), (200, 100, 1920, 1080), 3))

    def test_motion(self):
        self.assertEqual(self.path[1], (100, 50, 2880, 1620))
        rows = [json.dumps({"frameNumber": i, **dict(zip(G.FIELDS, r))}) for i, r in enumerate(self.path, 1)]
        out = list(G.transform(self.lines, G.measured(rows)))
        for before, after, rect in zip(self.lines, out, self.path, strict=True):
            self.assertEqual(G.RECT.sub(b"", before), G.RECT.sub(b"", after))
            self.assertEqual(tuple(json.loads(after)["frame"][k] for k in G.FIELDS), rect)
        with self.assertRaises(ValueError):
            list(G.measured(rows[::-1]))

    def test_rejections(self):
        for rectangles in [self.path[:2], self.path * 2, [(-1, 0, 100, 100)] * 3, [(0, 0, 6000, 100)] * 3]:
            with self.assertRaises(ValueError):
                list(G.transform(self.lines, rectangles))

    def test_publish(self):
        with TemporaryDirectory() as folder:
            src = Path(folder) / "clip.JSONL"
            dst = Path(folder) / "out.JSONL"
            src.write_bytes(b"".join(self.lines))
            args = [
                "geometry",
                str(src),
                str(dst),
                "--linear",
                "2",
                "0",
                "0",
                "3840",
                "2160",
                "200",
                "100",
                "1920",
                "1080",
            ]
            with patch.object(sys, "argv", args), self.assertRaises(ValueError):
                G.main()
            self.assertFalse(dst.exists())
            with patch.object(sys, "argv", args + ["--frames", "2"]):
                G.main()
            self.assertEqual(len(dst.read_bytes().splitlines()), 2)
            self.assertEqual(src.read_bytes(), b"".join(self.lines))


if __name__ == "__main__":
    unittest.main()
