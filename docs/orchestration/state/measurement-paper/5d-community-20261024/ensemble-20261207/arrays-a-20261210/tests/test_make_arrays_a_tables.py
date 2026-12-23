#!/usr/bin/env python3
"""Tests of the class-table generator, make_arrays_a_tables.py (local; no NERSC). Run: python3 -B tests/test_make_arrays_a_tables.py

The generator reads only `git show <commit>:<path>`, so these tests read the REAL repository's history (read-only):
ARRAYSA_TABLES_REPO, else this checkout's top level. The two class tables' commits must be in it. If they are
missing and ARRAYSA_TABLES_REPO is set, the tests FAIL (the mutant runner sets it, and a skip there would score a
mutant as surviving for no reason). If they are missing and it is unset, the tests skip.

* Identity: each committed table, and every attempts/<name>/ input it names, regenerates byte for byte at the commit
  and producer recorded in it. The universes table is in scope because the seeds delta edited its generator.
* Seeds refusals: each of roster_seeds' and one_pair's refusals gets one corrupted real task line; build_seeds' roster,
  input-pin, fence, receipt and code-set refusals each get one corrupted real input. The corruption is on the FIRST
  member, so each refusal comes before the other 79 members are built.
* Cross-binding: the generator's seeds constants are the driver's CLASSES["seeds"] (the class the driver checks a
  table against), computed independently of the code under test.
"""
import contextlib
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
import make_arrays_a_tables as mt  # noqa: E402
import make_setA139_rosters  # noqa: E402
import run_arrays_a as ra  # noqa: E402

mpt = mt.mpt
PRODUCER = "4231b14de5ea693e92cb31b1358a816b5c2f6625"      # login_arrays_a.sh PRODUCER (the universes classes)
#: the seeds' producer: the KI-113 fix's merge (login_arrays_a.sh, the seeds line); every seeds member a fix validation
PRODUCER_SEEDS = "a4fde1d9cae498d39161dd0478de95258db36c69"
_ENV = os.environ.get("ARRAYSA_TABLES_REPO")
REPO = Path(_ENV) if _ENV else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PKG_DIR,
                                                   capture_output=True, text=True).stdout.strip() or ".")


