#!/usr/bin/env python3
"""Tests of the (A) arrays' DEF 139 production mode, class universes139 (local; no NERSC).
Run: python3 -B tests/test_universes139.py

The generator reads only `git show <commit>:<path>`, so the identity tests read the REAL repository's history
(ARRAYSA_TABLES_REPO, else this checkout's top level), as test_make_arrays_a_tables.py does. Every expected value is
computed here from committed records, independently of the code under test:

* Plan: universes139's scratch_need_kib is EXACTLY ceil(1.25 x (outputs x 132,154,086 + 1,215,420,643 +
  4,135,148,544) / 1024), outputs = members + witnesses (one per task) + anchors (the director, 2026-12-11).
* Identity: the committed table and every file under tables/attempts-139/ and tables/rosters/ regenerate byte for byte
  at the commit and producer the table records.
* Roster: every ensemble-roster/1 row is (139, universes, s5p_universe, <member>, sha256 of its committed argv.json),
  one row per member, in table order.
* Inputs: every read of every member is exactly one inputs-139.json entry at that entry's sha256 (matched with the
  wrapper's own committed match_input); a member's npz/bkg pins in its argv are its reads'; every member reads the
  ONE designated dump d1ea28f5 (D:163); the 704 distinct reads are inputs-139's universes rows.
* Validations: each member's D3 validation is the one of its argv shape (Flux -> pilot-c m3 Flux:0; --weights-dir ->
  m4 MinosEfficiency:0; otherwise m2 2p2h:0), and its digest is the one pilot-c's committed fetch lists.
* Anchors: the 7 are U-A lanes 6 and 7's universes (CV excluded); each argv is U-A's committed rerun argv with only
  --out and the dump pin changed, the pin being the U-A fetch manifest's for that lane's dump.
* Driver: the job names of universes139 are u39 and collide with no other class's; check_table_139 passes the
  committed table; a reference-free member whose run.json pinned a read the table does not list FAILS member_checks
  (the smoke's refusal); census_139 refuses a re-hash that differs from the pin.
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
import make_arrays_a_tables as mt  # noqa: E402
import make_setA139_rosters as setA139_rosters  # noqa: E402
import run_arrays_a as ra  # noqa: E402

CLS = "universes139"
PRODUCER = "4231b14de5ea693e92cb31b1358a816b5c2f6625"
_ENV = os.environ.get("ARRAYSA_TABLES_REPO")
REPO = Path(_ENV) if _ENV else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PKG_DIR,
                                                   capture_output=True, text=True).stdout.strip() or ".")
TOP = PKG_DIR.parents[6]
TABLE = json.loads((PKG_DIR / "tables" / f"arrays-a-{CLS}.json").read_bytes())
REL = PKG_DIR.relative_to(TOP).as_posix()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def has_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"],
                          capture_output=True).returncode == 0


MISSING = [c for c in (TABLE["commit"], PRODUCER) if not has_commit(c)]


def need_history(case):
    if MISSING and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {MISSING}")
    if MISSING:
        case.skipTest(f"{REPO} lacks {MISSING}")


def show(path, commit=None):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit or TABLE['commit']}:{path}"],
                          capture_output=True, check=True).stdout


def option(argv, name):
    hits = [argv[i + 1] for i, t in enumerate(argv) if t == name]
    assert len(hits) == 1, (name, hits)
    return hits[0]


class Plan(unittest.TestCase):
    def test_plan_139_scratch_is_the_exact_ceil(self):
        plan = json.loads((PKG_DIR / "plan.json").read_bytes())
        s = plan["classes"][CLS]
        n_tasks = math.ceil(len(TABLE["members"]) / s["members_per_task"])
        outputs = len(TABLE["members"]) + n_tasks + len(TABLE["anchors"]["members"])
        self.assertEqual(outputs, 193)
        need = Fraction(5, 4) * (outputs * 132_154_086 + 1_215_420_643 + 4_135_148_544) / 1024
        self.assertEqual(s["scratch_need_kib"], math.ceil(need))

    def test_the_held_node_h_is_exact_and_under_the_cap(self):
        plan = json.loads((PKG_DIR / "plan.json").read_bytes())
        s = plan["classes"][CLS]
        n_tasks = math.ceil(175 / s["members_per_task"])
        held = ra.plan_fields(plan, CLS, 175, TOP)[2]
        secs = ra.tl_seconds(s["first_time_limit"]) + n_tasks * (ra.tl_seconds(s["time_limit"])
                                                                   + ra.tl_seconds(s["repeat_time_limit"]))
        self.assertEqual(Fraction(secs, 3600), Fraction(str(held)))
        self.assertLessEqual(held, s["cap_node_h"])


class Identity(unittest.TestCase):
    def test_the_table_regenerates_byte_for_byte(self):
        need_history(self)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "tables"
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG_DIR / "make_arrays_a_tables.py"), "--class", CLS,
                                "--repo", str(REPO), "--commit", TABLE["commit"], "--producer", PRODUCER,
                                "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            made = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
            # set A's batch rosters are another generator's: named by its BATCHES, each checked by its own rule (--check)
            batches = [name for _, _, name in setA139_rosters.BATCHES.values()]
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG_DIR / "make_setA139_rosters.py"), "--repo", str(REPO),
                                "--commit", TABLE["commit"], "--check"], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.split("\n")), (0, [*(f"OK {n}" for n in batches), ""]), r.stderr)
            committed = sorted([f"arrays-a-{CLS}.json",
                                *(p.relative_to(PKG_DIR / "tables").as_posix()
                                  for t in ("attempts-139", "rosters") for p in (PKG_DIR / "tables" / t).rglob("*")
                                  if p.is_file() and p.name not in ("cresp-139.tsv", "laterals-139.tsv", "periods-139.tsv", "periods-anchor-139.tsv",
                                                                "seeds-139.tsv", "setA-139.tsv", *batches))])     # other classes' rosters
            self.assertEqual(made, committed)
            for rel in made:
                self.assertEqual((out / rel).read_bytes(), (PKG_DIR / "tables" / rel).read_bytes(), rel)

    def test_the_sums_name_the_committed_table(self):
        sums = (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines()
        self.assertIn(f"{sha((PKG_DIR / 'tables' / f'arrays-a-{CLS}.json').read_bytes())}  arrays-a-{CLS}.json", sums)


class Roster(unittest.TestCase):
    def test_one_row_per_member_at_its_argv_sha(self):
        raw = (TOP / TABLE["roster"]["path"]).read_bytes()
        self.assertEqual(sha(raw), TABLE["roster"]["sha256"])
        lines = raw.decode().split("\n")
        self.assertEqual(lines[:2], ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"])
        self.assertEqual(lines[-1], "")
        rows = [l.split("\t") for l in lines[2:-1]]
        self.assertEqual([r[3] for r in rows], [m["name"] for m in TABLE["members"]])
        for r, m in zip(rows, TABLE["members"]):
            argv = (PKG_DIR / "tables" / "attempts-139" / m["name"] / "argv.json").read_bytes()
            self.assertEqual(r, ["139", "universes", "s5p_universe", m["name"], sha(argv)])
            self.assertEqual(json.loads(argv), m["producer_argv"])

    def test_the_wrapper_finds_exactly_one_row_per_member(self):
        sys.path.insert(0, str(TOP / "nd-unfolding" / "ensemble"))
        import ensemble_common as ec
        raw = (TOP / TABLE["roster"]["path"]).read_bytes()
        for m in TABLE["members"]:
            row = ec.roster_row(raw, "139", "s5p_universe", m["name"], m["task_argv_sha256"])
            self.assertEqual(row["class"], "universes")


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(TOP / "nd-unfolding" / "ensemble"))
        import ensemble_common as ec
        cls.ec = ec
        raw = (TOP / TABLE["input_manifest"]["path"]).read_bytes()
        assert sha(raw) == TABLE["input_manifest"]["sha256"]
        cls.entries = ec.input_manifest(raw, "139")

    def test_every_read_is_one_manifest_entry_at_its_sha(self):
        for m in TABLE["members"]:
            for p, d in m["reads"].items():
                self.assertEqual(self.ec.match_input(p, self.entries)["sha256"], d, (m["name"], p))

    def test_the_argv_pins_are_the_reads_and_the_dump_is_d1ea28f5(self):
        dump = [e for e in self.entries if e["name"] == "eav139-u1a/lane4/out/bkg/bkg_dump.npz"][0]
        self.assertTrue(dump["sha256"].startswith("d1ea28f5"))
        for m in TABLE["members"]:
            a = m["producer_argv"]
            self.assertEqual(option(a, "--bkg"), "/pscratch/sd/j/josephrb/" + dump["name"])
            self.assertEqual(option(a, "--expect-bkg-sha256"), dump["sha256"])
            self.assertEqual(option(a, "--expect-npz-sha256"), m["reads"][option(a, "--npz")])

    def test_the_distinct_reads_are_the_manifests_universes_rows(self):
        reads = {p for m in TABLE["members"] for p in m["reads"]}
        self.assertEqual(len(reads), 704)
        names = {self.ec.match_input(p, self.entries)["name"] for p in reads}
        # the two lane dumps are C-ANCHOR's only: every other entry is a production read
        anchors_only = {f"eav139-u1a/lane{n}/out/bkg/bkg_dump.npz" for n in (6, 7)}
        self.assertEqual(names, {e["name"] for e in self.entries} - anchors_only)

    def test_a_detector_universe_reads_its_denominator_and_no_tdw(self):
        for m in TABLE["members"]:
            tag = m["universe"].replace(":", "_")
            keys = {Path(p).name[len(tag) + 1:-len(".npy")] for p in m["reads"] if Path(p).name.startswith(tag + "_")}
            want = {"wt", "wr", "denom_nd", "bkgw"} if "--weights-dir" in m["producer_argv"] else {"wt", "wr", "tdw", "bkgw"}
            self.assertEqual(keys, want, m["name"])


class Validations(unittest.TestCase):
    def test_each_member_has_its_shapes_validation(self):
        fetch = show(mt.PILOT_C_FETCH).decode()
        listed = {path: digest for digest, path in
                  re.findall(r"^([0-9a-f]{64})  (/pscratch/\S+/ensemble_data\.done)$", fetch, flags=re.M)}
        want = {"flux": "m3-float32", "detector": "m4-float32", "plain": "m2-float32"}
        for shape, att in want.items():
            v = TABLE["validations"][shape]
            self.assertTrue(v["done"].endswith(f"/main/{att}/ensemble_data.done"))
            self.assertEqual(listed[v["done"]], v["sha256"])
        counts = {}
        for m in TABLE["members"]:
            a = m["producer_argv"]
            shape = ("flux" if option(a, "--universes").startswith("Flux:")
                     else "detector" if "--weights-dir" in a else "plain")
            self.assertEqual(m["validation"], shape)
            self.assertEqual(option(m["cmd"], "--validation"), TABLE["validations"][shape]["done"])
            self.assertEqual(m["code_sha256"], TABLE["validations"][shape]["executed"])
            counts[shape] = counts.get(shape, 0) + 1
        self.assertEqual(counts, {"flux": 100, "plain": 67, "detector": 8})


class Anchors(unittest.TestCase):
    def test_the_anchors_are_UA_s_own_argv(self):
        need_history(self)
        manifest = show(mt.UA_MANIFEST).decode().splitlines()
        anchors = TABLE["anchors"]["members"]
        self.assertEqual(len(anchors), 7)
        seen = set()
        for lane in (6, 7):
            dump = [l.split()[0] for l in manifest if l.endswith(f"./out/lane{lane}/out/bkg/bkg_dump.npz")]
            self.assertEqual(len(dump), 1)
            config = json.loads(show(f"{mt.UA}config-ua-lane{lane}.json"))
            for step in config["steps"]:
                argv = step.get("argv") or []
                if step.get("kind") != "rerun" or "--universes" not in argv or option(argv, "--universes") == "CV":
                    continue
                name = "S1_" + option(argv, "--universes").replace(":", "_")
                [a] = [x for x in anchors if x["name"] == name]
                seen.add(name)
                got = a["producer_argv"]
                diff = {argv[i] for i in range(len(argv)) if argv[i] != got[i]}
                self.assertEqual(len(got), len(argv))
                self.assertEqual(diff, {"__SHA__", option(argv, "--out")})
                self.assertEqual(option(got, "--expect-bkg-sha256"), dump[0])
                self.assertEqual(option(got, "--out"), "$OUT/product")
                self.assertEqual(a["reference"], f"{option(argv, '--out')}/{name}.npz")
                ref_rel = a["reference"][len("/pscratch/sd/j/josephrb/eav139-u1a/"):]
                [ref_sha] = [l.split()[0] for l in manifest if l.endswith(f"./out/{ref_rel}")]
                self.assertEqual(a["reference_sha256"], ref_sha)
        self.assertEqual(seen, {a["name"] for a in anchors})


class Driver(unittest.TestCase):
    def test_the_job_names_collide_with_no_other_class(self):
        names = {c: set(ra.job_names(c).values()) for c in ra.CLASSES}
        self.assertEqual(names[CLS], {"ensarradbg_u39", "ensarra_first_u39", "ensarra_main_u39", "ensarra_rep_u39"})
        for c in ra.CLASSES:
            if c != CLS:
                self.assertFalse(names[c] & names[CLS], c)
        self.assertTrue(ra.DEBUG_PW.fullmatch(f"ensemble-debug-arraysa-{CLS}-20261212T000000Z"))

    def test_check_table_139_passes_the_committed_table(self):
        members = ra.check_table(TABLE, CLS, TOP)
        self.assertEqual(len(members), 175)
        self.assertEqual(len(ra.table_anchors(TABLE, CLS)), 7)

    def test_check_table_139_refuses_a_member_off_its_validation(self):
        bad = json.loads(json.dumps(TABLE))
        m = bad["members"][0]
        i = m["cmd"].index("--validation")
        m["cmd"][i + 1] = bad["validations"]["plain" if m["validation"] != "plain" else "flux"]["done"]
        with self.assertRaises(ra.Refused):
            ra.check_table(bad, CLS, TOP)

    def test_check_table_139_refuses_a_roster_sha_off_the_argv(self):
        bad = json.loads(json.dumps(TABLE))
        bad["members"][3]["task_argv_sha256"] = "0" * 64
        with self.assertRaises(ra.Refused):
            ra.check_table(bad, CLS, TOP)

    def test_every_input_root_is_a_directory_above_the_reads(self):
        """Read 1's BLOCKER: ensemble_data.allowed_roots refuses a root that is not a directory, so no root may be a
        read (a file) and every read lies under one of the table's roots, which are every member cmd's."""
        roots = TABLE["input_roots"]
        reads = {p for m in TABLE["members"] for p in m["reads"]}
        self.assertFalse(set(roots) & reads)
        self.assertFalse([r for r in roots if Path(r).suffix])
        for p in reads:
            self.assertTrue(any(p.startswith(r + "/") for r in roots), p)
        for m in TABLE["members"]:
            self.assertEqual([m["cmd"][i + 1] for i, t in enumerate(m["cmd"]) if t == "--input-root"], roots)
        for a in TABLE["anchors"]["members"]:
            for i, t in enumerate(a["cmd"]):
                if t == "--input-root":
                    self.assertFalse(Path(a["cmd"][i + 1]).suffix, a["cmd"][i + 1])

    def refuses(self, edit):
        bad = json.loads(json.dumps(TABLE))
        edit(bad)
        with self.assertRaises(ra.Refused):
            ra.check_table(bad, CLS, TOP)

    def test_check_table_139_refuses_a_file_as_an_input_root(self):
        f = TABLE["members"][0]["producer_argv"][TABLE["members"][0]["producer_argv"].index("--npz") + 1]

        def edit(t):
            t["input_roots"] = [f, *t["input_roots"][1:]]
            for m in t["members"]:
                i = m["cmd"].index("--input-root")
                m["cmd"][i + 1] = f
        self.refuses(edit)

    def test_check_table_139_refuses_a_member_carrying_a_reference(self):
        self.refuses(lambda t: t["members"][5].update(reference=f"/pscratch/x/{t['members'][5]['name']}.npz"))

    def test_check_table_139_refuses_a_label_off_the_argv_shape(self):
        """The label AND the cmd's validation both say flux on a plain member: only its committed argv tells."""
        def edit(t):
            [m] = [m for m in t["members"] if m["validation"] == "plain"][:1]
            m["validation"] = "flux"
            m["code_sha256"] = t["validations"]["flux"]["executed"]
            i = m["cmd"].index("--validation")
            m["cmd"][i + 1:i + 4:2] = [t["validations"]["flux"]["done"], t["validations"]["flux"]["sha256"]]
        self.refuses(edit)

    def test_check_table_139_refuses_reads_without_the_argv_dump(self):
        def edit(t):
            m = t["members"][2]
            dump = option(m["producer_argv"], "--bkg")
            m["reads"] = {p: d for p, d in m["reads"].items() if p != dump}
        self.refuses(edit)

    def test_check_table_139_refuses_an_unknown_validation(self):
        self.refuses(lambda t: t["validations"].pop("detector"))

    def test_the_census_refuses_a_symlinked_parent_and_a_file_root(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            (d / "real").mkdir()
            (d / "real" / "x.npy").write_bytes(b"abc")
            (d / "alias").symlink_to(d / "real")
            a = SimpleNamespace(which="preflight", cls=CLS, pw=d)
            for path, root in ((d / "alias" / "x.npy", d / "real"), (d / "real" / "x.npy", d / "real" / "x.npy"),
                               (d / "real" / "x.npy", d / "alias"), (d / "real" / "x.npy", d / "missing")):
                with self.subTest(path=path.relative_to(d), root=root.relative_to(d)):
                    members = [{"name": "S1_X_0", "reads": {str(path): sha(b"abc")},
                                "cmd": ["w", "--input-root", str(root)]}]
                    with self.assertRaises(ra.Refused):
                        ra.census_139(a, members, [])
            ok = [{"name": "S1_X_0", "reads": {str(d / "real" / "x.npy"): sha(b"abc")},
                   "cmd": ["w", "--input-root", str(d / "real")]}]
            self.assertEqual(set(ra.census_139(a, ok, [])), {str(d / "real" / "x.npy")})

    def test_producer_options_parse_in_both_forms(self):
        """Read 2: the producer's parser takes --x v and --x=v, so the shape and the pins must too."""
        for argv, shape in ((["--universes", "Flux:3"], "flux"), (["--universes=Flux:3"], "flux"),
                            (["--universes", "GEANT_Neutron:1", "--weights-dir", "/w"], "detector"),
                            (["--universes", "GEANT_Neutron:1", "--weights-dir=/w"], "detector"),
                            (["--universes=2p2h:0"], "plain")):
            with self.subTest(argv=argv):
                self.assertEqual(ra.shape_139(argv), shape)
        self.assertEqual(ra.producer_option(["--npz=/a.npz"], "--npz"), "/a.npz")
        for bad in (["--npz", "/a", "--npz=/b"], ["--npz"], ["--npz", "--bkg", "/b"], ["--npz="]):
            with self.subTest(bad=bad), self.assertRaises(ra.Refused):
                ra.producer_option(bad, "--npz")

    def test_the_committed_argv_is_never_read_through_a_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(os.path.realpath(d))
            (w / "real").mkdir()
            (w / "real" / "argv.json").write_bytes(b"[]")
            (w / "alias").symlink_to(w / "real")
            (w / "real" / "link.json").symlink_to(w / "real" / "argv.json")
            self.assertEqual(ra.plain_committed(w, "real/argv.json", sha(b"[]"), "t"), b"[]")
            os.link(w / "real" / "argv.json", w / "real" / "hard.json")
            with self.assertRaisesRegex(ra.Refused, "one link"):        # read 3: a hard link is refused before reading
                ra.plain_committed(w, "real/hard.json", sha(b"[]"), "t")
            os.unlink(w / "real" / "hard.json")
            for rel in ("alias/argv.json", "real/link.json"):
                with self.subTest(rel=rel), self.assertRaises((ra.Refused, OSError)):
                    ra.plain_committed(w, rel, sha(b"[]"), "t")
            with self.assertRaises(ra.Refused):
                ra.plain_committed(w, "real/argv.json", "0" * 64, "t")

    def test_the_preflight_checks_each_validation_chain(self):
        with tempfile.TemporaryDirectory() as d:
            v = Path(os.path.realpath(d))
            (v / "run.json").write_bytes(b'{"verdict": "PASS"}')
            (v / "SHA256SUMS").write_bytes(b"sums\n")
            marker = {"sha256sums_sha256": sha(b"sums\n"), "products": {"run.json": sha(b'{"verdict": "PASS"}')}}
            (v / "ensemble_data.done").write_text(json.dumps(marker))
            vals = {"plain": {"done": str(v / "ensemble_data.done"),
                              "sha256": sha((v / "ensemble_data.done").read_bytes())}}
            ra.validation_chains(vals)
            # read 3: the marker is canonical and at its pin BEFORE a sibling is opened
            with self.assertRaisesRegex(ra.Refused, "not its pin"):
                ra.validation_chains({"plain": {**vals["plain"], "sha256": "0" * 64}})
            (v / "alias").symlink_to(v)
            with self.assertRaisesRegex(ra.Refused, "canonical"):
                ra.validation_chains({"plain": {**vals["plain"], "done": str(v / "alias" / "ensemble_data.done")}})
            (v / "run.json").write_bytes(b'{"verdict": "FAIL"}')
            with self.assertRaises(ra.Refused):
                ra.validation_chains(vals)
            (v / "run.json").unlink()
            with self.assertRaises(ra.Refused):
                ra.validation_chains(vals)

    def test_check_table_139_refuses_a_table_step_on_other_roots(self):
        def edit(t):
            c = t["table"]["cmd"]
            c[c.index("--input-root") + 1] = "/pscratch/sd/j/josephrb/elsewhere"
        self.refuses(edit)

    def test_input_roots_parse_in_both_forms(self):
        """Read 4: the wrapper takes --input-root=v too, so an extra root in that form is a different root set."""
        self.assertEqual(ra.cmd_roots(["w", "--input-root", "/a", "--input-root=/b"]), ["/a", "/b"])
        for bad in (["w", "--input-root"], ["w", "--input-root="], ["w", "--input-root", "--out"]):
            with self.subTest(bad=bad), self.assertRaises(ra.Refused):
                ra.cmd_roots(bad)
        self.refuses(lambda t: t["table"]["cmd"].append("--input-root=/pscratch/extra"))
        self.refuses(lambda t: t["members"][4]["cmd"].append("--input-root=/pscratch/extra"))

    def test_check_table_139_refuses_reads_without_the_argv_npz(self):
        """The argv's --npz must be a read at its pin (read 4's pinless case cannot be built from committed argv
        bytes: check_table_139 requires the pin to be 64-hex before comparing)."""
        def edit(t):
            m = t["members"][1]
            npz = option(m["producer_argv"], "--npz")
            m["reads"].pop(npz)
        bad = json.loads(json.dumps(TABLE))
        edit(bad)
        with self.assertRaises(ra.Refused):
            ra.check_table(bad, CLS, TOP)

    def test_check_table_139_refuses_an_anchor_input_not_named_by_its_cmd(self):
        def edit(t):
            a = t["anchors"]["members"][0]
            k = [k for k in a["inputs_sha256"] if k.endswith("read-pins.json")][0]
            a["inputs_sha256"]["docs/other/read-pins.json"] = a["inputs_sha256"].pop(k)
        self.refuses(edit)

    def test_a_member_that_pinned_an_unlisted_read_fails(self):
        """The smoke's refusal: run.json's reads must EQUAL the table's (an extra denom_nd pin fails)."""
        m = TABLE["members"][0]
        for extra, ok in ((None, True), ("/pscratch/x/bank_v2/extra_denom_nd.npy", False)):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as d:
                out = Path(d)
                reads = dict(m["reads"])
                if extra:
                    reads[extra] = "e" * 64
                files = {f"product/{m['name']}.npz": b"p", "product/ensemble-columns/c.npz": b"c",
                         "product/ensemble-union/u.npz": b"u",
                         "run.json": json.dumps({"verdict": "PASS", "reads": reads}).encode()}
                for rel, data in files.items():
                    (out / rel).parent.mkdir(parents=True, exist_ok=True)
                    (out / rel).write_bytes(data)
                prods = {k: sha(v) for k, v in files.items()}
                sums = "".join(f"{prods[k]}  {k}\n" for k in sorted(prods)).encode()
                (out / "SHA256SUMS").write_bytes(sums)
                (out / ra.DONE_MARKER).write_text(json.dumps({"schema": ra.DONE_SCHEMA, "verdict": "PASS",
                                                             "products": prods, "sha256sums_sha256": sha(sums)}))
                res = ra.member_checks(m, out)
                self.assertEqual(res["pass"], ok, res)
                self.assertEqual(res["reads"], ok)

    def test_the_census_refuses_a_file_off_its_pin(self):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d)                         # macOS /var is a symlink: the census refuses aliases
            f = Path(d) / "x.npy"
            f.write_bytes(b"abc")
            members = [{"name": "S1_X_0", "reads": {str(f): sha(b"abc")}, "cmd": ["w", "--input-root", str(f.parent)]}]
            a = SimpleNamespace(which="preflight", cls=CLS, pw=Path(d))
            cen = ra.census_139(a, members, [])
            self.assertEqual(cen[str(f)]["sha256"], sha(b"abc"))
            members[0]["reads"][str(f)] = sha(b"abd")
            with self.assertRaises(ra.Refused):
                ra.census_139(a, members, [])


if __name__ == "__main__":
    unittest.main()
