from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from zlib import crc32

from gunnm_mm import recheck
from gunnm_mm.delta import BLOCK, apply, decode, digest, encode, number, package, read_number


class Review(TestCase):
    def setUp(self):
        self.url = "/media/" + "b"*32 + ".webp"
        self.row = dict(key="demo|4", original="<tag>", translation="a-{br}-b",
                        context='<img src="' + self.url + '" alt="第 2 页"><script>alert()</script>')

    def test_single_page(self):
        html = recheck.sheet(self.row, 2, proposal="a")
        self.assertIn("https://paratranz.cn" + self.url, html)
        self.assertIn("控制符序列有变动", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;tag&gt;", html)
        self.assertNotIn("<tag>", html)
        with self.assertRaises(ValueError):
            recheck.sheet(self.row, 1)

    def test_no_evidence(self):
        self.assertIn("没有已标页", recheck.sheet(dict(self.row, context=None)))

    def test_untrusted_or_duplicate(self):
        for ctx in [self.row["context"]*2, self.row["context"].replace("/media/", "//example.org/")]:
            with self.assertRaises(ValueError):
                recheck.sheet(dict(self.row, context=ctx))

    def test_local_capture(self):
        with TemporaryDirectory() as work:
            local = Path(work) / "shot.png"
            local.write_bytes(b"\x89PNG\r\n\x1a\n")
            self.assertIn("data:image/png", recheck.sheet(self.row, 2, local))
            with self.assertRaises(ValueError):
                recheck.sheet(self.row, capture=local)


class Delta(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "base"
        self.target = self.root / "target"
        self.patch = self.root / "test.bps"
        self.out = self.root / "out"
        self.src.write_bytes(bytes(BLOCK * 2))

    def test_numbers(self):
        self.assertEqual(number(128), b"\x00\x80")
        for x in (0, 127, 128, 129, 16511, 16512, 2**32):
            self.assertEqual(x, read_number(BytesIO(number(x))))
        with self.assertRaises(ValueError):
            read_number(BytesIO(bytes(16)))

    def test_literal_fixture(self):
        self.src.write_bytes(b"A")
        self.target.write_bytes(b"B")
        encode(self.src, self.target, self.patch)
        prefix = b"BPS1\x81\x81\x80\x81B"
        for data in (b"A", b"B"):
            prefix += crc32(data).to_bytes(4, "little")
        self.assertEqual(self.patch.read_bytes(), prefix + crc32(prefix).to_bytes(4, "little"))

    def test_round_trip(self):
        for i, data in enumerate((b"X", bytes(BLOCK+1), bytes(14) + b"abc" + bytes(BLOCK*3),
                                  bytes(BLOCK*2) + b"x" * (2**20+1))):
            self.target.write_bytes(data)
            patch = self.root / str(i)
            encode(self.src, self.target, patch)
            output = patch.with_suffix(".test")
            decode(self.src, patch, output, len(data))
            self.assertEqual(output.read_bytes(), data)

    def test_corruption(self):
        self.target.write_bytes(b"hello")
        encode(self.src, self.target, self.patch)
        bad = bytearray(self.patch.read_bytes())
        bad[-1] ^= 1
        self.patch.write_bytes(bad)
        with self.assertRaises(ValueError):
            decode(self.src, self.patch, self.out, 5)
        self.assertFalse(self.out.exists())

    def test_delivery(self):
        self.target.write_bytes(b"x" * BLOCK)
        with self.assertRaises(ValueError):
            package(self.src, self.target, self.out, "demo", "bad", digest(self.target))
        package(self.src, self.target, self.out, "demo", digest(self.src), digest(self.target))
        with ZipFile(self.out / "demo.zip") as archive:
            self.assertEqual(set(archive.namelist()), {"demo.bps", "demo.cue", "manifest.json"})
        restored = apply(self.src, self.out / "demo.bps")
        self.assertEqual(digest(restored), digest(self.target))
        with self.assertRaises(FileExistsError):
            apply(self.src, self.out / "demo.bps")
        with self.assertRaises(ValueError):
            apply(self.target, self.out / "demo.bps")