def table(cls):
    return json.loads((PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_bytes())


def has_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"], capture_output=True).returncode == 0


COMMITS = {c: table(c)["commit"] for c in ("universes", "seeds")}
MISSING = [c for c in (*COMMITS.values(), PRODUCER, PRODUCER_SEEDS) if not has_commit(c)]


def need_history(case):
    if MISSING and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {MISSING}: the generator's history is not readable")
    if MISSING:
        case.skipTest(f"{REPO} lacks {MISSING} (set ARRAYSA_TABLES_REPO to a full clone)")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sums():
    return {l.split()[1]: l.split()[0] for l in (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip()}


class Identity(unittest.TestCase):
    """Each committed class table regenerates byte for byte, with every attempts/ input it names."""

    def regenerate(self, cls):
        need_history(self)
        t = table(cls)
        with tempfile.TemporaryDirectory(prefix="arraysa-gen-") as d:
            out = Path(d) / "t"
            with mock.patch("sys.stdout"):
                mt.main(["--class", cls, "--repo", str(REPO), "--commit", t["commit"], "--producer", t["producer_commit"],
                         "--out", str(out)])
            got = (out / f"arrays-a-{cls}.json").read_bytes()
            self.assertEqual(sha(got), sums()[f"arrays-a-{cls}.json"])
            self.assertEqual(got, (PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_bytes())
            made = sorted(p.relative_to(out).as_posix() for p in (out / "attempts").rglob("*") if p.is_file())
            named = sorted({k.split("/tables/", 1)[1] for m in t["members"] for k in m["inputs_sha256"]
                            if k != mt.FIX_FILES})
            self.assertEqual(made, named)
            for rel in made:
                self.assertEqual((out / rel).read_bytes(), (PKG_DIR / "tables" / rel).read_bytes(), rel)
        return t

    def test_the_seeds_table_regenerates_byte_for_byte(self):
        t = self.regenerate("seeds")
        self.assertEqual((t["class"], len(t["members"]), t["producer_commit"]), ("seeds", 80, PRODUCER_SEEDS))

    def test_the_universes_table_regenerates_byte_for_byte(self):
        t = self.regenerate("universes")
        self.assertEqual((t["class"], len(t["members"]), t["producer_commit"]), ("universes", 175, PRODUCER))


class SeedsConstants(unittest.TestCase):
    def test_the_seeds_constants_are_the_drivers_class(self):
        spec = ra.CLASSES["seeds"]
        self.assertEqual((mt.SEEDS["class"], mt.SEEDS["writer"], mt.SEEDS["n"], mt.SEEDS["ensemble"]),
                         ("seeds", spec["writer"], spec["n_members"], spec["manifest_ensemble"]))
        self.assertIs(mt.BUILDERS["seeds"], mt.build_seeds)
        self.assertIs(mt.BUILDERS["setA"], mt.build_setA)
        self.assertIs(mt.BUILDERS["universes"], mt.build)
        # set A's three batches and the run periods' fix have their own generators (make_setA139_batch_tables.py,
        # make_periods_fix_table.py)
        self.assertEqual(set(mt.BUILDERS) | set(make_setA139_rosters.BATCHES) | {"periodsfix", "periods139r"}, set(ra.CLASSES))
        self.assertFalse(set(mt.BUILDERS) & set(make_setA139_rosters.BATCHES))

    def test_the_committed_seeds_table_is_what_the_driver_expects(self):
        t = table("seeds")
        spec = ra.CLASSES["seeds"]
        self.assertEqual((t["class"], t["writer"], len(t["members"])), ("seeds", spec["writer"], spec["n_members"]))
        self.assertEqual(t["definition"]["def"], "135")
        self.assertTrue(set(ra.DEBUG_MEMBERS["seeds"]) <= {m["name"] for m in t["members"]})


class SeedsFixValidation(unittest.TestCase):
    """The KI-113 fix validation (the director's ruling (5), 2026-12-12): every seeds member runs ens_data_fix.py
    --fix-validation on the committed fix record, its code set M' at the fix's merge."""

    def test_every_member_is_routed_through_the_fix_validation_on_m_prime(self):
        t = table("seeds")
        raw = (REPO / mt.FIX_FILES).read_bytes()
        fix = json.loads(raw)
        self.assertEqual(t["fix"], {"path": mt.FIX_FILES, "sha256": sha(raw), "pr": fix["pr"], "head": fix["head"],
                                    "files": fix["files"]})
        ra.fixval_route(t, t["members"])
        ref = table("universes")["members"][0]["code_sha256"]     # the v1 code set (one producer for the S1 runs)
        for m in t["members"]:
            self.assertEqual(m["cmd"][:7], [f"{{W}}/{mt.FIXVAL}", "--fix-validation", "--fix-files",
                                            f"{{W}}/{mt.FIX_FILES}", "--expect-fix-files-sha256", sha(raw), "--"])
            self.assertEqual(m["cmd"][7:9], ["--writer", "s5p_numerics"])
            self.assertEqual(m["inputs_sha256"][mt.FIX_FILES], sha(raw))
            delta = {k for k, v in m["code_sha256"].items() if ref.get(k) != v}
            self.assertEqual(delta, {f"nd-unfolding/{n}" for n in fix["files"]} & set(m["code_sha256"]))
            self.assertTrue(delta)
            for k in delta:
                self.assertEqual(m["code_sha256"][k], fix["files"][Path(k).name])

    def test_a_plain_ensemble_data_member_or_another_record_refuses(self):
        t = table("seeds")
        plain = [dict(t["members"][0], cmd=[f"{{W}}/{mpt.WRAPPER}", *t["members"][0]["cmd"][7:]])]
        unpinned = [dict(t["members"][0], inputs_sha256={})]
        refree = [dict(t["members"][0], cmd=[*t["members"][0]["cmd"], "--reference-free"])]
        other = dict(t, fix=dict(t["fix"], sha256="0" * 64))
        dash = [dict(t["members"][0], cmd=[*t["members"][0]["cmd"], "--", "--x"])]
        for tab, ms in ((t, plain), (t, unpinned), (t, refree), (t, dash), (other, t["members"][:1])):
            with self.subTest(ms[0]["cmd"][-2:]), self.assertRaisesRegex(ra.Refused, "is not ens_data_fix.py --fix-valid"):
                ra.fixval_route(tab, ms)
        for fix in (None, dict(t["fix"], path=None), dict(t["fix"], sha256="x")):
            with self.subTest(fix=fix), self.assertRaisesRegex(ra.Refused, "names no fix record"):
                ra.fixval_route(dict(t, fix=fix), t["members"][:1])

    def test_the_generator_refuses_a_fix_that_changes_nothing_or_a_bad_record(self):
        meta = {"code_sha256": {"s5c_unfold.py": "1" * 64, "s5e_trace.py": "2" * 64}}
        with self.assertRaisesRegex(mt.Refused, "change no file"):
            mt.mprime_code(REPO, "c" * 40, "d" * 40, meta, {"files": {"fd_xcov.py": "3" * 64,
                                                                     "s5c_unfold.py": "1" * 64}})
        with self.assertRaisesRegex(mt.Refused, "does not run"):
            mt.fixval_cmd(["{W}/other.py", "--writer"], "a" * 64)
        good = json.loads((REPO / mt.FIX_FILES).read_bytes())
        for bad in (dict(good, extra=1), dict(good, schema="x"), dict(good, files={}), dict(good, pr="2116"),
                    dict(good, files={"../s5c_unfold.py": "1" * 64})):
            with self.subTest(bad=sorted(bad)), mock.patch.object(mpt, "show", lambda *a, **k: json.dumps(bad).encode()), \
                    self.assertRaisesRegex(mt.Refused, "not an exact"):
                mt.fix_record(REPO, "c" * 40)


class SeedsInputRoots(unittest.TestCase):
    def test_seeds_read_only_the_staged_inputs_root(self):
        """read 1 (MAJOR 1): the seeds' one --input-root is S/inputs, where both reads (npz, bkg) are staged"""
        want = [f"{mpt.S}/inputs"]
        t = table("seeds")
        self.assertEqual(t["input_roots"], want)
        roots = lambda cmd: [cmd[i + 1] for i, x in enumerate(cmd) if x == "--input-root"]
        self.assertEqual(roots(t["table"]["cmd"]), want)
        for m in t["members"]:
            self.assertEqual(roots(m["cmd"]), want, m["name"])
            for r in m["reads_receipted"]:
                self.assertTrue(r.startswith(want[0] + "/"), r)
        self.assertEqual(table("universes")["input_roots"], list(mt.INPUT_ROOTS))


class OnePair(unittest.TestCase):
    ARGV = ["--npz", "a", "--pairs=1:101,2:102", "--tag", "S1seed45"]

    def test_cuts_the_pairs_to_one(self):
        self.assertEqual(mt.one_pair(self.ARGV, "2:102"), ["--npz", "a", "--pairs=2:102", "--tag", "S1seed45"])

    def test_refusals(self):
        for argv in (["--npz", "a"], [*self.ARGV, "--pairs=3:103"], [*self.ARGV, "--pairs", "3:103"]):
            with self.subTest(argv=argv), self.assertRaises(mt.Refused):
                mt.one_pair(argv, "1:101")


class RosterSeeds(unittest.TestCase):
    """roster_seeds on the real tasks-seed.tsv lines 2-9, then on one corrupted line each."""

    def setUp(self):
        need_history(self)
        self.commit = COMMITS["seeds"]

    def test_the_roster_is_the_manifests_c_seed_rows_in_line_order(self):
        rows = mt.roster_seeds(REPO, self.commit)
        roster = mt.manifest_roster(REPO, self.commit, "C_seed", 80)
        self.assertEqual(sorted(f"{r[2]}.npz" for r in rows), sorted(roster))
        self.assertEqual([r[1] for r in rows], sorted(r[1] for r in rows))            # task-line order
        self.assertEqual({r[1] for r in rows}, set(range(2, 10)))                      # lines 2-9, each used
        self.assertEqual([r[2] for r in rows], [m["name"] for m in table("seeds")["members"]])
        for path, line, name, pair, argv in rows:
            b, j = pair.split(":")
            self.assertEqual(name, f"{mpt.option(argv, '--tag')}_b{b}_j{j}")

    def corrupt(self, edit):
        """roster_seeds with line 2's argv passed through edit (the real line, changed in one place)."""
        real = mpt.task_argv

        def fake(repo, commit, path, line, writer):
            argv = real(repo, commit, path, line, writer)
            return edit(list(argv)) if line == 2 else argv
        with mock.patch.object(mpt, "task_argv", fake):
            return mt.roster_seeds(REPO, self.commit)

    @staticmethod
    def sub(argv, prefix, new):
        [i] = [k for k, t in enumerate(argv) if t.startswith(prefix)]
        argv[i] = new
        return argv

    def test_refusals(self):
        def set_opt(name, value):
            def f(argv):
                argv[argv.index(name) + 1] = value
                return argv
            return f
        cases = {
            "a repeated pair": lambda a: self.sub(a, "--pairs=", "--pairs=1:101,1:101"),
            "a malformed pair": lambda a: self.sub(a, "--pairs=", "--pairs=1:101x,2:102"),
            "a pair with a sign": lambda a: self.sub(a, "--pairs=", "--pairs=1:-101"),
            "two --pairs= tokens": lambda a: [*a, "--pairs=11:111"],
            "no --pairs= token": lambda a: [t for t in a if not t.startswith("--pairs=")],
            "a tag not S1seed<N>": set_opt("--tag", "S1_Flux"),
            "a tag with a suffix": set_opt("--tag", "S1seed45x"),
            "an mc construction": set_opt("--construction", "mc"),
            "a repeated option": lambda a: [*a, "--iters", "5"],
            "a repeated option as --x=v": lambda a: [*a, "--iters=5"],
            "a '--'": lambda a: [*a, "--"],
            "a tag not its --estimator-seed": set_opt("--estimator-seed", "46"),
            # VM seeds-mut (fda47cdb): a seed that is not a number, named consistently by its tag
            "a non-numeric seed its tag names": lambda a: set_opt("--estimator-seed", "45x")(set_opt("--tag", "S1seed45x")(a)),
        }
        for what, edit in cases.items():
            with self.subTest(what), self.assertRaises(mt.Refused):
                self.corrupt(edit)

    def test_a_pair_repeated_across_lines_refuses(self):
        real = mpt.task_argv

        def fake(repo, commit, path, line, writer):
            return real(repo, commit, path, 2 if line == 3 else line, writer)
        with mock.patch.object(mpt, "task_argv", fake), self.assertRaises(mt.Refused):
            mt.roster_seeds(REPO, self.commit)


class BuildSeeds(unittest.TestCase):
    """build_seeds refuses each corrupted input; the corruption hits the first member."""

    def setUp(self):
        need_history(self)
        self.commit = COMMITS["seeds"]
        self.first = table("seeds")["members"][0]["name"]

    def build(self, producer=PRODUCER_SEEDS):
        return mt.build_seeds(REPO, self.commit, producer)

    def test_a_reference_not_in_the_roster_refuses(self):
        real = mt.manifest_roster

        def fake(*a, **k):
            r = dict(real(*a, **k))
            r[f"{self.first}.npz"] = "0" * 64
            return r
        with mock.patch.object(mt, "manifest_roster", fake), self.assertRaisesRegex(mt.Refused, self.first):
            self.build()

    def test_the_roster_must_be_the_c_seed_rows(self):
        calls = []
        real = mt.manifest_roster

        def spy(*a, **k):
            calls.append(a[2:] + tuple(k.values()))
            raise mt.Refused("stop here")
        with mock.patch.object(mt, "manifest_roster", spy), self.assertRaises(mt.Refused):
            self.build()
        self.assertEqual(calls, [("C_seed", 80)])
        self.assertEqual(len(real(REPO, self.commit, "C_seed", 80)), 80)

    def test_a_roster_row_no_task_line_names_refuses(self):
        real = mt.manifest_roster

        def fake(*a, **k):
            return {**real(*a, **k), "S1seed99_b1_j101.npz": "0" * 64}
        with mock.patch.object(mt, "manifest_roster", fake), self.assertRaisesRegex(mt.Refused, "frozen roster"):
            self.build()

    def test_a_task_pin_not_the_references_refuses(self):
        real = mpt.restage

        def fake(argv):
            out = real(argv)
            i = out.index("--expect-npz-sha256")
            return [*out[:i + 1], "f" * 64, *out[i + 2:]]
        with mock.patch.object(mpt, "restage", fake), self.assertRaisesRegex(mt.Refused, "input pins"):
            self.build()

    def test_a_read_under_a_protected_path_refuses(self):
        real = mpt.fence

        def fake(repo, commit):
            return [*real(repo, commit), f"{mpt.S}/inputs"]
        with mock.patch.object(mpt, "fence", fake), self.assertRaisesRegex(mt.Refused, "protected"):
            self.build()

    def test_a_read_not_receipted_with_its_digest_refuses(self):
        real = mpt.receipt

        def fake(repo, commit):
            rows = dict(real(repo, commit))
            p = f"{mpt.S}/inputs/of_inputs_5d.npz"
            rows[p] = {**rows[p], "sha256": "0" * 64}
            return rows
        with mock.patch.object(mpt, "receipt", fake), self.assertRaisesRegex(mt.Refused, "RECEIPT"):
            self.build()

    def test_a_producer_that_does_not_reproduce_the_code_refuses(self):
        root = subprocess.run(["git", "-C", str(REPO), "rev-list", "--max-parents=0", PRODUCER], capture_output=True,
                              text=True, check=True).stdout.split()[0]
        with self.assertRaises(mt.Refused):
            self.build(root)

    def test_the_unfixed_v1_producer_refuses(self):
        """the v1 code set is not M': a seeds table at the pre-fix producer cannot be generated"""
        with self.assertRaisesRegex(mt.Refused, "not the reference's"):
            self.build(PRODUCER)


class Main(unittest.TestCase):
    def test_refusals_before_anything_is_read(self):
        with tempfile.TemporaryDirectory(prefix="arraysa-gen-") as d:
            good = ["--repo", d, "--commit", "a" * 40, "--producer", "b" * 40, "--out", f"{d}/t"]
            for argv in (["--class", "spectators", *good], good, ["--class", "seeds", *good[:3], "a" * 39, *good[4:]],
                         ["--class", "seeds", *good[:5], "B" * 40, *good[6:]]):
                with self.subTest(argv=argv), mock.patch("sys.stderr"), self.assertRaises(SystemExit) as e:
                    mt.main(argv)
                self.assertNotEqual(e.exception.code, 0)
            Path(d, "t").mkdir()
            Path(d, "t", "arrays-a-seeds.json").write_text("{}")
            with mock.patch.object(mt, "BUILDERS", {"seeds": mock.Mock(side_effect=AssertionError("built"))}), \
                    self.assertRaisesRegex(SystemExit, "REFUSED"):
                mt.main(["--class", "seeds", *good])



# ------------------------------------------------------------------------------------------------ cresp135
#: C_resp's 135 validation producer: the commit whose files hash to its reference's recorded code set (login_arrays_a.sh)
PRODUCER_CRESP = "c1cba7bfb214a82abde5580c72c9ef3c4704e73f"
CRESP_MEMBER = "mp1s1_zero_b-_j-"


def need_cresp(case):
    need_history(case)
    missing = [c for c in (table("cresp135")["commit"], PRODUCER_CRESP) if not has_commit(c)]
    if missing and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {missing}")
    if missing:
        case.skipTest(f"{REPO} lacks {missing}")


class CrespIdentity(unittest.TestCase):
    """The committed cresp135 table and its one attempts-cresp/ input regenerate byte for byte."""

    def test_the_cresp135_table_regenerates_byte_for_byte(self):
        need_cresp(self)
        t = table("cresp135")
        with tempfile.TemporaryDirectory(prefix="arraysa-gen-") as d:
            out = Path(d) / "t"
            with mock.patch("sys.stdout"):
                mt.main(["--class", "cresp135", "--repo", str(REPO), "--commit", t["commit"], "--producer",
                         t["producer_commit"], "--out", str(out)])
            got = (out / "arrays-a-cresp135.json").read_bytes()
            self.assertEqual(sha(got), sums()["arrays-a-cresp135.json"])
            self.assertEqual(got, (PKG_DIR / "tables" / "arrays-a-cresp135.json").read_bytes())
            made = sorted(p.relative_to(out).as_posix() for p in (out / "attempts-cresp").rglob("*") if p.is_file())
            self.assertEqual(made, [f"attempts-cresp/{CRESP_MEMBER}/argv.json"])
            self.assertEqual((out / made[0]).read_bytes(), (PKG_DIR / "tables" / made[0]).read_bytes())
        self.assertEqual((t["class"], [m["name"] for m in t["members"]], t["producer_commit"], t["definition"]["def"]),
                         ("cresp135", [CRESP_MEMBER], PRODUCER_CRESP, "135"))


class CrespConstants(unittest.TestCase):
    """The generator's cresp135 constants are the driver's CLASSES["cresp135"], from the committed table."""

    def test_the_constants_are_the_drivers_class(self):
        spec = ra.CLASSES["cresp135"]
        self.assertEqual((mt.CRESP["writer"], mt.CRESP["ensemble"], len(mt.CRESP["members"])),
                         (spec["writer"], spec["manifest_ensemble"], spec["n_members"]))
        self.assertEqual(tuple(f"{n}.npz" for n in mt.CRESP["members"]), spec["roster_members"])
        self.assertEqual(ra.DEBUG_MEMBERS["cresp135"], mt.CRESP["members"])
        self.assertIs(mt.BUILDERS["cresp135"], mt.build_cresp135)
        self.assertTrue(ra.census_class("cresp135"))
        self.assertFalse(ra.reference_free("cresp135"))

    def test_the_member_reads_the_stage_by_census_never_by_receipt(self):
        [m] = table("cresp135")["members"]
        self.assertNotIn("reads_receipted", m)
        self.assertEqual(sorted(m["reads"]), [f"{mt.CRESP_ROOT}/lat_zero.npz", f"{mt.CRESP_ROOT}/lat_zero_bkg.npz"])
        argv = m["producer_argv"]
        self.assertEqual((mpt.option(argv, "--expect-npz-sha256"), mpt.option(argv, "--expect-bkg-sha256")),
                         (m["reads"][f"{mt.CRESP_ROOT}/lat_zero.npz"], m["reads"][f"{mt.CRESP_ROOT}/lat_zero_bkg.npz"]))
        self.assertEqual((mpt.option(argv, "--construction"), mpt.option(argv, "--tag")), ("data", "mp1s1_zero"))
        self.assertIn("--pairs=-:-", argv)                        # a central unfold: KI-113 does not reach it
        self.assertEqual(m["cmd"][m["cmd"].index("--input-root") + 1], mt.CRESP_ROOT)
        self.assertEqual(m["cmd"].count("--input-root"), 1)


class BuildCresp(unittest.TestCase):
    """build_cresp135 refuses each corrupted real input."""

    def setUp(self):
        need_cresp(self)
        self.commit = table("cresp135")["commit"]

    def build(self):
        return mt.build_cresp135(REPO, self.commit, PRODUCER_CRESP)

    def receipt_doc(self):
        raw = mpt.show(REPO, self.commit, mt.CRESP_RECEIPT, binary=True).decode()
        lines = raw.splitlines()
        i = lines.index("{")
        j = lines.index("}", i)
        return lines[:i], json.loads("\n".join(lines[i:j + 1])), lines[j + 1:]

    def with_receipt(self, edit):
        """build with the tape-stage receipt's JSON passed through edit, its pin moved to the edited bytes (so the
        refusal tested is the content one, not the pin)."""
        head, doc, tail = self.receipt_doc()
        doc = edit(doc)
        raw = ("\n".join([*head, json.dumps(doc, indent=1), *tail]) + "\n").encode()
        real = mpt.show

        def fake(repo, commit, path, binary=False):
            if path == mt.CRESP_RECEIPT:
                return raw if binary else raw.decode()
            return real(repo, commit, path, binary=binary)
        with mock.patch.object(mpt, "show", fake), mock.patch.object(mt, "CRESP_RECEIPT_SHA", sha(raw)):
            return self.build()

    def test_the_real_inputs_build(self):
        t, files = self.build()
        self.assertEqual([m["name"] for m in t["members"]], [CRESP_MEMBER])
        self.assertEqual(len(files), 1)

    def test_an_unpinned_receipt_refuses(self):
        with mock.patch.object(mt, "CRESP_RECEIPT_SHA", "0" * 64), self.assertRaisesRegex(mt.Refused, "pinned"):
            self.build()

    def test_receipt_content_refusals(self):
        def rows(doc):
            return doc["groups"]["cresp"]["members"]

        def drop_one(doc):
            rows(doc).pop()
            return doc

        def repeat_one(doc):
            rows(doc)[1] = dict(rows(doc)[0])
            return doc

        def bad_sha(doc):
            rows(doc)[0]["sha256"] = "x" * 64
            return doc

        def str_bytes(doc):
            rows(doc)[0]["bytes"] = str(rows(doc)[0]["bytes"])
            return doc

        def set_bytes(v):
            def f(doc):
                rows(doc)[0]["bytes"] = v
                return doc
            return f

        def wrong_digest(doc):                   # the member's own read, at a digest that is not its reference's
            for r in rows(doc):
                if r["dest"].endswith("cresp/lateral/lat_zero.npz"):
                    r["sha256"] = "0" * 64
            return doc
        cases = {"a FAIL verdict": (lambda d: {**d, "verdict": "FAIL"}, "PASS"),
                 "another schema": (lambda d: {**d, "schema": "tapestage-receipt/2"}, "PASS"),
                 "another stage top": (lambda d: {**d, "dest_top": mt.CRESP_TOP + "x"}, "PASS"),
                 "32 rows": (drop_one, "not 33"),
                 "a repeated row": (repeat_one, "repeated or malformed"),
                 "a malformed digest": (bad_sha, "repeated or malformed"),
                 "a size not an int": (str_bytes, "repeated or malformed"),
                 "a boolean size": (set_bytes(True), "repeated or malformed"),
                 "a zero size": (set_bytes(0), "repeated or malformed"),
                 "a negative size": (set_bytes(-5), "repeated or malformed"),
                 "a read not at the reference's pin": (wrong_digest, "reference's pin")}
        for what, (edit, why) in cases.items():
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, why):
                self.with_receipt(edit)

    def test_the_real_receipt_has_the_members_reads(self):
        _, doc, _ = self.receipt_doc()
        dests = {r["dest"] for r in doc["groups"]["cresp"]["members"]}
        self.assertTrue({"cresp/lateral/lat_zero.npz", "cresp/lateral/lat_zero_bkg.npz"} <= dests, dests)

    def test_roster_refusals(self):
        real = mpt.show

        def with_manifest(edit):
            def fake(repo, commit, path, binary=False):
                raw = real(repo, commit, path, binary=binary)
                if path != mt.MANIFEST:
                    return raw
                out = edit(raw.decode()).encode()
                return out if binary else out.decode()
            return fake

        def relocate(text):                      # the member's row, at a location that is not repo:
            return "\n".join(l.replace("\trepo:", "\thpss:") if f"\t{CRESP_MEMBER}.npz\t" in l
                             else l for l in text.split("\n"))

        def drop(text):
            return "\n".join(l for l in text.split("\n") if f"\t{CRESP_MEMBER}.npz\t" not in l)
        for what, edit, why in (("a row not at repo:", relocate, "not repo:"), ("10 rows", drop, "not 11")):
            raw = real(REPO, self.commit, mt.MANIFEST, binary=True)
            pinned = sha(edit(raw.decode()).encode())
            with self.subTest(what), mock.patch.object(mpt, "show", with_manifest(edit)), \
                    mock.patch.object(mt, "MANIFEST_SHA", pinned), self.assertRaisesRegex(mt.Refused, why):
                self.build()

    def test_an_unpinned_roster_refuses(self):
        with mock.patch.object(mt, "MANIFEST_SHA", "0" * 64), self.assertRaisesRegex(mt.Refused, "frozen roster"):
            self.build()

    def test_a_member_not_a_roster_row_refuses(self):
        for name in ("mp1s1_nope_b-_j-", "mp1s1_zero_b1_j101", "S1seed45_b1_j101"):
            with self.subTest(name), mock.patch.dict(mt.CRESP, {"members": (name,)}), \
                    self.assertRaisesRegex(mt.Refused, "not a C_resp row"):
                self.build()

    def test_a_reference_not_at_the_rosters_digest_refuses(self):
        """the committed reference's bytes, changed (the roster and receipt unchanged)"""
        real = mpt.show
        ref = table("cresp135")["members"][0]["reference"]

        def fake(repo, commit, path, binary=False):
            raw = real(repo, commit, path, binary=binary)
            return raw + (b"x" if binary else "x") if path == ref else raw
        with mock.patch.object(mpt, "show", fake), self.assertRaisesRegex(mt.Refused, "is not the roster's"):
            self.build()

    def test_a_receipt_not_the_rosters_variants_refuses(self):
        """read-cresp-1 (MINOR): 33 unique rows of another composition, or an unfold row not at the roster's digest"""
        def rows(doc):
            return doc["groups"]["cresp"]["members"]

        def rename(doc):                         # still 33 unique destinations, one of them not a roster variant's
            r = next(r for r in rows(doc) if r["dest"].endswith("lat_em_m1_bkg.npz"))
            r["dest"] = r["dest"].replace("lat_em_m1_bkg", "lat_em_m9_bkg")
            return doc

        def unf_digest(doc):
            next(r for r in rows(doc) if r["dest"].startswith("cresp/unf/"))["sha256"] = "0" * 64
            return doc
        for what, edit in (("another composition", rename), ("an unfold not at the roster's digest", unf_digest)):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, "roster variants"):
                self.with_receipt(edit)

    def test_a_reference_meta_with_a_jitter_or_eavail_refuses(self):
        real_load = mt.np.load
        for field, value in (("jitter_seed", 7), ("eavail_ratio_sha256", "e" * 64)):
            def load(f, **k):
                d = dict(real_load(f, **k))
                meta = json.loads(str(d["meta"]))
                meta[field] = value
                d["meta"] = json.dumps(meta)
                return d
            with self.subTest(field), mock.patch.object(mt.np, "load", load), \
                    self.assertRaisesRegex(mt.Refused, "central data unfold"):
                self.build()

    def test_the_reference_meta_of_read_cresp_2(self):
        """read-cresp-2 (MINOR): every key of CRESP_META present, of its type, at the defaults the command uses"""
        real_load = mt.np.load

        def drop(k):
            return lambda meta: meta.pop(k)

        def put(k, v):
            return lambda meta: meta.__setitem__(k, v)
        for what, edit in (("no jitter_seed key", drop("jitter_seed")), ("no capacity key", drop("capacity")),
                           ("estimator seed 7", put("estimator_seed", 7)), ("a capacity", put("capacity", "300,31")),
                           ("amplitude 0.1", put("amplitude", 0.1)), ("amplitude an int 0", put("amplitude", 0)),
                           ("iters True-ish float", put("iters", 5.0)), ("pseudo truth", put("truth", "pseudo"))):
            def load(f, edit=edit, **k):
                d = dict(real_load(f, **k))
                meta = json.loads(str(d["meta"]))
                edit(meta)
                d["meta"] = json.dumps(meta)
                return d
            with self.subTest(what), mock.patch.object(mt.np, "load", load), \
                    self.assertRaisesRegex(mt.Refused, "central data unfold"):
                self.build()

    def test_a_receipt_row_that_is_not_an_object_refuses(self):
        """read-cresp-2 (MINOR): a refusal, not an AttributeError"""
        def rows(doc):
            doc["groups"]["cresp"]["members"][3] = "cresp/unf/x.npz"
            return doc

        def not_a_list(doc):
            doc["groups"]["cresp"]["members"] = {"a": 1}
            return doc
        for what, edit in (("a string row", rows), ("members a map", not_a_list)):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, "list of row objects"):
                self.with_receipt(edit)

    def test_a_reference_not_a_central_data_unfold_refuses(self):
        real_load = mt.np.load

        def load(f, **k):
            d = dict(real_load(f, **k))
            meta = json.loads(str(d["meta"]))
            meta["bootstrap_seed"] = 1
            d["meta"] = json.dumps(meta)
            return d
        with mock.patch.object(mt.np, "load", load), self.assertRaisesRegex(mt.Refused, "central data unfold"):
            self.build()

    def test_a_read_under_a_protected_path_refuses(self):
        real = mpt.fence
        with mock.patch.object(mpt, "fence", lambda r, c: [*real(r, c), mt.CRESP_ROOT]), \
                self.assertRaisesRegex(mt.Refused, "protected"):
            self.build()

    def test_a_producer_whose_files_are_not_the_references_code_set_refuses(self):
        with self.assertRaises(mt.Refused):
            mt.build_cresp135(REPO, self.commit, PRODUCER_SEEDS)



