"""The sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): T1-T3, the budget, and the logins' real deploy spans.

    python3 -B test_sparse_deploy.py          (from this directory; reads the repo at HEAD, so commit first)

T1  every path a deploy must hold (sparse_deploy.required / producer_required) is wholly in its cone, and EXISTS in a
    real sparse checkout built the logins' way; the producer dirs producer_first walks are whole. The final-members
    deploys (login_f, DIR-RULING-F0-REVAL-INODES-1220 (B)) are checked the same way, per mode's producer set.
T2  every enumeration call (glob, rglob, listdir, scandir, walk, iterdir) in the bound code and the producers' code
    sets is in the reviewed ENUM_SITES table, and each one rooted in a deploy tree has its root wholly in the cone.
T3  no sparse index: index.sparse is false and `git ls-files --sparse -s` equals `git ls-files -s` (no collapsed
    dir), so the verifier's one `git ls-files -s -z -- rel` reads what a full clone reads.
BUDGET  each deploy's inodes, counted as the login counts them (find -xdev | wc -l), are under the login's cap.
SPANS  the logins' deploy blocks (git version gate ... inode cap), cut from the scripts and run with REAL git against a
    shared bare clone of this repo at HEAD: they pass, and they STOP on an old git, a cap under the count, a sparse
    index, a CONE block that is not the committed cone, and a producer worktree without its own cone.
EXACT   login_f's modes smoke-r and submit-r copy by exact patterns (the director, 2026-12-24): make_exact_copy.py's two
    lists are current, a real copy holds every needed file under the cap, and the generator refuses what it can't place.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_exact_copy as mx  # noqa: E402
import sparse_deploy as sd  # noqa: E402
import trace_exact_copy as tx  # noqa: E402

REV = sd.git("rev-parse", "HEAD", cwd=sd.REPO).strip()
ENUM = re.compile(r"\.r?glob\(|os\.listdir\(|os\.scandir\(|os\.walk\(|\.iterdir\(|glob\.glob\(")
E = sd.E
#: tracked files a bound code file names that NO deploy-run code reads (reviewed, 2026-12-20)
NOT_READ = {
    "docs/orchestration/state/s5p/s2-num-tasks.tsv":
        "make_pilot_tables.NUM_TASKS: the pilot table generator, run at table build time on the fleet; no module run "
        "at NERSC imports make_pilot_tables",
    "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv":
        "make_arrays_a_tables.LAT_TASKS: the table generator, run at build time; run_arrays_a.py hashes the "
        "generator's bytes (its code digest) and never imports it",
    "measurement-paper/phase1/mp1/mp1_s1_tables.py":
        "a provenance string (the S1 member's task_line) in make_arrays_a_tables, never opened",
}
GENERATORS = ("make_arrays_a_tables", "make_pilot_tables")
#: every enumeration call in the bound code and the producers' code sets: (file, a unique snippet of the call's line)
#: -> ("cone", <cone name>, <root dir(s)>) for a root in a deploy tree, or ("outside", <why>)
OUT_PW = "a PW/VDIR or output dir, never a deploy tree"
ENUM_SITES = {
    (f"{E}/arrays-a-20261210/make_arrays_a_tables.py", 'w.rglob("*")'):
        ("outside", "the temp tree _FROZEN_CHILD materializes from blobs at build time"),
    (f"{E}/arrays-a-20261210/run_arrays_a.py", '(wrapper / "nd-unfolding" / "ensemble").glob("*.py")'):
        ("cone", "wrapper", ("nd-unfolding/ensemble",)),
    (f"{E}/arrays-a-20261210/run_arrays_a.py", '(wrapper / "nd-unfolding" / "ensemble" / "fixval").glob("*.py")'):
        ("cone", "wrapper", ("nd-unfolding/ensemble/fixval",)),
    (f"{E}/arrays-a-20261210/run_arrays_a.py", '(out / "product").rglob("*")'): ("outside", OUT_PW),
    (f"{E}/arrays-a-20261210/sbatch_arrays_a.sh", "os.listdir(us)"): ("outside", "the interpreter's user site dir"),
    (f"{E}/class-verifier-20261209/ensemble_class_verify.py", "for name in os.listdir(fd)}"): ("outside", OUT_PW),
    (f"{E}/f0-class-verify-20261219/verify_f0_class.py", "for name in sorted(os.listdir(d)):"): ("outside", OUT_PW),
    (f"{E}/f0-class-verify-20261219/verify_f0_class.py", "F0.glob(pat)"): ("cone", "verify", (f"{E}/f0-20261213",)),
    (f"{E}/ll5d-class-verify-20261211/verify_ll5d_class.py", "os.listdir(d) if n.endswith"): ("outside", OUT_PW),
    (f"{E}/pilot-20261208/run_pilot.py", 'out.glob(spec["record"])'): ("outside", OUT_PW),
    # final-members (login_f): pilot-c's driver, the job login_f submits
    (f"{E}/pilot-c-20261209/run_pilot_c.py", 'out.glob(spec["record"])'): ("outside", OUT_PW),
    (f"{E}/pilot-c-20261209/run_pilot_c.py", "p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern)"):
        ("outside", OUT_PW),
    (f"{E}/pilot-c-20261209/run_pilot_c.py", "p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern)"):
        ("outside", OUT_PW),
    (f"{E}/pilot-20261208/run_pilot.py", "p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern)"):
        ("outside", OUT_PW),
    (f"{E}/pilot-20261208/run_pilot.py", "p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern)"):
        ("outside", OUT_PW),
    (f"{E}/verify-arrays-20261211/verify_guard.py", "os.listdir(d) if n.isdigit()"): ("outside", "/proc/self/fd"),
    (f"{E}/verify-arrays-20261211/verify_guard.py", "with os.scandir(d) as it:"): ("outside", OUT_PW),
    (f"{E}/verify-arrays-20261211/verify_guard.py", '"git_names": sorted(os.listdir(g))'):
        ("outside", "the clone's .git dir (names only), not its tree"),
    ("nd-unfolding/ensemble/ens_capture.py", "for cur, subdirs, files in os.walk(d, followlinks=False):"):
        ("cone", "producer", sd.PRODUCER_WALKED),
    ("nd-unfolding/ensemble/ens_capture.py", 'for f in list(d.glob("*.py")) + [q for q in d.iterdir()'):
        ("cone", "producer", sd.PRODUCER_WALKED),
    ("nd-unfolding/ensemble/ens_capture.py", 'names = {f.stem for d in allowed for f in d.glob("*.py")}'):
        ("cone", "producer", sd.PRODUCER_WALKED),
    ("nd-unfolding/ensemble/ens_capture.py", "any(out.iterdir())"): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/ens_capture.py", 'where.glob("*.npz")'): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/ens_capture.py", "os.walk(d, followlinks=False, onerror=stop)"):
        ("outside", "C-INPUT: the input roots on pscratch"),
    ("nd-unfolding/ensemble/ens_capture.py", "have = {p.name for p in Path(remade).glob(pattern)"): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/ens_capture.py", "odd = sorted(p.name for p in Path(remade).glob(pattern)"):
        ("outside", OUT_PW),
    ("nd-unfolding/ensemble/ensemble_data.py", "writer_out.iterdir()"): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/ensemble_data.py", 'writer_out.rglob("*")'): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py", 'out.glob(f"RUN-*-{os.getpid()}.done")'): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py", 'Path(remade).glob("RUN-*.done")'): ("outside", OUT_PW),
    ("nd-unfolding/ensemble/fixval/fixval_core.py", '_HERE.glob("*.py")'):
        ("cone", "wrapper", ("nd-unfolding/ensemble/fixval",)),
    ("nd-unfolding/evw5d/evw5d.py", 'out.rglob("*")'): ("outside", OUT_PW),
    ("nd-unfolding/s5p_stage1_inspect.py", "files += sorted((root / sub).glob(pat))"):
        ("outside", "the members' product dirs (load_products)"),
    ("nd-unfolding/s5p_stage1_inspect.py", '(a.s5e_runs / "cand/dev/sigma").glob("boot_b*.npz")'):
        ("outside", "the s5e run outputs"),
    ("nd-unfolding/s5p_stage1_inspect.py", '(a.s5e_runs / "cand/assess/data/boot").glob("boot_b*.npz")'):
        ("outside", "the s5e run outputs"),
}


def span(text: str, start: str, end: str) -> str:
    """The lines from the one line starting with `start` through the one line containing `end`, inclusive."""
    lines = text.splitlines(keepends=True)
    i = [k for k, l in enumerate(lines) if l.startswith(start)]
    j = [k for k, l in enumerate(lines) if end in l]
    assert len(i) == 1 and len(j) == 1 and i[0] < j[0], (start, end, i, j)
    return "".join(lines[i[0]:j[0] + 1])


def cap_of(text: str) -> int:
    m = re.findall(r"^DEPLOY_INODE_CAP=(\d+) ", text, re.M)
    assert len(m) == 1, m
    return int(m[0])


#: import names that resolve to no repo module: third-party (the conda env), or prose a docstring line begins with
NOT_REPO_MODULES = {"numpy": "third-party", "ROOT": "PyROOT, the conda env", "lightgbm": "third-party",
                    "tensorflow": "third-party", "xgboost": "third-party",
                    "omnifold": "2d unfold: sys.path gets an absolute /pscratch path (not the deploy), lazily",
                    "calls": "prose in a docstring", "happens": "prose in a docstring"}
#: (deploy, import name) -> why a repo module found only OUTSIDE the cone is never imported on the deploy's path; each
#: reason's premise is asserted in T1Imports
IMPORT_OUTSIDE = {
    ("verify", "evw5d"): "reached only through class_verify_roster139's (B)-mode `import ens_capture` inside a "
                         "function; the guard runs the roster verifier with --kind A only",
    ("wrapper", "omnifold"): "unfold_nd_omnifold_unbinned's OmniFold core (:1030-1033), which no class's writer runs: "
                             "every table's validations.executed set lies in the producer cone and holds no "
                             "unfold_nd_omnifold_unbinned",
    ("producer", "omnifold"): "as for the wrapper; and ens_capture.check_module_origins refuses a module loaded from "
                              "outside the producer dirs",
    ("final-wrapper", "omnifold"): "unfold_nd_omnifold_unbinned's OmniFold core, which no final-members attempt runs: no "
                                   "table login_f names has an attempt whose cmd or code_sha256 names "
                                   "unfold_nd_omnifold_unbinned, and every code_sha256 file lies in the producer cone",
    ("final-producer", "omnifold"): "as for the final-members wrapper; and ens_capture.check_module_origins refuses a "
                                    "module loaded from outside the producer dirs",
}


class Base(unittest.TestCase):
    pass


class T1Required(Base):
    def outside(self, req: dict, cone: list[str], rev: str = REV) -> dict:
        ty = sd.types(rev, req)
        return {p: w for p, w in req.items() if p not in NOT_READ and not sd.in_cone(p, cone, ty.get(p) == "tree")}

    def test_the_derivation_is_not_vacuous(self):
        v = sd.required(REV, "verify")
        for p in (f"{E}/verify-arrays-20261211/verify_guard.py", f"{E}/f0-20261213/gates",
                  "nd-unfolding/pv-ladder/readouts/h2_definition.json", f"{E}/f0-class-verify-20261219/verify_f0_class.py",
                  "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/"
                  "RELEASE-MANIFEST.tsv", f"{E}/verify-arrays-20261211/deploy-cone.txt"):
            self.assertIn(p, v)
        w = sd.required(REV, "wrapper")
        self.assertGreater(len(w), 1000)
        for p in ("setup_salloc_env.sh", "nd-unfolding/ensemble/fixval/ens_data_fix.py",
                  f"{E}/arrays-a-20261210/deploy-cone-producer.txt"):
            self.assertIn(p, w)
        self.assertEqual(len(sd.producer_required(REV)), len({t["producer_commit"] for t in sd.tables(REV).values()}))

    def test_every_input_manifest_receipt_is_required(self):
        """C-INPUT opens each manifest entry's receipt in W (ensemble_common.check_receipts; run_arrays_a._rebind_pairs).
        u39 R3 (job 63544151) STOPPED on a receipt the cone left out, so each one must be required and so in the cone."""
        w = sd.required(REV, "wrapper")
        seen = {}
        for cls, t in sorted(sd.tables(REV).items()):
            man = (t.get("input_manifest") or {}).get("path")
            if not man:
                continue
            for e in json.loads(sd.show(REV, man))["inputs"]:
                self.assertIn(e["receipt"], w, (cls, man, e["name"]))
                seen[e["receipt"]] = cls
        self.assertGreaterEqual(len(seen), 33, "the 139 manifests name 33 receipt files (31 outside the 84e664d7 cone)")
        self.assertIn("docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/manifest.txt",
                      seen)

    def test_every_required_verify_path_is_in_the_verify_cone(self):
        self.assertEqual(self.outside(sd.required(REV, "verify"), sd.cone(REV, "verify")), {})

    def test_every_required_wrapper_path_is_in_the_wrapper_cone(self):
        self.assertEqual(self.outside(sd.required(REV, "wrapper"), sd.cone(REV, "wrapper")), {})

    def test_the_final_derivation_is_not_vacuous(self):
        f = sd.required(REV, "final-wrapper")
        for p in (f"{E}/pilot-c-20261209/run_pilot_c.py", f"{E}/pilot-c-20261209/sbatch_c.sh",
                  f"{E}/repilot-lr-20261209/tables/final-members.json", f"{E}/final-members-20261210/tables/reval-members.json",
                  f"{E}/final-members-20261210/tables/attempts/mP/argv.json", f"{E}/final-members-20261210/deploy-cone-wrapper.txt",
                  f"{E}/final-members-20261210/deploy-cone-producer.txt", "nd-unfolding/ensemble/ensemble_data.py",
                  "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/"
                  "production-config.ready.json",
                  # ens_capture.RELEASE (:590-591, read by C-NOREF): a path over two adjacent literals (joined_literals)
                  "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/"
                  "RELEASE-MANIFEST.tsv"):
            self.assertIn(p, f)
        # each base derives its own: m4e reads the hypothesis at {W} (F0's base, DIR-RULING-M4E-HYPOTHESIS-ROOT-1220),
        # m5 at {PROD}/ in its producer 4f5a613f; m4e's producer 66cf3129 is not asked for it (it has no nullsF/)
        hyp = "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"
        self.assertIn(hyp, f)
        pr = sd.producer_required(REV, "final")
        self.assertIn(hyp, pr["4f5a613f383d3776db0be64eccc05e2d89af4a86"])
        self.assertNotIn(hyp, pr["66cf3129a10742c633842ca5c5ef0840a3039562"])
        modes = sd.final_modes(REV)
        self.assertEqual(sorted(modes), sorted(("submit", "submit-p", "p-only", "smoke", "smoke-p", "submit-r", "smoke-r")))
        tabs = sd.final_tables(REV)
        self.assertEqual(set(pr), sd.final_producers(list(tabs.values())))
        self.assertEqual(sd.final_producers([tabs[t] for t in modes["smoke-r"]]),
                         {"4f5a613f383d3776db0be64eccc05e2d89af4a86", "abdc88c52b909cfc1eb658ae97bd9defc8f640e7",
                          "ee299e106ca0a79fc5710666a9bcb3a9587f4677", "66cf3129a10742c633842ca5c5ef0840a3039562"})

    def test_a_git_object_read_is_exempt_only_while_its_reading_code_holds(self):
        """OPEN 2 of #2465: ess_capture names fd_data_product_cpl.json (joined literal) but reads it only by
        `git show MAIN_PIN:<path>` with a sha256 check (:257, :208-215), so arrays-a's cone need not hold it. If that
        read ever moves to the working tree, the exemption lapses and the path is required (and outside the cone)."""
        from unittest import mock
        (path, (f, anchors)), = sd.GIT_OBJECT_READS.items()
        self.assertEqual(sd.git_object_reads(REV, f), {path})
        self.assertIn(path, sd.joined_literals(REV, sd.show(REV, f)))
        self.assertNotIn(path, sd.required(REV, "wrapper"))
        real = sd.show
        src = real(REV, f)
        for edit in ((anchors[1], '    dp = json.loads((deploy / cfg["repo"]["dp"][0]).read_text())\n'),   # a tree read
                     (anchors[1], anchors[1] + '    dp2 = (deploy / cfg["repo"]["dp"][0]).read_bytes()\n'),  # plus one
                     (anchors[2], anchors[2].replace("d6752d2c", "00000000")),                           # another sha
                     (anchors[4], "        pass\n")):                                                   # unchecked
            moved = src.replace(edit[0], edit[1], 1)
            self.assertNotEqual(moved, src, edit)
            with mock.patch.object(sd, "show", lambda rev, p: moved if p == f else real(rev, p)):
                self.assertEqual(sd.git_object_reads(REV, f), set(), edit)

    def test_without_the_exemption_the_wrapper_requires_the_git_object_read(self):
        from unittest import mock
        (path, _), = sd.GIT_OBJECT_READS.items()
        with mock.patch.object(sd, "git_object_reads", lambda rev, b: set()):
            w = sd.required(REV, "wrapper")
        self.assertIn(path, w)
        self.assertTrue(w[path].startswith("joined literal in nd-unfolding/ess_e/ess_capture.py"), w[path])
        self.assertNotEqual(self.outside({path: w[path]}, sd.cone(REV, "wrapper")), {}, "outside arrays-a's cone")

    def test_every_required_final_wrapper_path_is_in_the_final_wrapper_cone(self):
        self.assertEqual(self.outside(sd.required(REV, "final-wrapper"), sd.cone(REV, "final-wrapper")), {})

    def test_the_not_read_files_are_named_only_by_the_generators(self):
        bound = [b for b in sd.bound_files(REV, "arrays-a") + sd.bound_files(REV, "verify") if b.endswith((".py", ".sh"))]
        for b in bound:
            src = sd.show(REV, b)
            if Path(b).stem in GENERATORS:      # a generator may import the other (build time, never at NERSC)
                continue
            for g in GENERATORS:
                self.assertIsNone(re.search(rf"^\s*(import|from)\s+{g}\b", src, re.M), (b, g))
        named = set()
        for b in bound:
            named |= sd.literals(REV, sd.show(REV, b)) & set(NOT_READ)
        self.assertEqual(named, set(NOT_READ), "a NOT_READ entry no bound file names any longer: drop it")

    def test_every_required_path_exists_in_real_sparse_checkouts(self):
        for name, which in (("verify", "verify"), ("wrapper", "wrapper"), ("final-wrapper", "final-wrapper")):
            d = sd.Deploy(REV, name)
            try:
                missing = [p for p in sd.required(REV, which) if p not in NOT_READ and not (d.w / p).exists()]
                self.assertEqual(missing, [], name)
            finally:
                d.close()

    def test_every_producer_holds_its_code_and_its_walked_dirs_whole(self):
        pcone = sd.cone(REV, "producer")
        for c, req in sorted(sd.producer_required(REV).items()):
            self.assertEqual(self.outside(req, pcone, c), {}, c)
            d = sd.Deploy(REV, "wrapper")
            try:
                p = d.add_producer(c, pcone)
                self.assertEqual([x for x in req if not (p / x).exists()], [], c)
                for wd, ty in sd.types(c, sd.PRODUCER_WALKED).items():
                    if ty == "tree":       # whole: no index entry under it is skip-worktree (counted in a pipe)
                        r = subprocess.run(["bash", "-c", 'set -o pipefail; git -C "$1" ls-files -t -- "$2" | '
                                            'awk \'$1 == "S" {s++} {n++} END {print n + 0, s + 0}\'', "c", str(p), wd],
                                           capture_output=True, text=True, check=True)
                        n, sk = map(int, r.stdout.split())
                        self.assertGreater(n, 0, (c, wd))
                        self.assertEqual(sk, 0, (c, wd))
            finally:
                d.close()


    def test_every_final_producer_holds_its_code_its_prod_paths_and_its_walked_dirs_whole(self):
        pcone = sd.cone(REV, "final-producer")
        for c, req in sorted(sd.producer_required(REV, "final").items()):
            self.assertEqual(self.outside(req, pcone, c), {}, c)
            d = sd.Deploy(REV, "final-wrapper")
            try:
                p = d.add_producer(c, pcone)
                self.assertEqual([x for x in req if not (p / x).exists()], [], c)
                for wd, ty in sd.types(c, sd.PRODUCER_WALKED).items():
                    if ty == "tree":       # whole: no index entry under it is skip-worktree (counted in a pipe)
                        r = subprocess.run(["bash", "-c", 'set -o pipefail; git -C "$1" ls-files -t -- "$2" | '
                                            'awk \'$1 == "S" {s++} {n++} END {print n + 0, s + 0}\'', "c", str(p), wd],
                                           capture_output=True, text=True, check=True)
                        n, sk = map(int, r.stdout.split())
                        self.assertGreater(n, 0, (c, wd))
                        self.assertEqual(sk, 0, (c, wd))
            finally:
                d.close()


class T1Imports(Base):
    # the two premises of IMPORT_OUTSIDE, each its own test:
    #   evw5d (verify):   class_verify_roster139 imports ens_capture only inside a function, and the guard runs it --kind A
    #   omnifold (wrapper, producer): no class writer executes unfold_nd_omnifold_unbinned; all executed files in the cone
    """Every import (module level or lazy) the deploys' entry code can reach resolves inside its cone, or is a
    reviewed NOT_REPO_MODULES name, or a reviewed IMPORT_OUTSIDE entry whose premises hold."""

    def check(self, which: str, rev: str, start, cone_rev: str = REV):
        seen, unresolved, outside = sd.import_closure(rev, start, which, cone_rev=cone_rev)
        self.assertEqual(sorted(set(unresolved) - set(NOT_REPO_MODULES)), [], (which, rev))
        self.assertEqual(sorted(m for m in outside if (which, m) not in IMPORT_OUTSIDE), [], (which, rev, outside))
        for m, hits in outside.items():
            for path, importer, how in sorted(hits):
                self.assertEqual(how, "lazy", (which, m, importer))
        return seen

    def test_the_verify_closure(self):
        seen = self.check("verify", REV, sd.entries(REV, "verify"))
        self.assertIn(f"{E}/verify-arrays-20261211/verify_guard.py", seen)

    def test_the_wrapper_closure(self):
        seen = self.check("wrapper", REV, sd.entries(REV, "wrapper"))
        self.assertIn("nd-unfolding/ensemble/ensemble_data.py", seen)

    def test_each_producer_closure(self):
        for c, req in sorted(sd.producer_required(REV).items()):
            self.check("producer", c, [p for p in req if p.endswith(".py")])

    def test_the_final_wrapper_closure(self):
        seen = self.check("final-wrapper", REV, sd.entries(REV, "final-wrapper"))
        for p in (f"{E}/pilot-c-20261209/run_pilot_c.py", "nd-unfolding/ensemble/ensemble_data.py",
                  "nd-unfolding/ensemble/ens_s5p_nullexp.py", "nd-unfolding/ensemble/ens_capture.py"):
            self.assertIn(p, seen)

    def test_each_final_producer_closure(self):
        for c, req in sorted(sd.producer_required(REV, "final").items()):
            self.check("final-producer", c, [p for p in req if p.endswith(".py")])

    def test_premise_omnifold_no_final_attempt_runs_unfold_nd_and_its_code_is_in_the_producer_cone(self):
        pcone = sd.cone(REV, "final-producer")
        for path, t in sd.final_tables(REV).items():
            for a in t["attempts"] + ([t["table"]] if t.get("table") else []):
                code = sorted(a.get("code_sha256") or {})
                self.assertEqual([p for p in code if not sd.in_cone(p, pcone, False)], [], path)
                self.assertFalse(any("unfold_nd_omnifold_unbinned" in x for x in code + a["cmd"]), path)

    def test_premise_verify_evw5d_roster139_imports_ens_capture_lazily_and_the_guard_runs_kind_A_only(self):
        r139 = sd.show(REV, f"{E}/class-verifier-20261209/class_verify_roster139.py")
        imp = [l for l in r139.splitlines() if re.match(r"\s*import ens_capture\b", l)]
        self.assertEqual(len(imp), 1)
        self.assertTrue(imp[0].startswith((" ", "\t")), "class_verify_roster139 imports ens_capture at module level")
        guard = sd.show(REV, f"{E}/verify-arrays-20261211/verify_guard.py")
        self.assertIn('str(ROSTER_VERIFIER), "--kind", "A"', guard)
        self.assertNotIn('"--kind", "B"', guard)

    def test_premise_omnifold_no_class_writer_executes_unfold_nd_and_every_executed_file_is_in_the_producer_cone(self):
        pcone = sd.cone(REV, "producer")
        for cls, t in sd.tables(REV).items():
            ex: set = set()

            def find(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        ex.update(v) if k == "executed" and isinstance(v, dict) else find(v)
                elif isinstance(o, list):
                    for v in o:
                        find(v)
            find(t)
            self.assertEqual(sorted(p for p in ex if not sd.in_cone(p, pcone, False)), [], cls)
            self.assertFalse(any("unfold_nd_omnifold_unbinned" in p for p in ex), cls)


class T2Enumeration(Base):
    def scanned(self) -> dict[str, str]:
        """{path: source} of the code the deploys run: the logins' bound .py/.sh files and the producers' code."""
        out = {}
        for login in ("verify", "arrays-a", "final"):
            for b in sd.bound_files(REV, login):
                if b.endswith((".py", ".sh")):
                    out[b] = sd.show(REV, b)
        for c, req in [*sd.producer_required(REV).items(), *sd.producer_required(REV, "final").items()]:
            for p in req:
                if p.endswith(".py"):
                    out.setdefault(p, sd.show(c, p))
        return out

    def test_every_enumeration_call_is_reviewed(self):
        seen = set()
        unreviewed = []
        for path, src in sorted(self.scanned().items()):
            for n, line in enumerate(src.splitlines(), 1):
                if not ENUM.search(line):
                    continue
                keys = [k for k in ENUM_SITES if k[0] == path and k[1] in line]
                if len(keys) != 1:
                    unreviewed.append(f"{path}:{n}: {line.strip()[:120]}")
                else:
                    seen.add(keys[0])
        self.assertEqual(unreviewed, [], "an enumeration call not in ENUM_SITES (or matching two entries)")
        self.assertEqual(sorted(set(ENUM_SITES) - seen), [], "an ENUM_SITES entry that matches no call any longer")

    def test_every_deploy_rooted_enumeration_is_wholly_in_its_cone(self):
        for (path, snip), cls in ENUM_SITES.items():
            if cls[0] != "cone":
                continue
            # a wrapper or producer site is run by the final-members deploy too, under its own cone
            names = {"verify": ("verify",), "wrapper": ("wrapper", "final-wrapper"),
                     "producer": ("producer", "final-producer")}[cls[1]]
            for name in names:
                cone = sd.cone(REV, name)
                for root in cls[2]:
                    self.assertTrue(sd.in_cone(root, cone, True), (path, snip, root, name))


class T3NoSparseIndex(Base):
    def test_the_index_is_full(self):
        for name in ("verify", "wrapper", "final-wrapper"):
            d = sd.Deploy(REV, name)
            try:
                w = str(d.w)
                self.assertEqual(sd.git("-C", w, "config", "--get", "index.sparse").strip(), "false")
                n, n_sparse, skip = sd.index_counts(d.w)
                self.assertEqual(n_sparse, n)          # a sparse index would collapse dirs: fewer --sparse entries
                self.assertGreater(skip, 0)            # and the cone is real: entries outside it are skip-worktree
                self.assertEqual(sd.git("-C", w, "status", "--porcelain"), "")
            finally:
                d.close()


class Budget(Base):
    def test_each_deploy_is_under_its_login_cap(self):
        self.assertEqual(cap_of((sd.REPO / sd.LOGINS["verify"]).read_text()), sd.CAPS["verify"])
        self.assertEqual(cap_of((sd.REPO / sd.LOGINS["arrays-a"]).read_text()), sd.CAPS["arrays-a"])
        self.assertEqual(cap_of((sd.REPO / sd.LOGINS["final"]).read_text()), sd.CAPS["final"])
        for line in sd.measure(REV):
            n = int(re.search(r" deploy=(\d+) ", line).group(1))
            cap = int(re.search(r" cap=(\d+)$", line).group(1))
            self.assertLess(n, cap, line)
            print(f"  BUDGET {line}", file=sys.stderr)


class Spans(Base):
    """The logins' deploy blocks, with REAL git: a shared bare clone of this repo is the URL, M is HEAD."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmp = Path(tempfile.mkdtemp(prefix="sparse-spans-"))
        sd.git("clone", "--quiet", "--bare", "--shared", str(sd.REPO), str(cls.tmp / "src.git"))
        old = cls.tmp / "oldgit"
        old.mkdir()
        real = shutil.which("git")
        (old / "git").write_text(f'#!/bin/bash\n[ "$1" = --version ] && {{ echo "${{T_GITV}}"; exit 0; }}\n'
                                 f'exec {shlex.quote(real)} "$@"\n')
        (old / "git").chmod(0o755)
        cls.vtext = (sd.REPO / sd.LOGINS["verify"]).read_text()
        cls.atext = (sd.REPO / sd.LOGINS["arrays-a"]).read_text()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_bash(self, script: str, gitv: str | None = None) -> tuple[int, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(sd.GIT_ENV)
        if gitv is not None:
            env["PATH"] = f"{self.tmp / 'oldgit'}:{env['PATH']}"
            env["T_GITV"] = gitv
        r = subprocess.run(["bash", "--noprofile", "--norc", "-c", script], cwd=self.tmp, env=env, capture_output=True,
                           text=True, timeout=600)
        return r.returncode, r.stdout + r.stderr

    def verify(self, text: str | None = None, cap: int | None = None, gitv: str | None = None) -> tuple[int, str, Path]:
        text = text if text is not None else self.vtext
        vdir = Path(tempfile.mkdtemp(prefix="vdir-", dir=self.tmp))
        self.addCleanup(shutil.rmtree, vdir, True)     # per test, not at tearDownClass (#2465 CI ENOSPC)
        (vdir / "deploy").mkdir()
        body = span(text, "export GIT_CONFIG_NOSYSTEM=1", 'over the cap $DEPLOY_INODE_CAP"')
        pre = (f'stop() {{ echo "STOP $*"; exit 2; }}\nVDIR={shlex.quote(str(vdir))}; W=$VDIR/deploy/wrapper\n'
               f'URL={shlex.quote(str(self.tmp / "src.git"))}; M={REV}; HERE={sd.VPKG}\n'
               f'DEPLOY_INODE_CAP={cap if cap is not None else cap_of(text)}\n')
        rc, out = self.run_bash(pre + body + 'echo "SPAN-OK"\n', gitv)
        return rc, out, vdir

    def arrays(self, text: str | None = None, cap: int | None = None, gitv: str | None = None,
               producer: str = "4231b14de5ea693e92cb31b1358a816b5c2f6625") -> tuple[int, str, Path]:
        text = text if text is not None else self.atext
        pw = Path(tempfile.mkdtemp(prefix="pw-", dir=self.tmp))
        self.addCleanup(shutil.rmtree, pw, True)     # per test, not at tearDownClass (#2465 CI ENOSPC)
        body = span(text, "gv=$(git --version)", 'over the cap $DEPLOY_INODE_CAP"')
        pre = (f'stop() {{ echo "STOP $*"; exit 2; }}\nPW={shlex.quote(str(pw))}; DD=$PW/deploy; W=$DD/wrapper\n'
               f'URL={shlex.quote(str(self.tmp / "src.git"))}; M={REV}; HERE={sd.APKG}; PRODUCER={producer}; PTAG=\n'
               f'DEPLOY_INODE_CAP={cap if cap is not None else cap_of(text)}\n')
        rc, out = self.run_bash(pre + body + 'echo "SPAN-OK"\n', gitv)
        return rc, out, pw

    def test_the_verify_deploy_passes_and_counts_under_its_cap(self):
        rc, out, vdir = self.verify()
        self.assertEqual(rc, 0, out[-3000:])
        self.assertTrue(out.rstrip().endswith("SPAN-OK"), out[-2000:])
        n = int(re.search(r"^deploy_inodes=(\d+) cap=", out, re.M).group(1))
        self.assertLess(n, cap_of(self.vtext))
        print(f"  SPAN verify deploy_inodes={n}", file=sys.stderr)

    def test_the_arrays_a_deploy_passes_with_its_producer_cone(self):
        rc, out, pw = self.arrays()
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("producer cone=[2d-unfolding nd-unfolding ] index.sparse=false", out)
        n = int(re.search(r"^deploy_inodes=(\d+) cap=", out, re.M).group(1))
        self.assertLess(n, cap_of(self.atext))
        print(f"  SPAN arrays-a (u39 producer) deploy_inodes={n}", file=sys.stderr)

    def test_an_old_or_unreadable_git_stops_before_the_clone(self):
        for v in ("git version 2.35.9", "git version 1.99.0", "git version 2.x", "", "version 2.43.0"):
            for run, w in ((self.verify, "deploy/wrapper"), (self.arrays, "deploy/wrapper")):
                with self.subTest(v=v, run=run.__name__):
                    rc, out, d = run(gitv=v)
                    self.assertEqual(rc, 2, out[-1500:])
                    self.assertIn("is not 2.36 or later", out)
                    self.assertFalse((d / w).exists())
        for v in ("git version 2.36.0", "git version 3.0.1"):
            with self.subTest(v=v):
                rc, out, _ = self.verify(gitv=v)
                self.assertEqual(rc, 0, out[-1500:])

    def test_a_cap_under_the_count_stops(self):
        for run in (self.verify, self.arrays):
            with self.subTest(run=run.__name__):
                rc, out, _ = run(cap=500)
                self.assertEqual(rc, 2, out[-1500:])
                self.assertIn("over the cap 500", out)

    def test_a_sparse_index_stops(self):
        for run, text in ((self.verify, self.vtext), (self.arrays, self.atext)):
            with self.subTest(run=run.__name__):
                rc, out, _ = run(text=text.replace("--no-sparse-index", "--sparse-index"))
                self.assertEqual(rc, 2, out[-1500:])
                self.assertIn("index is sparse", out)

    def test_a_cone_block_that_is_not_the_committed_cone_stops(self):
        cut = "nd-unfolding/pv-ladder/readouts\nCONE\n"
        self.assertEqual(self.vtext.count(cut), 1)
        rc, out, _ = self.verify(text=self.vtext.replace(cut, "CONE\n"))
        self.assertEqual(rc, 2, out[-1500:])
        self.assertIn("STOP", out)
        cut = "2d-unfolding\nnd-unfolding\nCONE\n# --- end CONE\n"
        self.assertEqual(self.atext.count(cut), 1)
        rc, out, _ = self.arrays(text=self.atext.replace(cut, "nd-unfolding\nCONE\n# --- end CONE\n"))
        self.assertEqual(rc, 2, out[-1500:])
        self.assertIn("a CONE block is not the clone's deploy-cone file", out)

    def test_a_producer_worktree_without_its_own_cone_stops(self):
        line = '  && git -C "$PROD" sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone-producer.txt" \\\n'
        self.assertEqual(self.atext.count(line), 1)
        rc, out, _ = self.arrays(text=self.atext.replace(line, ""))
        self.assertEqual(rc, 2, out[-1500:])
        self.assertIn("STOP", out)


class ExactCopy(Base):
    HYP = "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"

    def refused(self, text: str, **patched) -> None:
        with mock.patch.multiple(mx, **patched), self.assertRaises(mx.Refused) as c:
            mx.needs(REV)
        self.assertIn(text, str(c.exception))

    def test_the_two_lists_are_current_and_bound(self):
        for p, text in mx.derive(REV).items():
            self.assertEqual(sd.show(REV, p), text, p)
            self.assertIn(p, sd.bound_files(REV, "final"))

    def test_a_real_copy_holds_every_needed_file_under_the_cap(self):
        need = mx.needs(REV)
        d, roots = tx.copy(REV)
        try:
            self.assertEqual(set(roots), set(need))
            for c, files in need.items():
                self.assertEqual([p for p in sorted(files) if not (roots[c] / p).is_file()], [], c)
                rev = REV if c == "wrapper" else c
                for folder in mx.LOOKUP:         # modules are found by name: every .py directly there is copied
                    top = [p for p in sd.git("ls-tree", "--name-only", rev, "--", folder + "/", cwd=sd.REPO).splitlines() if p.endswith(".py")]
                    self.assertGreater(len(top), 5)
                    self.assertEqual(sorted(p.name for p in (roots[c] / folder).glob("*.py")), sorted(p.rsplit("/", 1)[1] for p in top), (c, folder))
            n = sd.count(d.dd)
            self.assertLessEqual(n, mx.CAP)
            print(f"  exact copy: deploy={n} cap={mx.CAP} " + " ".join(f"{c[:8]}:{sd.count(r)}" for c, r in roots.items()), file=sys.stderr)
        finally:
            d.close()

    def test_the_lists_hold_what_an_older_run_needed(self):
        need = mx.needs(REV)
        self.assertIn(self.HYP, need["wrapper"])
        self.assertIn(self.HYP, need["4f5a613f383d3776db0be64eccc05e2d89af4a86"])
        self.assertIn("nd-unfolding/pv-ladder/pvl_unfold.py", need["ee299e106ca0a79fc5710666a9bcb3a9587f4677"])
        for c in set(need) - {"wrapper"}:
            self.assertIn("nd-unfolding/s5e_trace.py", need[c])

    def test_what_the_run_would_not_notice_is_refused(self):
        self.refused("the run would not notice", UNNOTICED=(("wrapper", "docs/orchestration/state/s5p/ratios/nullsF/other.json"),))
        self.refused("the run would not notice", UNNOTICED=(("producers", self.HYP),))       # three producers do not need it
        real = sd.types
        c = "ee299e106ca0a79fc5710666a9bcb3a9587f4677"
        with mock.patch.object(sd, "types", lambda rev, ps: {p: "blob" for p in ps if p == "nd-unfolding/pv-ladder/__init__.py"} or real(rev, ps)), \
                self.assertRaises(mx.Refused) as e:
            mx.check_unnoticed({"wrapper": {self.HYP}, c: {"2d-unfolding/x.py"}})
        self.assertIn("has packages in nd-unfolding", str(e.exception))

    def test_an_import_it_cannot_place_is_refused(self):
        self.refused("numpy (imported by", NOT_REPO_MODULES=mx.NOT_REPO_MODULES - {"numpy"})
        self.refused("is outside the copy", LAZY_OUTSIDE=set())
        self.refused("does not hold", RUNS={**mx.RUNS, "pvl_unfold": ("pv-ladder/other.py",)})

    def test_two_modes_with_different_tables_are_refused(self):
        modes = sd.final_modes(REV)
        with mock.patch.object(sd, "final_modes", lambda rev: {**modes, "submit-r": modes["submit"]}), self.assertRaises(mx.Refused):
            mx.mode_tables(REV)


class Static(Base):
    def test_the_gate_precedes_the_clone_and_the_cap_precedes_every_sbatch(self):
        for name in ("verify", "arrays-a", "final"):
            text = (sd.REPO / sd.LOGINS[name]).read_text()
            gate = text.index("gv=$(git --version)")
            clone = text.index("clone --quiet --no-checkout")
            cap = text.index('over the cap $DEPLOY_INODE_CAP"')
            first_sbatch = min(m.start() for m in re.finditer(r"\$\(sbatch ", text))
            self.assertLess(gate, clone, name)
            self.assertLess(cap, first_sbatch, name)
            self.assertNotIn("--sparse-index ", text.replace("--no-sparse-index ", ""), name)

    def test_the_fillers_are_current(self):
        for d, f in (("verify-arrays-20261211", "fill_verify_pins.py"), ("arrays-a-20261210", "fill_arrays_a_pins.py"),
                     ("final-members-20261210", "make_final_c.py")):
            r = subprocess.run([sys.executable, "-B", f, "--check"], cwd=sd.ENS / d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_cones_are_bound(self):
        self.assertIn(sd.CONES["verify"], sd.bound_files(REV, "verify"))
        for k in ("wrapper", "producer"):
            self.assertIn(sd.CONES[k], sd.bound_files(REV, "arrays-a"))
        for k in ("final-wrapper", "final-producer"):
            self.assertIn(sd.CONES[k], sd.bound_files(REV, "final"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
