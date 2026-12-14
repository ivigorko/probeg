"""Проверки обнаружения отличий и подтверждения отчёта."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from tools.visual_check import compare, report


def sample(width=60, shift=0, color="black"):
    image = Image.new("RGB", (width, 40), "white")
    image.paste(color, (10 + shift, 10, 30 + shift, 30))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class VisualTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.diff = self.out / "diff.png"

    def test_self_and_antialiasing(self):
        self.assertEqual(compare(sample(), sample(), self.diff), 0)
        self.assertEqual(compare(sample(), sample(color="#080808"), self.diff), 0)
        self.assertFalse(self.diff.exists())

    def test_shift_and_resize(self):
        self.assertEqual(compare(sample(), sample(shift=1), self.diff), 40)
        self.assertTrue(self.diff.is_file())
        self.assertEqual(compare(sample(), sample(width=61), self.diff), 40)
        self.assertEqual(compare(sample(width=61), sample(), self.diff), 40)

    def test_approval_scope(self):
        rows = [{"label": "Главная", "status": "Изменено", "hash": "a", "files": {}}]

        def result(base="first", head="second", approved=""):
            with redirect_stdout(io.StringIO()):
                return report(self.out, rows, base, head, approved)

        self.assertEqual(result(), 1)
        code = json.loads((self.out / "result.json").read_text(encoding="utf-8"))["approval"]
        self.assertTrue(code)
        self.assertEqual(result(approved=code), 0)
        self.assertEqual(result(head="third", approved=code), 1)
        self.assertEqual(result(base="other", approved=code), 1)
        rows[0]["hash"] = "b"
        self.assertEqual(result(approved=code), 1)
        rows[0]["status"] = "Ошибка"
        self.assertEqual(result(approved=code), 2)
        self.assertFalse(json.loads((self.out / "result.json").read_text(encoding="utf-8"))["approval"])
        rows[0]["status"] = "Совпадает"
        self.assertEqual(result(), 0)
