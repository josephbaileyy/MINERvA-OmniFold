"""list_deploy.sh and delete_deploy.sh on a fake pscratch: real git clones and worktrees in a temp dir, each script's
literals (the pscratch root, the three deploy Ms, the four producer commits) mapped onto it. Rev 2 (DD rows): a
verify deploy (<PW>/verify-<UTC>/deploy, wrapper only), the DD-form refusals, the worktree-entry count, and
fill_cleanup_rows.py (one ROWS block in both scripts; a verify row needs a tracked fetch receipt naming its dir). Plus
the launcher's usage gates and the committed diff. Run: python3 -B test_cleanup.py"""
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
PWS = ["ensemble-ms139-smoke-20261218", "ensemble-debug-arraysa-laterals139-20261218T111937Z",
       "ensemble-debug-arraysa-seeds139-20261219T215058Z"]
MS = ["a6acb7ac1ac7bd92d3ce366b986edd267eb50d5c", "68273e627981993d03c901b6ed918719edbe2532",
      "543495adca7bd27f5c187d9b810fcba5a470e872"]
PRODS = [["abdc88c52b909cfc1eb658ae97bd9defc8f640e7", "ee299e106ca0a79fc5710666a9bcb3a9587f4677"],
         ["c1cba7bfb214a82abde5580c72c9ef3c4704e73f"], ["a4fde1d9cae498d39161dd0478de95258db36c69"]]
VDIR = "verify-20261221T010203Z"
BEGIN = "# --- ROWS (written by fill_cleanup_rows.py from rows.tsv; its --check fails on any drift): DD|M|producers\n"
END = "# --- end ROWS\n"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def fingerprint(d: Path):
    rows = []
    for p in sorted(d.rglob("*")):
        st = p.lstat()
        rows.append((str(p.relative_to(d)), st.st_mode, st.st_size,
                     hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() and not p.is_symlink() else ""))
    return rows


