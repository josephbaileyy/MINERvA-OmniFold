#!/usr/bin/env python3
"""Tests of make_readset.fence's SELF_RECORDS exemption (cov2d's terms and the director's ruling, 2026-12-07), on the
REAL tree: one shared sparse clone (docs/orchestration only) of this worktree's HEAD, edited per case and reset after.
The module under test is MAKE_READSET_PATH (default: beside this file), so mutants can run against a copy.

- The real tree passes: no protected or remaining atime hit; run 1's two records exempt with 206 hits each; the CLOSURE
  path still under ATIME_AGREED (A).
- (i) a one-byte edit to an exempt record refuses ("self record changed").
- (ii) a second tracked atime-named file naming one read path refuses, and the full hit list is printed.
- (iii) a protected path added to the read set refuses.
- (iv) closure, with the pins moved to the edited copy (so the closure check, not the sha, refuses): a fetch record
  missing one after-value; a submit row the fetch record does not close; a sacct row that is not terminal.
- the exact path only: a copy of the fetch record elsewhere under job-run-1/ is not exempt.
- an untracked exempt record, and a fetch commit that is not an ancestor of HEAD, refuse.
Run: python3 -I -B test_fence_self.py   (needs >= 10 GB free; about 1.1 GB for the clone, removed on exit)
"""
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = Path(os.environ.get("MAKE_READSET_PATH", HERE / "make_readset.py"))
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT).as_posix()
GIT_ID = ["-c", "user.name=fence-self test", "-c", "user.email=test@minerva-omnifold.invalid", "-c",
          "core.hooksPath=/dev/null"]


def load():
    spec = importlib.util.spec_from_file_location("make_readset_under_test", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *GIT_ID, *args], capture_output=True, text=True, check=True).stdout


