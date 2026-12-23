"""list_deploy.sh and delete_deploy.sh on a fake pscratch: real git clones and worktrees in a temp dir, each script's
literals (the pscratch root, the deploy M) mapped onto it. Plus the launcher's usage gates and the committed diff.
Rev 10: six PWs: the debugs of set A's batch 4 and of periods139r (each the wrapper clone at its M plus ONE producer worktree), and
eav139's four verify dirs inside the runs of periods139r and set A's batches 2, 3 and 4 (a wrapper clone each). Batch 4's run, whose own
deploy must stay, lies around the last row in every fixture; the fixture also holds each PW's other contents (debug/, logs/), which must stay.
Rev 4 (the rev-3 COUNTS pin): COUNTS equals the committed listing receipts/list-20261221T230754Z, and the KEEP guard
(U139-WEIGHTS-KEEP-1221) refuses any row that is, lies inside, contains or resolves into one of the six KEEP PWs.
Run: python3 -B test_cleanup.py"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = "/pscratch/sd/j/josephrb"
PWS = ["ensemble-debug-arraysa-setA139b2-20261222T192624Z",
       "ensemble-debug-arraysa-periods139r-20261222T210400Z",
       "ensemble-arraysa-periods139r-20261222T215543Z/verify-20261222T225441Z",
       "ensemble-arraysa-setA139b2-20261222T150600Z/verify-20261222T213659Z",
       "ensemble-arraysa-setA139b3-20261222T165400Z/verify-20261222T220632Z",
       "ensemble-arraysa-setA139b4-20261222T200502Z/verify-20261222T233958Z"]
#: batch 4's own run: it holds the last row's verify dir, and its own deploy (the same M and producer as row 1) is never a target
LIVE = "ensemble-arraysa-setA139b4-20261222T200502Z"
#: eav139's periods139 verify copy: confirmed, but inside a KEEP PW, so it is no row
IN_KEEP = "verify-20261222T211034Z"
MS = ["0cd78f529830eef1c187196006a269a946235f1f",
      "0cd78f529830eef1c187196006a269a946235f1f",
      "40c151662733d3b0faab4bcc173e641729fbad3a",
      "7cf32968b4f2b1d76a51ebed11fb2db843981ea3",
      "7cf32968b4f2b1d76a51ebed11fb2db843981ea3",
      "7cf32968b4f2b1d76a51ebed11fb2db843981ea3"]
PRODUCER = "1a08792570e688c0ff428a5d0c57848559b49531"
PRODS = [[PRODUCER], ["a4fde1d9cae498d39161dd0478de95258db36c69"], [], [], [], []]
#: how many children (a wrapper each, plus the producers) the rows pin
N_KIDS = sum(1 + len(c) for c in PRODS)
#: Rev 10: exactly these rows. The PW, M, producer and count from each committed login output, all under arrays-a-run-20261211/:
#: setA139b4-debug-20261222T192618Z, periods139r-debug-20261222T210358Z and eav139's four verify submits. Each login counted its
#: deploy folder too; the listing counts only the children, so each row must list exactly one fewer (as in revs 8 and 9)
AT_LOGIN = [20302, 26293, 11099, 10683, 10683, 10683]
ROWS_WANT = "\n".join(f"{ROOT}/{pw}|{m}|{' '.join(c)}" for pw, m, c in zip(PWS, MS, PRODS))
#: U139-WEIGHTS-KEEP-1221 / CENSUS-KEEP-ROUTE: production and central PWs holding per-event columns, never a target.
#: Each name from a committed record: refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out:389 and
#: arrays-a-run-20261211/{universes139,seeds135,seeds139,laterals139}-production-verdict.txt:7, periods139-...:6.
KEEP_WANT = [f"{ROOT}/{n}" for n in (
    "ensemble-refree-leg-20261211",
    "ensemble-arraysa-universes139-20261221T031354Z",
    "ensemble-arraysa-seeds-20261219T135543Z",
    "ensemble-arraysa-seeds139-20261219T223544Z",
    "ensemble-arraysa-laterals139-20261218T142603Z",
    "ensemble-arraysa-periods139-20261219T061733Z")]
#: rev 10's own LIST, whose COUNT and DIRTY lines COUNTS pins; None until it has run, on the day of the DELETE
LISTING = None
LISTING_SHA256 = ""
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


COUNTS_LINE = re.compile(r"\nCOUNTS='[^']*'\n")
ROWS_LINE = re.compile(r"\nROWS='([^']*)'\n")
KEEP_LINE = re.compile(r"\nKEEP='([^']*)'\n")
GUARD_LINE = """while IFS='|' read -r PW M PRODS; do keep_guard "$PW"; keep_guard "$PW/deploy"; done <<< "$ROWS"\n"""


def rows_from_listing(so: str) -> list[str]:
    """<PW>/deploy/<child>|files|dirs|dirty, one per DIRTY line, from a listing's DD, COUNT and DIRTY lines."""
    rows, dd, cnt = [], None, {}
    for l in so.splitlines():
        f = l.split()
        if not f:
            continue
        if f[0] == "DD":
            dd = f[1]
        elif f[0] == "COUNT":
            cnt[(dd, f[1])] = (f[2], f[3])
        elif f[0] == "DIRTY":
            rows.append(f"{dd}/{f[1]}|{cnt[(dd, f[1])][0]}|{cnt[(dd, f[1])][1]}|{f[2]}")
    return rows


