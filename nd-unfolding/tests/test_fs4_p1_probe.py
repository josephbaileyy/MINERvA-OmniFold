"""Tests of the fix study's step (iv) P1 probe (fs4_p1_probe.py, fs4_p1_launch.sh; STEP4-T0-INTERFACE-SPEC.md section 5).

Each refusal and each status has a test, and tests/fs4_p1_mutation.py plants one defect per test.

    python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_p1_probe.py
"""
import ast
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
sys.path.insert(0, str(HERE))
import fs4_p1_probe as P  # noqa: E402
import fb_pilot_s_derived as DV  # noqa: E402

M = REPO / "docs/orchestration/state/measurement-paper"
FD_SUMS = M / "5d-community-20261024/fd/receipts-stab-a1r/full/SHA256SUMS"
FD_QUEUE = M / "5d-community-20261024/fd/receipts-stab-a1r/connect/queue.tsv"
S5E_INV = M / "5d-design-20261023/stage0/INVENTORY.sha256"
# The R family's second pin list (STEP4-T0 spec section 9, P5: credit only if both lists agree)
S5E_F0B = M / "5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b"
RELOC = M / "5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json"
PROBE, LAUNCH, BOUND_LAUNCH = ND / "fs4_p1_probe.py", ND / "fs4_p1_launch.sh", ND / "pfb_copy_launch.sh"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@contextlib.contextmanager
def no_o_noatime():
    """This platform without O_NOATIME, whatever it is (macOS has none; Linux has one)."""
    had = hasattr(os, "O_NOATIME")
    saved = getattr(os, "O_NOATIME", None)
    if had:
        delattr(os, "O_NOATIME")
    try:
        yield
    finally:
        if had:
            os.O_NOATIME = saved


# A harmless flag that every platform has, standing in for O_NOATIME in the fixture reads. Without the real flag a read
# moves the file's atime, which the probe reports as MOVED; the status tests leave atime out of the compared keys, and
# test_a_moved_atime_is_moved shows that the probe compares it.
STAND_IN = os.O_NONBLOCK
NO_ATIME = tuple(k for k in P.FD_KEYS if k != "st_atime_ns")


class Fake:
    """A stat result with one field replaced."""
    def __init__(self, st, **over):
        self.st, self.over = st, over

    def __getattr__(self, k):
        return self.over.get(k, getattr(self.st, k))


# ---------------------------------------------------------------------------------------------- 1. the list
class T1List(unittest.TestCase):
    def test_list_is_the_families_committed_sums(self):
        # FD-STAB's root is the queue's --out root for its control rows, read from the committed queue
        outs = {re.search(r"--out\t(\S+)", ln).group(1) for ln in FD_QUEUE.read_text().splitlines()
                if ln.startswith("stab_control_")}
        roots = {o.split("/runs/control/")[0] + "/" for o in outs}
        self.assertEqual(len(roots), 1, outs)
        root = roots.pop()
        want = []
        for fam, sub in (("S", "runs/control/stability/"), ("B", "runs/control/closure/")):
            for ln in FD_SUMS.read_text().splitlines():
                h, p = ln.split("  ", 1)
                if p.startswith(sub):
                    want.append((fam, root + p, h))
        for ln in S5E_INV.read_text().splitlines():
            h, p = ln.split("  ", 1)
            if re.fullmatch(r"/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s8000[0-3]\d\.npz", p):
                want.append(("C3", p, h))
        self.assertEqual([tuple(r) for r in P.LIST], want)
        f0b = {}
        for ln in S5E_F0B.read_text().splitlines():
            h, p = ln.split("  ", 1)
            f0b.setdefault(p, set()).add(h)
        c3 = [(p, h) for f, p, h in P.LIST if f == "C3"]
        self.assertEqual([(p, f0b.get(p)) for p, _ in c3], [(p, {h}) for p, h in c3],
                         "each C3 pin is also the HPSS f0b manifest's, and only that")
        self.assertEqual(len(P.LIST), 110)
        self.assertEqual({f: sum(r[0] == f for r in P.LIST) for f in ("S", "B", "C3")}, {"S": 52, "B": 18, "C3": 40})
        P.check_list(P.LIST)

    def test_no_protected_path_and_no_discovery_call_in_the_package(self):
        reloc = json.loads(RELOC.read_text())
        orig = [DV.ORIGINAL_NPZ, DV.ORIGINAL_BKG, reloc["bank"][0], reloc["detector_dir"][0]]
        forbidden = orig + [str(Path(p).parent) + "/" for p in orig]
        self.assertTrue(all(len(x) > 25 for x in forbidden))
        for f in (PROBE, LAUNCH):
            t = f.read_text()
            for x in forbidden:
                self.assertNotIn(x, t, f"{f.name} names a protected path or its directory: {x}")
        for root in P.ROOTS.values():
            self.assertFalse(any(root.startswith(x) for x in forbidden), root)
        tree = ast.parse(PROBE.read_text())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        for call in ("glob", "listdir", "scandir", "walk", "iterdir", "environ", "getenv"):
            self.assertNotIn(call, names, f"the probe uses {call}")