class Remote(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        src = self.t / "src"
        src.mkdir()
        git("init", "-q", str(src))
        commits = []
        for k in range(7):
            (src / "f.txt").write_text(f"{k}\n")
            git("add", "f.txt", cwd=src)
            git("commit", "-q", "-m", str(k), cwd=src)
            commits.append(git("rev-parse", "HEAD", cwd=src))
        self.map = {ROOT: str(self.t / "ps")}
        it = iter(commits)
        for pw, m, prods in zip(PWS, MS, PRODS):
            dd = self.t / "ps" / pw / "deploy"
            dd.mkdir(parents=True)
            (self.t / "ps" / pw / "logs").mkdir()
            (self.t / "ps" / pw / "logs" / "keep.txt").write_text("keep\n")
            w = dd / "wrapper"
            git("clone", "-q", str(src), str(w))
            mm = next(it)
            git("checkout", "-q", "--detach", mm, cwd=w)
            self.map[m] = mm
            for c in prods:
                cc = next(it)
                git("worktree", "add", "-q", "--detach", str(dd / f"producer-{cc}"), cc, cwd=w)
                self.map[c] = cc
        self.ps = self.t / "ps"
        self.commits = commits
        self.src = src
        self.rows = None
        self.counts = self.pin_counts()

    def base_rows(self):
        return [f"{ROOT}/{pw}/deploy|{m}|{' '.join(pr)}" for pw, m, pr in zip(PWS, MS, PRODS)]

    def add_verify(self, i=0, commit=0):
        """A verify deploy under PWS[i]: <PW>/verify-<UTC>/deploy/wrapper, a full clone at a commit, no producers; the
        verify dir's own OUT files stay. Returns its row (in the real literals) and its DD on the fake pscratch."""
        vd = self.ps / PWS[i] / VDIR
        (vd / "deploy").mkdir(parents=True)
        (vd / "s.out.txt").write_text("keep\n")
        w = vd / "deploy" / "wrapper"
        git("clone", "-q", str(self.src), str(w))
        vm = "f" * 39 + str(i)
        self.map[vm] = self.commits[commit]
        git("checkout", "-q", "--detach", self.commits[commit], cwd=w)
        return f"{ROOT}/{PWS[i]}/{VDIR}/deploy|{vm}|", vd / "deploy"

    def use_rows(self, rows):
        self.rows = rows
        self.counts = self.pin_counts()

    def pin_counts(self):
        """COUNTS rows as the real flow makes them: from a listing's COUNT and DIRTY lines."""
        rc, so, se = self.run_s("list_deploy.sh", "list", self.map)
        assert rc == 0, so + se
        rows, dd, cnt = [], None, {}
        for l in so.splitlines():
            f = l.split()
            if f[0] == "DD":
                dd = f[1]
            elif f[0] == "COUNT":
                cnt[(dd, f[1])] = (f[2], f[3])
            elif f[0] == "DIRTY":
                rows.append(f"{dd}/{f[1]}|{cnt[(dd, f[1])][0]}|{cnt[(dd, f[1])][1]}|{f[2]}")
        return "\n".join(rows)

    def script(self, name, mapping=None, counts=True):
        s = (HERE / name).read_text()
        if self.rows is not None:
            assert s.count(BEGIN) == 1 and s.count(END) == 1
            a, b = s.index(BEGIN) + len(BEGIN), s.index(END)
            s = s[:a] + "ROWS='" + "\n".join(self.rows) + "'\n" + s[b:]
        for k, v in sorted((mapping or self.map).items(), key=lambda kv: -len(kv[0])):
            s = s.replace(k, v)
        if name == "delete_deploy.sh" and counts:
            assert s.count("\nCOUNTS='PENDING'\n") == 1
            s = s.replace("\nCOUNTS='PENDING'\n", f"\nCOUNTS='{self.counts}'\n")
        p = self.t / name
        p.write_text(s)
        return p

    def run_s(self, name, mode, mapping=None, counts=True):
        with open(self.script(name, mapping, counts)) as fh:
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
        for i in range(3):
            self.assertIn(f"DD {self.dd(i)}\n", so)
            self.assertIn(f"HEAD {self.map[MS[i]]}\n", so)
        self.assertIn("CHILD wrapper dir dir-with-.git\n", so)
        self.assertEqual(len(re.findall(r"^CHILD producer-[0-9a-f]{40} dir file-\.git$", so, re.M)), 4)
        self.assertEqual(len(re.findall(r"^COUNT \S+ [0-9]+ [0-9]+$", so, re.M)), 7)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")

    def test_every_child_gets_one_dirty_line_after_its_count(self):
        (self.dd(1) / "plan.json").write_text("{}\n")
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        lines = so.splitlines()
        kids = [l.split()[1] for l in lines if l.startswith("CHILD ")]
        dirty = [l.split()[1] for l in lines if l.startswith("DIRTY ")]
        self.assertEqual(kids, dirty)
        self.assertIn("DIRTY plan.json nogit", so)
        for i, l in enumerate(lines):
            if l.startswith("DIRTY ") and not l.endswith("nogit"):
                self.assertEqual(lines[i - 1].split()[:2], ["COUNT", l.split()[1]])

    def test_list_flags_a_missing_deploy(self):
        shutil.rmtree(self.dd(1))
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 1)
        self.assertIn(f"MISSING-OR-LINK {self.dd(1)}", so)

    def test_delete_removes_exactly_the_pinned_children(self):
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        for i in range(3):
            self.assertTrue(self.dd(i).is_dir())
            self.assertEqual(list(self.dd(i).iterdir()), [])
            self.assertIn(f"REMAINING 0 {self.ps / PWS[i]}/deploy", so)
            self.assertEqual((self.ps / PWS[i] / "logs" / "keep.txt").read_text(), "keep\n")
        self.assertEqual(so.count("REMOVED "), 7)

    def refused_untouched(self, needle, mapping=None):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", mapping)
        self.assertEqual(rc, 2, so)
        self.assertIn(needle, so)
        self.assertNotIn("REMOVED", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_an_extra_child_in_the_last_pw_refuses_before_any_removal(self):
        (self.dd(2) / "plan.json").write_text("{}\n")
        self.refused_untouched("not exactly")

    def test_a_missing_producer_refuses(self):
        p = next(self.dd(0).glob("producer-*"))
        shutil.rmtree(p)
        self.refused_untouched("not exactly")

    def test_a_wrapper_at_another_commit_refuses(self):
        git("checkout", "-q", "--detach", "HEAD~1", cwd=self.dd(1) / "wrapper")
        self.refused_untouched("HEAD is not")

    def test_a_producer_that_is_a_clone_not_a_worktree_refuses(self):
        p = next(self.dd(2).glob("producer-*"))
        c = p.name[len("producer-"):]
        shutil.rmtree(p)
        git("clone", "-q", str(self.dd(2) / "wrapper"), str(p))
        git("checkout", "-q", "--detach", c, cwd=p)
        self.refused_untouched("is not a worktree")

    def test_a_worktree_of_another_clone_refuses(self):
        p = next(self.dd(1).glob("producer-*"))
        p.joinpath(".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n")
        self.refused_untouched("does not name a worktree of")

    def test_a_linked_deploy_refuses(self):
        real = self.t / "real-deploy"
        self.dd(0).rename(real)
        self.dd(0).symlink_to(real)
        self.refused_untouched("missing or a link")

    def test_list_counts_dirty_lines_and_writes_no_index(self):
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(len(re.findall(r"^DIRTY \S+ 0$", so, re.M)), 7)
        (self.dd(0) / "wrapper" / "job-output.npz").write_bytes(b"x")
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertIn("DIRTY wrapper 1\n", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_list_never_refreshes_a_stale_index(self):
        """GIT_OPTIONAL_LOCKS=0: a tracked file with a new mtime (same bytes) makes the index stale; a status that
        may write would refresh .git/index. The listing must leave every byte (the index included) as it was."""
        for i in range(3):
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
        p = next(self.dd(2).glob("producer-*"))
        (p / "out.npz").write_bytes(b"x")
        self.refused_untouched("files/dirs/dirty are")

    def test_a_tracked_file_changed_in_place_refuses_by_dirty(self):
        (self.dd(1) / "wrapper" / "f.txt").write_text("changed\n")
        self.refused_untouched("files/dirs/dirty are")

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)

    # --- rev 2: verify deploys (wrapper only) and the DD rows
    def test_a_verify_deploy_is_listed_then_its_wrapper_alone_removed(self):
        row, vdd = self.add_verify()
        self.use_rows(self.base_rows() + [row])
        before = fingerprint(self.ps)
        rc, so, se = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(fingerprint(self.ps), before)
        self.assertIn(f"DD {vdd}\n", so)
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        self.assertIn(f"PRECHECK OK {vdd} [wrapper ]", so)
        self.assertIn(f"REMOVED {vdd}/wrapper\n", so)
        self.assertIn(f"REMAINING 0 {vdd}\n", so)
        self.assertEqual(so.count("REMOVED "), 8)
        self.assertTrue(vdd.is_dir())
        self.assertEqual((vdd.parent / "s.out.txt").read_text(), "keep\n")

    def test_a_verify_deploy_alone(self):
        row, vdd = self.add_verify(2, 6)
        self.use_rows([row])
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.count("REMOVED "), 1)
        self.assertEqual(list(vdd.iterdir()), [])
        for i in range(3):
            self.assertTrue((self.dd(i) / "wrapper").is_dir())

    def test_a_verify_wrapper_with_a_worktree_elsewhere_refuses(self):
        """want = {wrapper} for a verify row, so the children match; its .git/worktrees must still hold 0 entries."""
        row, vdd = self.add_verify()
        self.use_rows(self.base_rows() + [row])
        git("worktree", "add", "-q", "--detach", str(self.t / "elsewhere"), self.commits[1], cwd=vdd / "wrapper")
        self.refused_untouched("worktrees holds 1 entries, not the 0 pinned producers")

    def test_an_extra_worktree_entry_of_a_pw_wrapper_refuses(self):
        git("worktree", "add", "-q", "--detach", str(self.t / "elsewhere"), self.commits[0], cwd=self.dd(1) / "wrapper")
        self.refused_untouched("worktrees holds 2 entries, not the 1 pinned producers")

    def test_a_verify_dir_behind_a_link_refuses(self):
        row, vdd = self.add_verify()
        real = self.t / "real-verify"
        vdd.parent.rename(real)
        vdd.parent.symlink_to(real)
        self.use_rows(self.base_rows())          # counts pinned without the verify row, which is then added last
        self.rows = self.base_rows() + [row]
        self.refused_untouched("is missing or a link")
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 1)
        self.assertIn(f"MISSING-OR-LINK {vdd}", so)

    def test_a_dd_reached_through_a_linked_root_refuses_by_realpath(self):
        """No link at PW, verify-<UTC> or DD, but the root is a link: realpath(DD) != DD."""
        link = self.t / "pslink"
        link.symlink_to(self.ps)
        m = dict(self.map)
        m[ROOT] = str(link)
        self.refused_untouched("is missing or a link", m)
        rc, so, _ = self.run_s("list_deploy.sh", "list", m)
        self.assertEqual(rc, 1)
        self.assertEqual(so.count("MISSING-OR-LINK"), 3)

    def test_dd_rows_of_any_other_form_refuse(self):
        (self.ps / PWS[0] / "job").mkdir()
        (self.ps / PWS[0] / "verify-x" / "deploy").mkdir(parents=True)
        good = self.base_rows()
        m = MS[0]
        for dd in (f"{ROOT}/{PWS[0]}/job", f"{ROOT}/{PWS[0]}/verify-x/deploy", f"{ROOT}/../deploy", f"{ROOT}/./deploy",
                   f"{ROOT}/{PWS[0]}/deploy/", f"{ROOT}/{PWS[0]}/deploy/sub", f"{ROOT}/{PWS[0]}/../{PWS[1]}/deploy",
                   f"{ROOT}/deploy", f"{ROOT}/.{PWS[0]}/deploy", f"{ROOT}/{PWS[0]}/{VDIR}/x/deploy"):
            with self.subTest(dd=dd):
                self.rows = good
                self.counts = self.pin_counts()
                self.rows = good + [f"{dd}|{m}|"]
                self.refused_untouched("is not <PW>/deploy or <PW>/verify-<UTC>/deploy")
                rc, so, _ = self.run_s("list_deploy.sh", "list")
                self.assertEqual(rc, 1)
                self.assertIn("MISSING-OR-LINK", so)

    def test_malformed_rows_refuse(self):
        good = self.base_rows()
        dd0 = f"{ROOT}/{PWS[0]}/deploy"
        for bad, needle in ((good + [good[1]], "listed twice"),
                            ([f"{dd0}|{MS[0][:39]}|{' '.join(PRODS[0])}"] + good[1:], "malformed"),
                            ([f"{dd0}|{MS[0]}|{PRODS[0][0]} {PRODS[0][0]}"] + good[1:], "malformed"),
                            ([f"{dd0}|{MS[0]}|{PRODS[0][0]}  {PRODS[0][1]}x"] + good[1:], "malformed")):
            with self.subTest(needle=needle, bad=bad[0][-50:]):
                self.rows = bad
                self.refused_untouched(needle)