class PinnedRows(unittest.TestCase):
    """Rev 10: ROWS is exactly the six rows; COUNTS is their committed listing's eight rows; KEEP is the six PWs."""

    def test_rows_are_the_six_rows(self):
        s = (HERE / "delete_deploy.sh").read_text()
        [rows] = ROWS_LINE.findall(s)
        self.assertEqual(rows, ROWS_WANT)

    def test_counts_are_the_committed_listing(self):
        if LISTING is None:                                    # not listed yet: a delete must refuse (COUNTS PENDING)
            self.assertEqual(COUNTS_LINE.findall((HERE / "delete_deploy.sh").read_text()), ["\nCOUNTS='PENDING'\n"])
            return
        so = LISTING.read_bytes()
        self.assertEqual(hashlib.sha256(so).hexdigest(), LISTING_SHA256)
        rows = rows_from_listing(so.decode())
        self.assertEqual(len(rows), N_KIDS)
        per_pw = [sum(int(f) + int(d) for p, f, d, _ in (r.split("|") for r in rows) if p.startswith(f"{ROOT}/{pw}/deploy/")) for pw in PWS]
        self.assertEqual(per_pw, [n - 1 for n in AT_LOGIN])      # the director: any other count is a stop
        self.assertEqual([l.split()[-1] for l in so.decode().splitlines() if l.startswith("LOCKED ")], ["0"] * (len(PWS) + N_KIDS))
        s = (HERE / "delete_deploy.sh").read_text()
        [m] = COUNTS_LINE.findall(s)
        self.assertEqual(m.strip("\n"), "COUNTS='" + "\n".join(rows) + "'")

    def test_keep_is_exactly_the_six(self):
        s = (HERE / "delete_deploy.sh").read_text()
        [keep] = KEEP_LINE.findall(s)
        self.assertEqual(keep.split("\n"), KEEP_WANT)
        self.assertEqual(s.count(GUARD_LINE), 1)
        self.assertEqual(s.count('    keep_guard "${PW:?}/deploy/${NAME:?}"\n    rm -rf'), 1)
        self.assertLess(s.index(GUARD_LINE), s.index('[ "$COUNTS" != PENDING ]'))

    def test_list_names_the_same_pws(self):
        s = (HERE / "list_deploy.sh").read_text()
        m = re.search(r"^for PW in (.*?); do$", s, re.M | re.S)
        self.assertEqual(m.group(1).replace("\\\n", " ").split(), [f"{ROOT}/{pw}" for pw in PWS])


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def fingerprint(d: Path):
    rows = []
    for p in sorted(d.rglob("*")):
        st = p.lstat()
        rows.append((str(p.relative_to(d)), st.st_mode, st.st_size,
                     hashlib.sha256(p.read_bytes()).hexdigest() if not p.is_symlink() and p.is_file() else ""))
    return rows