# ---------------------------------------------------------------------------------------------- 2. refusals
class T2Refusals(unittest.TestCase):
    ROOTS = {"S": "/r/s/", "B": "/r/b/", "C3": "/r/c/"}
    COUNTS = {"S": 1, "B": 1, "C3": 1}
    H = "a" * 64

    def rows(self, **over):
        rows = {"S": ("S", "/r/s/x.npz", self.H), "B": ("B", "/r/b/d/y.npz", self.H), "C3": ("C3", "/r/c/z.npz", self.H)}
        rows.update(over)
        return list(rows.values())

    def refuses(self, rows, why):
        with self.assertRaises(P.Stop) as cm:
            P.check_list(rows, self.ROOTS, self.COUNTS)
        self.assertEqual(cm.exception.code, 4)
        self.assertIn(why, cm.exception.reason)

    def test_a_good_list_passes(self):
        P.check_list(self.rows(), self.ROOTS, self.COUNTS)

    def test_a_duplicate_path_refuses(self):
        self.refuses(self.rows() + [("S", "/r/s/x.npz", self.H)], "listed twice")

    def test_a_path_outside_its_root_refuses(self):
        self.refuses(self.rows(S=("S", "/r/b/x.npz", self.H)), "is not a plain .npz under")

    def test_a_dotdot_path_refuses(self):
        self.refuses(self.rows(S=("S", "/r/s/../q.npz", self.H)), "is not a plain .npz under")

    def test_a_glob_character_refuses(self):
        self.refuses(self.rows(S=("S", "/r/s/*.npz", self.H)), "is not a plain .npz under")

    def test_a_bad_pin_refuses(self):
        self.refuses(self.rows(S=("S", "/r/s/x.npz", "A" * 64)), "64 lowercase hex")

    def test_a_wrong_count_refuses(self):
        self.refuses(self.rows()[:2], "family counts")

    def test_no_o_noatime_opens_nothing(self):
        calls = []
        with no_o_noatime(), mock.patch.object(P.os, "lstat", side_effect=lambda *a: calls.append(a)), \
                mock.patch.object(P.os, "open", side_effect=lambda *a: calls.append(a)), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            rc = P.main(["probe"])
        self.assertEqual(rc, 3)
        self.assertEqual(calls, [])
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["stop"]["code"], 3)
        self.assertEqual(doc["rows"], [])

    def test_a_bad_list_stops_before_any_open(self):
        calls = []
        bad = list(P.LIST[:-1])
        with mock.patch.object(P, "LIST", tuple(bad)), \
                mock.patch.object(P.os, "lstat", side_effect=lambda *a: calls.append(a)), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = P.main(["probe"])
        self.assertEqual((rc, calls), (4, []))

    def test_usage_takes_no_path_and_no_extra_argument(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for argv in ([], ["probe", "/pscratch/sd/j/josephrb/x.npz"], ["verify"], ["other"]):
                self.assertEqual(P.main(argv), 2, argv)


# ---------------------------------------------------------------------------------------------- 3. the rows
class T3Rows(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.good = self.d / "good.npz"
        self.good.write_bytes(b"pinned bytes")
        self.pin = sha(b"pinned bytes")

    def test_each_status(self):
        (self.d / "other.npz").write_bytes(b"other bytes")
        (self.d / "link.npz").symlink_to(self.good)
        (self.d / "dir.npz").mkdir()
        rows = [("S", str(self.good), self.pin), ("S", str(self.d / "other.npz"), self.pin),
                ("S", str(self.d / "gone.npz"), self.pin), ("S", str(self.d / "link.npz"), self.pin),
                ("S", str(self.d / "dir.npz"), self.pin)]
        with mock.patch.object(P, "FD_KEYS", NO_ATIME):
            got = [r["status"] for r in P.run(rows, STAND_IN)]
            rec = P.run(rows[:1], STAND_IN)[0]
        self.assertEqual(got, ["EQUAL", "UNEQUAL", "MISSING", "NOT-REGULAR", "NOT-REGULAR"])
        self.assertEqual((rec["sha256"], rec["bytes"]), (self.pin, len(b"pinned bytes")))

    def test_every_open_carries_the_noatime_flag(self):
        flags = []
        real = os.open

        def spy(path, fl, *a, **k):
            flags.append(fl)
            return real(path, fl, *a, **k)

        with mock.patch.object(P.os, "open", side_effect=spy):
            P.run([("S", str(self.good), self.pin)], STAND_IN)
        self.assertEqual(len(flags), 1)
        self.assertTrue(flags[0] & STAND_IN and flags[0] & os.O_NOFOLLOW and not flags[0] & (os.O_WRONLY | os.O_RDWR))

    def test_a_refused_noatime_open_is_unreadable_and_not_retried(self):
        calls = []

        def eperm(path, fl, *a, **k):
            calls.append(fl)
            raise PermissionError(1, "Operation not permitted")

        with mock.patch.object(P.os, "open", side_effect=eperm):
            rec = P.run([("S", str(self.good), self.pin)], STAND_IN)[0]
        self.assertEqual(rec["status"], "UNREADABLE")
        self.assertEqual(len(calls), 1, "an O_NOATIME refusal is retried")

    def test_a_file_that_changes_during_its_read_is_moved(self):
        real = os.read
        state = {"n": 0}

        def grow(fd, n):
            state["n"] += 1
            if state["n"] == 1:
                with open(self.good, "ab") as fh:
                    fh.write(b"+")
            return real(fd, n)

        with mock.patch.object(P.os, "read", side_effect=grow):
            rec = P.run([("S", str(self.good), self.pin)], STAND_IN)[0]
        self.assertEqual(rec["status"], "MOVED", rec)

    def test_a_moved_atime_is_moved(self):
        self.assertIn("st_atime_ns", P.FD_KEYS)
        real = os.fstat
        state = {"n": 0}

        def later(fd):
            state["n"] += 1
            st = real(fd)
            return Fake(st, st_atime_ns=st.st_atime_ns + 1) if state["n"] == 2 else Fake(st, st_atime_ns=1)

        with mock.patch.object(P.os, "fstat", side_effect=later):
            rec = P.run([("S", str(self.good), self.pin)], STAND_IN)[0]
        self.assertEqual(rec["status"], "MOVED")
        self.assertEqual(rec["moved"], ["st_atime_ns"])

    def test_the_verdicts(self):
        def rows(*st):
            return [{"family": f, "status": s} for f, s in st]

        counts = {"S": 2, "B": 1}
        v = P.verdicts(rows(("S", "EQUAL"), ("S", "EQUAL"), ("B", "EQUAL")), counts)
        self.assertEqual({f: x["verdict"] for f, x in v.items()}, {"S": "REUSE", "B": "REUSE"})
        v = P.verdicts(rows(("S", "EQUAL"), ("S", "MISSING"), ("B", "UNEQUAL")), counts)
        self.assertEqual({f: x["verdict"] for f, x in v.items()}, {"S": "FALLBACK", "B": "FALLBACK"})
        for bad in ("NOT-REGULAR", "UNREADABLE", "MOVED"):
            v = P.verdicts(rows(("S", "MISSING"), ("S", bad), ("B", "EQUAL")), counts)
            self.assertEqual(v["S"]["verdict"], "INCOMPLETE", bad)
        v = P.verdicts(rows(("S", "EQUAL"), ("B", "EQUAL")), counts)
        self.assertEqual(v["S"]["verdict"], "INCOMPLETE", "a row short")


# ---------------------------------------------------------------------------------------------- 4. read only, no discovery
AUDIT = textwrap.dedent("""
    import json, os, sys
    sys.path.insert(0, sys.argv[1])
    import fs4_p1_probe as P
    rows = json.loads(sys.argv[2])
    ev = []
    def hook(name, args):
        if name == "open":
            ev.append(["open", str(args[0]), str(args[1]), int(args[2] or 0)])
        elif name in ("os.listdir", "os.scandir", "glob.glob", "os.mkdir", "os.rename", "os.remove", "shutil.copyfile"):
            ev.append([name, str(args[0]) if args else ""])
    sys.addaudithook(hook)
    P.run(rows, os.O_NONBLOCK)
    sys.addaudithook(lambda *a: None)
    print(json.dumps(ev))
""")


class T4ReadOnly(unittest.TestCase):
    def test_the_probe_writes_nothing_and_lists_no_directory(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.npz").write_bytes(b"x")
            (d / "sub").mkdir()
            (d / "sub" / "b.npz").write_bytes(b"y")
            rows = [["S", str(d / "a.npz"), sha(b"x")], ["B", str(d / "sub" / "b.npz"), sha(b"z")],
                    ["C3", str(d / "gone.npz"), sha(b"q")]]
            before = sorted(str(p) for p in d.rglob("*"))
            r = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", AUDIT, str(ND), json.dumps(rows)],  # -B: -I ignores PYTHONDONTWRITEBYTECODE
                               capture_output=True, text=True, cwd=d)
            self.assertEqual(r.returncode, 0, r.stderr)
            ev = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertEqual(sorted(str(p) for p in d.rglob("*")), before, "the probe created a file")
        listed = {str(Path(x[1]).resolve()) for x in rows}
        for e in ev:
            self.assertEqual(e[0], "open", f"the probe called {e}")
            path, mode, flags = e[1], e[2], e[3]
            self.assertIn(str(Path(path).resolve()), listed, f"the probe opened {path}, which is not in its list")
            self.assertFalse(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC), e)
            self.assertNotRegex(mode, r"[wax+]", e)
        self.assertEqual(len([e for e in ev if e[0] == "open"]), 2, ev)


# ---------------------------------------------------------------------------------------------- 5. verify
class T5Verify(unittest.TestCase):
    def doc(self):
        rows = [{"family": f, "path": p, "pin": h, "status": "EQUAL", "sha256": h} for f, p, h in P.LIST]
        rows[0] = dict(rows[0], status="MISSING")
        del rows[0]["sha256"]
        with mock.patch.object(P.os, "uname", return_value=("", "host")):
            return P.document(rows, noatime=True)

    def test_a_consistent_document_verifies_and_main_reports_it(self):
        d = self.doc()
        self.assertEqual(P.verify(d), [])
        self.assertEqual(d["families"]["S"]["verdict"], "FALLBACK")
        self.assertEqual(d["families"]["C3"]["verdict"], "REUSE")
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "p1.json"
            f.write_text(json.dumps(d))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(P.main(["verify", str(f)]), 0)
            self.assertIn("P1 S  FALLBACK", out.getvalue())
            d["families"]["S"]["verdict"] = "REUSE"
            f.write_text(json.dumps(d))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(P.main(["verify", str(f)]), 6)

    def test_each_inconsistency_is_found(self):
        d = self.doc()
        d["families"]["S"]["verdict"] = "REUSE"
        self.assertIn("the families' verdicts are not those of the rows", P.verify(d))
        d = self.doc()
        d["rows"][1]["status"] = "UNEQUAL"
        self.assertTrue(any("does not match its sha256" in b for b in P.verify(d)))
        d = self.doc()
        d["rows"][1], d["rows"][2] = d["rows"][2], d["rows"][1]
        self.assertIn("the rows are not LIST's rows in LIST's order", P.verify(d))
        d = self.doc()
        d["list_sha256"] = "0" * 64
        self.assertIn("list_sha256 is not LIST's", P.verify(d))
        d = self.doc()
        d["stop"] = {"code": 3, "reason": "x"}
        self.assertTrue(any("the probe stopped" in b for b in P.verify(d)))


# ---------------------------------------------------------------------------------------------- 6. the launcher
STUB_SSH = """#!/bin/sh
printf '%s\\n' "$@" >> "$STUB/args"
for a; do last=$a; done
case "$last" in
  ssh\\ *) exec sh -c "$last" ;;
esac
tee "$STUB/stdin" | sh -c "$last"
"""


class T6Launcher(unittest.TestCase):
    def test_the_launcher_pins_the_probe_and_reuses_the_bound_bootstrap_and_hops(self):
        text, bound = LAUNCH.read_text(), BOUND_LAUNCH.read_text()
        self.assertIn(f'S="$HERE/fs4_p1_probe.py"; SHA={sha(PROBE.read_bytes())}\n', text)
        for pat in (r"^BOOT=[0-9a-f]+$", r"^SSH=\(.*\)$", r"^HOP=\(.*\n.*\)$"):
            self.assertEqual(re.search(pat, text, re.M).group(0), re.search(pat, bound, re.M).group(0), pat)
        self.assertIn('INNER="/usr/bin/python3 -I -S -c \'import sys;exec(bytes.fromhex(sys.argv[1]))\' $BOOT $SHA probe"',
                      text)
        self.assertIn('> "$F/p1-probe.json" 2> "$F/p1-probe.err"', text)
        self.assertIn("# Usage: bash fs4_p1_launch.sh <new empty dir> <loginNN>", text)

    def test_the_launcher_refuses_other_bytes_and_runs_the_pinned_ones_through_the_bootstrap(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            (d / "bin" / "ssh").write_text(STUB_SSH)
            (d / "bin" / "ssh").chmod(0o755)
            env = {"PATH": f"{d / 'bin'}:/usr/bin:/bin", "STUB": str(d)}
            for body, approved in ((PROBE.read_bytes() + b"\n# edited\n", False), (PROBE.read_bytes(), True)):
                w = d / "wt"
                shutil.rmtree(w, ignore_errors=True)
                w.mkdir()
                shutil.copy(LAUNCH, w / LAUNCH.name)
                (w / "fs4_p1_probe.py").write_bytes(body)
                out = d / "session"
                shutil.rmtree(out, ignore_errors=True)
                out.mkdir()
                for f in ("stdin", "args"):
                    (d / f).unlink(missing_ok=True)
                r = subprocess.run(["bash", str(w / LAUNCH.name), str(out), "login27"], capture_output=True,
                                   text=True, env=env)
                if not approved:
                    self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
                    self.assertIn("the captured probe is not the approved one", r.stdout)
                    self.assertFalse((d / "args").exists(), "ssh ran for an unapproved probe")
                    continue
                self.assertEqual((d / "stdin").read_bytes(), PROBE.read_bytes(), "ssh is sent the pinned probe")
                args = (d / "args").read_text()
                self.assertIn("saul.nersc.gov", args)
                self.assertIn(f" {sha(PROBE.read_bytes())} probe", args)
                self.assertEqual(sorted(p.name for p in out.iterdir()), ["p1-probe.err", "p1-probe.json"])
                doc = json.loads((out / "p1-probe.json").read_text())
                self.assertEqual(doc["list_sha256"], P.list_sha256(P.LIST), "the bootstrap ran the pinned probe")
                if hasattr(os, "O_NOATIME"):  # Linux: every /pscratch path is missing here
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertIn("P1 S  FALLBACK", r.stdout)
                else:  # macOS: the probe stops before any open
                    self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                    self.assertEqual(doc["stop"]["code"], 3)
                    self.assertIn("STOP: the probe exited 3", r.stdout)


if __name__ == "__main__":
    unittest.main()
