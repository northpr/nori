"""server/bin/plane-update: argv validation, comment/state updates against a stubbed Plane (no network)."""
import contextlib, importlib.machinery, io, os, subprocess, sys, tempfile, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]

STATES = [{"id": "s1", "name": "Todo"}, {"id": "s2", "name": "In Progress"}, {"id": "s3", "name": "Done"}]


def load():
    argv, sys.argv = sys.argv, ["plane-update", "lib"]
    try:
        return importlib.machinery.SourceFileLoader("pu", str(REPO / "server/bin/plane-update")).load_module()
    finally:
        sys.argv = argv


class FakeOb:
    def __init__(self, state="s1", missing=False):
        self.calls, self.state, self.missing = [], state, missing

    def plane(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "GET" and path.startswith("/work-items/"):
            if self.missing:
                raise RuntimeError(f"Plane GET {path}: 404 b'not found'")
            return {"id": "w1", "project": "p1", "state": {"id": self.state, "name": "x"}}
        if method == "GET" and path.endswith("/states/"):
            return {"results": STATES}
        return {}

    def writes(self):
        return [c for c in self.calls if c[0] != "GET"]


def run(argv, text="", ob=None):
    ob = ob or FakeOb()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = load().main(argv, text, ob)
    return rc, out.getvalue(), err.getvalue(), ob


class Updates(unittest.TestCase):
    def test_comment_and_state(self):
        rc, out, _, ob = run(["APP-33", "--state", "done"], "Done: shipped\n- tested")
        self.assertEqual(rc, 0)
        (m1, p1, b1), (m2, p2, b2) = ob.writes()
        self.assertEqual((m1, p1), ("POST", "/projects/p1/work-items/w1/comments/"))
        self.assertEqual(b1["comment_html"], "<p>💻 Laptop: Done: shipped</p><ul><li>tested</li></ul>")
        self.assertEqual((m2, p2, b2), ("PATCH", "/projects/p1/work-items/w1/", {"state": "s3"}))
        self.assertIn("→ Done", out)

    def test_multiword_state_slug(self):
        rc, _, _, ob = run(["APP-1", "--state", "in-progress"])
        self.assertEqual(rc, 0)
        self.assertEqual(ob.writes(), [("PATCH", "/projects/p1/work-items/w1/", {"state": "s2"})])

    def test_comment_only(self):
        rc, _, _, ob = run(["APP-1"], "note")
        self.assertEqual(rc, 0)
        self.assertEqual([c[0] for c in ob.writes()], ["POST"])

    def test_same_state_no_patch(self):
        rc, out, _, ob = run(["APP-1", "--state", "todo"], ob=FakeOb(state="s1"))
        self.assertEqual(rc, 0)
        self.assertEqual(ob.writes(), [])
        self.assertIn("already Todo", out)

    def test_html_escaped(self):
        _, _, _, ob = run(["APP-1"], "<script>x</script> & y")
        self.assertIn("&lt;script&gt;", ob.writes()[0][2]["comment_html"])


class NothingWrittenOnError(unittest.TestCase):
    def test_unknown_state_writes_nothing(self):
        rc, _, err, ob = run(["APP-1", "--state", "in-review"], "comment too")
        self.assertEqual(rc, 2)
        self.assertEqual(ob.writes(), [])
        self.assertIn("in-progress", err)

    def test_missing_ticket(self):
        rc, _, err, ob = run(["APP-999", "--state", "done"], "x", FakeOb(missing=True))
        self.assertEqual(rc, 2)
        self.assertEqual(ob.writes(), [])
        self.assertIn("not found", err)

    def test_nothing_to_do(self):
        rc, _, err, ob = run(["APP-1"], "  \n")
        self.assertEqual(rc, 2)
        self.assertEqual(ob.calls, [])

    def test_comment_too_long(self):
        rc, _, err, ob = run(["APP-1"], "a" * 10001)
        self.assertEqual(rc, 2)
        self.assertEqual(ob.calls, [])

    def exits_2(self, argv):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as c:
            load().main(argv, "x", FakeOb())
        self.assertEqual(c.exception.code, 2)

    def test_bad_args(self):
        self.exits_2(["app-14"])
        self.exits_2(["APP-0"])
        self.exits_2(["APP-33; id"])
        self.exits_2(["APP-33", "--state", "In Progress"])
        self.exits_2(["APP-33", "--state", "done$(id)"])
        self.exits_2(["APP-33", "--title", "x"])
        self.exits_2(["APP-33", "extra"])


class PlaneErrors(unittest.TestCase):
    def test_plane_error_is_reported(self):
        class Broken(FakeOb):
            def plane(self, method, path, body=None):
                raise RuntimeError("Plane GET x: 500 b'boom'")
        rc, _, err, _ = run(["APP-1"], "x", Broken())
        self.assertEqual(rc, 1)
        self.assertIn("500", err)

    def test_missing_token(self):
        class NoToken(FakeOb):
            def plane(self, method, path, body=None):
                raise FileNotFoundError("/home/a/.plane-mcp.env")
        rc, _, err, _ = run(["APP-1"], "x", NoToken())
        self.assertEqual(rc, 1)
        self.assertIn("set-token plane", err)


class OnlyWithPlane(unittest.TestCase):
    def wanted(self, plane):
        d = Path(tempfile.mkdtemp())
        (d / "nori.conf").write_text(f'PRESET="starter"\nPLANE={plane}\n')
        r = subprocess.run(["bash", "-c", '. "$NORI_ROOT/scripts/conf.sh" && nori_bin_wanted plane-update && echo yes || echo no'],
                           env={**os.environ, "NORI_ROOT": str(REPO), "NORI_CONF": str(d / "nori.conf")}, capture_output=True, text=True)
        return r.stdout.strip()

    def test_installed_only_when_plane_is_on(self):
        self.assertEqual(self.wanted("true"), "yes")
        self.assertEqual(self.wanted("false"), "no")


if __name__ == "__main__":
    unittest.main()
