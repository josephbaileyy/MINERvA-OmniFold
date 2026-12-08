#!/usr/bin/env python3
"""Harness for the filled U-C connect (eavail139_u1_connect_uc.sh) after INCIDENT 2 (2026-12-08).

U-C's two submit attempts were reset by NERSC at the canonical check, which then sent all 677 input paths (46,282
bytes) in one ssh argv. The fix (the director's ruling on INCIDENT 2) sends each path list on stdin and proves its
delivery. This file covers that fix and nothing else of U-C's connect, which is otherwise the U-A connect's
template, exercised by test_connect_u1.py:

- TestRemoteScripts runs the remote scripts exactly as the filled connect holds them, through the connect's own
  quoting (RB plus printf %q, under an outer bash -c standing in for the login shell), on a temporary tree. A
  shim supplies Linux's sha256sum and GNU stat -c on macOS.
- TestSubmitDelivery runs the whole submit against the harness's stub ssh. The stub reads the list from stdin and
  computes RECEIVED itself, with knobs for a truncated delivery, a transport failure (rc 255) and a skipped path.

The rig is binding 3's (test_connect_b3p.py), re-targeted through test_connect_u1.py to U-C at HEAD. Run this file
on its own: it re-targets the shared harness module's globals.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
import test_connect_u1 as u  # noqa: E402  (imports and patches binding 3's harness)

h = u.h
UB = u.UB
ROOT = "/pscratch/sd/j/josephrb/eav139-u1c"
NAME = "eav139_u1c"
CFGS = [f"config-uc-lane{k}" for k in range(24)]
FAMS = [f"lane{k}" for k in range(24)]
CONNECT = "eavail139_u1_connect_uc.sh"
h.ROOT, h.NAME, h.CFGS, h.FAMS = ROOT, NAME, CFGS, FAMS
u.ROOT, u.NAME, u.CFGS, u.FAMS = ROOT, NAME, CFGS, FAMS
u.HISTS.clear()
for c in CFGS:
    u.HISTS.update(json.loads((HERE / f"{c}.json").read_text())["hist_pins"])

# the stub's stdin protocol for the two list commands, ahead of its argv handlers (its "stat -c" handler parsed
# paths from argv and would now see the remote script instead)
OLD = '''if "squeue -h -u josephrb" in cmd:\n'''
NEW = '''if "RECEIVED" in cmd:
    what = "canonical" if "SYMLINK-COMPONENT" in cmd else "atime"
    lines = sys.stdin.read().splitlines()
    if sc.get("list_rc255") == what:
        sys.stderr.write("Connection reset by peer\\n"); sys.exit(255)
    if sc.get("list_truncate") == what:
        lines = lines[:-1]
    if sc.get("list_corrupt") == what:                     # the same count, one path altered in transit
        lines = lines[:-1] + [lines[-1] + "x"]
    body = "".join(l + "\\n" for l in lines)
    head = "RECEIVED %d %s\\n" % (len(lines), hashlib.sha256(body.encode()).hexdigest())
    if what == "canonical":
        if "canonical_out" in sc:
            out(head + sc["canonical_out"], sc.get("canonical_rc", 0))
        out(head + "CHECKED %d\\n" % (len(lines) - (1 if sc.get("list_skip") else 0)))
    import time as _t
    now = int(_t.time()); age = int(sc.get("atime_age_days", 10)) * 86400
    out(head + f"{now}\\n" + "".join(f"{now - age} 1 {p}\\n" for p in lines))
''' + OLD
assert h.STUB.count(OLD) == 1
h.STUB = h.STUB.replace(OLD, NEW, 1)
ARGV_BOUND = 8192          # every ssh command line of the U-C submit stays under this


def setUpModule():
    h.setUpModule()        # the rig's main is HEAD (U-C binds at HEAD; test_connect_u1 moves it to U-A's M)


tearDownModule = h.tearDownModule


class UCRig(u.URig):
    def env(self):
        env = super().env()
        env["STUB_ROOT"] = ROOT
        return env

    def run(self, *args):
        p = subprocess.run(["bash", str(self.clone / UB / CONNECT), *args], capture_output=True, text=True,
                           env=self.env())
        return p.returncode, p.stdout + p.stderr


def expected_lists(clone):
    """the canonical and reused lists, computed here from the configs (not by the connect)"""
    canon, reused = {"/pscratch/sd/j/josephrb"}, set()
    for c in CFGS:
        cfg = json.loads((clone / UB / f"{c}.json").read_text())
        canon |= {p for s in cfg["steps"] for p in s.get("inputs", [])
                  if p.startswith("/pscratch/") and not p.startswith(cfg["ns"] + "/")}
        canon |= set(cfg["reused_unprotected"])
        reused |= set(cfg["reused_unprotected"])
    return sorted(canon), sorted(reused)


class Case(unittest.TestCase):
    def make(self, scenario=None):
        sc = {"iris": h.iris_charged(20000 - 100), **(scenario or {})}       # 12.00 node-h held fits 100 remaining
        r = UCRig(sc)
        self.addCleanup(r.cleanup)
        return r

    def submit(self, r):
        return r.run("submit", str(r.t / "OUT"), r.m)


class TestSubmitDelivery(Case):
    def test_happy_submit_sends_both_lists_on_stdin_with_bounded_argv(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        calls = r.calls()
        self.assertEqual(sum("sbatch --parsable" in c for c in calls), 1)
        self.assertLess(max(len(c) for c in calls), ARGV_BOUND, max(calls, key=len)[:300])
        canon, reused = expected_lists(r.clone)
        self.assertGreater(len(canon), 600)
        o = r.t / "OUT"
        self.assertEqual((o / "canonical-list.txt").read_text(), "".join(p + "\n" for p in canon))
        self.assertEqual((o / "atime-list.txt").read_text(), "".join(p + "\n" for p in reused))
        for lst, rec in (("canonical-list.txt", "canonical.txt"), ("atime-list.txt", "atime-received.txt")):
            data = (o / lst).read_bytes()
            want = f"RECEIVED {data.count(b'\n')} {hashlib.sha256(data).hexdigest()}"
            self.assertEqual((o / rec).read_text().splitlines()[0], want, rec)
        self.assertEqual((o / "canonical.txt").read_text().splitlines()[1], f"CHECKED {len(canon)}")
        for c in calls:                        # no path of either list rides in argv
            self.assertNotIn("/eav139-b1-run2/out/bank_v2/", c)

    def refuses_before_submission(self, r, rc_want, text):
        rc, out = self.submit(r)
        self.assertEqual(rc, rc_want, out)
        self.assertIn(text, out)
        self.assertFalse(any("sbatch --test-only" in c or "sbatch --parsable" in c or "mkdir -m 700" in c
                             for c in r.calls()), out)
        return out

    def test_a_truncated_canonical_delivery_refuses(self):
        self.refuses_before_submission(self.make({"list_truncate": "canonical"}), 7,
                                       "the canonical check: the remote did not receive the list sent")

    def test_a_truncated_atime_delivery_refuses(self):
        self.refuses_before_submission(self.make({"list_truncate": "atime"}), 7,
                                       "the atime listing: the remote did not receive the list sent")

    def test_a_corrupted_delivery_with_the_same_count_refuses(self):
        for what, text in (("canonical", "the canonical check: the remote"), ("atime", "the atime listing: the remote")):
            self.refuses_before_submission(self.make({"list_corrupt": what}), 7, text)

    def test_a_skipped_path_refuses(self):
        self.refuses_before_submission(self.make({"list_skip": True}), 7,
                                       "the canonical check did not check every path sent")

    def test_transport_rc_255_is_reported_as_transport(self):
        for what in ("canonical", "atime"):
            out = self.refuses_before_submission(self.make({"list_rc255": what}), 6, "TRANSPORT: ssh rc 255 during")
            self.assertNotIn("missing or not canonical", out)

    def test_missing_and_symlink_component_keep_their_refusal(self):
        for line in ("MISSING /pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz\n",
                     "SYMLINK-COMPONENT /pscratch/sd/j/josephrb/eav139-b1-run2\n"):
            r = self.make({"canonical_out": line, "canonical_rc": 1})
            self.refuses_before_submission(r, 7, "an input is missing or not canonical")
            self.assertIn(line.split()[0], (r.t / "OUT" / "canonical.txt").read_text())


class TestRemoteScripts(unittest.TestCase):
    """the remote scripts as the filled connect holds them, run through the connect's own quoting"""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory(prefix="uc-remote-")
        t = Path(cls._td.name).resolve()        # macOS: /var is a symlink to /private/var
        cls.t = t
        (t / "shim").mkdir()
        (t / "shim" / "sha256sum").write_text('#!/bin/sh\nexec /usr/bin/shasum -a 256 "$@"\n')
        # a CANARY: it drains its stdin before stat-ing, so a loop that hands it the loop's stdin loses paths
        # (real stat never reads stdin; the director's condition 2)
        (t / "shim" / "stat").write_text('#!/bin/sh\n[ "$1" = -c ] || exit 9\nshift 2\n/bin/cat > /dev/null\n'
                                         'exec /usr/bin/stat -f "%a %z %N" "$@"\n')
        for f in ("sha256sum", "stat"):
            (t / "shim" / f).chmod(0o755)
        tree = t / "tree"
        (tree / "a" / "b").mkdir(parents=True)
        (tree / "real").mkdir()
        for f in ("a/b/f1", "a/f2", "real/f3", "a/f4", "a/f5"):
            (tree / f).write_text(f)
        (tree / "link").symlink_to(tree / "real")
        (tree / "g*").mkdir()                          # a directory literally named g*, beside a symlink gsym
        (tree / "g*" / "f").write_text("f")
        (tree / "gsym").symlink_to(tree / "real")
        cls.tree = tree

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def remote(self, which, paths, connect=None):
        """run the connect's CANON_SH or ATIME_SH the way remote_list sends it: RB + printf %q, stdin = the list"""
        text = (connect or (HERE / CONNECT)).read_text()
        defs = [l for l in text.splitlines() if re.match(r"(LIST_HEAD|CANON_SH|ATIME_SH)=", l)]
        self.assertEqual(len(defs), 3)
        prog = "\n".join(defs) + f'''
RB=(/usr/bin/env -i PATH={self.t}/shim:/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
/bin/bash -c "${{RB[*]}} $(printf %q "${which}")"
'''
        data = "".join(p + "\n" for p in paths)
        p = subprocess.run(["/bin/bash", "-c", prog], input=data, capture_output=True, text=True)
        head = f"RECEIVED {len(paths)} {hashlib.sha256(data.encode()).hexdigest()}"
        return p.returncode, p.stdout.splitlines(), head

    def good(self):
        return [str(self.tree / f) for f in ("a/b/f1", "a/f2", "real/f3", "a/f4", "a/f5")]

    def test_the_filled_connect_holds_the_template_scripts(self):
        defs = lambda f: [l for l in f.read_text().splitlines() if re.match(r"(LIST_HEAD|CANON_SH|ATIME_SH)=", l)]
        self.assertEqual(defs(HERE / CONNECT), defs(HERE / "eavail139_u1_connect.template.sh"))

    def test_every_path_is_received_then_checked(self):
        rc, out, head = self.remote("CANON_SH", self.good())
        self.assertEqual((rc, out), (0, [head, "CHECKED 5"]))

    def test_a_symlink_component_and_a_missing_path_refuse(self):
        rc, out, head = self.remote("CANON_SH", [str(self.tree / "a/f2"), str(self.tree / "link/f3")])
        self.assertEqual((rc, out), (1, [head, f"SYMLINK-COMPONENT {self.tree / 'link'}"]))
        rc, out, head = self.remote("CANON_SH", [str(self.tree / "a/f2"), str(self.tree / "nope")])
        self.assertEqual((rc, out), (1, [head, f"MISSING {self.tree / 'nope'}"]))

    def test_a_glob_character_is_not_expanded(self):
        rc, out, head = self.remote("CANON_SH", [str(self.tree / "a/f*")])
        self.assertEqual((rc, out), (1, [head, f"MISSING {self.tree / 'a/f*'}"]))

    def test_a_component_is_never_globbed(self):
        """set -f: a literal g* component must not expand onto the symlink gsym (a false SYMLINK-COMPONENT)"""
        rc, out, head = self.remote("CANON_SH", [str(self.tree / "g*" / "f")])
        self.assertEqual((rc, out), (0, [head, "CHECKED 1"]))

    def test_a_command_in_the_loop_that_reads_stdin_is_caught_by_the_count(self):
        """the ssh-in-a-loop bug: a loop command reading stdin eats paths; CHECKED then falls short of RECEIVED"""
        text = (HERE / CONNECT).read_text()
        old = 'test -e "$p" </dev/null || {'
        self.assertEqual(text.count(old), 1)
        bad = self.t / "eater.sh"
        bad.write_text(text.replace(old, 'test -e "$p" && cat >/dev/null || {'))
        rc, out, head = self.remote("CANON_SH", self.good(), connect=bad)
        self.assertEqual(out[0], head)
        self.assertNotEqual(out[-1], "CHECKED 5")

    def test_the_atime_listing_names_every_path_after_received(self):
        rc, out, head = self.remote("ATIME_SH", self.good())
        self.assertEqual(rc, 0, out)
        self.assertEqual(out[0], head)
        self.assertRegex(out[1], r"^\d+$")
        self.assertEqual([l.split(" ", 2)[2] for l in out[2:]], self.good())

    def list_code(self, var):
        """the connect's own list-building python for PATHS or REUSED, as filled"""
        text = (HERE / CONNECT).read_text()
        m = re.findall(rf"\n  {var}=\$\(cd \"\$R\" && python3 -I -B -c '\n(.*?)'", text, re.S)
        self.assertEqual(len(m), 1, var)
        return m[0]

    def run_list_code(self, var, paths):
        cfg = self.t / f"cfg-{var}.json"
        cfg.write_text(json.dumps({"ns": "/pscratch/sd/j/josephrb/eav139-u1c/lane0", "reused_unprotected": paths,
                                   "steps": [{"inputs": paths}]}))
        return subprocess.run([sys.executable, "-I", "-B", "-c", self.list_code(var), str(cfg)],
                              capture_output=True, text=True)

    def test_the_lists_are_one_path_per_line_and_whitespace_refuses(self):
        ok = ["/pscratch/sd/j/josephrb/x/a.npy", "/pscratch/sd/j/josephrb/x/b.npy"]
        for var in ("PATHS", "REUSED"):
            p = self.run_list_code(var, ok)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(set(p.stdout.splitlines()) - {"/pscratch/sd/j/josephrb"}, set(ok), var)
            for bad in ("/pscratch/sd/j/josephrb/x/a b.npy", "/pscratch/sd/j/josephrb/x/a\nb.npy",
                        "/pscratch/sd/j/josephrb/x/a\tb.npy"):
                p = self.run_list_code(var, ok + [bad])
                self.assertNotEqual(p.returncode, 0, f"{var}: {bad!r} passed")

    def test_a_missing_path_fails_the_atime_listing(self):
        rc, out, head = self.remote("ATIME_SH", [str(self.tree / "a/f2"), str(self.tree / "nope")])
        self.assertEqual(rc, 1)
        self.assertEqual(out[0], head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
