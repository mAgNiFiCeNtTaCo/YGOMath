"""tools/build_portable.py: what may go in the zip (no data, no tests or notes, nothing naming this PC's user)."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_portable as bp  # noqa: E402


class Portable(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def fake_embed(self):
        z = self.dir / "embed.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("python314._pth", "python314.zip\n.\n# import site\n")
            f.writestr("python.exe", b"MZ")
        return z

    def test_stage_lays_out_the_app_and_nothing_private(self):
        top = bp.stage(self.dir / "YGOMath", self.fake_embed())
        for name in ("Start YGOMath.cmd", "Stop YGOMath.cmd", "Add Desktop and Start menu shortcuts.cmd",
                     "READ ME FIRST.txt", "launch.pyw", "ygomath/calc.py", "web/index.html", "tools/install.py"):
            self.assertTrue((top / name).is_file(), name)
        self.assertEqual((top / "python" / "python314._pth").read_text(encoding="utf-8").splitlines(),
                         ["python314.zip", ".", ".."])
        self.assertFalse((top / "data").exists())
        self.assertEqual(bp.forbidden_files(top), [])
        start = (top / "Start YGOMath.cmd").read_text(encoding="ascii")
        self.assertIn(r'"python\pythonw.exe" launch.pyw', start)
        self.assertIn(bp.app_version(), (top / "READ ME FIRST.txt").read_text(encoding="utf-8"))

    def test_forbidden_files_are_found(self):
        top = self.dir / "t"
        for rel in ("data/ygomath.db", "data/phone.json", "tests/test_x.py", "ygomath/__pycache__/a.pyc",
                    "specs/shots/a.png", "web/app.js", "python/Lib/data/ok.txt"):
            (top / rel).parent.mkdir(parents=True, exist_ok=True)
            (top / rel).write_text("x")
        self.assertEqual(bp.forbidden_files(top), ["data/phone.json", "data/ygomath.db", "specs/shots/a.png",
                                                   "tests/test_x.py", "ygomath/__pycache__/a.pyc"])

    def test_a_file_naming_the_builders_user_folder_is_found(self):
        top = self.dir / "m"
        top.mkdir()
        (top / "a.txt").write_text(r"C:\Users\SomeOne\x")
        (top / "b.txt").write_bytes(r"c:\users\someone\y".encode("utf-16-le"))
        (top / "c.txt").write_text("nothing here")
        form = r"\users\someone"
        marks = [form.encode("utf-8"), form.encode("utf-16-le")]
        self.assertEqual(bp.files_with_builder_marks(top, marks), ["a.txt", "b.txt"])


if __name__ == "__main__":
    unittest.main()