# ------------------------------------------------------------------------------------------------ cresp139
C139 = "cresp139"


def need_c139(case):
    need_history(case)
    missing = [c for c in (table(C139)["commit"], PRODUCER_CRESP) if not has_commit(c)]
    if missing and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {missing}")
    if missing:
        case.skipTest(f"{REPO} lacks {missing}")


class Cresp139Identity(unittest.TestCase):
    """The committed cresp139 table, its 11 attempts-cresp139/ argv files and its DEF 139 roster regenerate byte for
    byte."""

    def test_the_cresp139_table_regenerates_byte_for_byte(self):
        need_c139(self)
        t = table(C139)
        with tempfile.TemporaryDirectory(prefix="arraysa-gen-") as d:
            out = Path(d) / "t"
            with mock.patch("sys.stdout"):
                mt.main(["--class", C139, "--repo", str(REPO), "--commit", t["commit"], "--producer",
                         t["producer_commit"], "--out", str(out)])
            got = (out / "arrays-a-cresp139.json").read_bytes()
            self.assertEqual(sha(got), sums()["arrays-a-cresp139.json"])
            self.assertEqual(got, (PKG_DIR / "tables" / "arrays-a-cresp139.json").read_bytes())
            made = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
            self.assertEqual(len(made), 13)
            for rel in made:
                self.assertEqual((out / rel).read_bytes(), (PKG_DIR / "tables" / rel).read_bytes(), rel)
        self.assertEqual((t["class"], len(t["members"]), t["producer_commit"], t["definition"]["def"]),
                         (C139, 11, PRODUCER_CRESP, "139"))


