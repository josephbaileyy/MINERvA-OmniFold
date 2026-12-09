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
    data = sys.stdin.buffer.read()                         # the raw bytes, as the remote's read -d "" takes them
    if sc.get("list_rc") and sc["list_rc"][0] == what:
        sys.stderr.write("Connection reset by peer\\n"); sys.exit(sc["list_rc"][1])
    t = sc.get("list_transit", {}).get(what)               # what the transport does to the stream
    if t == "drop_last_line":
        data = data[:data[:-1].rfind(b"\\n") + 1]
    elif t == "drop_last_byte":
        data = data[:-1]
    elif t == "extra_lf":
        data = data + b"\\n"
    elif t == "nul":
        data = data[:5] + b"\\0" + data[5:]
    elif t == "alter_last_path":                           # the same count, one path altered
        data = data[:-1] + b"x\\n"
    data = data.split(b"\\0", 1)[0]                        # read -d "" stops at a NUL
    head = "RECEIVED %d %s\\n" % (data.count(b"\\n"), hashlib.sha256(data).hexdigest())
    paths = data.decode().splitlines()
    if what == "canonical":
        if "canonical_out" in sc:
            out(head + sc["canonical_out"], sc.get("canonical_rc", 0))
        noise = "a line between\\n" if sc.get("list_extra_line") else ""
        out(head + noise + "CHECKED %d\\n" % (len(paths) - (1 if sc.get("list_skip") else 0)))
    import time as _t
    now = int(_t.time()); age = int(sc.get("atime_age_days", 10)) * 86400
    out(head + f"{now}\\n" + "".join(f"{now - age} 1 {p}\\n" for p in paths))
''' + OLD
assert h.STUB.count(OLD) == 1
h.STUB = h.STUB.replace(OLD, NEW, 1)
# every ssh command line of the U-C submit stays at or under the longest one NERSC has taken from this template: U-A's
# remote sha256sum check, 5,691 bytes in test_connect_u1's rig at U-A's M (same paths), which ran on 12-06
# (receipts/submit-ua-20261206/remote-sha.txt). U-C's longest is that same check, 5,584 bytes (read ucfix-r1 MINOR).
ARGV_BOUND = 5691


def setUpModule():
    h.setUpModule()        # the rig's main is HEAD (U-C binds at HEAD; test_connect_u1 moves it to U-A's M)


tearDownModule = h.tearDownModule


class UCRig(u.URig):
    ack_id = None

    def env(self):
        env = super().env()
        env["STUB_ROOT"] = ROOT
        if self.ack_id is not None:
            env["EAV139_COV2D_ACK"] = self.ack_id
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
        self.assertLessEqual(max(len(c) for c in calls), ARGV_BOUND, max(calls, key=len)[:300])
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

    def test_any_change_to_either_stream_in_transit_refuses(self):
        """read uc-fix r1 BLOCKER: a dropped last byte, an extra LF and a NUL must refuse, not only whole lines"""
        for what, text in (("canonical", "the canonical check: the remote did not receive the list sent"),
                           ("atime", "the atime listing: the remote did not receive the list sent")):
            for t in ("drop_last_line", "drop_last_byte", "extra_lf", "nul", "alter_last_path"):
                with self.subTest(what=what, transit=t):
                    self.refuses_before_submission(self.make({"list_transit": {what: t}}), 7, text)

    def test_a_skipped_path_refuses(self):
        self.refuses_before_submission(self.make({"list_skip": True}), 7,
                                       "the canonical check did not check every path sent")

    def test_a_line_between_received_and_checked_refuses(self):
        self.refuses_before_submission(self.make({"list_extra_line": True}), 7,
                                       "the canonical check did not check every path sent")

    def test_transport_rc_255_is_reported_as_transport(self):
        for what in ("canonical", "atime"):
            out = self.refuses_before_submission(self.make({"list_rc": [what, 255]}), 6,
                                                 "TRANSPORT: ssh rc 255 during")
            self.assertNotIn("missing or not canonical", out)

    def test_an_rc_the_remote_scripts_never_give_is_no_verdict(self):
        """read uc-fix r1 MINOR: 126 (launcher), 143 (ssh killed) are neither an input verdict nor 255"""
        for what in ("canonical", "atime"):
            for code in (2, 126, 143):
                out = self.refuses_before_submission(self.make({"list_rc": [what, code]}), 6,
                                                     f"no remote verdict: rc {code} during")
                self.assertNotIn("did not receive", out)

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
        # read uc-fix r1: a symlink literally named [s], and a plain directory s. Without set -f the component [s]
        # globs (in the remote's cwd) to s, so the walk tests s, not the symlink, and a symlinked path passes.
        (tree / "[s]").symlink_to(tree / "real")
        (tree / "s").mkdir()
        cls.tree = tree

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def remote(self, which, paths, connect=None, raw=None, cwd=None):
        """run the connect's CANON_SH or ATIME_SH the way remote_list sends it: RB + printf %q, stdin = the list
        (or RAW bytes in its place); head is the RECEIVED line for the list as sent, one path per line"""
        text = (connect or (HERE / CONNECT)).read_text()
        defs = [l for l in text.splitlines() if re.match(r"(LIST_HEAD|CANON_SH|ATIME_SH)=", l)]
        self.assertEqual(len(defs), 3)
        prog = "\n".join(defs) + f'''