class Static(unittest.TestCase):
    def test_every_nersc_path_is_the_root_or_a_pinned_dd_row(self):
        dds = {l.split("|")[0] for l in (HERE / "rows.tsv").read_text().splitlines() if l and not l.startswith("#")}
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            s = (HERE / name).read_text()
            paths = set(re.findall(r"/pscratch/[^\s|'\";]*", s))
            allowed = {ROOT} | dds
            self.assertTrue(paths and paths <= allowed, (name, paths - allowed))
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc"):
                self.assertNotIn(word, s, (name, word))

    def test_list_has_no_write_word(self):
        s = (HERE / "list_deploy.sh").read_text()
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
        for word in (" rm ", "rmdir", " mv ", " cp ", "mkdir", "touch", " > ", ">>", "truncate", "chmod", "ln ",
                     "worktree", "checkout", "clean", "-delete", "tee "):
            self.assertNotIn(word, code, word)

    def test_delete_removes_only_by_a_pinned_dd_and_name(self):
        s = (HERE / "delete_deploy.sh").read_text()
        rms = [l.strip() for l in s.splitlines() if re.search(r"\brm\b", l) and not l.lstrip().startswith("#")]
        self.assertEqual(rms, ['rm -rf --one-file-system -- "${DD:?}/${NAME:?}" || stop "rm ${DD}/${NAME} failed"'])
        loops = [l.strip() for l in s.splitlines() if "for NAME in" in l]
        self.assertEqual(loops, ['for NAME in wrapper $(for c in $PRODS; do echo "producer-$c"; done); do',
                                 'for NAME in $(for c in $PRODS; do echo "producer-$c"; done) wrapper; do'])
        self.assertNotIn("*", s.split("ROWS='")[1].split("'")[0])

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


