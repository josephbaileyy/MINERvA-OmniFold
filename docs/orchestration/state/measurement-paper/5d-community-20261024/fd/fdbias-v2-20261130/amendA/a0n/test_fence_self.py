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
- F1 (no table parameter; no non-test file names it), F2 (an unreadable record refuses, never crashes), F3 (refusals
  name the file; a fetch commit that does not hold the record is not called "differs").
- the coverage-job closure rule for run 2 (ruling C): one test per term.
- read #1806 findings 2-3: the two job files and readset-job.tsv must be the pinned ones; an opened row stays opened
  under another spelling of its path; an unreadable record file is named.
- cov2d's conditions, the director's ruling 2026-12-07: (b) every root is absolute and not the filesystem root;
  (a) the preflight records HERE and the Python prefixes, which become roots, unless the entry states legacy_preflight
  (and any it does record are roots even then); rows are compared in canonical form, so //a/b is a/b.
Run: python3 -I -B test_fence_self.py   (needs >= 10 GB free; about 1.1 GB for the clone, removed on exit)
"""
import copy
import hashlib
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        cls.run2 = cls.table["A0 coverage run 2"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tearDown(self):
        git(self.repo, "reset", "-q", "--hard", self.base)
        git(self.repo, "clean", "-fdq", "--", "docs/orchestration")

    def fence(self, rows=None, table=None):
        rows = copy.deepcopy(rows or self.rows)
        if table is None:
            return self.M.fence(self.repo, rows)
        with mock.patch.object(self.M, "SELF_RECORDS", table):
            return self.M.fence(self.repo, rows)

    def refuses(self, needle, **kw):
        """Asserts a Refusal naming needle. Any other exception is a FAIL, not an ERROR, so a mutant that lets a raw
        error escape is killed by its target (mutants-fence-self-4: f2-unwrap-errors)."""
        try:
            self.fence(**kw)
        except self.M.Refusal as x:
            msg = str(x)
        except Exception as x:      # noqa: BLE001 -- the point is to turn any other exception into a test failure
            self.fail(f"expected a Refusal containing {needle!r}, got {type(x).__name__}: {x}")
        else:
            self.fail(f"expected a Refusal containing {needle!r}, got none")
        self.assertIn(needle, msg)
        return msg

    def commit_and_repin(self, edits, run="A0-N run 1"):
        """Writes {repo path: bytes}, commits them, and returns a table whose pins and fetch commit (and, for a
        coverage entry, launch M and evidence pins) name the edit, so only the term under test can refuse."""
        for p, b in edits.items():
            (self.repo / p).write_bytes(b)
        git(self.repo, "add", "--", *edits)
        git(self.repo, "commit", "-q", "-m", "edit")
        head = git(self.repo, "rev-parse", "HEAD").strip()
        t = copy.deepcopy(self.table)
        e = t[run]
        e["fetch_commit"] = head
        for key in ("sacct", "fetch", "submit"):
            e[key] = (e[key][0], sha(self.repo / e[key][0]))
        cov = e.get("coverage")
        if cov:
            for key in ("binding", "preflight", "fence_trips", "stop_lines"):
                cov[key] = (cov[key][0], sha(self.repo / cov[key][0]))
            if cov["readset"][0] in edits or any(c in edits for c in cov["code"]):
                cov["launch_m"] = head
                cov["readset"] = (cov["readset"][0], sha(self.repo / cov["readset"][0]))
                cov["code"] = {c: sha(self.repo / c) for c in cov["code"]}
        return t

    def run2_rebind(self, readset_bytes):
        """Edits for a changed readset-job.tsv whose new sha the run's binding file also binds (so only the row's
        role decides)."""
        rs, bd = self.run2["coverage"]["readset"][0], self.run2["coverage"]["binding"][0]
        new = hashlib.sha256(readset_bytes).hexdigest()
        old = self.run2["coverage"]["readset"][1]
        bind = (self.repo / bd).read_bytes()
        self.assertEqual(bind.count(old.encode()), 1)
        return {rs: readset_bytes, bd: bind.replace(old.encode(), new.encode())}

    def test_real_tree_passes(self):
        res = self.fence()
        self.assertEqual((res["hits"], res["atime_hits_remaining"], res["self_exempt_records"]), (0, [], 4))
        self.assertEqual(res["self_exempt_hits_per_file"], {self.run1["fetch"][0]: 206, self.run1["submit"][0]: 206,
                                                            self.run2["fetch"][0]: 5, self.run2["submit"][0]: 206})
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
        self.refuses("lacks a before or an after", table=t)

    def test_iv_submit_row_not_closed_refuses(self):
        p = self.run1["fetch"][0]
        rec = json.loads((self.repo / p).read_text())
        gone = sorted(rec["before_ns"])[3]
        del rec["before_ns"][gone], rec["after_ns"][gone]
        t = self.commit_and_repin({p: json.dumps(rec, indent=1, sort_keys=True).encode()})
        self.assertIn(gone, (self.repo / self.run1["submit"][0]).read_text())
        self.refuses("row not closed by", table=t)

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

    # ---- F1 to F3 (the agy read of #1801; the director's ruling 2026-12-07)
    def test_f1_fence_takes_no_table(self):
        self.assertEqual(list(inspect.signature(self.M.fence).parameters), ["repo", "rows"])
        for f in sorted(HERE.glob("*.py")):
            if not f.name.startswith(("test_", "mutants_")):
                self.assertNotIn("self_records", f.read_text(), f.name)

    def test_f2_unreadable_record_refuses(self):
        """F2, and F3 for read failures (read #1806 finding 3): the refusal names the run AND the file."""
        p = self.run1["fetch"][0]
        t = self.commit_and_repin({p: b"{not json"})
        self.refuses(f"self record unreadable: A0-N run 1: {p}: JSONDecodeError", table=t)
        git(self.repo, "reset", "-q", "--hard", self.base)
        s = self.run1["submit"][0]
        (self.repo / s).unlink()                                    # still tracked, gone from the tree
        self.refuses(f"self record unreadable: A0-N run 1: {s}: FileNotFoundError")
        git(self.repo, "reset", "-q", "--hard", self.base)
        # Errors no file helper names reach check_self's own handler, which must still refuse: a table entry without
        # its sacct pin, and a fetch record that is valid JSON but not an object (mutants-fence-self-7: f2-unwrap-errors
        # survived once the helpers took the file errors).
        t2 = copy.deepcopy(self.table)
        del t2["A0-N run 1"]["sacct"]
        self.refuses("self record unreadable: A0-N run 1: KeyError", table=t2)
        t3 = self.commit_and_repin({p: b"[]\n"})
        self.refuses("self record unreadable: A0-N run 1: AttributeError", table=t3)

    def test_f3_refusals_name_the_file(self):
        p = self.run1["sacct"][0]
        t = self.commit_and_repin({p: (self.repo / p).read_bytes().replace(b"|COMPLETED|", b"|RUNNING|")})
        self.assertIn(p, self.refuses("not closed", table=t))
        root = git(self.repo, "rev-list", "--max-parents=0", "HEAD").split()[0]
        t2 = copy.deepcopy(t)       # the repinned table, so only the fetch commit can refuse (receipt tests-fence-self-3)
        t2["A0-N run 1"]["fetch_commit"] = root
        msg = self.refuses(f"does not hold {self.run1['fetch'][0]}", table=t2)
        self.assertNotIn("differs", msg)

    # ---- the coverage-job closure rule (ruling C, 2026-12-07): one test per term
    def test_cov_product_row_made_non_product_refuses(self):
        rs = self.run2["coverage"]["readset"][0]
        lines = (self.repo / rs).read_bytes().split(b"\n")
        i = next(k for k, ln in enumerate(lines) if b"\tproduct\t" in ln)
        gone = lines[i].split(b"\t")[3].decode()
        lines[i] = lines[i].replace(b"\tproduct\t", b"\tnot-a-product\t")
        t = self.commit_and_repin(self.run2_rebind(b"\n".join(lines)), run="A0 coverage run 2")
        self.assertIn(gone, self.refuses("row not closed by", table=t))

    def test_cov_changed_evidence_sha_refuses(self):
        for key in ("fence_trips", "stop_lines", "binding", "preflight"):
            t = copy.deepcopy(self.table)
            c = t["A0 coverage run 2"]["coverage"]
            c[key] = (c[key][0], hashlib.sha256(b"other").hexdigest())
            self.refuses(f"coverage {key} {c[key][0]} does not match its pin", table=t)

    def test_cov_nonempty_fence_trips_refuses(self):
        p = self.run2["coverage"]["fence_trips"][0]
        t = self.commit_and_repin({p: b"[STOP] fence: open read '/x' pid 1\n"}, run="A0 coverage run 2")
        self.refuses(f"coverage fence_trips {p} is not empty", table=t)

    def test_cov_nonempty_stop_lines_refuses(self):
        p = self.run2["coverage"]["stop_lines"][0]
        t = self.commit_and_repin({p: b"[STOP] x\n"}, run="A0 coverage run 2")
        self.refuses(f"coverage stop_lines {p} is not empty", table=t)

    def test_cov_missing_after_on_an_opened_row_refuses(self):
        p = self.run2["fetch"][0]
        rec = json.loads((self.repo / p).read_text())
        del rec["after_ns"][sorted(rec["after_ns"])[0]]
        t = self.commit_and_repin({p: json.dumps(rec, indent=1).encode()}, run="A0 coverage run 2")
        self.refuses("lacks a before or an after", table=t)

    def test_cov_opened_row_listed_as_product_stays_unclosable(self):
        """An inputs or fine-rho row closes only by a before and an after, even if the readset also lists its path as a
        product row: the coverage rule never closes a row the job opens (mutants-fence-self-4: cov-opened-rows-closable)."""
        rs = self.run2["coverage"]["readset"][0]
        lines = (self.repo / rs).read_bytes().rstrip(b"\n").split(b"\n")
        inp = next(ln for ln in lines if b"\tinputs\t" in ln)
        p = inp.split(b"\t")[3].decode()
        edits = self.run2_rebind(b"\n".join(lines + [inp.replace(b"\tinputs\t", b"\tproduct\t")]) + b"\n")
        f = self.run2["fetch"][0]
        rec = json.loads((self.repo / f).read_text())
        for k in ("before_ns", "after_ns"):
            del rec[k][p]
        edits[f] = json.dumps(rec, indent=1).encode()
        t = self.commit_and_repin(edits, run="A0 coverage run 2")
        self.assertIn(p, self.refuses("row not closed by", table=t))

    def test_cov_moved_undeclared_refuses(self):
        p = self.run2["fetch"][0]
        rec = json.loads((self.repo / p).read_text())
        rec["moved_undeclared"] = ["/pscratch/sd/j/josephrb/zz.npz"]
        t = self.commit_and_repin({p: json.dumps(rec, indent=1).encode()}, run="A0 coverage run 2")
        self.refuses("moved_undeclared is not []", table=t)

    def test_cov_sacct_must_be_completed(self):
        p = self.run2["sacct"][0]
        t = self.commit_and_repin({p: (self.repo / p).read_bytes().replace(b"|COMPLETED|", b"|FAILED|")},
                                  run="A0 coverage run 2")
        self.refuses("is FAILED, not COMPLETED", table=t)

    def test_cov_code_pin_must_match_launch_m(self):
        t = copy.deepcopy(self.table)
        c = t["A0 coverage run 2"]["coverage"]
        job = next(k for k in c["code"] if k.endswith("/a0n_job.py"))
        c["code"][job] = hashlib.sha256(b"other").hexdigest()
        self.refuses(f"{job} at launch M", table=t)

    def test_cov_binding_must_bind_the_code(self):
        bd = self.run2["coverage"]["binding"][0]
        job = next(k for k in self.run2["coverage"]["code"] if k.endswith("/a0n_job.py"))
        b = (self.repo / bd).read_bytes()
        pin = self.run2["coverage"]["code"][job].encode()
        t = self.commit_and_repin({bd: b.replace(pin, b"0" * 64)}, run="A0 coverage run 2")
        self.refuses(f"does not bind {job}", table=t)

    def test_cov_row_under_the_job_root_is_not_closable(self):
        p = self.run2["coverage"]["preflight"][0]
        pre = json.loads((self.repo / p).read_text())
        pre["ns"] = "/pscratch/sd/j/josephrb"                       # every product path is under it
        t = self.commit_and_repin({p: json.dumps(pre, indent=1).encode()}, run="A0 coverage run 2")
        self.refuses("row not closed by", table=t)

    def test_cov_code_must_pin_both_job_files(self):
        t = copy.deepcopy(self.table)
        c = t["A0 coverage run 2"]["coverage"]
        del c["code"][next(k for k in c["code"] if k.endswith("/a0n_job.py"))]
        self.refuses("coverage code does not pin ['a0n_job.py']", table=t)

    def test_cov_readset_must_be_readset_job(self):
        t = copy.deepcopy(self.table)
        c = t["A0 coverage run 2"]["coverage"]
        other = c["readset"][0].replace("readset-job.tsv", "readset.tsv")
        c["readset"] = (other, sha(self.repo / other))
        self.refuses(f"coverage readset {other} is not readset-job.tsv", table=t)

    def test_cov_preflight_must_name_both_roots(self):
        p = self.run2["coverage"]["preflight"][0]
        pre = json.loads((self.repo / p).read_text())
        del pre["ns"]
        t = self.commit_and_repin({p: json.dumps(pre, indent=1).encode()}, run="A0 coverage run 2")
        self.refuses(f"{p} root ns None is not an absolute path", table=t)

    def preflight_table(self, drop_legacy=False, **set_keys):
        """A committed preflight with set_keys changed, and the repinned table (legacy_preflight dropped if asked)."""
        p = self.run2["coverage"]["preflight"][0]
        pre = json.loads((self.repo / p).read_text())
        pre.update(set_keys)
        t = self.commit_and_repin({p: json.dumps(pre, indent=1).encode()}, run="A0 coverage run 2")
        if drop_legacy:
            del t["A0 coverage run 2"]["coverage"]["legacy_preflight"]
        return p, t

    def test_cov_roots_must_be_absolute_and_not_slash(self):
        """cov2d's condition (b) and its "//" finding: a root that would exclude nothing refuses: relative, empty, the
        filesystem root, a leading "//" (normpath keeps it), or any root not equal to its normpath."""
        for v, why in (("fdb-a0cov-run1/deploy", "is not an absolute path"), ("", "is not an absolute path"),
                       ("/", "is the filesystem root"), ("//", "is not in normal form"),
                       ("//pscratch/sd/j/josephrb", "is not in normal form"),
                       ("/pscratch/sd/j/josephrb/", "is not in normal form"),
                       ("/pscratch/sd/j/josephrb/x/..", "is not in normal form")):
            p, t = self.preflight_table(deploy=v)
            self.refuses(f"{p} root deploy {v!r} {why}", table=t)
            git(self.repo, "reset", "-q", "--hard", self.base)

    def test_cov_preflight_must_record_here_and_python_prefixes(self):
        """cov2d's condition (a): without legacy_preflight, a preflight lacking HERE or a Python prefix refuses; one
        that records all four, none over a product row, passes."""
        t = copy.deepcopy(self.table)
        del t["A0 coverage run 2"]["coverage"]["legacy_preflight"]
        p = self.run2["coverage"]["preflight"][0]
        self.refuses(f"{p} does not record here, sys_prefix, sys_base_prefix, sys_exec_prefix", table=t)
        _, t2 = self.preflight_table(drop_legacy=True, here="/zz/deploy/a0n", sys_prefix="/zz/py",
                                     sys_base_prefix="/zz/py-base", sys_exec_prefix="/zz/py-exec")
        res = self.fence(table=t2)
        self.assertEqual((res["hits"], res["atime_hits_remaining"]), (0, []))

    def test_cov_legacy_entry_still_uses_recorded_python_roots(self):
        """cov2d's second nit: with legacy_preflight set, any Python root the preflight does record is still a root."""
        _, t = self.preflight_table(sys_exec_prefix="/pscratch/sd/j/josephrb")
        self.assertIn("legacy_preflight", t["A0 coverage run 2"]["coverage"])
        self.refuses("row not closed by", table=t)

    def test_cov_recorded_python_prefixes_are_roots(self):
        """A recorded Python prefix over the product rows makes them unclosable, as deploy and ns do."""
        _, t = self.preflight_table(drop_legacy=True, here="/zz/deploy/a0n", sys_prefix="/zz/py",
                                    sys_base_prefix="/zz/py-base", sys_exec_prefix="/pscratch/sd/j/josephrb")
        self.refuses("row not closed by", table=t)

    def _inputs_row(self):
        rs = self.run2["coverage"]["readset"][0]
        lines = (self.repo / rs).read_bytes().rstrip(b"\n").split(b"\n")
        i = next(k for k, ln in enumerate(lines) if b"\tinputs\t" in ln)
        return lines, i, lines[i].split(b"\t")[3].decode()

    def test_cov_product_row_spelling_an_opened_path_stays_unclosable(self):
        """A product row whose path is another spelling (a/./b, or //a/b, which normpath keeps) of an opened row's path,
        named in the submit record, does not close: rows are compared in canonical form (read #1806 finding 2; cov2d's
        "//" finding)."""
        for spelling in ("/pscratch/./", "//pscratch/"):
            lines, i, p = self._inputs_row()
            var = p.replace("/pscratch/", spelling, 1)
            edits = self.run2_rebind(b"\n".join(lines + [lines[i].replace(b"\tinputs\t", b"\tproduct\t").replace(
                p.encode(), var.encode())]) + b"\n")
            sub = self.run2["submit"][0]
            sl = (self.repo / sub).read_text().splitlines()
            row = next(ln for ln in sl[1:] if ln.split(" ", 2)[2] == p)
            edits[sub] = ("\n".join(sl + [row.replace(p, var)]) + "\n").encode()
            t = self.commit_and_repin(edits, run="A0 coverage run 2")
            self.assertIn(var, self.refuses("row not closed by", table=t))
            git(self.repo, "reset", "-q", "--hard", self.base)

    def test_cov_opened_row_spelled_differently_still_opens_its_path(self):
        """An inputs row spelled a/./b still makes the product row a/b unclosable (read #1806 finding 2)."""
        lines, i, p = self._inputs_row()
        var = p.replace("/pscratch/", "/pscratch/./", 1)
        inp = lines[i]
        lines[i] = inp.replace(p.encode(), var.encode())
        edits = self.run2_rebind(b"\n".join(lines + [inp.replace(b"\tinputs\t", b"\tproduct\t")]) + b"\n")
        f = self.run2["fetch"][0]
        rec = json.loads((self.repo / f).read_text())
        for k in ("before_ns", "after_ns"):
            del rec[k][p]
        edits[f] = json.dumps(rec, indent=1).encode()
        t = self.commit_and_repin(edits, run="A0 coverage run 2")
        self.assertIn(p, self.refuses("row not closed by", table=t))

    def test_cov_rule_is_only_for_coverage_entries(self):
        t = copy.deepcopy(self.table)
        del t["A0 coverage run 2"]["coverage"]                    # the run-1 rule alone cannot close run 2
        self.refuses("row not closed by", table=t)


if __name__ == "__main__":
    unittest.main(verbosity=2)