RB=(/usr/bin/env -i PATH={self.t}/shim:/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
/bin/bash -c "${{RB[*]}} $(printf %q "${which}")"
'''
        data = "".join(p + "\n" for p in paths).encode()
        p = subprocess.run(["/bin/bash", "-c", prog], input=data if raw is None else raw, capture_output=True,
                           cwd=cwd)
        head = f"RECEIVED {len(paths)} {hashlib.sha256(data).hexdigest()}"
        return p.returncode, p.stdout.decode().splitlines(), head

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
        """set -f: the component [s] is the symlink [s], never the directory s it would glob to"""
        rc, out, head = self.remote("CANON_SH", [str(self.tree / "[s]" / "f3")], cwd=self.tree)
        self.assertEqual((rc, out), (1, [head, f"SYMLINK-COMPONENT {self.tree / '[s]'}"]))

    def test_the_remote_hashes_the_bytes_it_read(self):
        """read uc-fix r1 BLOCKER: a missing last LF, an extra LF or a NUL changes RECEIVED from the list sent"""
        data = "".join(p + "\n" for p in self.good()).encode()
        for name, raw in (("drop_last_byte", data[:-1]), ("extra_lf", data + b"\n"),
                          ("nul", data[:5] + b"\0" + data[5:]), ("two_lf_at_end", data + b"\n\n")):
            for which in ("CANON_SH", "ATIME_SH"):
                with self.subTest(name=name, which=which):
                    rc, out, head = self.remote(which, self.good(), raw=raw)
                    self.assertTrue(out and out[0].startswith("RECEIVED "), out)
                    self.assertNotEqual(out[0], head)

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
                        "/pscratch/sd/j/josephrb/x/a\tb.npy", "/pscratch/sd/j/josephrb/x/a\x00b.npy",
                        "/pscratch/sd/j/josephrb/x/a\x1bb.npy"):
                p = self.run_list_code(var, ok + [bad])
                self.assertNotEqual(p.returncode, 0, f"{var}: {bad!r} passed")

    def test_a_missing_path_fails_the_atime_listing(self):
        rc, out, head = self.remote("ATIME_SH", [str(self.tree / "a/f2"), str(self.tree / "nope")])
        self.assertEqual(rc, 1)
        self.assertEqual(out[0], head)


class TestAckFieldsAndFence(Case):
    """The director's token fix (2026-12-08): the ack id and the P pair are matched as whole fields, where grep -qwF took
    "A1" inside "A1-old" and failed open; the sacct fence pairs (id, name) exactly, the id as sacct prints it."""

    def sub(self, ack, scenario=None, ack_id=None):
        p_row = u.P_PAIR.replace(":", "|") + "|PENDING\n"
        r = UCRig({"iris": h.iris_charged(20000 - 100), "squeue": p_row, **(scenario or {})}, exempt=u.P_PAIR)
        self.addCleanup(r.cleanup)
        r.ack_id = ack_id
        r.sublog.write_text(u.LOG_FIXTURE)
        r.ackfile = r.t / "cov2d-ack.txt"
        r.ackfile.write_text(ack)
        rc, out = self.submit(r)
        return r, rc, out

    def test_a_colliding_ack_id_refuses_with_no_call(self):
        for ack in (f"token=TEST-NO-ACK-old exempt={u.P_PAIR}\n", f"token=XTEST-NO-ACK exempt={u.P_PAIR}\n",
                    f"token=TEST-NO-ACK.v2 exempt={u.P_PAIR}\n"):
            r, rc, out = self.sub(ack)
            self.assertEqual(rc, 3, (ack, out))
            self.assertIn("whole fields: TEST-NO-ACK", out, ack)
            self.assertEqual(r.calls(), [], ack)

    def test_a_colliding_pair_refuses_with_no_call(self):
        for ack in (f"token=TEST-NO-ACK exempt={u.P_PAIR}.x\n", f"token=TEST-NO-ACK exempt=1{u.P_PAIR}\n",
                    f"token=TEST-NO-ACK exempt={u.P_PAIR}-old\n"):
            r, rc, out = self.sub(ack)
            self.assertEqual(rc, 3, (ack, out))
            self.assertIn("whole fields: " + u.P_PAIR, out, ack)
            self.assertEqual(r.calls(), [], ack)

    def refused(self, ack, missing, ack_id=None):
        r, rc, out = self.sub(ack, ack_id=ack_id)
        self.assertEqual(rc, 3, (ack, out))
        self.assertIn("whole fields: " + missing, out, ack)
        self.assertEqual(r.calls(), [], ack)

    def passed(self, ack, ack_id=None):
        r, rc, out = self.sub(ack, ack_id=ack_id)
        self.assertEqual(rc, 0, (ack, out))
        self.assertTrue(any("sbatch --parsable" in c for c in r.calls()), ack)

    def test_punctuation_around_whole_fields_passes(self):
        self.passed(f"cov2d -> eav139: token=TEST-NO-ACK, one U-C submit; exempt={u.P_PAIR}.\n")

    def test_the_real_ack_formats_pass(self):
        # the literal window format (a token then ", launch_by"), the token with a colon, the U-A ack's form, and quotes
        for ack in (f"window token TEST-NO-ACK, launch_by 14:37:44Z; guard exempt={u.P_PAIR}\n",
                    f"window token TEST-NO-ACK: launch_by 14:37:44Z exempt={u.P_PAIR}:\n",
                    f"cov2d -> ibu-chi: token=TEST-NO-ACK, ONE U-C submit under guard rev 7.1\nexempt={u.P_PAIR}\n",
                    f"token=\"TEST-NO-ACK\" exempt=<{u.P_PAIR}> (one submit)\n",
                    f"token=TEST-NO-ACK\texempt={u.P_PAIR}"):
            self.passed(ack)

    def test_slash_and_repeated_punctuation_collisions_refuse(self):
        # U-C token read r1: "/" was a delimiter and rstrip took any number of periods, both failing open
        self.refused(f"token=old/TEST-NO-ACK/new exempt={u.P_PAIR}\n", "TEST-NO-ACK")
        self.refused(f"token=TEST-NO-ACK... exempt={u.P_PAIR}\n", "TEST-NO-ACK")
        self.refused(f"token=TEST-NO-ACK:: exempt={u.P_PAIR}\n", "TEST-NO-ACK")
        self.refused(f"token=TEST-NO-ACK exempt={u.P_PAIR}/old\n", u.P_PAIR)
        self.refused(f"token=TEST-NO-ACK exempt={u.P_PAIR}..\n", u.P_PAIR)
        self.refused(f"token=TEST-NO-ACK exempt=x/{u.P_PAIR}\n", u.P_PAIR)

    def test_the_fetch_holds_the_same_ack_gate(self):
        # U-C token read r2: the ack check runs before the submit/fetch split; a fetch with the P exemption takes it too
        for ack, ok in ((f"token=TEST-NO-ACK-old exempt={u.P_PAIR}\n", False),
                        (f"token=old/TEST-NO-ACK exempt={u.P_PAIR}\n", False),
                        (f"window token TEST-NO-ACK, launch_by 14:37:44Z; exempt={u.P_PAIR}\n", True)):
            p_row = u.P_PAIR.replace(":", "|") + "|PENDING\n"
            r = UCRig({"iris": h.iris_charged(20000 - 100), "squeue": p_row}, exempt=u.P_PAIR)
            self.addCleanup(r.cleanup)
            r.sublog.write_text(u.LOG_FIXTURE)
            r.ackfile = r.t / "cov2d-ack.txt"
            r.ackfile.write_text(ack)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            if ok:
                self.assertIn(f"P pair {u.P_PAIR}: the log's single eav139_b3p row, and in the ack file", out, ack)
            else:
                self.assertEqual(rc, 3, (ack, out))
                self.assertIn("whole fields: TEST-NO-ACK", out, ack)
                self.assertEqual(r.calls(), [], ack)

    def test_an_ack_id_ending_in_a_period_matches_exactly(self):
        self.passed(f"token=A1. exempt={u.P_PAIR}\n", ack_id="A1.")
        self.passed(f"token=A1.. exempt={u.P_PAIR}\n", ack_id="A1.")        # one final "." of the sentence dropped
        self.refused(f"token=A1 exempt={u.P_PAIR}\n", "A1.", ack_id="A1.")

    def test_the_fence_pairs_id_and_name_and_keeps_the_suffix(self):
        b1 = u.B1_IDS[0]
        for rows, word in ((f"{b1}|eav139_zz|COMPLETED\n", "unlogged"),            # a logged id under another name
                           (f"{b1}.batch|eav139_b1|COMPLETED\n", "JobID|JobName|State"),   # the suffix is kept
                           (f"{b1}| eav139_b1|COMPLETED\n", "JobID|JobName|State")):
            r = self.make({"sacct_user": rows})
            r.sublog.write_text(u.LOG_FIXTURE)
            rc, out = self.submit(r)
            self.assertEqual(rc, 5, (rows, out))
            self.assertIn(word, out, rows)
            self.assertFalse(any("sbatch --parsable" in c for c in r.calls()), rows)
        # a logged name under an unlogged id is a second job of that name (U-C token read r2: name-only survived)
        r = self.make({"sacct_user": f"{b1}9|eav139_b1|COMPLETED\n"})
        r.sublog.write_text(u.LOG_FIXTURE)
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        self.assertIn("unlogged", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))
        for line in (f"{b1} nope eav139_b1", f"{b1} 21600", f"{b1} 21600 eav139_b1 x", f"x{b1} 21600 eav139_b1",
                     f"{b1} 21600 eav139_b1!"):              # not "id limit name": limit, count, id, name
            r = self.make({"sacct_user": f"{b1}|eav139_b1|COMPLETED\n"})
            r.sublog.write_text(u.LOG_FIXTURE + line + "\n")
            rc, out = self.submit(r)
            self.assertEqual(rc, 5, (line, out))
            self.assertIn("submission-log line", out, line)
        r = self.make({"sacct_user": f"{b1}|eav139_b1|COMPLETED\n123|other|CANCELLED by 1001\n124_[1-3]|x|PENDING\n"
                                     "124_[1-3]|other_eav139_notes|PENDING\n||\n"})
        r.sublog.write_text(u.LOG_FIXTURE)             # b1's row is logged under its own name
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)                   # the logged pair and other lanes\' rows pass

    def test_the_fence_refuses_wrong_field_counts_and_takes_any_log_whitespace(self):
        b1 = u.B1_IDS[0]
        for rows in (f"{b1}|eav139_b1\n", f"{b1}|eav139_b1|COMPLETED|x\n", "123|other\n"):
            r = self.make({"sacct_user": rows})
            r.sublog.write_text(u.LOG_FIXTURE)
            rc, out = self.submit(r)
            self.assertEqual(rc, 5, (rows, out))
            self.assertIn("JobID|JobName|State", out, rows)
            self.assertFalse(any("sbatch --parsable" in c for c in r.calls()), rows)
        r = self.make({"sacct_user": f"{b1}|eav139_b1|COMPLETED\n"})
        r.sublog.write_text("".join(l.replace(" ", "\t") + "\n" for l in u.LOG_FIXTURE.splitlines()))
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)                   # a tab-separated log is the same log


class TestOtherConnectsUnchanged(unittest.TestCase):
    """condition 5: U-A's filled connect is byte-identical to its version at the fix's base, origin/main a0e3c631 (read
    from git, the connect U-C's fence named), and the ua phase still fills it"""
    BASE = "a0e3c631563be78ef0bb4e2e3629c055b4ba348b"

    def test_u_a_connect_is_byte_identical_to_the_base(self):
        rel = f"{UB}/eavail139_u1_connect_ua.sh"
        base = subprocess.run(["git", "-C", str(HERE), "show", f"{self.BASE}:{rel}"], capture_output=True,
                              check=True).stdout
        self.assertEqual((HERE / "eavail139_u1_connect_ua.sh").read_bytes(), base)

    def test_the_ua_phase_still_fills_it_and_from_the_pre_fix_template(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "fill_connect_u1.py"), "check", "ua", str(HERE)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("RECEIVED", (HERE / "eavail139_u1_connect_ua.sh").read_text())

    def test_the_other_eavail139_connects_are_unchanged(self):
        for rel in ("binding1/eavail139_b1_connect.sh", "binding2/eavail139_b2_connect_pilot.sh",
                    "binding3/eavail139_b3p_connect.sh"):
            path = f"docs/orchestration/state/v2-20261130/eavail139/{rel}"
            d = subprocess.run(["git", "-C", str(HERE), "diff", "--quiet", self.BASE, "HEAD", "--", path])
            self.assertEqual(d.returncode, 0, rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
