"""The local add-on hook (ygomath/addons.py): what it finds, what it refuses, and the tests add-ons bring."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ygomath import addons  # noqa: E402


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / ("hooktest%d" % id(self))
        web = self.root / "demo" / "web"
        (web / "obs").mkdir(parents=True)
        (web / "page.js").write_text("window.YGOMathAddon({name: 'demo', show() {}});", encoding="utf-8")
        (web / "page.css").write_text(".demo {}", encoding="utf-8")
        (web / "obs" / "board.html").write_text("<p>board</p>", encoding="utf-8")
        (self.root / "demo" / "routes.py").write_text(
            "def hello(handler, who):\n    return {'hello': who}\n\n"
            "ROUTES = [('GET', r'/api/demo/(\\w+)', hello)]\n", encoding="utf-8")
        (self.root / "Not-an-addon").mkdir()
        (self.root / "empty").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_folder_means_no_addons(self):
        gone = Path(self.tmp.name) / "nothing-here"
        self.assertEqual(addons.names(gone), [])
        self.assertEqual(addons.pages(gone), [])
        self.assertEqual(addons.routes(gone), [])
        self.assertIsNone(addons.web_file("/addons/demo/page.js", gone))

    def test_names_and_pages(self):
        self.assertEqual(addons.names(self.root), ["demo", "empty"])
        self.assertEqual(addons.pages(self.root), [
            {"name": "demo", "script": "/addons/demo/page.js", "style": "/addons/demo/page.css"}])

    def test_web_files_stay_inside_the_web_folder(self):
        ok = addons.web_file("/addons/demo/obs/board.html", self.root)
        self.assertEqual(ok, self.root / "demo" / "web" / "obs" / "board.html")
        for bad in ("/addons/demo/../routes.py", "/addons/demo/..", "/addons/demo/obs/../../routes.py",
                    "/addons/demo/%2e%2e/routes.py", "/addons/other/page.js", "/addons/demo/", "/addons/demo",
                    "/addons/demo/missing.js", "/addons/demo/.hidden", "/addons/Not-an-addon/x.js",
                    "/addons/demo/a/b/c/d/e/f/g.js", "/addons/demo/obs\\board.html"):
            self.assertIsNone(addons.web_file(bad, self.root), bad)

    def test_routes_load_and_a_broken_addon_is_left_out(self):
        (self.root / "broken").mkdir()
        (self.root / "broken" / "routes.py").write_text("ROUTES = [('GET', '/not-api', print)]\n", encoding="utf-8")
        said = []
        found = addons.routes(self.root, log=said.append)
        self.assertEqual([(m, p.pattern) for m, p, _f in found], [("GET", r"/api/demo/(\w+)")])
        self.assertEqual(found[0][2](None, "you"), {"hello": "you"})
        self.assertEqual(len(said), 1)
        self.assertIn("broken", said[0])

    def test_private_folder_never_ships(self):
        if not (ROOT / ".gitignore").is_file() or not (ROOT / "tools" / "build_portable.py").is_file():
            self.skipTest("a download has no ignore file or zip builder to check")
        self.assertIn("private/", (ROOT / ".gitignore").read_text(encoding="utf-8").split())
        sys.path.insert(0, str(ROOT / "tools"))
        import build_portable
        self.assertNotIn("private", build_portable.APP_DIRS)
        self.assertTrue(build_portable.FORBIDDEN.search("private/x/routes.py"))


def load_tests(loader, tests, pattern):
    """Add the tests of the add-ons on this PC (none in a copy without private/)."""
    for name in addons.names():
        folder = addons.DIR / name / "tests"
        if folder.is_dir():
            tests.addTests(loader.discover(str(folder), pattern="test_*.py", top_level_dir=str(ROOT)))
    return tests


if __name__ == "__main__":
    unittest.main()