class Filler(unittest.TestCase):
    """fill_cleanup_rows.py in a temp git checkout: one ROWS block in both scripts from rows.tsv; strict rows; a verify
    row needs a TRACKED receipt whose bytes name its <PW>/verify-<UTC> dir."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        git("init", "-q", str(self.t))
        self.d = self.t / "pkg"
        self.d.mkdir()
        for n in ("fill_cleanup_rows.py", "list_deploy.sh", "delete_deploy.sh", "rows.tsv"):
            shutil.copy(HERE / n, self.d / n)
        self.vd = f"{ROOT}/{PWS[1]}/{VDIR}"
        (self.t / "receipts").mkdir()
        (self.t / "receipts" / "fetch-out.txt").write_text(f"VERIFY_DIR={self.vd}\n")
        (self.t / "receipts" / "other.txt").write_text("VERIFY_DIR=elsewhere\n")
        git("add", "-A", cwd=self.t)
        git("commit", "-q", "-m", "base", cwd=self.t)
        self.vrow = f"{self.vd}/deploy|{'e' * 40}||receipts/fetch-out.txt"

    def run_f(self, *a):
        r = subprocess.run(["python3", "-I", "-B", str(self.d / "fill_cleanup_rows.py"), *a], capture_output=True,
                           text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def add_row(self, row):
        with open(self.d / "rows.tsv", "a") as fh:
            fh.write(row + "\n")

    def test_the_committed_rows_match_both_scripts(self):
        rc, out = self.run_f("--check")
        self.assertEqual(rc, 0, out)
        self.assertIn("OK (3 rows, both scripts)", out)

    def test_a_verify_row_with_a_tracked_receipt_is_written_into_both_scripts(self):
        self.add_row(self.vrow)
        rc, out = self.run_f("--check")
        self.assertEqual(rc, 1, out)
        self.assertIn("DRIFT ['list_deploy.sh', 'delete_deploy.sh']", out)
        rc, out = self.run_f()
        self.assertEqual(rc, 0, out)
        rc, out = self.run_f("--check")
        self.assertEqual(rc, 0, out)
        for n in ("list_deploy.sh", "delete_deploy.sh"):
            s = (self.d / n).read_text()
            self.assertIn(f"\n{self.vd}/deploy|{'e' * 40}|'\n# --- end ROWS\n", s, n)
            self.assertNotIn("receipts/", s)

    def test_bad_rows_refuse_and_write_nothing(self):
        before = {n: (self.d / n).read_bytes() for n in ("list_deploy.sh", "delete_deploy.sh")}
        (self.t / "receipts" / "untracked.txt").write_text(f"VERIFY_DIR={self.vd}\n")
        dd0 = f"{ROOT}/{PWS[0]}/deploy"
        for row, needle in (
                (f"{self.vd}/deploy|{'e' * 40}||receipts/untracked.txt", "not a tracked file"),
                (f"{self.vd}/deploy|{'e' * 40}||receipts/missing.txt", "not a tracked file"),
                (f"{self.vd}/deploy|{'e' * 40}||receipts/other.txt", "does not name"),
                (f"{self.vd}/deploy|{'e' * 40}||-", "needs the repo path"),
                (f"{self.vd}/deploy|{'e' * 40}||", "needs the repo path"),
                (f"{self.vd}/deploy|{'e' * 40}||../receipts/fetch-out.txt", "needs the repo path"),
                (f"{self.vd}/deploy|{'e' * 40}||/etc/hostname", "needs the repo path"),
                (f"{self.vd}/deploy|{'e' * 40}|{'a' * 40}|receipts/fetch-out.txt", "wrapper only"),
                (f"{ROOT}/x/deploy|{'e' * 40}|{'a' * 40}|receipts/fetch-out.txt", "takes receipt '-'"),
                (f"{ROOT}/../deploy|{'e' * 40}||-", "is not"),
                (f"{ROOT}/./deploy|{'e' * 40}||-", "is not"),
                (f"{ROOT}/.x/deploy|{'e' * 40}||-", "is not"),
                (f"{ROOT}/x/job|{'e' * 40}||-", "is not"),
                (f"{ROOT}/x/verify-x/deploy|{'e' * 40}||-", "is not"),
                (f"{ROOT}/x/deploy/|{'e' * 40}||-", "is not"),
                (f"{dd0}|{'e' * 40}||-", "listed twice"),
                (f"{ROOT}/x/deploy|{'E' * 40}||-", "M is not 40 hex"),
                (f"{ROOT}/x/deploy|{'e' * 40}|{'a' * 40} {'a' * 40}|-", "distinct 40-hex"),
                (f"{ROOT}/x/deploy|{'e' * 40}|{'a' * 40}  {'b' * 40}|-", "distinct 40-hex"),
                (f"{ROOT}/x/deploy|{'e' * 40}||-|x", "not 4")):
            with self.subTest(row=row):
                shutil.copy(HERE / "rows.tsv", self.d / "rows.tsv")
                self.add_row(row)
                for a in ((), ("--check",)):
                    rc, out = self.run_f(*a)
                    self.assertEqual(rc, 1, out)
                    self.assertIn(needle, out)
                for n, b in before.items():
                    self.assertEqual((self.d / n).read_bytes(), b, n)

    def test_two_rows_blocks_refuse(self):
        p = self.d / "delete_deploy.sh"
        s = p.read_text()
        a, b = s.index(BEGIN), s.index(END) + len(END)
        p.write_text(s[:b] + s[a:b] + s[b:])
        rc, out = self.run_f("--check")
        self.assertEqual(rc, 1, out)
        self.assertIn("markers must each appear exactly once", out)


if __name__ == "__main__":
    unittest.main()