class Cresp139Constants(unittest.TestCase):
    """The generator's cresp139 constants are the driver's, the hook's and the committed table's."""

    def test_the_constants_are_the_drivers_class(self):
        spec, t = ra.CLASSES[C139], table(C139)
        self.assertEqual((mt.CRESP139["writer"], mt.CRESP139["ensemble"], len(t["members"])),
                         (spec["writer"], spec["manifest_ensemble"], spec["n_members"]))
        self.assertIs(mt.BUILDERS[C139], mt.build_cresp139)
        self.assertTrue(ra.census_class(C139))
        self.assertFalse(ra.reference_free(C139))
        self.assertTrue(set(ra.DEBUG_MEMBERS[C139]) <= {m["name"] for m in t["members"]})

    def test_the_budget_is_ub_s_longest_2e_step_times_1_25(self):
        """Computed here from the committed U-B steps, apart from the driver: the budget, and the debug member is the
        slowest one."""
        longest = {}
        for lane in range(1, 8):
            steps = json.loads(mpt.show(REPO, table(C139)["commit"], f"{mt.UB_FETCH}out/lane{lane}/out/steps.json"))
            for st in steps:
                if st["step"].startswith("rerun-mp1s1_"):
                    longest[st["step"][len("rerun-"):] + "_b-_j-"] = st["seconds"]
        self.assertEqual(len(longest), 11)
        slowest = max(longest, key=longest.get)
        self.assertEqual(ra.DEBUG_MEMBERS[C139], (slowest,))
        self.assertEqual(ra.member_budget_s(C139), math.ceil(longest[slowest] * 1.25))

    def test_each_member_reads_the_v2_dump_and_rebound_bkg_by_census(self):
        for m in table(C139)["members"]:
            argv, v = m["producer_argv"], m["name"][len("mp1s1_"):-len("_b-_j-")]
            self.assertNotIn("reads_receipted", m)
            self.assertEqual(m["reads"], {mpt.option(argv, "--npz"): mpt.option(argv, "--expect-npz-sha256"),
                                          mpt.option(argv, "--bkg"): mpt.option(argv, "--expect-bkg-sha256")})
            self.assertEqual(mpt.option(argv, "--npz"), f"{mt.UB_P3}/mp1_{v}_v2.npz")
            self.assertEqual(mpt.option(argv, "--bkg"), f"{mt.UB_ROOT}lane{m['lane']}/out/bkg_{v}/lat_{v}_bkg.npz")
            self.assertEqual((mpt.option(argv, "--construction"), mpt.option(argv, "--tag")), ("data", f"mp1s1_{v}"))
            self.assertIn("--pairs=-:-", argv)                    # a central unfold: KI-113 does not reach it
            self.assertEqual(m["reference"], f"{mt.UB_ROOT}lane{m['lane']}/out/mp1s1_{v}/{m['name']}.npz")