class Remote(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        src = self.t / "src"
        src.mkdir()
        git("init", "-q", str(src))
        commits = []
        for k in range(12):
            (src / "f.txt").write_text(f"{k}\n")
            git("add", "f.txt", cwd=src)
            git("commit", "-q", "-m", str(k), cwd=src)
            commits.append(git("rev-parse", "HEAD", cwd=src))
        self.map = {ROOT: str(self.t / "ps")}
        it = iter(commits)
        for pw, m, prods in zip(PWS, MS, PRODS):
            dd = self.t / "ps" / pw / "deploy"
            dd.mkdir(parents=True)
            (self.t / "ps" / pw / "out").mkdir()
            (self.t / "ps" / pw / "out" / "class-verify.json").write_text("{}\n")
            (self.t / "ps" / pw / "logs").mkdir()   # the PW's other contents: NOT TOUCHED
            (self.t / "ps" / pw / "logs" / "keep.txt").write_text("keep\n")
            (self.t / "ps" / pw / "debug").mkdir()
            (self.t / "ps" / pw / "debug" / "debug-run.json").write_text("{}\n")
            w = dd / "wrapper"
            git("clone", "-q", str(src), str(w))
            mm = self.map.setdefault(m, next(it))
            git("checkout", "-q", "--detach", mm, cwd=w)
            for c in prods:
                cc = self.map.setdefault(c, next(it))   # one real producer commit: one fake commit in every PW
                git("worktree", "add", "-q", "--detach", str(dd / f"producer-{cc}"), cc, cwd=w)
        self.ps = self.t / "ps"
        self.live = self.ps / LIVE / "deploy"          # the live run: the same two commits, its own clone and worktree
        self.live.mkdir(parents=True)
        git("clone", "-q", str(src), str(self.live / "wrapper"))
        git("checkout", "-q", "--detach", self.map[MS[0]], cwd=self.live / "wrapper")
        p = self.map[PRODUCER]
        git("worktree", "add", "-q", "--detach", str(self.live / f"producer-{p}"), p, cwd=self.live / "wrapper")
        self.counts = self.pin_counts()

    def pin_counts(self):
        """COUNTS rows as the real flow makes them: from a listing's COUNT and DIRTY lines."""
        rc, so, se = self.run_s("list_deploy.sh", "list", self.map)
        assert rc == 0, so + se
        return "\n".join(rows_from_listing(so))

    def script(self, name, mapping=None, counts=True, transform=None):
        s = (HERE / name).read_text()
        for k, v in (mapping or self.map).items():
            s = s.replace(k, v)
        if name == "delete_deploy.sh":
            assert len(COUNTS_LINE.findall(s)) == 1
            s = COUNTS_LINE.sub(lambda m: f"\nCOUNTS='{self.counts if counts else 'PENDING'}'\n", s)
        if transform:
            s = transform(s)
        p = self.t / name
        p.write_text(s)
        return p

    def run_s(self, name, mode, mapping=None, counts=True, transform=None):
        with open(self.script(name, mapping, counts, transform)) as fh:
            r = subprocess.run(["env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "bash", "--noprofile", "--norc", "-s",
                                mode], stdin=fh, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def dd(self, i):
        return self.ps / PWS[i] / "deploy"

    def test_list_reads_and_writes_nothing(self):
        before = fingerprint(self.ps)
        rc, so, se = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(fingerprint(self.ps), before)
        for i in range(len(PWS)):
            self.assertIn(f"DD {self.dd(i)}\n", so)
            self.assertIn(f"HEAD {self.map[MS[i]]}\n", so)
        self.assertEqual(len(re.findall(r"^CHILD wrapper dir dir-with-\.git$", so, re.M)), len(PWS))
        self.assertEqual(len(re.findall(r"^CHILD producer-[0-9a-f]{40} dir file-\.git$", so, re.M)), N_KIDS - len(PWS))
        self.assertEqual(len(re.findall(r"^CHILD ", so, re.M)), N_KIDS)
        self.assertEqual(len(re.findall(r"^COUNT \S+ [0-9]+ [0-9]+$", so, re.M)), N_KIDS)
        self.assertEqual(len(re.findall(r"^LOCKED \. 0$", so, re.M)), len(PWS))
        self.assertEqual(len(re.findall(r"^LOCKED (?:wrapper|producer-[0-9a-f]{40}) 0$", so, re.M)), N_KIDS)
        self.assertEqual(so.count("LOCKED "), len(PWS) + N_KIDS)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")

    def test_every_child_gets_one_dirty_line_after_its_count(self):
        (self.dd(0) / "plan.json").write_text("{}\n")
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        lines = so.splitlines()
        kids = [l.split()[1] for l in lines if l.startswith("CHILD ")]
        dirty = [l.split()[1] for l in lines if l.startswith("DIRTY ")]
        self.assertEqual(kids, dirty)
        self.assertIn("DIRTY plan.json nogit", so)
        for i, l in enumerate(lines):
            if l.startswith("DIRTY ") and not l.endswith("nogit"):
                self.assertEqual([x.split()[:2] for x in lines[i - 2:i]], [["COUNT", l.split()[1]], ["LOCKED", l.split()[1]]])

    def test_list_flags_a_missing_deploy(self):
        shutil.rmtree(self.dd(0))
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 1)
        self.assertIn(f"MISSING-OR-LINK {self.dd(0)}", so)

    def test_delete_removes_exactly_the_pinned_children(self):
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        for i in range(len(PWS)):
            self.assertTrue(self.dd(i).is_dir())
            self.assertEqual(list(self.dd(i).iterdir()), [])
            self.assertIn(f"REMAINING 0 {self.ps / PWS[i]}/deploy", so)
            self.assertEqual((self.ps / PWS[i] / "logs" / "keep.txt").read_text(), "keep\n")
            self.assertEqual((self.ps / PWS[i] / "debug" / "debug-run.json").read_text(), "{}\n")
            self.assertEqual((self.ps / PWS[i] / "out" / "class-verify.json").read_text(), "{}\n")
            removed = re.findall(rf"^REMOVED {re.escape(str(self.dd(i)))}/(\S+)$", so, re.M)
            self.assertEqual(removed, [*(f"producer-{self.map[c]}" for c in PRODS[i]), "wrapper"])   # the producer first
        self.assertEqual(so.count("REMOVED "), N_KIDS)

    def refused_untouched(self, needle, mapping=None, transform=None):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", mapping, transform=transform)
        self.assertEqual(rc, 2, so)
        self.assertIn(needle, so)
        self.assertNotIn("REMOVED", so)
        self.assertEqual(fingerprint(self.ps), before)
        return so

    # --- KEEP (rev 4). Each case moves PW 1's real, deletable deploy onto a KEEP-shaped path, so without the guard the
    # delete would PASS its precheck and remove KEEP's children; the guard must refuse first, with nothing removed.
    def move_pw0(self, dest: Path):
        """Move PW 1 to dest and repair its worktree links, so its precheck and COUNTS still pass at the new place."""
        src = self.ps / PWS[0]
        dest.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dest)
        w = dest / "deploy" / "wrapper"
        git("worktree", "repair", *[str(p) for p in sorted((dest / "deploy").glob("producer-*"))], cwd=w)

    def retarget(self, new_pw: str):
        """The script with PW 1's mapped literal (in ROWS and COUNTS) replaced by new_pw."""
        old = f"{self.ps}/{PWS[0]}"
        return lambda s: s.replace(old + "|", new_pw + "|").replace(old + "/deploy/", new_pw + "/deploy/")

    def test_every_keep_pw_refuses_as_a_row_before_the_precheck(self):
        for k in KEEP_WANT:
            with self.subTest(keep=k):
                dest = self.ps / k.rsplit("/", 1)[1]
                self.move_pw0(dest)
                so = self.refused_untouched(f"KEEP: {dest} is or lies inside KEEP {dest}", transform=self.retarget(str(dest)))
                self.assertNotIn("PRECHECK OK", so)
                dest.rename(self.ps / PWS[0])
                w = self.ps / PWS[0] / "deploy" / "wrapper"
                git("worktree", "repair", *[str(p) for p in sorted((self.ps / PWS[0] / "deploy").glob("producer-*"))], cwd=w)

    def test_the_moved_fixture_would_delete_without_the_guard(self):
        """The fixture is honest: with the guard lines removed, the moved PW passes and is deleted (what KEEP prevents)."""
        dest = self.ps / KEEP_WANT[1].rsplit("/", 1)[1]
        self.move_pw0(dest)
        strip = lambda s: self.retarget(str(dest))(s).replace(GUARD_LINE, "").replace(
            '    keep_guard "${PW:?}/deploy/${NAME:?}"\n', "")
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", transform=strip)
        self.assertEqual(rc, 0, so)
        self.assertIn(f"REMOVED {dest}/deploy/wrapper", so)

    def test_a_row_inside_a_keep_refuses(self):
        dest = self.ps / KEEP_WANT[2].rsplit("/", 1)[1] / "sub"
        self.move_pw0(dest)
        self.refused_untouched("is or lies inside KEEP", transform=self.retarget(str(dest)))

    def test_a_row_containing_a_keep_refuses(self):
        self.refused_untouched(f"KEEP: {self.ps} contains KEEP", transform=self.retarget(str(self.ps)))

    def test_a_noncanonical_row_refuses(self):
        name = KEEP_WANT[3].rsplit("/", 1)[1]
        self.move_pw0(self.ps / name)
        for bad in (f"{self.ps}//{name}", f"{self.ps}/x/../{name}", f"{self.ps}/./{name}"):
            with self.subTest(bad=bad):
                self.refused_untouched(f"KEEP: {bad} is not a canonical path", transform=self.retarget(bad))

    def test_a_symlink_alias_of_a_keep_refuses(self):
        dest = self.ps / KEEP_WANT[4].rsplit("/", 1)[1]
        self.move_pw0(dest)
        (self.ps / "alias").symlink_to(dest)
        self.refused_untouched(f"KEEP: {self.ps}/alias is or lies inside KEEP {dest}", transform=self.retarget(f"{self.ps}/alias"))

    def test_a_row_at_the_real_target_of_a_linked_keep_path_refuses(self):
        """If a KEEP literal is itself a link (as a pscratch path could be), the row at its real target refuses."""
        real = self.t / "real" / "target"
        self.move_pw0(real)
        (self.ps / KEEP_WANT[0].rsplit("/", 1)[1]).symlink_to(real)
        self.refused_untouched(f"KEEP: {real} resolves into KEEP", transform=self.retarget(str(real)))

    def test_the_per_target_guard_alone_refuses_before_any_rm(self):
        """Defence in depth: with the ROWS guard removed, the guard before each rm still refuses, nothing removed."""
        dest = self.ps / KEEP_WANT[5].rsplit("/", 1)[1]
        self.move_pw0(dest)
        t = lambda s: self.retarget(str(dest))(s).replace(GUARD_LINE, "")
        so = self.refused_untouched("is or lies inside KEEP", transform=t)
        self.assertIn("PRECHECK OK", so)

    # --- rev 5: the outside review of #2519 (D2, D4, D6, D11)
    def link_keep(self, target):
        k = self.ps / KEEP_WANT[0].rsplit("/", 1)[1]
        k.symlink_to(target)
        return k

    def test_a_keep_that_resolves_inside_a_row_refuses(self):
        """D2: a KEEP name linking INTO a pinned wrapper. The link lies outside the deploy, so every count still agrees."""
        k = self.link_keep(self.dd(0) / "wrapper" / ".git")
        so = self.refused_untouched(f"KEEP: KEEP {k} resolves inside {self.ps / PWS[0]}")
        self.assertNotIn("PRECHECK OK", so)

    def test_the_linked_keep_fixture_would_delete_without_the_d2_check(self):
        self.link_keep(self.dd(0) / "wrapper" / ".git")
        line = '    case "$rk" in "$rp"/*) stop "KEEP: KEEP $k resolves inside $p" ;; esac\n'
        def strip(s):
            self.assertEqual(s.count(line), 1)
            return s.replace(line, "")
        _, so, _ = self.run_s("delete_deploy.sh", "delete", transform=strip)
        self.assertIn(f"REMOVED {self.dd(0)}/wrapper", so)   # the KEEP target went with it; D4 stops only afterwards
        self.assertFalse((self.dd(0) / "wrapper").exists())

    def test_a_keep_that_cannot_be_resolved_refuses(self):
        """D4: only a truly absent KEEP is skipped (the other five are absent here); a dangling link, a loop and a
        target behind an unsearchable directory each refuse."""
        locked = self.t / "locked"
        (locked / "x").mkdir(parents=True)
        self.addCleanup(locked.chmod, 0o700)
        k = self.ps / KEEP_WANT[0].rsplit("/", 1)[1]
        for case, target in (("dangling", self.t / "gone"), ("loop", k), ("denied", locked / "x")):
            with self.subTest(case=case):
                k.symlink_to(target)
                locked.chmod(0o000 if case == "denied" else 0o700)
                self.refused_untouched(f"KEEP: KEEP {k} cannot be resolved")
                k.unlink()

    def test_a_keep_behind_an_unsearchable_directory_refuses(self):
        """D4: no link anywhere, so only realpath's own message tells "cannot look" from "absent"."""
        locked = self.t / "locked"
        (locked / "x").mkdir(parents=True)
        self.addCleanup(locked.chmod, 0o700)
        locked.chmod(0)
        k = self.ps / KEEP_WANT[0].rsplit("/", 1)[1]
        def move(s):
            self.assertEqual(s.count(f"KEEP='{k}\n"), 1)
            return s.replace(f"KEEP='{k}\n", f"KEEP='{locked}/x\n")
        self.refused_untouched(f"KEEP: KEEP {locked}/x cannot be resolved", transform=move)

    def test_a_row_that_cannot_be_resolved_refuses_in_the_guard(self):
        (self.ps / "dangling").symlink_to(self.t / "gone")
        self.refused_untouched(f"KEEP: {self.ps}/dangling cannot be resolved", transform=self.retarget(f"{self.ps}/dangling"))

    def test_a_repository_fsmonitor_never_runs(self):
        """D6: a core.fsmonitor helper named in a wrapper's own config writes a file if any git call runs it."""
        ran, helper = self.t / "fsmonitor-ran", self.t / "helper.sh"
        helper.write_text(f"#!/bin/sh\necho x >> {ran}\n")
        helper.chmod(0o755)
        w = self.dd(0) / "wrapper"
        git("config", "core.fsmonitor", str(helper), cwd=w)
        git("status", "--porcelain", cwd=w)
        self.assertTrue(ran.exists(), "the fixture's helper does not run at all")
        ran.unlink()
        rc, so, _ = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so)
        self.assertFalse(ran.exists())

    # --- rev 9: the write-permission check (rev 8's delete stopped half-way at a write-locked copy)
    def lock(self, d: Path, mode=0o555):
        """Take write permission from one existing directory: the counts stay as pinned."""
        self.addCleanup(d.chmod, 0o755)
        d.chmod(mode)

    def test_a_write_protected_folder_in_the_last_row_refuses_before_any_removal(self):
        self.lock(self.dd(-1) / "wrapper" / ".git" / "refs")
        so = self.refused_untouched(f"STOP {self.dd(-1)}/wrapper is LOCKED: 1 of its directories")
        self.assertEqual(so.count("PRECHECK OK"), len(PWS) - 1)      # every other row had passed, and nothing went

    def test_a_write_protected_folder_in_a_producer_refuses(self):
        self.lock(next(self.dd(1).glob("producer-*")))
        self.refused_untouched("is LOCKED: 1 of its directories")

    def test_a_write_protected_deploy_refuses(self):
        self.lock(self.dd(-1))
        self.refused_untouched(f"STOP {self.dd(-1)} is LOCKED: it is not ours or not writable")

    def test_an_unreadable_folder_refuses(self):
        self.lock(self.dd(-1) / "wrapper" / ".git" / "hooks", 0)      # git never opens it (hooksPath), so only the check sees it
        before = [(p, p.lstat().st_mode) for i in range(len(PWS)) for p in sorted(self.dd(i).iterdir())]
        rc, so, _ = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 2, so)
        self.assertIn(f"STOP {self.dd(-1)}/wrapper cannot be checked for write permission", so)
        self.assertNotIn("REMOVED", so)
        self.assertEqual([(p, p.lstat().st_mode) for i in range(len(PWS)) for p in sorted(self.dd(i).iterdir())], before)

    def test_a_folder_of_another_user_refuses(self):
        """The same check asked for another uid: every directory here is then someone else's."""
        def other(s):
            self.assertEqual(s.count('-user "$(id -u)"'), 1)
            return s.replace('-user "$(id -u)"', f'-user "{os.getuid() + 1}"')
        self.refused_untouched("is LOCKED: it is not ours", transform=other)

    def test_the_locked_fixture_would_be_half_deleted_without_the_check(self):
        """The fixture is honest: without the check the first row goes and the delete stops at the lock, as in rev 8."""
        self.lock(self.dd(-1) / "wrapper" / ".git" / "refs")
        def strip(s):
            return "\n".join(l for l in s.split("\n") if not l.lstrip().startswith(("l=$(locked", '[ "$l" = 0 ]')))
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", transform=strip)
        self.assertEqual(rc, 2, so)
        self.assertIn(f"REMOVED {self.dd(0)}/wrapper", so)
        self.assertIn(f"STOP rm {self.dd(-1)}/wrapper failed", so)

    def test_list_counts_locked_folders(self):
        self.lock(self.dd(-1) / "wrapper" / ".git" / "refs")
        self.lock(self.dd(0))
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertEqual(re.findall(r"^LOCKED \S+ [1-9][0-9]*$", so, re.M), ["LOCKED . 1", "LOCKED wrapper 1"])
        self.assertLess(so.index("LOCKED . 1"), so.index(f"DD {self.dd(1)}"))

    def test_list_reports_an_unreadable_folder(self):
        self.lock(self.dd(-1) / "wrapper" / ".git" / "refs", 0)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 1, so)
        self.assertIn("\nLOCKED wrapper unreadable\n", so)

    def test_a_child_left_after_the_removals_stops(self):
        """D11: a child that appears after the precheck is never removed, and the run must not end rc 0."""
        late = self.dd(0) / "late"
        t = lambda s: s.replace("# --- removals:", f"mkdir {late}\n# --- removals:")
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", transform=t)
        self.assertEqual(rc, 2, so)
        self.assertIn(f"REMAINING 1 {self.dd(0)}\nSTOP 1 children remain under {self.dd(0)}\n", so)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=2$")
        self.assertTrue(late.is_dir())

    def test_an_extra_child_in_the_last_pw_refuses_before_any_removal(self):
        (self.dd(len(PWS) - 1) / "plan.json").write_text("{}\n")
        self.refused_untouched("not exactly")

    def test_a_missing_producer_refuses(self):
        shutil.rmtree(next(self.dd(0).glob("producer-*")))
        self.refused_untouched("not exactly")

    def test_a_producer_at_another_commit_refuses(self):
        p = next(self.dd(0).glob("producer-*"))
        git("checkout", "-q", "--detach", git("rev-list", "-1", "--all", "--not", "HEAD", cwd=p), cwd=p)
        self.refused_untouched("HEAD is not")

    def test_a_producer_that_is_a_clone_not_a_worktree_refuses(self):
        p = next(self.dd(0).glob("producer-*"))
        shutil.rmtree(p)
        git("clone", "-q", str(self.dd(0) / "wrapper"), str(p))
        git("checkout", "-q", "--detach", self.map[PRODUCER], cwd=p)
        self.refused_untouched("is not a worktree")

    def test_a_producer_that_is_the_other_pws_worktree_refuses(self):
        """A producer whose .git names the LIVE run's wrapper must not pass."""
        p = next(self.dd(0).glob("producer-*"))
        g = (p / ".git").read_text()
        p.joinpath(".git").write_text(g.replace(str(self.dd(0) / "wrapper"), str(self.live / "wrapper")))
        self.assertNotEqual((p / ".git").read_text(), g)
        self.refused_untouched("does not name a worktree of")

    def test_the_run_around_a_verify_dir_stays(self):
        """Batch 4's run holds the last row's verify dir. Its own deploy has row 1's two commits: never touched, never named."""
        self.assertEqual(PWS[-1].split("/")[0], LIVE)
        self.assertNotIn(LIVE, PWS)
        run = self.ps / LIVE
        keep = lambda: [r for r in fingerprint(run) if not r[0].startswith(PWS[-1].split("/")[1] + "/deploy/")]
        before = keep()
        self.assertGreater(len(before), 20)
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(keep(), before)
        self.assertNotIn(f"{LIVE}/deploy", so)

    def test_no_run_folder_and_no_kept_copy_is_a_target(self):
        """Each verify row names the verify dir itself; the production deploys and the copy inside a KEEP PW appear nowhere."""
        for f in ("list_deploy.sh", "delete_deploy.sh"):
            code = "\n".join(l for l in (HERE / f).read_text().split("\n") if not l.lstrip().startswith("#"))
            self.assertNotIn(IN_KEEP, code)
            for pw in PWS:
                if "/" in pw:
                    self.assertNotIn(f"{pw.split('/')[0]}/deploy", code)
                    self.assertNotIn(f"{pw.split('/')[0]}|", code)

    def test_the_verify_copy_inside_a_keep_pw_would_refuse(self):
        """Why the periods139 copy is left out: as a row it stops the whole run, with nothing removed."""
        dest = self.ps / KEEP_WANT[5].rsplit("/", 1)[1] / IN_KEEP
        self.move_pw0(dest)
        so = self.refused_untouched(f"KEEP: {dest} is or lies inside KEEP", transform=self.retarget(str(dest)))
        self.assertNotIn("PRECHECK OK", so)

    def test_a_write_locked_run_folder_does_not_stop_its_verify_row(self):
        """eav139's verify locks its run folder, not its own verify dir: only the deploy itself must be writable."""
        run = self.ps / LIVE
        for d in (run, run / "deploy"):
            self.lock(d)
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        self.assertIn(f"REMAINING 0 {self.dd(-1)}\n", so)

    def test_a_producer_in_a_verify_deploy_refuses(self):
        """A verify's row pins no producer: one found there is an unlisted child."""
        git("worktree", "add", "-q", "--detach", str(self.dd(2) / "producer-x"), "HEAD", cwd=self.dd(2) / "wrapper")
        self.refused_untouched("not exactly")

    def test_a_missing_wrapper_refuses(self):
        shutil.rmtree(self.dd(0) / "wrapper")
        self.refused_untouched("not exactly")

    def test_an_unpinned_producer_worktree_refuses(self):
        """A debug's row pins one producer: a second worktree beside it is an unlisted child."""
        w = self.dd(0) / "wrapper"
        git("worktree", "add", "-q", "--detach", str(self.dd(0) / "producer-x"), "HEAD", cwd=w)
        self.refused_untouched("not exactly")

    def test_a_wrapper_at_another_commit_refuses(self):
        w = self.dd(0) / "wrapper"   # the fixture's M is the first commit (no parent): move to another one
        git("checkout", "-q", "--detach", git("rev-list", "-1", "--all", "--not", "HEAD", cwd=w), cwd=w)
        self.refused_untouched("HEAD is not")

    def test_a_wrapper_that_is_a_worktree_not_a_clone_refuses(self):
        w = self.dd(0) / "wrapper"
        other = self.t / "other"
        git("clone", "-q", str(w), str(other))
        shutil.rmtree(w)
        git("worktree", "add", "-q", "--detach", str(w), self.map[MS[0]], cwd=other)
        self.refused_untouched("is not a clone")

    def test_a_linked_deploy_refuses(self):
        real = self.t / "real-deploy"
        self.dd(0).rename(real)
        self.dd(0).symlink_to(real)
        self.refused_untouched("missing or a link")

    def test_list_counts_dirty_lines_and_writes_no_index(self):
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(len(re.findall(r"^DIRTY \S+ 0$", so, re.M)), N_KIDS)
        (self.dd(0) / "wrapper" / "job-output.npz").write_bytes(b"x")
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertIn("DIRTY wrapper 1\n", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_list_never_refreshes_a_stale_index(self):
        """GIT_OPTIONAL_LOCKS=0: a tracked file with a new mtime (same bytes) makes the index stale; a status that
        may write would refresh .git/index. The listing must leave every byte (the index included) as it was."""
        for i in range(len(PWS)):
            f = self.dd(i) / "wrapper" / "f.txt"
            st = f.stat()
            os.utime(f, (st.st_atime + 100, st.st_mtime + 100))
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_unpinned_counts_refuse(self):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", counts=False)
        self.assertEqual(rc, 2, so)
        self.assertIn("COUNTS is PENDING", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_a_job_output_written_inside_a_tree_refuses(self):
        """Director S1: an untracked file inside a producer worktree changes its counts and its DIRTY."""
        (next(self.dd(0).glob("producer-*")) / "out.npz").write_bytes(b"x")
        self.refused_untouched("files/dirs/dirty are")

    def test_a_tracked_file_changed_in_place_refuses_by_dirty(self):
        (self.dd(0) / "wrapper" / "f.txt").write_text("changed\n")
        self.refused_untouched("files/dirs/dirty are")

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)


class Static(unittest.TestCase):
    def test_every_nersc_path_is_a_pw_literal_plus_deploy(self):
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            s = (HERE / name).read_text()
            paths = set(re.findall(r"/pscratch/[^\s|'\";]*", s))
            allowed = {f"{ROOT}/{pw}" for pw in PWS} | {f"{ROOT}/{pw}/deploy" for pw in PWS}
            if name == "delete_deploy.sh":   # the COUNTS rows (each PW's pinned children) and the KEEP literals
                allowed |= set(KEEP_WANT)
                allowed |= {f"{ROOT}/{pw}/deploy/{c}" for pw, prods in zip(PWS, PRODS)
                            for c in ("wrapper", *(f"producer-{x}" for x in prods))}
            self.assertTrue(paths and paths <= allowed, (name, paths - allowed))
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc"):
                self.assertNotIn(word, s, (name, word))

    def test_list_has_no_write_word(self):
        s = (HERE / "list_deploy.sh").read_text()
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
        for word in (" rm ", "rmdir", " mv ", " cp ", "mkdir", "touch", " > ", ">>", "truncate", "chmod", "ln ",
                     "worktree", "checkout", "clean", "-delete", "tee "):
            self.assertNotIn(word, code, word)

    def test_delete_removes_only_by_a_pinned_pw_and_name(self):
        s = (HERE / "delete_deploy.sh").read_text()
        rms = [l.strip() for l in s.splitlines() if re.search(r"\brm\b", l) and not l.lstrip().startswith("#")]
        self.assertEqual(rms, ['rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}" || stop "rm ${PW}/deploy/${NAME} failed"'])
        self.assertNotIn("*", s.split("ROWS='")[1].split("'")[0])

    def test_every_git_call_disables_hooks_and_fsmonitor(self):
        code = [l for l in (HERE / "delete_deploy.sh").read_text().splitlines() if not l.lstrip().startswith("#")]
        calls = [c for l in code for c in re.findall(r"(?:^|[ (;&|])git +(-\S.*)", l)]
        self.assertEqual(len(calls), 2, calls)
        for c in calls:
            self.assertTrue(c.startswith("-c core.hooksPath=/dev/null -c core.fsmonitor=false -C "), c)

    def run_step(self, ssh_rc, block):
        """The launcher's own text from step() to its end, with a fake ssh; block: s-rc.txt cannot be written."""
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, ignore_errors=True)
        (t / "ssh").write_text(f"#!/bin/sh\ncat > /dev/null\necho out\nexit {ssh_rc}\n")
        (t / "ssh").chmod(0o755)
        (t / "snap").write_text("x\n")
        out = t / "OUT"
        out.mkdir()
        if block:
            (out / "s-rc.txt").mkdir()
        s = (HERE / "connect_cleanup.sh").read_text()
        self.assertEqual(s.count("\nstep() {"), 1)
        head = (f"set -u\nset -o noclobber\ncertleft() {{ echo 99999; }}\nCAFF=; PERL=/usr/bin/perl; SSH={t}/ssh; NUSER=u\n"
                f"KEY=k; CERT=c; HOST_L=h; RCMD=r; SNAP={t}/snap; WALL=60; OUT={out}\n")
        r = subprocess.run(["bash", "-c", head + s[s.index("\nstep() {"):]], capture_output=True, text=True, timeout=60)
        self.assertEqual((out / "s.out").read_text(), "out\n", r.stdout + r.stderr)   # the fake ssh did run
        return r, out

    def test_a_step_whose_rc_file_cannot_be_written_never_exits_0(self):
        """D10"""
        r, out = self.run_step(0, block=False)
        self.assertEqual((r.returncode, (out / "s-rc.txt").read_text()), (0, "0\n"), r.stdout + r.stderr)
        r, _ = self.run_step(0, block=True)
        self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
        self.assertIn("STOP step s: ssh_rc=0", r.stdout)
        r, _ = self.run_step(5, block=True)
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)

    def test_the_pins_and_the_diff(self):
        r = subprocess.run(["python3", "-I", "-B", str(HERE / "fill_cleanup_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        p = subprocess.run(["diff", "-u", "--label", "connect_arrays_a.sh", "--label", "connect_cleanup.sh",
                            str(HERE.parent / "arrays-a-20261210/connect_arrays_a.sh"), str(HERE / "connect_cleanup.sh")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, (HERE / "connect-vs-arrays-a.diff").read_text())

    def test_the_launcher_refuses_bad_usage_before_any_gate(self):
        for args in ([], ["a" * 64, "ACK-COV2D-X"], ["a" * 64, "ACK-COV2D-X", "fetch", "x"],
                     ["a" * 64, "ACK-COV2D-X", "list", "--force"], ["a" * 64, "ACK-COV2D-X", "delete", "x", "y"]):
            r = subprocess.run(["bash", str(HERE / "connect_cleanup.sh"), *args], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=60)
            self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
            self.assertIn("REFUSED: usage", r.stdout)


if __name__ == "__main__":
    unittest.main()