class Fence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shutil.disk_usage(Path.home()).free < 10 * 2**30:
            raise RuntimeError("refused: under 10 GB free")
        cls.M = load()
        cls.tmp = tempfile.TemporaryDirectory(prefix="fence-self-")
        cls.repo = Path(cls.tmp.name).resolve() / "clone"
        head = git(WT, "rev-parse", "HEAD").strip()
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(WT), str(cls.repo)], check=True)
        git(cls.repo, "sparse-checkout", "set", "docs/orchestration")
        git(cls.repo, "checkout", "-q", head)
        cls.base = head
        lines = (cls.repo / REL / "readset-job.tsv").read_text().splitlines()
        hd = lines[0].split("\t")
        cls.rows = [dict(zip(hd, ln.split("\t"))) for ln in lines[1:] if ln]
        cls.table = cls.M.SELF_RECORDS
        cls.run1 = cls.table["A0-N run 1"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tearDown(self):
        git(self.repo, "reset", "-q", "--hard", self.base)
        git(self.repo, "clean", "-fdq", "--", "docs/orchestration")

    def fence(self, rows=None, table=None):
        return self.M.fence(self.repo, copy.deepcopy(rows or self.rows), self_records=table)

    def refuses(self, needle, **kw):
        with self.assertRaises(self.M.Refusal) as cm:
            self.fence(**kw)
        self.assertIn(needle, str(cm.exception))
        return str(cm.exception)

    def commit_and_repin(self, edits):
        """Writes {repo path: bytes}, commits them, and returns a table whose pins and fetch commit name the edit."""
        for p, b in edits.items():
            (self.repo / p).write_bytes(b)
        git(self.repo, "add", "--", *edits)
        git(self.repo, "commit", "-q", "-m", "edit")
        t = copy.deepcopy(self.table)
        e = t["A0-N run 1"]
        e["fetch_commit"] = git(self.repo, "rev-parse", "HEAD").strip()
        for key in ("sacct", "fetch", "submit"):
            e[key] = (e[key][0], sha(self.repo / e[key][0]))
        return t

    def test_real_tree_passes(self):
        res = self.fence()
        self.assertEqual((res["hits"], res["atime_hits_remaining"], res["self_exempt_records"]), (0, [], 2))
        self.assertEqual(res["self_exempt_hits_per_file"], {self.run1["fetch"][0]: 206, self.run1["submit"][0]: 206})
        self.assertEqual([a["path"] for a in res["atime_agreed"]], [self.M.CLOSURE])

    def test_i_one_byte_edit_refuses(self):
        # one digit changed inside a value, so the file stays well formed and closed: only the sha check can refuse
        for key, anchor in (("fetch", b'.npz": '), ("submit", b"\n"), ("sacct", b"|0:0|")):
            p = self.repo / self.run1[key][0]
            b = p.read_bytes()
            i = b.index(anchor) + len(anchor)
            i = next(j for j in range(i, len(b)) if 48 <= b[j] <= 57)
            p.write_bytes(b[:i] + (b"8" if b[i:i + 1] != b"8" else b"7") + b[i + 1:])
            self.refuses("self record changed")
            git(self.repo, "checkout", "-q", "--", self.run1[key][0])

    def test_ii_second_atime_file_refuses_with_full_list(self):
        name = "docs/orchestration/state/zz-atime-probe.txt"
        (self.repo / name).write_text(self.rows[5]["path"] + "\n")
        git(self.repo, "add", "--", name)
        msg = self.refuses("atime hits (1)")
        self.assertIn(name, msg)

    def test_iii_protected_path_refuses(self):
        prot = json.loads(git(self.repo, "show", f"HEAD:{self.M.PROTECTED_CONFIG}"))["cov2d_protected_paths"][0]
        child = prot.rstrip("/") + "/zz-not-named-anywhere.npz"    # under a protected path; no atime file names it
        rows = self.rows + [dict(self.rows[0], path=child)]
        msg = self.refuses("protected hits (", rows=rows)
        self.assertIn(child, msg)
        self.assertIn("atime hits (0)", msg)

    def test_iv_fetch_record_missing_an_after_refuses_on_closure(self):
        # a path the submit record does not name, with a before and no after: only the fetch-record closure refuses
        p = self.run1["fetch"][0]
        rec = json.loads((self.repo / p).read_text())
        rec["before_ns"]["/pscratch/sd/j/josephrb/zz-open-row.npz"] = 1
        t = self.commit_and_repin({p: json.dumps(rec, indent=1, sort_keys=True).encode()})
        self.refuses("fetch record lacks a before or an after", table=t)

    def test_iv_submit_row_not_closed_refuses(self):
        p = self.run1["fetch"][0]
        rec = json.loads((self.repo / p).read_text())
        gone = sorted(rec["before_ns"])[3]
        del rec["before_ns"][gone], rec["after_ns"][gone]
        t = self.commit_and_repin({p: json.dumps(rec, indent=1, sort_keys=True).encode()})
        self.assertIn(gone, (self.repo / self.run1["submit"][0]).read_text())
        self.refuses("submit row not closed", table=t)

    def test_iv_sacct_not_terminal_refuses(self):
        p = self.run1["sacct"][0]
        t = self.commit_and_repin({p: (self.repo / p).read_bytes().replace(b"|COMPLETED|", b"|RUNNING|")})
        self.refuses("not closed", table=t)
        orig = subprocess.run(["git", "-C", str(self.repo), "show", f"{self.base}:{p}"], capture_output=True,
                              check=True).stdout
        t2 = self.commit_and_repin({p: orig.replace(b"62751622|", b"62751623|")})
        self.refuses("not closed", table=t2)

    def test_exact_path_only(self):
        src = self.repo / self.run1["fetch"][0]
        for name in ("atime-copy.json", "../atime.json"):
            dst = (src.parent / name).resolve()
            shutil.copyfile(src, dst)
            git(self.repo, "add", "--", str(dst.relative_to(self.repo)))
            self.refuses("atime hits (206)")
            git(self.repo, "reset", "-q", "--hard", self.base)
            git(self.repo, "clean", "-fdq", "--", "docs/orchestration")

    def test_untracked_record_refuses(self):
        git(self.repo, "rm", "-q", "--cached", "--", self.run1["submit"][0])
        self.refuses("is not tracked")

    def test_fetch_commit_must_be_an_ancestor(self):
        t = copy.deepcopy(self.table)
        git(self.repo, "checkout", "-q", "--orphan", "lonely")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "lonely")
        t["A0-N run 1"]["fetch_commit"] = git(self.repo, "rev-parse", "HEAD").strip()
        git(self.repo, "checkout", "-q", self.base)
        self.refuses("not an ancestor of HEAD", table=t)


if __name__ == "__main__":
    unittest.main(verbosity=2)