class BuildCresp139(unittest.TestCase):
    """build_cresp139 refuses each corrupted real input."""

    def setUp(self):
        need_c139(self)
        self.commit = table(C139)["commit"]

    def build(self, producer=PRODUCER_CRESP):
        return mt.build_cresp139(REPO, self.commit, producer)

    def with_file(self, path, edit, pin=None):
        """build with ``path``'s committed text passed through edit; ``pin`` (a module constant name, or a
        (name, key) pair of a dict constant) moved to the edited bytes, so the refusal tested is the content one."""
        real = mpt.show
        text = edit(real(REPO, self.commit, path))

        def fake(repo, commit, p, binary=False):
            if p == path:
                return text.encode() if binary else text
            return real(repo, commit, p, binary=binary)
        patches = [mock.patch.object(mpt, "show", fake)]
        if isinstance(pin, str):
            patches.append(mock.patch.object(mt, pin, sha(text.encode())))
        elif pin is not None:
            patches.append(mock.patch.dict(getattr(mt, pin[0]), {pin[1]: sha(text.encode())}))
        with contextlib.ExitStack() as stack:
            for pt in patches:
                stack.enter_context(pt)
            return self.build()

    def steps_edit(self, lane, edit):
        path = f"{mt.UB_FETCH}out/lane{lane}/out/steps.json"
        return self.with_file(path, lambda t: json.dumps(edit(json.loads(t)), indent=1) + "\n", ("UB_STEPS_SHA", lane))

    def test_the_real_inputs_build(self):
        t, files = self.build()
        self.assertEqual(len(t["members"]), 11)
        self.assertEqual(len(files), 12)
        self.assertEqual(len(t["tables"]), 11)
        self.assertEqual(len({x["path"] for x in t["tables"]}), 11)

    def test_a_fetch_that_is_not_a_pass_refuses(self):
        F = mt.UB_FETCH
        for what, path, edit, msg in (
                ("rc 1", F + "rc.txt", lambda t: "1\n", "rc.txt"),
                ("job FAILED", F + "sacct-job.txt", lambda t: t.replace("COMPLETED|0:0", "FAILED|1:0"), "COMPLETED"),
                ("a STOP line", F + "STOP-LINES.txt", lambda t: "[STOP] x\n", "STOP-LINES"),
                ("lane 3 evidence", F + "evidence-lane3.txt", lambda t: "EVIDENCE OK\nx\n", "evidence"),
                ("lane 5 sums", F + "sums-check-lane5.txt", lambda t: "SUMS MISMATCH\n", "SHA256SUMS")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, msg):
                self.with_file(path, edit)

    def test_a_repinned_or_malformed_manifest_refuses(self):
        with self.assertRaisesRegex(mt.Refused, "pinned U-B npz manifest"):
            self.with_file(mt.UB_MANIFEST, lambda t: t + "\n")
        for what, edit in (("a short line", lambda t: t + "abc 1\n"),
                           ("a repeated path", lambda t: t + t.splitlines()[1] + "\n")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, "malformed or repeated"):
                self.with_file(mt.UB_MANIFEST, edit, "UB_MANIFEST_SHA")

    def test_a_reference_or_background_not_at_the_manifest_digest_refuses(self):
        for kind, msg in (("mp1s1_zero", "reference"), ("bkg_zero", "rebound background")):
            def edit(t, kind=kind):
                return "".join(("0" * 64 + l[64:] if f"/{kind}/" in l else l) + "\n" for l in t.splitlines())
            with self.subTest(kind), self.assertRaisesRegex(mt.Refused, msg):
                self.with_file(mt.UB_MANIFEST, edit, "UB_MANIFEST_SHA")

    def test_a_repinned_steps_file_refuses(self):
        with self.assertRaisesRegex(mt.Refused, "steps.json is not the pinned"):
            self.with_file(f"{mt.UB_FETCH}out/lane1/out/steps.json", lambda t: t + "\n")

    def test_corrupted_steps_refuse(self):
        def bad_verify(st):
            next(s for s in st if s["kind"] == "verify" and s["path"].endswith("_v2.npz"))["expect"] = "0" * 64
            return st

        def rc1(st):
            next(s for s in st if s["step"] == "rerun-mp1s1_xtalk_p1")["rc"] = 1
            return st

        def bkg_rc1(st):
            next(s for s in st if s["step"] == "rerun-bkg_xtalk_p1")["rc"] = 1
            return st

        def repeated(st):
            return [*st, st[0]]

        def verified_twice(st):              # read-cresp139-1 MAJOR 3: a second verify of the dump, under another name
            v = next(s for s in st if s["kind"] == "verify" and s["path"].endswith("_v2.npz"))
            return [*st, {**v, "step": v["step"] + "-again"}]
        for what, edit, msg in (("a verify not at its expected digest", bad_verify, "expected digest"),
                                ("a failed 2e", rc1, "reference"), ("a failed rebind", bkg_rc1, "rebound"),
                                ("a repeated step", repeated, "repeats a step"),
                                ("the dump verified twice", verified_twice, "2 times")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, msg):
                self.steps_edit(7, edit)

    def test_a_135_reference_not_at_the_frozen_roster_digest_refuses(self):
        """read-cresp139-1 MAJOR 3: the code set comes from each member's committed 135 reference, read at the frozen
        roster's digest, so other bytes at its path refuse."""
        roster = mt.cresp_roster(REPO, self.commit)
        path = roster["mp1s1_em_p1_b-_j-.npz"][1]
        real = mpt.show

        def fake(repo, commit, p, binary=False):
            if p == path:
                return b"not the reference" if binary else "not the reference"
            return real(repo, commit, p, binary=binary)
        with mock.patch.object(mpt, "show", fake), self.assertRaisesRegex(mt.Refused, "is not the roster's"):
            self.build()

    def config_edit(self, lane, edit):
        return self.with_file(f"{mt.UB}config-ub-lane{lane}.json", lambda t: json.dumps(edit(json.loads(t)), indent=1))

    def test_a_2e_argv_that_is_not_the_mp1_s1_line_refuses(self):
        def step(c):
            return next(s for s in c["steps"] if s.get("name") == "rerun-mp1s1_xtalk_p1")

        def extra(c):
            step(c)["argv"] += ["--eavail-ratio", "/pscratch/r.json"]
            return c

        def iters(c):
            a = step(c)["argv"]
            a[a.index("--iters") + 1] = "4"
            return c

        def other_npz(c):
            a = step(c)["argv"]
            a[a.index("--npz") + 1] = "/pscratch/sd/j/josephrb/eav139-b3-p2/mp1/out/mp1_xtalk_p1_v2.npz"
            return c
        for what, edit, msg in (("an extra option", extra, "MP-1 S1"), ("4 iterations", iters, "MP-1 S1"),
                                ("another dump", other_npz, "does not read")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, msg):
                self.config_edit(7, edit)

    def test_variants_that_are_not_the_roster_s_refuse(self):
        def drop(c):
            c["steps"] = [s for s in c["steps"] if s.get("name") != "rerun-mp1s1_xtalk_p1"]
            return c

        def twice(c):
            c["steps"].append(next(s for s in c["steps"] if s.get("name") == "rerun-mp1s1_xtalk_p1"))
            return c
        for what, edit, msg in (("a dropped variant", drop, "roster"), ("a repeated variant", twice, "repeated")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, msg):
                self.config_edit(7, edit)

    def test_a_code_record_other_than_the_producers_refuses(self):
        def numerics(c):
            c["code"][mt.UB_DEPLOY + "nd-unfolding/s5p_numerics.py"] = "0" * 64
            return c

        def truths(c):
            c["code"][mt.UB_DEPLOY + "nd-unfolding/s5p_truths.py"] = "0" * 64
            return c

        def none(c):
            del c["code"][mt.UB_DEPLOY + "nd-unfolding/s5p_numerics.py"]
            return c
        for what, edit, msg in (("s5p_numerics", numerics, "executed"), ("s5p_truths", truths, "pinned pair"),
                                ("no numerics", none, "no ")):
            with self.subTest(what), self.assertRaisesRegex(mt.Refused, msg):
                self.config_edit(4, edit)

    def test_a_producer_without_ub_s_code_refuses(self):
        with self.assertRaises(mt.Refused):
            self.build(PRODUCER_SEEDS)

    def test_a_read_under_a_protected_path_refuses(self):
        real = mpt.fence
        for root in (mt.UB_P3, mt.UB_ROOT + "lane5/out/bkg_other_p1", mt.UB_ROOT + "lane2/out/mp1s1_meson_m1"):
            with self.subTest(root), mock.patch.object(mpt, "fence", lambda r, c: [*real(r, c), root]), \
                    self.assertRaisesRegex(mt.Refused, "protected"):
                self.build()


if __name__ == "__main__":
    unittest.main()
