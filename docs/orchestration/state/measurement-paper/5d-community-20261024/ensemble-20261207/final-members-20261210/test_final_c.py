"""Tests of the FINAL-MEMBERS job package (make_final_c.py and what it writes). Run from the repository checkout:

    python3 -I -B test_final_c.py

The P modes are tested on a SYNTHETIC stage receipt (paths and digests from the spec; mtimes invented; META's code
digests hashed from the 5B deploy commit's blobs), never committed. Every roster is loaded by pilot-c's own
run_pilot_c.load_tables, the function the job runs.
"""
import difflib
import hashlib
import importlib.util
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

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
PC = HERE.parent / "pilot-c-20261209"
BROSTER = HERE.parent / "drafts/B-roster.txt"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mf = load("make_final_c", HERE / "make_final_c.py")
rp = load("run_pilot_c", PC / "run_pilot_c.py")
M1_CODE_KEYS = ("omnifold_nn_core.py", "s5c_pseudo.py", "s5c_unfold.py", "s5e_candidate.py", "s5e_deform.py",
                "s5e_trace.py", "s5n_pseudo.py", "s5p_numerics.py", "unfold_2d_omnifold_unbinned.py", "xsec_nd.py")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def synthetic_receipt(path, meta_over=None, rows_over=None):
    """A receipt in the spec's format: the three staged files, and a META whose code digests are the 5B deploy's."""
    code = {}
    for k in M1_CODE_KEYS:
        top = "2d-unfolding" if k == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding"
        code[k] = sha(mf.git_show(mf.P_PRODUCER, f"{top}/{k}"))
    meta = {"code_sha256": code, "input_npz_sha256": mf.STAGED_SHA["lat_npz"],
            "bkg_dump_sha256": mf.STAGED_SHA["lat_bkg"], "config": "R", "iters": 5, "construction": "data",
            "estimator_seed": 42, "threads": 32, **(meta_over or {})}
    sizes = {"lat_npz": 1548311762, "lat_bkg": 28494515, "reference": 95555}
    lines = [f"RECEIPT\t{mf.STAGED_P[k]}\t{sizes[k]}\t{1797000000000000000 + i}\t{(rows_over or {}).get(k, mf.STAGED_SHA[k])}"
             for i, k in enumerate(sorted(mf.STAGED_P))]
    lines.append("META\t" + json.dumps(meta, sort_keys=True))
    Path(path).write_text("\n".join(lines) + "\n")


class WithReceipt:
    """mf.build() with a synthetic receipt; the outputs are written under a temporary repo-shaped root."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rec = Path(self.tmp.name) / "receipt.txt"
        synthetic_receipt(self.rec)
        self._old = (mf.read_receipt, mf.P_RECEIPT_SHA)

        def read():
            b = self.rec.read_bytes()
            mf.P_RECEIPT_SHA = hashlib.sha256(b).hexdigest()   # the pin follows the synthetic receipt
            return b
        mf.read_receipt = read

    def tearDown(self):
        mf.read_receipt, mf.P_RECEIPT_SHA = self._old
        self.tmp.cleanup()

    def written(self, out):
        """Each built file at <tmp>/<its repo path>; final-members.json copied beside them."""
        root = Path(self.tmp.name) / "w"
        for p, b in out.items():
            q = root / p.relative_to(REPO)
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(b)
        q = root / mf.FINAL.relative_to(REPO)
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mf.FINAL, q)
        return root


def tables_of(login, key):
    m = re.search(rf'^TABLES_{key}="([^"]*)"$', login, re.M)
    assert m, key
    return m[1].split()


class Generator(unittest.TestCase):
    def test_only_the_named_bound_blob_moved(self):
        """main moved pilot-c's bound blobs named in BOUND_MOVED (#2004 ens_ll5d_lat.py; the LL5D re-smoke 3 noatime fix,
        ens_capture.py); only those moves, to those blobs, pass."""
        self.assertEqual(sorted(p for p, _ in mf.BOUND_MOVED),
                         ["nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ens_ll5d_lat.py"])
        saved = dict(mf.BOUND_MOVED)
        try:
            mf.BOUND_MOVED.clear()
            with self.assertRaises(SystemExit):
                mf.bound_rows({})
            mf.BOUND_MOVED.update({k: "0" * 64 for k in saved})
            with self.assertRaises(SystemExit):
                mf.bound_rows({})
        finally:
            mf.BOUND_MOVED.clear()
            mf.BOUND_MOVED.update(saved)

    def test_check_is_ok_and_p_files_follow_the_receipt(self):
        """Both stage states (read 1, finding 9): P's files exist exactly when HEAD tracks the receipt."""
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_final_c.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "final-members: OK"), r.stdout + r.stderr)
        staged = mf.read_receipt() is not None
        self.assertEqual((mf.PERIOD.exists(), mf.P_ARGV.exists()), (staged, staged))

    def test_work_dirs_and_prefixes_are_fresh_and_distinct(self):
        pws = [m[1] for m in mf.MODES.values()]
        self.assertEqual(len(set(pws)), len(pws))
        self.assertFalse(set(pws) & (mf.pc_make.USED_PW | {mf.pc_make.PW_SUBMIT, mf.pc_make.PW_SMOKE}))
        for j, *_ in mf.MODES.values():
            self.assertTrue(j.startswith("enspilot"), j)     # pilot-c's squeue gate refuses any queued enspilot* job

    def test_rosters_are_the_directors(self):
        r = {m: v[2] for m, v in mf.MODES.items()}
        self.assertEqual(r["submit"], ("m5", "m6", "m7", "m7b", "m7g"))
        self.assertEqual(r["submit-p"], ("m5", "m6", "m7", "m7b", "m7g", "mP"))
        self.assertEqual(r["p-only"], ("mP",))
        self.assertEqual(r["smoke"], ("m5", "m6", "m7g"))
        self.assertEqual(r["smoke-p"], ("mP",))
        self.assertEqual(r["submit-r"], ("m5", "m6", "m7", "m4e"))   # one per F0 (writer, role): -REF-1220, -ROLE-1220
        self.assertEqual(r["smoke-r"], ("m5", "m6", "m7", "m4e"))
        self.assertEqual({m: (v[4], v[5], v[6]) for m, v in mf.MODES.items()},
                         {**{m: ("regular", "2.0", "01:00:00") for m in ("submit", "submit-p", "p-only", "submit-r")},
                          **{m: ("debug", "1.0", "00:30:00") for m in ("smoke", "smoke-p", "smoke-r")}})
        self.assertEqual({m: v[7] for m, v in mf.MODES.items() if v[7]},
                         {"submit": ("smoke",), "submit-p": ("smoke", "smoke-p"), "p-only": ("smoke-p",),
                          "submit-r": ("smoke-r",)})

    def test_the_revalidation_modes_are_new_and_take_the_reval_table(self):
        """the re-validation PWs are fresh (the final pilot's own PWs are never reused) and their table is final-members'
        m5, m6 and m7 rows byte for byte, then m4e (DIR-RULING-F0-ROLE-1220), apart from the note and m4e's class"""
        self.assertEqual({mf.MODES[m][1] for m in ("submit-r", "smoke-r")},
                         {"ensemble-final-reval-20261220", "ensemble-final-smoke-reval-20261220"})
        fm, rv = json.loads(mf.FINAL.read_text()), json.loads(mf.REVAL.read_text())
        self.assertEqual(rv["attempts"][:3], [a for a in fm["attempts"] if a["attempt"] in ("m5", "m6", "m7")])
        self.assertEqual([a["attempt"] for a in rv["attempts"]], ["m5", "m6", "m7", "m4e"])
        self.assertEqual({k: x for k, x in rv.items() if k not in ("attempts", "note", "classes")},
                         {k: x for k, x in fm.items() if k not in ("attempts", "note", "classes")})
        self.assertEqual(rv["classes"], dict(fm["classes"], m4e="closure and coverage (F0, 8,545)"))
        login = mf.LOGIN.read_text()
        for mode in ("submit-r", "smoke-r"):
            specs = [f"{REPO / x.split(':')[0]}:{x.split(':')[1]}" for x in tables_of(login, mf.MODES[mode][3])]
            attempts, tables, table, fence = rp.load_tables(specs, list(mf.MODES[mode][2]))
            self.assertEqual(sorted(a["attempt"] for a in attempts), ["m4e", "m5", "m6", "m7"])
            self.assertEqual({a["wave"] for a in attempts}, {2})
            self.assertEqual(table["path"], "table/of_inputs_5d.table.npz")

    def test_m4e_is_f0_row_4s_expectation_member_in_m5s_shape(self):
        """DIR-RULING-F0-ROLE-1220: m4e is f0r4-1's first member, read from F0's pinned table and SHA256SUMS.f0b:8466;
        it differs from m5 only in what names that member, and runs in role expectation"""
        rv, fm = json.loads(mf.REVAL.read_text()), json.loads(mf.FINAL.read_text())
        m5, m4e = (next(a for a in rv["attempts"] if a["attempt"] == n) for n in ("m5", "m4e"))
        self.assertEqual(mf.row4(next(a for a in fm["attempts"] if a["attempt"] == "m5")), m4e)   # the generator, live
        self.assertEqual(sorted(k for k in m4e if m4e[k] != m5[k]),
                         ["attempt", "cmd", "member", "note", "producer_commit", "product", "reads", "reference_tape",
                          "repeat", "stop_file"])
        hyp = "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"    # F0's base, not m5's producer
        self.assertEqual(m4e["cmd"][m4e["cmd"].index("--hypothesis") + 1], "{W}/" + hyp)
        self.assertEqual(set(m4e["reads"]) ^ set(m5["reads"]), {"{W}/" + hyp, "{PROD}/" + hyp})
        self.assertEqual(m4e["reads"]["{W}/" + hyp], m5["reads"]["{PROD}/" + hyp])
        f0raw = mf.F0_MEMBERS.read_bytes()
        self.assertEqual(hashlib.sha256(f0raw).hexdigest(), mf.F0_MEMBERS_SHA)
        f0 = json.loads(f0raw)
        row = next(m for m in f0["members"] if m["name"] == "f4_genie_cv_half_s970000")
        sums = (REPO / f0["sources"]["f0b_sums"]["path"]).read_text().split("\n")
        self.assertEqual(sums[8465], f"{m4e['reference_tape']['sha256']}  /{m4e['reference_tape']['member']}")
        self.assertEqual(m4e["reference_tape"]["sha256"],
                         "a1fa35bc6bf4d3bb0126918d75ea712e6823b222e16b7174133b051ecd7db689")
        self.assertEqual((m4e["reference_tape"]["bytes"], m4e["reference_tape"]["hpss_tar"]),
                         (row["reference"]["bytes"], m5["reference_tape"]["hpss_tar"]))
        self.assertEqual(m4e["producer_commit"], f0["producer_commit"]["f0r4-1"])
        self.assertEqual((m4e["product"], m4e["writer"], m4e["repeat"]["products"]),
                         (row["product"], "s5p_nullexp", [row["product"]]))
        cmd, out = m4e["cmd"], m4e["cmd"].index("--out")
        self.assertEqual(cmd[out - 4:out], ["--no-nuisance", "--expectation", "--mc-fraction", "half"])
        self.assertEqual(cmd[cmd.index("--pseudo-seeds") + 1], "970000:970000")
        self.assertEqual(cmd[cmd.index("--code-reference") + 1], "{REF}/" + m4e["reference_tape"]["member"])
        self.assertEqual(cmd[:cmd.index("--code-reference")], m5["cmd"][:m5["cmd"].index("--code-reference")])

    def test_m4e_refuses_off_its_sources(self):
        fm = json.loads(mf.FINAL.read_text())
        m5 = next(a for a in fm["attempts"] if a["attempt"] == "m5")
        orig = mf.F0_MEMBERS_SHA
        try:
            mf.F0_MEMBERS_SHA = "0" * 64
            with self.assertRaisesRegex(SystemExit, "f0-members.json is not at"):
                mf.row4(m5)
        finally:
            mf.F0_MEMBERS_SHA = orig
        orig = mf.ROW4_F0B_LINE
        try:
            mf.ROW4_F0B_LINE = 8467
            with self.assertRaisesRegex(SystemExit, "is not row 4's f0r4-1 s5p_nullexp member"):
                mf.row4(m5)
        finally:
            mf.ROW4_F0B_LINE = orig
        f0 = json.loads(mf.F0_MEMBERS.read_bytes())       # a table re-pinned with another reference digest
        next(m for m in f0["members"] if m["name"] == mf.ROW4_NAME)["reference"]["sha256"] = "9" * 64
        with tempfile.TemporaryDirectory() as tmp:
            alt = Path(tmp) / "f0-members.json"
            alt.write_text(json.dumps(f0))
            saved = mf.F0_MEMBERS, mf.F0_MEMBERS_SHA
            try:
                mf.F0_MEMBERS, mf.F0_MEMBERS_SHA = alt, hashlib.sha256(alt.read_bytes()).hexdigest()
                with self.assertRaisesRegex(SystemExit, "SHA256SUMS.f0b:8466 is not f4_genie_cv_half_s970000's"):
                    mf.row4(m5)
            finally:
                mf.F0_MEMBERS, mf.F0_MEMBERS_SHA = saved
        odd = json.loads(json.dumps(m5))
        odd["cmd"][odd["cmd"].index("--iters") + 1] = "4"
        with self.assertRaisesRegex(SystemExit, "F0 row 4's --iters '5' is not m5's '4'"):
            mf.row4(odd)
        odd = json.loads(json.dumps(m5))                  # m5 reading the hypothesis from yet another root
        hi = odd["cmd"].index("--hypothesis") + 1
        odd["cmd"][hi] = odd["cmd"][hi].replace("{PROD}/", "{REF}/")
        with self.assertRaisesRegex(SystemExit, "F0 row 4's --hypothesis .* is not m5's '\\{REF\\}/"):
            mf.row4(odd)
        odd = json.loads(json.dumps(m5))                  # the read m5 names for it is missing
        odd["reads"] = {k: v for k, v in odd["reads"].items() if "null-genie_cv-F.json" not in k}
        with self.assertRaisesRegex(SystemExit, "is not one of its reads"):
            mf.row4(odd)
        odd = json.loads(json.dumps(m5))                  # the read's digest is not the file's bytes here
        odd["reads"] = {k: ("0" * 64 if "null-genie_cv-F.json" in k else v) for k, v in odd["reads"].items()}
        with self.assertRaisesRegex(SystemExit, "at this checkout is not m5's read digest"):
            mf.row4(odd)


class ResolutionBase(unittest.TestCase):
    """DIR-RULING-M4E-HYPOTHESIS-ROOT-1220: every member's path-valued option and read that names a base resolves to a
    tracked blob at ITS base ({W}: this commit; {PROD}: the member's producer_commit), with the read's digest; no option
    is a bare relative tracked path (its base would be the job's cwd). Over every committed table and the live
    generator's re-validation table, so a normalization that hides a base (#2452's m4e) fails here."""

    BASES = ("{W}/", "{PROD}/")

    def blob(self, rev, path):
        r = subprocess.run(["git", "-C", str(REPO), "cat-file", "-t", f"{rev}:{path}"], capture_output=True, text=True)
        return r.returncode == 0 and r.stdout.strip() == "blob"

    def check(self, label, doc):
        bad = []
        for a in doc.get("attempts", []):
            prod = a.get("producer_commit")
            toks = [t for t in a.get("cmd", []) if isinstance(t, str)]
            named = {t for t in toks if t.startswith(self.BASES)} | {k for k in a.get("reads", {}) if k.startswith(self.BASES)}
            for t in sorted(named):
                base, path = t.split("/", 1)
                rev = "HEAD" if base == "{W}" else prod
                if not rev or not self.blob(rev, path):
                    bad.append(f"{a['attempt']}: {t} is no tracked blob at {rev}")
                elif t in a.get("reads", {}) and sha(mf.git_show(rev, path)) != a["reads"][t]:
                    bad.append(f"{a['attempt']}: read {t} at {rev} is not its digest")
            for t in toks[1:]:
                if "/" in t and not t.startswith(("/", "{", "-")) and self.blob("HEAD", t):
                    bad.append(f"{a['attempt']}: {t} is a bare relative tracked path (no base)")
        self.assertEqual(bad, [], label)

    def test_every_table_resolves_at_its_bases(self):
        for path in (mf.REVAL, mf.FINAL, HERE / "tables/smoke-final.json", HERE / "tables/period-members.json"):
            with self.subTest(table=path.name):
                self.check(path.name, json.loads(path.read_text()))

    def test_the_live_revalidation_table_resolves_at_its_bases(self):
        self.check("make_final_c.reval()", json.loads(mf.reval()))

    def test_a_member_off_its_base_fails(self):
        doc = json.loads(mf.reval())
        m6 = next(a for a in doc["attempts"] if a["attempt"] == "m6")
        i = next(i for i, t in enumerate(m6["cmd"]) if t.startswith("{W}/"))
        m6["cmd"][i] = "{PROD}/" + m6["cmd"][i][len("{W}/"):].replace("ensemble/", "ensemble/no-such-")
        with self.assertRaises(AssertionError):
            self.check("m6 off its base", doc)


class Separable(unittest.TestCase):
    """Without the receipt: submit and smoke load; the P modes have no tables and STOP at login."""

    def test_submit_and_smoke_load_without_p(self):
        login = mf.LOGIN.read_text()
        for mode in ("submit", "smoke", "submit-r", "smoke-r"):
            specs = [f"{REPO / s.split(':')[0]}:{s.split(':')[1]}" for s in tables_of(login, mf.MODES[mode][3])]
            attempts, tables, table, fence = rp.load_tables(specs, list(mf.MODES[mode][2]))
            self.assertEqual(sorted(a["attempt"] for a in attempts), sorted(mf.MODES[mode][2]))
            self.assertEqual(table["path"], "table/of_inputs_5d.table.npz")

    def test_p_modes_stop_without_a_receipt(self):
        old = mf.read_receipt
        mf.read_receipt = lambda: None
        try:
            out = mf.build()
        finally:
            mf.read_receipt = old
        self.assertNotIn(mf.PERIOD, out)
        login = out[mf.LOGIN].decode()
        for key in ("SUBMITP", "PONLY", "SMOKEP"):
            self.assertEqual(tables_of(login, key), [], key)
        self.assertNotIn(mf.P_RECEIPT_REL, login)
        self.assertIn('[ -n "$TABLES" ] || { echo "STOP mode $MODE has no tables', login)

    def test_smoke_is_one_wave(self):
        doc = json.loads(mf.SMOKE_FINAL.read_text())
        self.assertEqual({a["attempt"]: a["wave"] for a in doc["attempts"]}, {"m5": 2, "m6": 2, "m7g": 2})

    def test_carrier_has_no_attempts(self):
        self.assertEqual(mf.carrier(), mf.CARRIER.read_bytes())
        doc = json.loads(mf.carrier())
        self.assertEqual(doc["attempts"], [])
        self.assertTrue(doc["table"] and doc["fence"])


class PeriodTables(WithReceipt, unittest.TestCase):
    def test_every_roster_loads(self):
        out = mf.build()
        root = self.written(out)
        login = out[mf.LOGIN].decode()
        for mode, (_, _, roster, key, *_r) in mf.MODES.items():
            specs = []
            for s in tables_of(login, key):
                path, digest = s.split(":")
                specs.append(f"{root / path}:{digest}")
            attempts, tables, table, fence = rp.load_tables(specs, list(roster))
            self.assertEqual(sorted(a["attempt"] for a in attempts), sorted(roster), mode)
            want = "table/lat_ALL.table.npz" if "mP" in roster else "table/of_inputs_5d.table.npz"
            self.assertEqual(table["path"], want, mode)

    def test_p_argv_is_the_launchers_child(self):
        """Independent anchor: the B-roster's literal child line (drafts/B-roster.txt:27), RP/... re-pointed."""
        out = mf.build()
        argv = json.loads(out[mf.P_ARGV])
        line = re.search(r"\*\*Child:\*\* `([^`]*)`", BROSTER.read_text().splitlines()[26])[1]
        want = shlex.split(line)[1:]
        d = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods"     # PERIOD-STAGE-SPEC.md, literally
        moved = {"RP/dumps/lat_ALL.npz": f"{d}/lat_ALL.npz", "RP/dumps/lat_ALL_bkg.npz": f"{d}/lat_ALL_bkg.npz",
                 "RP/unf/ALL": "$OUT/product"}
        self.assertEqual(argv, [moved.get(t, t) for t in want])

    def test_p_reads_and_reference_are_inside_the_fifth_root(self):
        out = mf.build()
        p = json.loads(out[mf.PERIOD])["attempts"][0]
        ref = p["cmd"][p["cmd"].index("--reference") + 1]            # what the wrapper opens (read 1, finding 10)
        self.assertEqual(p["cmd"].count("--reference"), 1)
        for path in [*p["reads_receipted"], p["reference"], ref]:
            self.assertTrue(path.startswith(mf.PERIODS_ROOT + "/"), path)
        self.assertEqual(sorted(p["reads_receipted"]), sorted(mf.STAGED_P.values()))
        self.assertEqual(p["producer_commit"], mf.P_PRODUCER)
        self.assertEqual(json.loads(out[mf.PERIOD])["table"]["producer_commit"], mf.P_PRODUCER)

    def test_code_digest_off_the_deploy_refuses(self):
        synthetic_receipt(self.rec, meta_over={"code_sha256": {"s5p_numerics.py": "0" * 64}})
        with self.assertRaises(SystemExit):
            mf.build()

    def test_input_pins_off_the_meta_refuse(self):
        synthetic_receipt(self.rec, meta_over={"bkg_dump_sha256": "f09727d04521f77ba101a51eb77f6182305baaad8a342dc59b7a3d86cf37ea66"})
        with self.assertRaises(SystemExit):
            mf.build()

    def test_a_producer_parameter_off_the_meta_refuses(self):
        synthetic_receipt(self.rec, meta_over={"estimator_seed": 43})
        with self.assertRaises(SystemExit):
            mf.build()

    def test_a_staged_digest_off_the_spec_refuses(self):
        synthetic_receipt(self.rec, rows_over={"reference": "0" * 64})
        with self.assertRaises(SystemExit):
            mf.build()

    def test_five_root_check_passes_this_jobs_tables(self):
        out = mf.build()
        root = self.written(out)
        files = [root / mf.PERIOD.relative_to(REPO), root / mf.CARRIER.relative_to(REPO)]
        # the check resolves committed --argv-json files against the wrapper checkout: give it the temp tree's
        rc = load("roots_f", mf.ROOTS_F)
        rc.WRAPPER = root
        shutil.copytree(REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts",
                        root / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts")
        self.assertEqual(rc.main([str(f) for f in files]), 0)


class Receipt(unittest.TestCase):
    """The committed stage receipt (read 1, findings 4, 5, 7, 11)."""

    def test_the_committed_receipt_is_the_approved_blob_and_bound(self):
        b = mf.read_receipt()
        self.assertIsNotNone(b, "HEAD tracks no stage receipt")
        self.assertEqual(hashlib.sha256(b).hexdigest(), mf.P_RECEIPT_SHA)
        self.assertIn(f"{mf.P_RECEIPT_SHA}  {mf.P_RECEIPT_REL}\n", mf.LOGIN.read_text())
        self.assertEqual(json.loads(mf.PERIOD.read_text())["receipt"], mf.P_RECEIPT_REL)

    def test_a_receipt_off_the_pin_refuses(self):
        old = mf.read_receipt
        mf.read_receipt = lambda: old() + b"\n"
        try:
            with self.assertRaises(SystemExit):
                mf.build()
        finally:
            mf.read_receipt = old

    def test_an_argv_off_the_b_roster_refuses(self):
        old = mf.capture_child

        def perturbed(*a):     # the tag: a token the reference's META does not attest, so only the anchor sees it
            child, rec, out = old(*a)
            i = child.index("--tag")
            return child[:i + 1] + [child[i + 1] + "x"] + child[i + 2:], rec, out
        mf.capture_child = perturbed
        try:
            with self.assertRaises(SystemExit) as cm:
                mf.build()
        finally:
            mf.capture_child = old
        self.assertIn("is not the B-roster's child line", str(cm.exception))

    def test_both_anchors_drifting_together_refuse(self):
        """Delta read 1, finding 1: the step row and the B-roster line both at seed 43 still refuse (their pins)."""
        old = mf.git_show

        def show(rev, path):
            b = old(rev, path)
            if path in (mf.STEP_TSV, mf.B_ROSTER_REL):
                b = b.replace(b"--estimator-seed 42", b"--estimator-seed 43").replace(b"--estimator-seed\t42", b"--estimator-seed\t43")
            return b
        self.assertNotEqual(show("HEAD", mf.B_ROSTER_REL), old("HEAD", mf.B_ROSTER_REL))
        mf.git_show = show
        try:
            with self.assertRaises(SystemExit) as cm:
                mf.build()
        finally:
            mf.git_show = old
        self.assertIn("pinned", str(cm.exception))

    def test_each_anchor_is_pinned_on_its_own(self):
        old = mf.git_show
        for path, word in ((mf.STEP_TSV, "step row"), (mf.B_ROSTER_REL, "B-roster line")):
            def show(rev, p, path=path):
                b = old(rev, p)
                return b.replace(b"--estimator-seed", b"--estimator-seed ") if p == path else b
            mf.git_show = show
            try:
                with self.assertRaises(SystemExit) as cm:
                    mf.build()
            finally:
                mf.git_show = old
            self.assertIn(f"is not the pinned {word}", str(cm.exception))

    def test_the_launcher_is_the_deploys_blob_not_the_working_tree(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "fd_ct_period_inputs.py").write_text("raise SystemExit('the working-tree launcher was read')\n")
            old = mf.ND
            mf.ND = Path(t)
            try:
                out = mf.build()
            finally:
                mf.ND = old
        self.assertEqual(out[mf.P_ARGV], mf.P_ARGV.read_bytes())

    def test_a_table_code_pin_off_the_wrapper_refuses(self):
        old = mf.git_show
        want = hashlib.sha256(old(mf.P_PRODUCER, "nd-unfolding/xsec_nd.py")).hexdigest()

        def show(rev, path):
            b = old(rev, path)
            return b.replace(want.encode(), b"0" * 64) if path == mf.ESS_CAPTURE else b
        mf.git_show = show
        try:
            with self.assertRaises(SystemExit):
                mf.build()
        finally:
            mf.git_show = old

    def test_a_flux_row_refuses(self):
        with tempfile.TemporaryDirectory(dir=HERE) as t:      # inside the repo: build() records FINAL's repo path
            doc = json.loads(mf.FINAL.read_text())
            doc["attempts"][0]["gate"] = "flux-addendum"
            q = Path(t) / "final-members.json"
            q.write_text(json.dumps(doc))
            old = mf.FINAL
            mf.FINAL = q
            try:
                with self.assertRaises(SystemExit):
                    mf.build()
            finally:
                mf.FINAL = old


class Presubmit(unittest.TestCase):
    """check_presubmit_f.py (delta reads 1-3), on real files under a resolved temporary root, with a fence of 36 paths
    of which one is a temporary protected directory, through the runner's own fence_roots and fenced."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(os.path.realpath(self.tmp.name))
        self.root, self.prot = self.t / "root", self.t / "protected"
        self.root.mkdir()
        self.prot.mkdir()
        (self.root / "a.json").write_text("{}")
        (self.prot / "secret.json").write_text("{}")
        paths = [str(self.prot)] + [f"/nonexistent/fence/{i}" for i in range(35)]
        raw = json.dumps({"cov2d_protected_paths": paths}).encode()
        (self.t / "fence.json").write_bytes(raw)
        self.fence = {"path": "fence.json", "sha256": hashlib.sha256(raw).hexdigest()}
        self.ps = load("presubmit_f", mf.PRESUB)

    def tearDown(self):
        self.tmp.cleanup()

    def table(self, reads, root=None, attempt="m7g", deferred=None, fence=True):
        r = str(root or self.root)
        doc = {"table": {"cmd": ["x", "--input-root", r]}, **({"fence": self.fence} if fence else {}),
               "attempts": [{"attempt": attempt, "deferred": deferred, "cmd": ["x", "--input-root", r],
                             "reads": {str(p): "0" * 64 for p in reads}, "reads_receipted": {}}]}
        q = self.t / f"t{len(list(self.t.glob('t*.json')))}.json"
        q.write_text(json.dumps(doc))
        return str(q)

    def problems(self, roster, tables):
        return self.ps.problems(str(self.t), rp, roster, tables)

    def test_real_files_and_roots_pass(self):
        self.assertEqual(self.problems("m7g", [self.table([self.root / "a.json", "{W}/x"])]), [])

    def test_links_missing_and_non_files_refuse(self):
        (self.root / "dangling.json").symlink_to(self.root / "gone.json")
        for reads, root in (([self.root / "dangling.json"], None), ([self.root / "gone.json"], None),
                            ([self.root], None), ([self.root / "a.json"], self.t / "none")):
            self.assertTrue(self.problems("m7g", [self.table(reads, root)]), (reads, root))

    def test_alias_spellings_pass(self):
        """Delta reads 2-3: the wrapper accepts alias spellings; a link to a regular file outside the fence passes."""
        (self.t / "rootlink").symlink_to(self.root)
        (self.root / "leaf.json").symlink_to(self.root / "a.json")
        self.assertEqual(self.problems("m7g", [self.table([self.t / "rootlink/a.json", self.root / "leaf.json"],
                                                          self.t / "rootlink")]), [])

    def test_a_path_resolving_into_the_fence_refuses(self):
        """Delta read 3, finding 4: the declared spelling is outside, the resolved one inside."""
        (self.root / "via.json").symlink_to(self.prot / "secret.json")
        (self.t / "protlink").symlink_to(self.prot)
        self.assertTrue(self.problems("m7g", [self.table([self.root / "via.json"])]))
        self.assertTrue(self.problems("m7g", [self.table([self.t / "protlink/secret.json"])]))
        self.assertTrue(self.problems("m7g", [self.table([self.root / "a.json"], self.t / "protlink")]))

    def test_a_fence_root_that_is_an_alias(self):
        """Delta read 5: the fence names an alias of the protected tree; a read through another alias refuses."""
        (self.t / "fencelink").symlink_to(self.prot)
        (self.t / "otherlink").symlink_to(self.prot)
        paths = [str(self.t / "fencelink")] + [f"/nonexistent/fence/{i}" for i in range(35)]
        raw = json.dumps({"cov2d_protected_paths": paths}).encode()
        (self.t / "fence.json").write_bytes(raw)
        self.fence = {"path": "fence.json", "sha256": hashlib.sha256(raw).hexdigest()}
        self.assertTrue(self.problems("m7g", [self.table([self.t / "otherlink/secret.json"])]))
        self.assertEqual(self.problems("m7g", [self.table([self.root / "a.json"])]), [])

    def test_the_equals_spelling_of_input_root(self):
        q = Path(self.table([self.root / "a.json"]))
        doc = json.loads(q.read_text())
        doc["attempts"][0]["cmd"] = ["x", f"--input-root={self.prot}"]
        q.write_text(json.dumps(doc))
        self.assertTrue(self.problems("m7g", [str(q)]))

    def test_the_jobs_one_fence_covers_every_table(self):
        tables = [self.table([self.prot / "secret.json"], fence=False), self.table([self.root / "a.json"])]
        self.assertTrue(self.problems("m7g", tables))
        self.assertTrue(self.problems("m7g", [self.table([self.root / "a.json"], fence=False)]))   # no fence: refused

    def test_only_the_scheduled_roster(self):
        gone = [self.root / "gone.json"]
        self.assertEqual(self.problems("m5", [self.table(gone)]), [])
        self.assertEqual(self.problems("m7g", [self.table(gone, deferred="flux")]), [])
        self.assertEqual(self.ps.main([str(self.t), str(PC / "run_pilot_c.py"), "m7g", self.table(gone)]), 1)

    def test_the_login_runs_it_before_the_preflight_and_binds_it(self):
        login = mf.LOGIN.read_text()
        call = '"$W/$HF/check_presubmit_f.py" "$W" "$W/$HC/run_pilot_c.py" "$ROSTER" "${TF[@]}"'
        self.assertIn(call, login)
        i, j = login.index('stop "the preflight"'), login.index(call)
        self.assertLess(j, login.index('"$W/$HC/run_pilot_c.py" --pass preflight'))     # fence before any touch
        self.assertLess(i, login.index("main=$(sbatch"))
        self.assertIn(f"{hashlib.sha256(mf.PRESUB.read_bytes()).hexdigest()}  {mf.PRESUB.relative_to(REPO).as_posix()}\n", login)

    def test_the_real_tables_name_no_placeholder_read_outside_w(self):
        """Every read the check skips is a {W}, {PROD} or {REF} path (in the verified clones, or fetched by sha); the
        rest it stats."""
        for t in (mf.FINAL, mf.PERIOD, mf.CARRIER, mf.SMOKE_FINAL):
            for a in json.loads(t.read_text())["attempts"]:
                for path in {**(a.get("reads") or {}), **(a.get("reads_receipted") or {})}:
                    self.assertTrue("{" not in path or path.startswith(("{W}/", "{PROD}/", "{REF}/")), path)


class SubmitPAfterSubmit(unittest.TestCase):
    def run_line(self, mode, made):
        line = next(x for x in mf.LOGIN.read_text().splitlines() if x.startswith('[ "$MODE" = submit-p ]'))
        with tempfile.TemporaryDirectory() as t:
            if made:
                Path(t, mf.MODES["submit"][1]).mkdir()
            r = subprocess.run(["bash", "-c", f'set -u; P=$1; MODE=$2\n{line}\necho ON', "x", t, mode],
                               capture_output=True, text=True)
        return r.returncode, r.stdout.strip()

    def test_submit_p_after_submit_refuses(self):
        self.assertEqual(self.run_line("submit-p", True)[0], 2)
        self.assertEqual(self.run_line("submit-p", False), (0, "ON"))
        self.assertEqual(self.run_line("p-only", True), (0, "ON"))


class InputRoots(unittest.TestCase):
    def test_five_roots_refuse_pilot_cs_four(self):
        rc = load("roots_f2", mf.ROOTS_F)
        self.assertEqual(rc.ROOTS[-1], mf.PERIODS_ROOT)
        self.assertEqual(len(rc.ROOTS), 5)
        self.assertNotEqual(rc.main([str(PC / "tables/pilot-members.json")]), 0)

    def test_carrier_carries_the_five(self):
        rc = load("roots_f3", mf.ROOTS_F)
        self.assertEqual(rc.main([str(mf.CARRIER)]), 0)


class Producers(WithReceipt, unittest.TestCase):
    def producers(self, login, specs):
        code = re.search(r"PRODUCERS=\$\(\"\$PYL\" -I -B -c '(.*?)' \"\$\{TF\[@\]\}\"\)", login, re.S)[1]
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, *specs], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return set(r.stdout.split())

    def test_table_producer_is_deployed(self):
        """The guard: a table entry's producer is deployed even when no attempt runs at it. In these rosters m6 runs
        at the carrier's producer too, so the guard is shown on the carrier alone (no attempts)."""
        out = mf.build()
        root = self.written(out)
        login = out[mf.LOGIN].decode()
        carrier = json.loads(out[mf.CARRIER])["table"]["producer_commit"]
        final = {a["producer_commit"] for a in json.loads(mf.FINAL.read_text())["attempts"]}
        self.assertEqual(self.producers(login, [str(root / mf.CARRIER.relative_to(REPO))]), {carrier})
        got = self.producers(login, [str(root / s.split(":")[0]) for s in tables_of(login, "SUBMIT")])
        self.assertEqual(got, final | {carrier})
        got = self.producers(login, [str(root / s.split(":")[0]) for s in tables_of(login, "PONLY")])
        self.assertEqual(got, {mf.P_PRODUCER})


GATE_RUN = r'''set -u
HERE=$1; M=$2; MODE=$3; GIT=/usr/bin/git; SNAPDIR=$1
{gate}
echo GATE-OK
'''


PILOT_C_SMOKE = (HERE.parent / "pilot-c-run-20261209/re2fetch-20261210T051040Z/s.out")   # a real passing smoke fetch


def kind_tables(kind):
    """The kind's committed tables as the launcher passes them ("rel:sha256 ..."), read from the login's TABLES_ lines."""
    key = mf.MODES[kind][3]
    return re.search(rf'^TABLES_{key}="([^"]*)"$', mf.LOGIN.read_text(), flags=re.M).group(1)


def fetch_receipt(kind, m, jids=None, prefix=None, pw=None, roster=None, m_rep=None, main_extra=(),
                  rep_extra=(), drop_main=(), drop_rep=(), states=("COMPLETED|0:0", "COMPLETED|0:0"), end_rc=0,
                  tamper=False, fetch_extra=(), main_job_line=None, run_over=None, crep_over=None, drop_files=(),
                  preamble=None, tail=(), wave_main=None, manifest_drop=(), late_files=(), after_end="", manifest_first=(), names=("main", "repeat")):
    """A synthetic smoke fetch s.out in fetch_f.sh's format (as pilot-c's re2fetch-20261210T051040Z/s.out)."""
    jids = jids or (("100", "101") if kind == "smoke" else ("200", "201"))       # Slurm ids are unique across kinds
    prefix = prefix or mf.MODES[kind][0]
    pw = pw or f"/pscratch/sd/j/josephrb/{mf.MODES[kind][1]}"
    roster = roster or mf.MODES[kind][2]
    pre = preamble if preamble is not None else f"main job {jids[0]}\nrepeat job {jids[1]}\n"
    text = (f"host=login05 start=2026-12-11T00:00:00Z\n{pre}== sacct {jids[0]},{jids[1]}\n"
            "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
            f"{jids[0]}|{prefix}_{names[0]}|{states[0]}|2026-12-11T00:01:00|2026-12-11T00:09:00|480|nid1||node=1\n"
            f"{jids[1]}|{prefix}_{names[1]}|{states[1]}|2026-12-11T00:10:00|2026-12-11T00:18:00|480|nid2||node=1\n"
            + "".join(f"{x}\n" for x in fetch_extra))
    allfiles = {}
    for p, jid, head, extra, drop in (("main", jids[0], m, main_extra, drop_main),
                                      ("repeat", jids[1], m_rep or m, rep_extra, drop_rep)):
        first = (main_job_line if p == "main" and main_job_line else f"host=nid1 node=nid1 job={jid} pass={p} start=2026-12-11T00:01:00Z")
        lines = [first, f"wrapper head={head} porcelain=[]",
                 (wave_main if p == "main" and wave_main else "wave 2: " + " ".join(f"{a}=rc0" for a in roster)), *(["C-REPEAT PASS"] if p == "repeat" else []),
                 f"pilot {p}: PASS", "run_pilot rc=0", "end=2026-12-11T00:09:00Z", *extra]
        content = "".join(f"{x}\n" for x in lines if x not in drop)
        recorded = content + ("edited\n" if tamper and p == "main" else "")
        files = {f"{pw}/logs/{prefix}_{p}_{jid}.out": (content, recorded)}
        run = {"schema": "ensemble-pilot-run/1", "pass": p, "slurm_job": jid, "pass_all": True,
               "tables": [{"path": f"{pw}/deploy/wrapper/{t.rsplit(':', 1)[0]}", "sha256": t.rsplit(":", 1)[1],
                           "table": None} for t in kind_tables(kind).split()],
               "attempts": {a: {"rc": 0, "verdict": "PASS"} for a in roster}, **((run_over or {}).get(p, {}))}
        rj = json.dumps(run, indent=1) + "\n"
        files[f"{pw}/{p}/pilot-run.json"] = (rj, rj)
        if p == "repeat":
            cr = json.dumps({"schema": "ensemble-pilot-c-repeat/1", "pass": True,
                             "attempts": {a: {"pass": True, "jobs": list(jids), "steps": [[0, "PASS"], [0, "PASS"]]}
                                          for a in roster},
                             **(crep_over or {})}, indent=1) + "\n"
            files[f"{pw}/repeat/c-repeat.json"] = (cr, cr)
        allfiles.update(files)
    late = ""
    for path, (c, rec) in allfiles.items():
        if path in drop_files:
            continue
        sec = f"== FILE {path} sha256={sha(c.encode())} bytes={len(rec.encode())}\n{rec}\n"
        late, text = (late + sec, text) if path in late_files else (late, text + sec)
    text += "".join(f"{x}\n" for x in tail) + late
    man = "".join(f"{x}\n" for x in manifest_first) + "".join(f"{sha(c.encode())}\t{len(rec.encode())}\t{path[len(pw) + 1:]}\n"
                  for path, (c, rec) in sorted(allfiles.items()) if path not in manifest_drop)
    return (text + f"== MANIFEST (every file under PW except the deploy)\n{man}end=2026-12-11T00:20:00Z rc={end_rc}\n"
            + after_end)


def reval_receipt(identity=None):
    """The real December submit's fetch turned into a passing smoke-r receipt at M = "a" * 40 (test_check_reval.build);
    identity(member) may give a member another product identity."""
    t = load("test_check_reval", HERE / "test_check_reval.py")
    t.M = SmokeGate.M

    def edit(path, d):
        a = path.split("/")[-3] if "/RUN-" in path else None
        if a and identity and identity(a):
            d["side_files"][0]["product_identity_sha256"] = identity(a)
    return t.build("smoke-r", edit).decode()


class SmokeGate(unittest.TestCase):
    M = "a" * 40

    def gate(self, mode, lines, receipts=None, commit=True, commit_receipts=True, dirty=None, checker=None, reval=None):
        """lines: smoke-pass.txt lines; a "{sha:PATH}" in a line is replaced by PATH's sha256 in receipts (or in
        dirty, the receipts rewritten on disk after the commit). checker: other bytes for the pinned checker."""
        src = mf.LAUNCHER.read_text()
        block = src[src.index('case "$MODE" in\n  submit) NEED='):src.index('echo "gates passed:')]
        receipts = receipts or {}
        with tempfile.TemporaryDirectory() as t:
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
            git = lambda *a: subprocess.run(["git", "-C", t, *a], check=True, env=env, capture_output=True)  # noqa: E731
            subprocess.run(["git", "init", "-q", t], check=True, env=env)
            pkg = Path(t, "final-members-20261210")      # check_reval.py finds the login and the receipt rule there
            pkg.mkdir()
            (pkg / "check_reval.py").write_bytes(reval or mf.CHECK_REVAL.read_bytes())
            (pkg / "login_f.sh").write_bytes(mf.LOGIN.read_bytes())
            (pkg / mf.SMOKE_CHECK.name).write_bytes(checker or mf.SMOKE_CHECK.read_bytes())
            for rel, text in receipts.items():
                Path(t, rel).parent.mkdir(parents=True, exist_ok=True)
                Path(t, rel).write_text(text)
            text = "".join(f"{x}\n" for x in lines)
            for rel, body in {**receipts, **(dirty or {})}.items():
                text = text.replace(f"{{sha:{rel}}}", hashlib.sha256(body.encode()).hexdigest())
            (pkg / "smoke-pass.txt").write_text(text)
            if commit_receipts and receipts:
                git("add", *receipts)
            if commit:
                git("add", f"{pkg.name}/smoke-pass.txt")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "t", "--allow-empty")
            for rel, body in (dirty or {}).items():
                Path(t, rel).write_text(body)
            r = subprocess.run(["bash", "-c", GATE_RUN.format(gate=block), "gate", str(pkg), self.M, mode],
                               capture_output=True, text=True, env=env)
        return r.returncode, r.stdout

    def ok(self, kinds, **kw):
        rec = {f"run/{k}/s.out": reval_receipt() if k == "smoke-r" else fetch_receipt(k, self.M, **kw) for k in kinds}
        return [f"{k} PASS M={self.M} RECEIPT=run/{k}/s.out SHA256={{sha:run/{k}/s.out}}" for k in kinds], rec

    def test_each_submit_needs_its_smokes(self):
        self.assertEqual(self.gate("submit", *self.ok(["smoke"]))[0], 0)
        self.assertEqual(self.gate("submit", *self.ok(["smoke-p"]))[0], 8)
        self.assertEqual(self.gate("p-only", *self.ok(["smoke-p"]))[0], 0)
        self.assertEqual(self.gate("p-only", *self.ok(["smoke"]))[0], 8)
        self.assertEqual(self.gate("submit-r", *self.ok(["smoke-r"]))[0], 0)    # the re-validation's own smoke
        self.assertEqual(self.gate("submit-r", *self.ok(["smoke"]))[0], 8)      # the final pilot's smoke is not it
        self.assertEqual(self.gate("submit", *self.ok(["smoke-r"]))[0], 8)
        self.assertEqual(self.gate("submit-p", *self.ok(["smoke"]))[0], 8)
        self.assertEqual(self.gate("submit-p", *self.ok(["smoke", "smoke-p"]))[0], 0)

    def test_submit_r_needs_smoke_rs_result(self):
        """The director, 2026-12-24: not only its clean end. The receipt below is complete and passes the receipt rule."""
        lines, rec = self.ok(["smoke-r"])
        (rel, text), = rec.items()
        rc, out = self.gate("submit-r", lines, rec)
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"smoke-r PASS M=a{40} .* identity equal for m6, m7, m4e")
        rc, out = self.gate("submit-r", lines, {rel: reval_receipt(lambda a: "0" * 64 if a == "m6" else None)})
        self.assertEqual(rc, 8, out)
        self.assertIn("main/m6: product identity", out)
        self.assertIn("smoke-r did not give the reference's result", out)
        self.assertIn("smoke smoke-r: PASS", out)                                        # the receipt rule alone would let it through
        rc, out = self.gate("submit-r", lines, {rel: fetch_receipt("smoke-r", self.M)})   # no run records at all
        self.assertEqual(rc, 8, out)
        rc, out = self.gate("submit-r", lines, rec, reval=mf.CHECK_REVAL.read_bytes() + b"#\n")
        self.assertEqual(rc, 8, out)
        self.assertIn("not the pinned one", out)

    def test_another_m_or_uncommitted_refuses(self):
        lines, rec = self.ok(["smoke"])
        self.assertEqual(self.gate("submit", [x.replace(f"M={self.M}", f"M={'b' * 40}") for x in lines], rec)[0], 8)
        self.assertEqual(self.gate("submit", lines, rec, commit=False)[0], 8)
        self.assertEqual(self.gate("submit", [lines[0] + " (not this one)"], rec)[0], 8)      # a whole line
        self.assertEqual(self.gate("submit", lines * 2, rec)[0], 8)                             # exactly one
        self.assertEqual(self.gate("submit", [f"smoke PASS M={self.M}"], rec)[0], 8)            # pilot-c's bare line

    def test_the_receipt_must_be_the_cited_blob_of_head(self):
        lines, rec = self.ok(["smoke"])
        self.assertEqual(self.gate("submit", [re.sub(r"SHA256=\S+", "SHA256=" + "0" * 64, lines[0])], rec)[0], 8)
        self.assertEqual(self.gate("submit", [lines[0].replace("run/smoke/s.out", "run/gone/s.out")], rec)[0], 8)
        self.assertEqual(self.gate("submit", lines, rec, commit_receipts=False)[0], 8)   # on disk, not in HEAD
        # committed, then changed on disk, the line citing the disk's sha: HEAD's blob is what counts
        disk = {"run/smoke/s.out": fetch_receipt("smoke", self.M, fetch_extra=["edited"])}
        self.assertEqual(self.gate("submit", lines, rec, dirty=disk)[0], 8)

    def test_the_receipt_binds_each_verdict_to_its_job(self):
        """Delta reads 2 to 4: each verdict in its own job's log and records, in that kind's work dir, at M, in the
        fetch's order."""
        k, rel = "smoke", "run/smoke/s.out"
        roster = mf.MODES[k][2]
        r0 = roster[0]
        line = f"{k} PASS M={self.M} RECEIPT={rel} SHA256={{sha:{rel}}}"
        loose = (f"main job 100\nrepeat job 101\n== FILE /pscratch/sd/j/josephrb/{mf.MODES[k][1]}/logs/login.log sha256={'0' * 64} bytes=1\n"
                 f"wrapper head={self.M} porcelain=[]\nwrapper head={self.M} porcelain=[]\npilot main: PASS\npilot repeat: PASS\n"
                 "C-REPEAT PASS\nrun_pilot rc=0\nrun_pilot rc=0\nend=x rc=0\n")
        bad = {
            "loose verdicts, no job sections": loose,
            "the repeat at another M": fetch_receipt(k, self.M, m_rep="b" * 40),
            "the main log's head line twice, the repeat at another M": fetch_receipt(
                k, self.M, m_rep="b" * 40, main_extra=[f"wrapper head={self.M} porcelain=[]"]),
            "a FETCH-ERROR": fetch_receipt(k, self.M, fetch_extra=["FETCH-ERROR cat x"]),
            "the fetch's rc 3": fetch_receipt(k, self.M, end_rc=3),
            "a FAILED job": fetch_receipt(k, self.M, states=("COMPLETED|0:0", "FAILED|1:0")),
            "one job id for both": fetch_receipt(k, self.M, jids=("100", "100")),
            "the other kind's jobs": fetch_receipt(k, self.M, prefix=mf.MODES["smoke-p"][0]),
            "the other kind's PW": fetch_receipt(k, self.M, pw=f"/pscratch/sd/j/josephrb/{mf.MODES['smoke-p'][1]}"),
            "an edited log section": fetch_receipt(k, self.M, tamper=True),
            "a main section holding another job's log": fetch_receipt(
                k, self.M, main_job_line="host=nid9 node=nid9 job=999 pass=main start=2026-12-11T00:01:00Z"),
            "an attempt missing": fetch_receipt(k, self.M, roster=mf.MODES[k][2][:-1]),
            "an attempt at rc1": fetch_receipt(k, self.M, rep_extra=["wave 3: m5=rc1"]),
            "C-REPEAT in the main log only": fetch_receipt(k, self.M, drop_rep=["C-REPEAT PASS"], main_extra=["C-REPEAT PASS"]),
            "a nonzero run_pilot rc": fetch_receipt(k, self.M, rep_extra=["run_pilot rc=1"]),
            "a FAIL verdict": fetch_receipt(k, self.M, rep_extra=["pilot repeat: FAIL"]),
            # delta read 3, finding 1: ids and accounting only from their own sections
            "a TAIL supplying the repeat's id": fetch_receipt(
                k, self.M, preamble="main job 100\nrepeat job: none recorded (partial submit)\n",
                tail=["== TAIL repeat/logs/m5.out", "repeat job 101"]),
            "a TAIL supplying a COMPLETED row": fetch_receipt(
                k, self.M, states=("COMPLETED|0:0", "FAILED|1:0"),
                tail=["== TAIL main/logs/m5.out", f"101|{mf.MODES[k][0]}_repeat|COMPLETED|0:0|x"]),
            # finding 2: one head line, in place; records agree; exact wave tokens
            "a clean head line appended, the original at another M": fetch_receipt(
                k, self.M, m_rep="b" * 40, rep_extra=[f"wrapper head={self.M} porcelain=[]"]),
            "no run records": fetch_receipt(k, self.M, drop_files=[f"/pscratch/sd/j/josephrb/{mf.MODES[k][1]}/main/pilot-run.json"]),
            "a run record off its job": fetch_receipt(k, self.M, run_over={"repeat": {"slurm_job": "999"}}),
            "a run record with pass_all false": fetch_receipt(k, self.M, run_over={"main": {"pass_all": False}}),
            "a C-REPEAT record that failed": fetch_receipt(k, self.M, crep_over={"pass": False}),
            "a wave token m5=rc1=rc0": fetch_receipt(k, self.M, main_extra=["wave 9: m5=rc1=rc0"]),
            "m5=rc1 in m5=rc0's place": fetch_receipt(
                k, self.M, wave_main="wave 2: " + " ".join(f"{a}=rc{int(a == 'm5')}" for a in mf.MODES[k][2])),
            "the log's waves short of the roster, its run record full": fetch_receipt(
                k, self.M, wave_main="wave 2: " + " ".join(f"{a}=rc0" for a in mf.MODES[k][2][:-1])),
            # delta read 4: the records' content, the fetch's order, the MANIFEST
            "pass_all 1, not true": fetch_receipt(k, self.M, run_over={"repeat": {"pass_all": 1}}),
            "an attempt at rc 1 in the run record": fetch_receipt(k, self.M, run_over={"repeat": {"attempts": {
                a: {"rc": int(a == r0), "verdict": "PASS"} for a in roster}}}),
            "an attempt's verdict STOP in the run record": fetch_receipt(k, self.M, run_over={"main": {"attempts": {
                a: {"rc": 0, "verdict": "STOP" if a == r0 else "PASS"} for a in roster}}}),
            "a C-REPEAT attempt that failed": fetch_receipt(k, self.M, crep_over={"attempts": {
                a: {"pass": a != r0, "jobs": ["100", "101"], "steps": [[0, "PASS"], [0, "PASS"]]} for a in roster}}),
            "a C-REPEAT for other jobs": fetch_receipt(k, self.M, crep_over={"attempts": {
                a: {"pass": True, "jobs": ["7", "8"], "steps": [[0, "PASS"], [0, "PASS"]]} for a in roster}}),
            "a run record of other tables": fetch_receipt(k, self.M, run_over={"main": {"tables": []}}),
            "a FILE missing from the MANIFEST": fetch_receipt(
                k, self.M, manifest_drop=[f"/pscratch/sd/j/josephrb/{mf.MODES[k][1]}/main/pilot-run.json"]),
            "a FILE after the end line": fetch_receipt(k, self.M, after_end="== FILE x sha256=" + "0" * 64 + " bytes=0\n\n"),
            "a second sacct marker hiding a FAILED row": fetch_receipt(
                k, self.M, fetch_extra=["== sacct 100,101", f"101|{mf.MODES[k][0]}_repeat|FAILED|1:0|a|b|1|n||t"]),
            "a sacct row of four fields": fetch_receipt(k, self.M, fetch_extra=[f"101|{mf.MODES[k][0]}_repeat|COMPLETED|0:0"]),
            # delta read 5
            "a top row under another job name": fetch_receipt(k, self.M, names=("main", "main")),
            "a row of a third job": fetch_receipt(k, self.M, fetch_extra=["999|other|COMPLETED|0:0|a|b|1|n||t"]),
            "a C-REPEAT step rc false": fetch_receipt(k, self.M, crep_over={"attempts": {
                a: {"pass": True, "jobs": ["100", "101"], "steps": [[False, "PASS"], [0, "PASS"]]} for a in roster}}),
            "two MANIFEST headers": fetch_receipt(k, self.M, manifest_first=["== MANIFEST (every file under PW except the deploy)"]),
            "a failed step row": fetch_receipt(k, self.M, fetch_extra=["100.3|m5|FAILED|1:0|a|b|1|n||t"]),
            "a C-REPEAT step at STOP": fetch_receipt(k, self.M, crep_over={"attempts": {
                a: {"pass": True, "jobs": ["100", "101"], "steps": [[1, "STOP"], [0, "PASS"]]} for a in roster}}),
            "a MANIFEST row twice, the first another sha": fetch_receipt(k, self.M, manifest_first=[
                f"{'0' * 64}\t5\tmain/pilot-run.json"]),
            "the repeat's log only after a TAIL": fetch_receipt(
                k, self.M, tail=["== TAIL repeat/logs/m5.out", "x"],
                late_files=[f"/pscratch/sd/j/josephrb/{mf.MODES[k][1]}/logs/{mf.MODES[k][0]}_repeat_101.out"]),
            "a second head line at another M": fetch_receipt(k, self.M, main_extra=[f"wrapper head={'b' * 40} porcelain=[]"]),
        }
        for what, body in bad.items():
            self.assertEqual(self.gate("submit", [line], {rel: body})[0], 8, what)
        self.assertEqual(self.gate("submit", [line], {rel: fetch_receipt(k, self.M)})[0], 0)

    def test_payload_text_is_not_framing(self):
        """Delta read 3, finding 3: text inside a hash-valid log or a TAIL cannot become framing or a fetch error."""
        k, rel = "smoke", "run/smoke/s.out"
        line = f"{k} PASS M={self.M} RECEIPT={rel} SHA256={{sha:{rel}}}"
        for what, body in {
            "an '== ' line inside a log": fetch_receipt(k, self.M, main_extra=["== diagnostic =="]),
            "an end= line inside a log": fetch_receipt(k, self.M, main_extra=["end=2026 rc=7"]),
            "a TAIL naming FETCH-ERROR-notes.txt": fetch_receipt(k, self.M, tail=["== TAIL main/logs/m5.err", "FETCH-ERROR-notes.txt"]),
            "a last TAIL with no final newline": fetch_receipt(k, self.M, tail=["== TAIL main/logs/m5.err", "50%@@"]).replace(
                "@@\n== MANIFEST", "== MANIFEST"),
        }.items():
            self.assertEqual(self.gate("submit", [line], {rel: body})[0], 0, what)

    def test_a_lagging_extern_step_passes(self):
        """Delta read 6, finding 1: an .extern step can lag the job; earlier receipts show RUNNING and CANCELLED."""
        k, rel = "smoke", "run/smoke/s.out"
        line = f"{k} PASS M={self.M} RECEIPT={rel} SHA256={{sha:{rel}}}"
        rec = fetch_receipt(k, self.M, fetch_extra=["101.extern|extern|RUNNING|0:0|a|b|1|n||t"])
        self.assertEqual(self.gate("submit", [line], {rel: rec})[0], 0)
        rec = fetch_receipt(k, self.M, fetch_extra=["101.batch|batch|RUNNING|0:0|a|b|1|n||t"])
        self.assertEqual(self.gate("submit", [line], {rel: rec})[0], 8)

    def test_one_job_cannot_serve_two_kinds(self):
        """Delta read 5: two receipts, each consistent, reusing the same two jobs under the two kinds' names."""
        rec = {f"run/{k}/s.out": fetch_receipt(k, self.M, jids=("100", "101")) for k in ("smoke", "smoke-p")}
        lines = [f"{k} PASS M={self.M} RECEIPT=run/{k}/s.out SHA256={{sha:run/{k}/s.out}}" for k in ("smoke", "smoke-p")]
        self.assertEqual(self.gate("submit-p", lines, rec)[0], 8)

    def test_one_receipt_cannot_serve_both_kinds(self):
        rec = {"run/s.out": fetch_receipt("smoke", self.M)}
        lines = [f"{k} PASS M={self.M} RECEIPT=run/s.out SHA256={{sha:run/s.out}}" for k in ("smoke", "smoke-p")]
        self.assertEqual(self.gate("submit-p", lines, rec)[0], 8)

    def test_a_checker_off_its_pin_refuses(self):
        lines, rec = self.ok(["smoke"])
        self.assertEqual(self.gate("submit", lines, rec, checker=mf.SMOKE_CHECK.read_bytes() + b"\n")[0], 8)

    def test_the_checker_passes_pilot_cs_real_smoke_receipt(self):
        """Positive control on real data: pilot-c's re-smoke 2 fetch (PASS by the director's ruling)."""
        sc = load("smoke_receipt_f", mf.SMOKE_CHECK)
        m = "66426a732dbca29ceb69644159c53cfccecf0f2b"
        with tempfile.TemporaryDirectory() as t:
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-q", t], check=True, env=env)
            Path(t, "s.out").write_bytes(PILOT_C_SMOKE.read_bytes())
            Path(t, "sp.txt").write_text(f"smoke PASS M={m} RECEIPT=s.out SHA256={sha(PILOT_C_SMOKE.read_bytes())}\n")
            subprocess.run(["git", "-C", t, "add", "-A"], check=True, env=env)
            subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "t"], check=True, env=env)
            pw = "/pscratch/sd/j/josephrb/ensemble-pilot-c-resmoke-20261210"
            hc = subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True, env=env).stdout.strip()
            tb = " ".join(f"{(PC / 'tables' / n).relative_to(REPO).as_posix()}:{sha((PC / 'tables' / n).read_bytes())}"
                          for n in ("smoke-lr-members.json", "smoke-members.json"))
            sc.check(t, hc, "sp.txt", "smoke", m, "enspilotcs", pw, "m1-float32,m5,m6,m7", tb)      # raises on refusal
            for roster, tables in (("m1-float32,m5,m6", tb), ("m1-float32,m5,m6,m7", tb.split()[0])):
                with self.assertRaises(sc.Refuse):
                    sc.check(t, hc, "sp.txt", "smoke", m, "enspilotcs", pw, roster, tables)

    def test_a_tail_of_non_utf8_bytes_passes(self):
        """Delta read 4: a TAIL is a log's raw tail; its bytes need not decode."""
        sc = load("smoke_receipt_f", mf.SMOKE_CHECK)
        k = "smoke"
        blob = fetch_receipt(k, self.M, tail=["== TAIL main/logs/m5.err", "@@"]).encode().replace(b"@@", b"\xff\xfe")
        j, pw, roster, key = mf.MODES[k][:4]
        sc.check_receipt(blob, self.M, j, f"/pscratch/sd/j/josephrb/{pw}", ",".join(roster), kind_tables(k))

    def test_smokes_need_no_pass(self):
        self.assertEqual(self.gate("smoke", []), (0, "GATE-OK\n"))


#: the director's (c), 2026-12-11: fetch_f.sh's lines that tail every logs/*.err the attempt loop did not reach (TAILED
#: newline-delimited and matched whole since the F4 delta read; every tail through tailf)
FETCH_ERR_LINES = (
    "TAILED=$'\\n'",
    '    [ -f "$PW/$pass/logs/$a.err" ] && { echo "== TAIL $pass/logs/$a.err"; tail -n 80 "$PW/$pass/logs/$a.err"; }',
    '    [ -f "$PW/$pass/logs/$a.err" ] && { TAILED="$TAILED$pass/$a"$\'\\n\'; echo "== TAIL $pass/logs/$a.err"; tailf 80 "$PW/$pass/logs/$a.err"; }',
    '  for f in "$PW/$pass"/logs/*.err; do',
    '    [ -f "$f" ] || continue; a=${f##*/}; a=${a%.err}',
    '    case "$TAILED" in *$\'\\n\'"$pass/$a"$\'\\n\'*) continue ;; esac',
    '    echo "== TAIL $pass/logs/$a.err (not tailed above)"; tailf 80 "$f"',
    '    [ -f "${f%.err}.out" ] && { echo "== TAIL $pass/logs/$a.out"; tailf 20 "${f%.err}.out"; }',
    '  done',
)


#: tier3's F4 and its delta read, 2026-12-11: fetch_f.sh's fail-closed lines, and the pilot-c lines they replace
FETCH_F4_LINES = (
    'shopt -u xpg_echo nocasematch',
    '[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }',
    '[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW, or it is a symbolic link"; exit 2; }',
    '  id=$(cat "$PW/$k.jobid" 2>/dev/null)',
    '  id=; f=$PW/$k.jobid',
    '  if [ -L "$f" ] || { [ -e "$f" ] && [ ! -f "$f" ]; }; then fail "$k.jobid is a link or not a regular file"',
    '  elif [ -e "$f" ]; then',
    '    hx=$(od -An -tx1 -v "$f") || { fail "od $k.jobid"; hx=; }',
    "    hx=${hx//[$' \\n']/}",
    '    if [[ $hx =~ ^(3[0-9])+(0a)?$ ]]; then for ((i = 0; i < ${#hx}; i += 2)); do [ "${hx:i:2}" = 0a ] || id+=${hx:i+1:1}; done',
    '    else fail "$k.jobid is not one job id and a newline (an empty file is a failed write)"; fi',
    '  fi',
    '  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"',
    '  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || { r=$?; echo; fail "sacct rc $r"; }',
    'show() { echo "== FILE $1 sha256=$(sha256sum "$1" | cut -d\' \' -f1) bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo; }',
    'badname() { local LC_ALL=C; case "$1" in *[[:cntrl:]\\ ]*) fail "a name has a control character or a space: $(printf %q "$1")"; return 0 ;; esac; return 1; }',
    'tailf() { local lb s; [ -L "$2" ] && { fail "$2 is a symbolic link"; return; }; tail -n "$1" "$2" | sed \'s/^==/|==/\'; s=("${PIPESTATUS[@]}"); [ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ] || { echo; fail "tail $2 | sed"; }; lb=$(tail -c 1 "$2" | od -An -tx1; s=("${PIPESTATUS[@]}"); [ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ]) || { echo; fail "tail -c 1 $2 | od"; return; }; [ ! -s "$2" ] || [ "${lb// /}" = 0a ] || echo; }',
    'PWP=$(cd -P -- "$PW" && pwd -P) || fail "cannot resolve $PW"',
    'show() {',
    '  local d b',
    '  badname "$1" && return',
    '  [ -L "$1" ] && { fail "$1 is a symbolic link"; return; }',
    '  [ -f "$1" ] || { fail "$1 is not a regular file"; return; }',
    '  d=${1%/*}; [ "$(cd -P -- "$d" && pwd -P)" = "$PWP${d#"$PW"}" ] || { fail "$1 is reached through a symbolic link"; return; }',
    '  d=$(sha256sum < "$1") || { fail "sha256sum $1"; return; }',
    '  d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1 printed no digest"; return; }',
    '  b=$(stat -c %s "$1") || { fail "stat $1"; return; }',
    '  [[ $b =~ ^[0-9]+$ ]] || { fail "stat $1 printed no size"; return; }',
    '  echo "== FILE $1 sha256=$d bytes=$b"; cat "$1" || { echo; fail "cat $1"; }; echo',
    '}',
    '  [ -f "$f" ] && show "$f"',
    '  { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"',
    '  [ -L "$PW/$pass" ] || { [ -e "$PW/$pass" ] && [ ! -d "$PW/$pass" ]; } && fail "$pass is a link or not a directory"',
    '    badname "$a" && continue',
    '    [ "$a" = table ] && continue',
    '    [ -L "${d%/}" ] && { fail "$pass/$a is a symbolic link"; continue; }',
    '    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do [ -f "$d$f" ] && show "$d$f"; done',
    '    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do [ -f "$f" ] && show "$f"; done',
    '    [ -f "$PW/$pass/logs/$a.out" ] && { echo "== TAIL $pass/logs/$a.out"; tail -n 20 "$PW/$pass/logs/$a.out"; }',
    '    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do { [ -e "$d$f" ] || [ -L "$d$f" ]; } && show "$d$f"; done',
    '    for u in ensemble-union product product/ensemble-union; do',
    '      [ -L "$d$u" ] || { [ -e "$d$u" ] && [ ! -d "$d$u" ]; } && fail "$pass/$a/$u is a link or not a directory"',
    '    done',
    '    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done',
    '    [ -f "$PW/$pass/logs/$a.out" ] && { echo "== TAIL $pass/logs/$a.out"; tailf 20 "$PW/$pass/logs/$a.out"; }',
    '  [ -f "$PW/$pass/logs-table/make-table.err" ] && { echo "== TAIL $pass/logs-table/make-table.err"; tail -n 80 "$PW/$pass/logs-table/make-table.err"; }',
    '    badname "$a" && continue',
    '  [ -f "$PW/$pass/logs-table/make-table.err" ] && { echo "== TAIL $pass/logs-table/make-table.err"; tailf 80 "$PW/$pass/logs-table/make-table.err"; }',
    'list=$(find "$PW" -path "$PW/deploy" -prune -o -type f -printf \'%P\\t%s\\n\') || fail "find rc $?"',
    "while IFS=$'\\t' read -r rel size; do",
    '  [ -n "$rel" ] || continue',
    '  d=$(sha256sum "$PW/$rel" | cut -d\' \' -f1) || fail "sha256sum $rel"',
    'seen=',
    "while IFS= read -r -d '' rec; do",
    '  case "$rec" in "//rc "*) seen=1; [ "$rec" = "//rc 0 0" ] || fail "find|sort rcs ${rec#//rc }"; continue ;; esac',
    "  rel=${rec%$'\\t'*}; size=${rec##*$'\\t'}",
    '  badname "$rel" && continue',
    '  [[ $rec == *$\'\\t\'* && $size =~ ^[0-9]+$ ]] || { fail "find printed a record without a size"; continue; }',
    '  d=$(sha256sum < "$PW/$rel") || { fail "sha256sum $rel"; continue; }',
    '  d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel printed no digest"; continue; }',
    'done <<< "$(printf \'%s\\n\' "$list" | sort)"',
    'done < <(find "$PW" -path "$PW/deploy" -prune -o -type f -printf \'%P\\t%s\\0\' | sort -z; printf \'//rc %s %s\\0\' "${PIPESTATUS[0]}" "${PIPESTATUS[1]}")',
    '[ -n "$seen" ] || fail "find|sort ended without its rc record"',
)


#: the lines the sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)) adds to login_f.sh, exactly
SPARSE_LINES = (
    'gv=$(git --version) || stop "git --version"',
    'echo "git: $gv"',
    '[[ $gv =~ ^git\\ version\\ ([0-9]+)\\.([0-9]+) ]] \\',
    '  && { [ "${BASH_REMATCH[1]}" -gt 2 ] || { [ "${BASH_REMATCH[1]}" -eq 2 ] && [ "${BASH_REMATCH[2]}" -ge 36 ]; }; } \\',
    '  || stop "git [$gv] is not 2.36 or later (the sparse deploy needs it)"',
    "cat > \"$PW/cone-wrapper.txt\" <<'CONE'", "cat > \"$PW/cone-producer.txt\" <<'CONE'", "CONE",
    '[ -s "$PW/cone-wrapper.txt" ] && [ -s "$PW/cone-producer.txt" ] || stop "a CONE block is empty (make_final_c.py was not run)"',
    'git clone --quiet --no-checkout "$URL" "$W" \\',
    '  && git -C "$W" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET" \\',
    '  && git -C "$W" checkout --quiet --detach "$M" || stop clone',
    'sl=$(git -C "$W" sparse-checkout list) || stop "git sparse-checkout list"',
    'xs=$(git -C "$W" config --get index.sparse) || stop "the wrapper has no index.sparse setting"',
    r'''echo "wrapper cone=[$(tr '\n' ' ' <<< "$sl")] index.sparse=$xs"''',
    '[ "$sl" = "$(cat "$SET")" ] && [ "$xs" = false ] || stop "the wrapper is not the bound cone, or its index is sparse"',
    'cmp -s "$PW/cone-wrapper.txt" "$W/$HF/deploy-cone-wrapper.txt" && cmp -s "$PW/cone-producer.txt" "$W/$HF/deploy-cone-producer.txt" \\',
    '''  || stop "a CONE block is not the clone's deploy-cone file"''',
    '  git -C "$W" worktree add --quiet --no-checkout --detach "$DD/producer-$c" "$c" \\',
    '    && git -C "$DD/producer-$c" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET" \\',
    '    && git -C "$DD/producer-$c" checkout --quiet --detach "$c" || stop "worktree $c"',
    '  sl=$(git -C "$DD/producer-$c" sparse-checkout list) || stop "git sparse-checkout list $c"',
    '  xs=$(git -C "$DD/producer-$c" config --get index.sparse) || stop "producer $c has no index.sparse setting"',
    r'''  echo "producer cone=[$(tr '\n' ' ' <<< "$sl")] index.sparse=$xs"''',
    '  [ "$sl" = "$(cat "$SET")" ] && [ "$xs" = false ] || stop "producer $c is not the bound cone, or its index is sparse"',
    '''ni=$(set -o pipefail; find "$DD" -xdev | wc -l) || stop "count the deploy's inodes"''',
    'echo "deploy_inodes=$ni cap=$DEPLOY_INODE_CAP"',
    '[ "$ni" -le "$DEPLOY_INODE_CAP" ] || stop "the deploy holds $ni inodes, over the cap $DEPLOY_INODE_CAP"',
)
#: the lines the exact copy of smoke-r and submit-r (the director, 2026-12-24) adds, exactly
EXACT_LINES = (
    'EXACT=0; case "$MODE" in smoke-r|submit-r) EXACT=1; DEPLOY_INODE_CAP=2033 ;; esac   # 1767 measured (wrapper 922 + 4 producers), 1694 when it was set (+20%)',
    "cat > \"$PW/exact-patterns.tsv\" <<'PATTERNS'", "PATTERNS",
    'copyset() {   # copyset <wrapper|commit> <its folders file>: the folders, or with EXACT=1 its patterns, and the flag',
    "  HOW=--cone; SET=$2",
    r"""  [ "$EXACT" = 0 ] || { HOW=--no-cone; SET=$PW/exact-$1.txt; awk -F'\t' -v c="$1" '$1 == c {print $2}' "$PW/exact-patterns.tsv" > "$SET"; }""",
    '  [ -s "$SET" ] || stop "nothing to copy for $1"', "}",
    'copyset wrapper "$PW/cone-wrapper.txt"', '  copyset "$c" "$PW/cone-producer.txt"',
    """cmp -s "$PW/exact-patterns.tsv" "$W/$HF/deploy-exact-patterns.tsv" || stop "the PATTERNS block is not the clone's deploy-exact-patterns.tsv\"""",
    'if [ "$EXACT" = 1 ]; then   # every file these modes read must be in its copy; the list is bound',
    "  need=$W/$HF/deploy-exact-needs.tsv; miss=; n=0",
    r'''  [ "$(cut -f1 "$need" | sort -u)" = "$(printf '%s\n' $PRODUCERS wrapper | sort -u)" ] || stop "deploy-exact-needs.tsv is not of these producers"''',
    r"""  while IFS=$'\t' read -r c f; do""", '    d=$DD/producer-$c; [ "$c" = wrapper ] && d=$W',
    '    n=$((n + 1)); [ -f "$d/$f" ] && [ ! -L "$d/$f" ] || miss="$miss $c:$f"',
    '  done < "$need" || stop "read deploy-exact-needs.tsv"',
    '  [ -z "$miss" ] || stop "needed files are not in the copy:$miss"',
    '  echo "exact copy: $n needed files present"', "fi",
)


#: what connect_f.sh adds for the stop file and for smoke-r's result (the director, 2026-12-24), as patterns of a whole line's start
RESULT_LINES = (
    r"^STOPFILE=/home/agent/director-tools/hub/NERSC-STOP$", r'^\[ ! -e "\$STOPFILE" \] && \[ ! -L "\$STOPFILE" \] \|\| ',
    # submit-r waits for smoke-r's result (the director, 2026-12-24)
    r'^    if \[ "\$k" = smoke-r \]; then   # its result', r"^    fi$", r"^      CR=\$HERE/check_reval.py$", r'^      cr=\$\(shasum -a 256 "\$CR"\)',
    r'^      \[ "\$\{cr%% \*\}" = [0-9a-f]{64} \] \|\|', r'^      rel=\$\("\$GIT" -C "\$top" cat-file blob "\$hc:\$sprel" \| awk ',
    r'^      "\$GIT" -C "\$top" cat-file blob "\$hc:\$rel" >\| "\$SNAPDIR/blob"', r'^      /usr/bin/python3 -I -B "\$CR" "\$SNAPDIR/blob" smoke-r "\$M"',
)
ALLOW = {   # derived file: (parent, the regexes every changed line must match)
    "login_f.sh": ("login_c.sh", [
        r"^# ", r"^#$", r"^HF=", r"^TABLES_[A-Z]+=", r'^  [a-z-]+\) J=enspilotf', r"^          TABLES=\$TABLES_",
        r'^  \*\) echo "STOP mode must be one of', r'^\[ -n "\$TABLES" \]', r'^"\$PYL" -I -B "\$W/\$HF/check_input_roots_f.py"',
        r"^d = \[json.load", r'^c = \{a\["producer_commit"\] for t in d', r'^c \|= \{t\["table"\]\["producer_commit"\]',
        r"^FLUX_SCHEDULED=0$", r"^[0-9a-f]{64}  \S+$",
        r'^\[ "\$MODE" = submit-p \] && \[ -e "\$P/ensemble-final-20261211" \]', r'^"\$PYL" -I -B "\$W/\$HF/check_presubmit_f.py"',
        # the sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)): its lines exactly, the cap and its comment, the cones
        *(f"^{re.escape(x)}$" for x in SPARSE_LINES + EXACT_LINES), r"^(wrapper|[0-9a-f]{40})\t/[A-Za-z0-9_./*-]+$", r"^DEPLOY_INODE_CAP=\d+ +# ", r"^ {44}# ",
        r"^(2d-unfolding|nd-unfolding|docs/orchestration/state/[A-Za-z0-9_./-]+)$",
        r"^done$",                  # the producer loop's end, which the diff pairs with the lines the loop gains
        # pilot-c lines that go: its full clone and full producer worktree (the sparse deploy)
        r'^git clone --quiet "\$URL" "\$W" && git -C "\$W" checkout --quiet --detach "\$M" \|\| stop clone$',
        r'^  git -C "\$W" worktree add --quiet --detach "\$DD/producer-\$c" "\$c" \|\| stop "worktree \$c"$',
        # pilot-c lines that go: its mode block, TABLES block, FLUX check, check_input_roots call and producer line
        r'^  (submit|smoke)\) +J=enspilotc', r"^          TABLES=\$TABLES_(SUBMIT|SMOKE); FLUX_SCHEDULED",
        r'^  \*\) echo "STOP mode must be submit or smoke"', r"^FLUX_(SUBMIT|SMOKE)=", r"^\[\[ \$FLUX_SCHEDULED =~",
        r'^"\$PYL" -I -B "\$W/\$HC/check_input_roots.py"', r'^c = \{a\["producer_commit"\] for t in sys.argv'],
    ),
    "fetch_f.sh": ("fetch_c.sh", [r"^# ", r"^  [a-z-]+\) +PW=/pscratch/sd/j/josephrb/ensemble-(final|pilot-c)", r'^  \*\) echo "STOP the kind must be',
                                  *(f"^{re.escape(x)}$" for x in FETCH_ERR_LINES + FETCH_F4_LINES)]),
    "connect_f.sh": ("connect_c.sh", [
        r"^# ", r"^OUTROOT=", r"^SL=\$HERE/login_", r"^SF=\$HERE/fetch_", r"^SL_SHA=", r"^SF_SHA=",
        r"^  (submit\|smoke|submit\|submit-p)", r'^          case "\$KIND" in', r'^  \*\) echo "REFUSED: usage:',
        r"^  fetch\)  \[", r"^                       on && \(index",
        # the smoke-pass gate: pilot-c's single-line check goes; the per-kind loop through the pinned receipt checker comes
        r'^case "\$MODE" in$', r"^  (submit|submit-p|p-only|submit-r)\) NEED=", r"^  \*\) NEED= ;;$", r"^esac$",
        r'^if \[ -n "\$NEED" \]; then$', r'^if \[ "\$MODE" = submit \]; then$', r"^  # ",
        r'^  "\$GIT" -C "\$HERE" (ls-files|status)', r'^  (dirty|top|sprel|hc)=\$\("\$GIT" -C', r'^  \[ -z "\$dirty" \]',
        r"^  SP=\$HERE/smoke-pass.txt$", r"^  SC=\$HERE/check_smoke_receipt_f.py$", r'^  sc=\$\(shasum -a 256 "\$SC"\)',
        r'^  \[ "\$\{sc%% \*\}" = [0-9a-f]{64} \] \|\|', r"^  for k in \$NEED; do$", r'^    case "\$k" in$',
        r"^      smoke(-p)?\) KJ=enspilotfsp?; KPW=/pscratch/sd/j/josephrb/ensemble-final-smoke(-p)?-20261211; KROSTER=[a-zA-Z0-9,]+$",
        # the re-validation's smoke kind (DIR-RULING-F0-SAMECODE-REF-1220), exactly
        r"^      smoke-r\) KJ=enspilotfsr; KPW=/pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220; KROSTER=m5,m6,m7,m4e$",
        r'^        KTABLES="(\S+:[0-9a-f]{64}( \S+:[0-9a-f]{64})*)?" ;;$',
        r'^      \*\) echo "REFUSED: unknown smoke kind', r"^    esac$",
        r'^    out=\$\(/usr/bin/python3 -I -B "\$SC" "\$top" "\$hc" "\$sprel" "\$k" "\$M" "\$KJ" "\$KPW" "\$KROSTER" "\$KTABLES"\) \|\|',
        r'^    echo "\$out"$', r'^    j=\$\{out##\* jobs=\}; \[\[', r'^    for x in \$\{j%,\*\} \$\{j#\*,\}; do$',
        r'^      case " \$SEEN " in \*" \$x "\*\) echo "REFUSED: job \$x serves two smoke kinds"', r"^    done$",
        r"^  SEEN=$", r"^  done$",
        *RESULT_LINES,
        r'^  echo "smoke: (\[\$NEED\] )?passed', r"^  first=\$\(/usr/bin/head", r'^  \[ "\$first" = "smoke PASS'],
    ),
    "check_input_roots_f.py": ("check_input_roots.py", [r"^\"\"\"", r"^GENERATED|^the period member|^nothing else|^$",
                                                         r"^The combined re-pilot", r"^ROOTS = \["]),
}


class DerivedDiffs(unittest.TestCase):
    """Every line a derived file changes, against its pilot-c parent, is on that file's allowlist."""

    def test_only_allowlisted_lines_differ(self):
        for name, (parent, pats) in ALLOW.items():
            a = (PC / parent).read_text().splitlines()
            b = mf.render_power.unrender((HERE / name).read_text()).splitlines() if name == "connect_f.sh" \
                else (HERE / name).read_text().splitlines()                    # power block: fleet-power's own tests
            changed = [ln[1:] for ln in difflib.unified_diff(a, b, lineterm="", n=0)
                       if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
            self.assertTrue(changed, name)
            bad = [ln for ln in changed if not any(re.search(p, ln) for p in pats)]
            self.assertEqual(bad, [], f"{name}: lines off the allowlist")

    def test_node_code_is_pilot_cs(self):
        login = mf.LOGIN.read_text()
        for f in ("run_pilot_c.py", "sbatch_c.sh"):
            self.assertIn(f"$W/$HC/{f}", login)
        self.assertIn('"$PYL" -I -B "$W/$HF/check_input_roots_f.py" "${TF[@]}"', login)
        self.assertNotIn("$HC/check_input_roots.py", login)
        sums = dict(reversed(ln.split("  ", 1)) for ln in re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", login, re.S)[1].splitlines())
        for f in ("run_pilot_c.py", "sbatch_c.sh"):
            p = f"{mf.PCREL}/{f}"
            self.assertEqual(sums[p], sha((REPO / p).read_bytes()))

    def test_bound_rows_are_the_files(self):
        login = mf.LOGIN.read_text()
        for ln in re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", login, re.S)[1].splitlines():
            digest, path = ln.split("  ", 1)
            self.assertEqual(sha((REPO / path).read_bytes()), digest, path)

    def test_the_launcher_refuses_while_the_stop_file_is_there(self):
        """The two lines cut from the launcher, run on a stop file that is absent, a file, and a dangling link."""
        src = mf.LAUNCHER.read_text()
        const, = re.findall(r"^STOPFILE=.*$", src, re.M)
        self.assertEqual(const, "STOPFILE=/home/agent/director-tools/hub/NERSC-STOP")
        line, = re.findall(r'^\[ ! -e "\$STOPFILE" \].*$', src, re.M)
        self.assertLess(src.index(line), src.index('step s "$HOST_L"'))
        with tempfile.TemporaryDirectory() as t:
            f = Path(t, "STOP")
            run = lambda: subprocess.run(["bash", "-c", f"STOPFILE={shlex.quote(str(f))}\n{line}\necho ON"], capture_output=True, text=True)  # noqa: E731
            self.assertEqual((run().returncode, run().stdout), (0, "ON\n"))
            f.symlink_to("nowhere")
            self.assertEqual(run().returncode, 3)
            f.unlink()
            f.write_text("")
            self.assertEqual(run().returncode, 3)

    def test_launcher_pins_the_login_and_fetch(self):
        src = mf.LAUNCHER.read_text()
        self.assertIn(f"SL_SHA={sha(mf.LOGIN.read_bytes())}\n", src)
        self.assertIn(f"SF_SHA={sha(mf.FETCH.read_bytes())}\n", src)

    def test_fetch_and_login_know_every_mode(self):
        fetch, login = mf.FETCH.read_text(), mf.LOGIN.read_text()
        for mode, (j, pw, *_r) in mf.MODES.items():
            self.assertIn(f"  {mode}) PW=/pscratch/sd/j/josephrb/{pw} ;;\n", fetch)
            self.assertIn(f"  {mode}) J={j}; PW=$P/{pw}; ROSTER=", login)

    def test_bash_parses(self):
        for f in (mf.LOGIN, mf.FETCH, mf.LAUNCHER):
            r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f.name}: {r.stderr}")


class FetchTails(unittest.TestCase):
    """fetch_f.sh, run by the real bash on a local PW (the director's (c), 2026-12-11; ens-build's ec4d28f0 is the
    model). An attempt that stopped before making its directory has only logs/<attempt>.err, which the attempt loop
    never reaches: it must still be tailed. Every err is tailed exactly once, the attempt loop's own included."""
    M = "a" * 40
    ERRS = {"main/logs/data-central.err": "STOP: a never-started attempt\n",     # no attempt directory
            "main/logs/m5.err": "m5's own err\n",                               # its directory exists: the loop's
            "main/logs/table.err": "an err beside a skipped directory\n",       # table/ exists but the loop skips it
            "repeat/logs/m6.err": "the repeat's never-started attempt\n"}

    def plant(self, pw):
        for d in ("main/logs", "main/m5", "main/table", "repeat/logs"):
            (pw / d).mkdir(parents=True)
        for rel, text in self.ERRS.items():
            (pw / rel).write_text(text)
        (pw / "main/logs/data-central.out").write_text("its out\n")

    def fetch(self):
        src = mf.FETCH.read_text()
        line = f"  smoke) PW=/pscratch/sd/j/josephrb/{mf.MODES['smoke'][1]} ;;\n"
        self.assertEqual(src.count(line), 1)
        with tempfile.TemporaryDirectory() as t:
            pw = Path(t).resolve() / "PW"
            self.plant(pw)
            r = subprocess.run(["bash", "-s", "fetch", "smoke"], input=src.replace(line, f"  smoke) PW={pw} ;;\n"),
                               capture_output=True, text=True, timeout=60)
        return r.stdout

    def test_an_err_without_an_attempt_directory_is_tailed_once(self):
        out = self.fetch()
        for rel, text in self.ERRS.items():
            self.assertEqual(out.count(text), 1, (rel, out))
        self.assertIn("== TAIL main/logs/m5.err\nm5's own err\n", out)
        for rel in ("main/logs/data-central.err", "main/logs/table.err", "repeat/logs/m6.err"):
            self.assertIn(f"== TAIL {rel} (not tailed above)\n{self.ERRS[rel]}", out)
        self.assertIn("== TAIL main/logs/data-central.out\nits out\n", out)

    def test_the_new_tails_parse_in_a_smoke_receipt(self):
        """The smoke gate's parser (check_smoke_receipt_f.py) accepts a receipt carrying these TAIL sections, as the
        real bash printed them."""
        out = self.fetch()
        block = out[out.index("== TAIL "):out.index("== MANIFEST")]
        self.assertIn("(not tailed above)", block)
        sc = load("smoke_receipt_f", mf.SMOKE_CHECK)
        k = "smoke"
        j, pw, roster = mf.MODES[k][:3]
        sc.check_receipt(fetch_receipt(k, self.M, tail=block.splitlines()).encode(), self.M, j,
                         f"/pscratch/sd/j/josephrb/{pw}", ",".join(roster), kind_tables(k))     # raises on refusal


#: the wrappers FetchFailClosed puts first on PATH. Each takes ONLY the argv form fetch_f.sh uses (else exit 99), can
#: be made to fail on demand, and otherwise runs the real GNU tool when PATH has one. Without one it emulates the GNU
#: form (macOS has no `stat -c`), unless FETCH_TEST_REQUIRE_GNU is set: then it exits 98, so a run that sets it has
#: used the real tools throughout.
SHIM_LIB = r'''
import hashlib, os, shutil, stat, subprocess, sys
def real(name, probe):
    path = os.environ["FETCH_TEST_REAL_PATH"]
    exe = shutil.which(name, path=path)
    if exe and probe in subprocess.run([exe, "--version"], capture_output=True, text=True).stdout:
        return exe
    if os.environ.get("FETCH_TEST_REQUIRE_GNU"):
        sys.stderr.write(f"shim: no GNU {name} on PATH\n"); sys.exit(98)
    return None
def refuse(a):
    sys.stderr.write(f"shim: unexpected argv {a}\n"); sys.exit(99)
'''
SHIMS = {
    "sha256sum": r'''
a = sys.argv[1:]
if a: refuse(a)
data = sys.stdin.buffer.read()
if data == b"BREAK-SHA-RC\n": sys.exit(1)
if data == b"BREAK-SHA-EMPTY\n": sys.exit(0)                 # pilot-c's failure mode: no digest, rc 0
if data == b"BREAK-SHA-RCVALID\n":                            # a digest that looks right, then rc 1
    print(hashlib.sha256(data).hexdigest() + "  -"); sys.exit(1)
exe = real("sha256sum", "GNU coreutils")
if exe: sys.exit(subprocess.run([exe], input=data).returncode)
print(hashlib.sha256(data).hexdigest() + "  -")
''',
    "stat": r'''
a = sys.argv[1:]
if len(a) != 3 or a[:2] != ["-c", "%s"]: refuse(a)
if a[2].endswith("BREAK-STAT.json"): sys.exit(1)
if a[2].endswith("BREAK-STAT-EMPTY.json"): sys.exit(0)        # no size, rc 0
if a[2].endswith("BREAK-STAT-RCVALID.json"):                  # a size that looks right, then rc 1
    print(os.stat(a[2]).st_size); sys.exit(1)
exe = real("stat", "GNU coreutils")
if exe: os.execv(exe, [exe] + a)
print(os.stat(a[2]).st_size)
''',
    "find": r'''
a = sys.argv[1:]
if len(a) != 9 or a[1:] != ["-path", a[0] + "/deploy", "-prune", "-o", "-type", "f", "-printf", "%P\\t%s\\0"]: refuse(a)
exe = real("find", "GNU findutils")
if exe:
    rc = subprocess.run([exe] + a).returncode
else:
    rc, root = 0, a[0]
    for dp, dns, fns in os.walk(root):
        if dp == root and "deploy" in dns:
            dns.remove("deploy")
        for n in dns + fns:
            p = os.path.join(dp, n)
            st = os.lstat(p)
            if stat.S_ISREG(st.st_mode):
                sys.stdout.buffer.write(os.fsencode(os.path.relpath(p, root)) + b"\t" + str(st.st_size).encode() + b"\0")
if os.environ.get("FETCH_TEST_FIND_JUNK"):
    sys.stdout.buffer.write(b"main.jobid\0")                   # a record with no size
sys.stdout.flush()
sys.exit(1 if os.environ.get("FETCH_TEST_FIND_FAIL") else rc)
''',
    "sort": r'''
a = sys.argv[1:]
if a != ["-z"]: refuse(a)
data = sys.stdin.buffer.read()
if os.environ.get("FETCH_TEST_SORT_FAIL"): sys.exit(2)
exe = real("sort", "GNU coreutils") or shutil.which("sort", path=os.environ["FETCH_TEST_REAL_PATH"])
rc = subprocess.run([exe, "-z"], input=data).returncode
if os.environ.get("FETCH_TEST_SORT_KILL_PARENT"):              # the process substitution dies before its rc record
    sys.stdout.flush(); os.kill(os.getppid(), 9)
sys.exit(rc)
''',
    "tail": r'''
a = sys.argv[1:]
if not (len(a) == 3 and ((a[0] == "-n" and a[1].isdigit()) or a[:2] == ["-c", "1"])): refuse(a)
if a[0] == "-c" and os.environ.get("FETCH_TEST_TAILC_FAIL"): sys.exit(1)
exe = shutil.which("tail", path=os.environ["FETCH_TEST_REAL_PATH"])
os.execv(exe, [exe] + a)
''',
    "od": r'''
a = sys.argv[1:]
if a[:2] != ["-An", "-tx1"] or a[2:] and (len(a) != 4 or a[2] != "-v"): refuse(a)
if a[2:] and a[3].endswith("main.jobid") and os.environ.get("FETCH_TEST_OD_PARTIAL"):
    sys.stdout.write(" 31 32"); sys.exit(1)                    # a partial id, then a failure
data = sys.stdin.buffer.read() if not a[2:] else b""
if not a[2:] and os.environ.get("FETCH_TEST_OD_FAIL"): sys.exit(9)   # consumed the byte, then failed
exe = real("od", "GNU coreutils")
if exe: sys.exit(subprocess.run([exe] + a, input=data if not a[2:] else None).returncode)
if a[2:]: data = open(a[3], "rb").read()
for i in range(0, len(data), 16): print("".join(" %02x" % c for c in data[i:i + 16]))
''',
    "sacct": r'''
if os.environ.get("FETCH_TEST_SACCT_PARTIAL"):
    sys.stdout.write("123|"); sys.exit(1)                      # a partial row, then a failure
print('JobID|State')
''',
    "sed": r'''
a = sys.argv[1:]
if a != ["s/^==/|==/"]: refuse(a)
data = sys.stdin.buffer.read()
if os.environ.get("FETCH_TEST_SED_FAIL"): sys.exit(4)
exe = real("sed", "GNU sed")
if exe: sys.exit(subprocess.run([exe] + a, input=data).returncode)
sys.stdout.buffer.write(b"".join(b"|" + l if l.startswith(b"==") else l for l in data.splitlines(keepends=True)))
''',
    "cat": r'''
a = sys.argv[1:]
if len(a) > 1: refuse(a)                                     # cat FILE, or cat on stdin (a mutant's pass-through)
if a and a[0].endswith("/logs/login.log") and os.environ.get("FETCH_TEST_CAT_PARTIAL"):
    sys.stdout.write("log"); sys.exit(1)                      # a partial body, then a failure
exe = real("cat", "GNU coreutils") or shutil.which("cat", path=os.environ["FETCH_TEST_REAL_PATH"])
os.execv(exe, [exe] + a)
''',
}
CHECK_OUT = HERE.parent / "final-members-run-20261211/check-fetch-out/check_fetch_out_f.py"


def utf8_locale():
    """A UTF-8 locale this machine has, or None."""
    names = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.split()
    for want in ("C.UTF-8", "C.utf8", "en_US.UTF-8", "en_US.utf8"):
        if want in names:
            return want
    return None


def case_sensitive_tmp():
    """Whether the temp file system keeps "a" and "A" apart (the VM's ext4 does; macOS APFS by default does not)."""
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "a").write_text("")
        return not (Path(t) / "A").exists()


class FetchFailClosed(unittest.TestCase):
    """fetch_f.sh's fail-closed lines (tier3's F4 and its delta read, 2026-12-11), run by the real bash on a local PW.
    A link or non-directory where a pass, ensemble-union/ or product/ directory is expected; a symbolic link on a FILE
    section's path; an ASCII control character in a name; a digest, size, find, sort or tail that fails are each a
    FETCH-ERROR with rc 3. A TAIL ends on a newline. A clean PW, and attempts whose verdict is a top-level run.json or
    STOP.json or absent, give rc 0, and the MANIFEST equals an independent walk, which the laptop-side compensating
    check (check_fetch_out_f.py) passes."""
    KIND = "smoke"

    def plant(self, pw):
        files = {"main.jobid": "1\n", "repeat.jobid": "2\n", "logs/login.log": "login\n",
                 "main/m5/run.json": "{}\n", "main/m5/ensemble-union/RUN-m5.json": '{"ok": 1}\n',
                 "repeat/m5/product/ensemble-union/STOP-m5.json": '{"stop": 1}\n',
                 "main/logs/m5.err": "e\n", "main/table": "a regular file the loop skips\n",
                 "deploy/code.py": "never listed\n"}
        for rel, text in files.items():
            (pw / rel).parent.mkdir(parents=True, exist_ok=True)
            (pw / rel).write_text(text)

    def run_fetch(self, mutate=None, env=None, pw_link=False):
        src = mf.FETCH.read_text()
        line = f"  {self.KIND}) PW=/pscratch/sd/j/josephrb/{mf.MODES[self.KIND][1]} ;;\n"
        self.assertEqual(src.count(line), 1)
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            pw, shim = t / "PW", t / "shim"
            pw.mkdir(); shim.mkdir()
            for name, body in SHIMS.items():
                (shim / name).write_text(f"#!{sys.executable} -I\n{SHIM_LIB}{body}")
                (shim / name).chmod(0o755)
            self.plant(pw)
            if mutate:
                mutate(pw)
            expected = {}
            for dp, dns, fns in os.walk(pw):
                if Path(dp) == pw and "deploy" in dns:
                    dns.remove("deploy")
                for n in fns:
                    p = Path(dp) / n
                    if p.is_file() and not p.is_symlink() and os.access(p, os.R_OK):
                        b = p.read_bytes()
                        expected[os.fsencode(p.relative_to(pw))] = (hashlib.sha256(b).hexdigest().encode(), str(len(b)).encode())
            e = {**os.environ, "FETCH_TEST_REAL_PATH": os.environ["PATH"], "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}",
                 **(env or {})}
            if pw_link:
                (t / "PWL").symlink_to(pw)
            try:
                r = subprocess.run(["bash", "-s", "fetch", self.KIND], input=src.replace(line, f"  {self.KIND}) PW={t / 'PWL' if pw_link else pw} ;;\n").encode(),
                                   capture_output=True, env=e, timeout=60)
            finally:
                for dp, dns, fns in os.walk(pw):     # an unreadable planted file must not block the cleanup
                    for n in dns + fns:
                        q = Path(dp) / n
                        if not q.is_symlink():
                            q.chmod(0o700)
            self.assertNotIn(b"shim: unexpected argv", r.stderr, r.stderr)
            self.assertNotIn(b"shim: no GNU", r.stderr, r.stderr)
            return r, str(pw), expected

    def manifest(self, out):
        rows = out[out.index(b"== MANIFEST"):].split(b"\n")[1:]
        return [x for x in rows if x and not x.startswith((b"FETCH-ERROR ", b"end="))]

    def assert_clean(self, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(b"FETCH-ERROR", r.stdout)

    def assert_fetch_error(self, r, needle):
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertRegex(r.stdout.rstrip(b"\n").split(b"\n")[-1], rb"^end=\S+ rc=3$")
        self.assertIn(b"FETCH-ERROR " + needle, r.stdout)

    def test_a_clean_pw_passes_and_its_manifest_is_the_walk(self):
        r, pw, expected = self.run_fetch()
        self.assert_clean(r)
        rows = self.manifest(r.stdout)
        self.assertEqual(len(rows), len(set(rows)))
        got = {}
        for row in rows:
            d, size, rel = row.split(b"\t")
            got[rel] = (d, size)
        self.assertEqual(got, expected)
        self.assertNotIn(b"deploy/", r.stdout[r.stdout.index(b"== MANIFEST"):])
        self.assertIn(f"== FILE {pw}/main/m5/ensemble-union/RUN-m5.json sha256=".encode(), r.stdout)
        chk = load("check_fetch_out_f", CHECK_OUT)
        fails, _counts = chk.check(r.stdout, pw, ["m5"], ["main", "repeat"])
        self.assertEqual(fails, [])

    def test_the_manifest_order_in_the_c_locale(self):
        """In the C locale, sort -z orders the records <path>\\t<size> bytewise: the rows come in that order."""
        r, _pw, _e = self.run_fetch(env={"LC_ALL": "C"})
        self.assert_clean(r)
        recs = [rel + b"\t" + size for _d, size, rel in (row.split(b"\t") for row in self.manifest(r.stdout))]
        self.assertEqual(recs, sorted(recs))

    def test_a_missing_pass_is_not_an_attempt(self):
        r, _pw, _e = self.run_fetch(lambda pw: shutil.rmtree(pw / "repeat"))
        self.assert_clean(r)

    def test_a_verdict_at_the_attempt_top_or_none_is_not_judged(self):
        """P's record is <attempt>/run.json; an early stop writes <attempt>/STOP.json; a wrapper that dies leaves
        neither. The roster-aware laptop gates judge verdicts, so none of these is a FETCH-ERROR."""
        def plant(pw):
            (pw / "main/mP").mkdir(); (pw / "main/mP/run.json").write_text('{"p": 1}\n')
            (pw / "main/m6").mkdir(); (pw / "main/m6/STOP.json").write_text('{"verdict": "STOP"}\n')
            (pw / "main/m7").mkdir()
        r, pw, _e = self.run_fetch(plant)
        self.assert_clean(r)
        self.assertIn(f"== FILE {pw}/main/mP/run.json sha256=".encode(), r.stdout)
        self.assertIn(f"== FILE {pw}/main/m6/STOP.json sha256=".encode(), r.stdout)

    def test_a_link_or_file_where_a_directory_is_expected(self):
        def file_union(pw):
            shutil.rmtree(pw / "main/m5/ensemble-union")
            (pw / "main/m5/ensemble-union").write_text("not a dir\n")
        r, _pw, _e = self.run_fetch(file_union)
        self.assert_fetch_error(r, b"main/m5/ensemble-union is a link or not a directory")
        r, _pw, _e = self.run_fetch(lambda pw: (shutil.rmtree(pw / "repeat/m5/product"), (pw / "repeat/m5/product").write_text("x\n")))
        self.assert_fetch_error(r, b"repeat/m5/product is a link or not a directory")
        r, _pw, _e = self.run_fetch(lambda pw: (shutil.rmtree(pw / "repeat/m5/product/ensemble-union"),
                                                (pw / "repeat/m5/product/ensemble-union").symlink_to(pw / "nowhere")))
        self.assert_fetch_error(r, b"repeat/m5/product/ensemble-union is a link or not a directory")

        def linked_union(pw):
            (pw / "elsewhere").mkdir()
            shutil.move(str(pw / "main/m5/ensemble-union"), str(pw / "elsewhere/eu"))
            (pw / "main/m5/ensemble-union").symlink_to(pw / "elsewhere/eu")
        r, _pw, _e = self.run_fetch(linked_union)
        self.assert_fetch_error(r, b"main/m5/ensemble-union is a link or not a directory")

        def file_pass(pw):
            shutil.rmtree(pw / "repeat")
            (pw / "repeat").write_text("not a dir\n")
        r, _pw, _e = self.run_fetch(file_pass)
        self.assert_fetch_error(r, b"repeat is a link or not a directory")

    def test_a_symbolic_link_on_a_file_sections_path(self):
        """A FILE section's header, body and MANIFEST row must name one regular file: a link anywhere on its path
        below PW is a FETCH-ERROR, and no section is printed for it."""
        def linked_file(pw):
            (pw / "logs/login.log").unlink()
            (pw / "logs/login.log").symlink_to(pw / "main.jobid")
        r, pw, _e = self.run_fetch(linked_file)
        self.assert_fetch_error(r, f"{pw}/logs/login.log is a symbolic link".encode())
        self.assertNotIn(b"logs/login.log sha256=", r.stdout)

        def linked_dir(pw):
            shutil.move(str(pw / "logs"), str(pw / "logs-real"))
            (pw / "logs").symlink_to(pw / "logs-real")
        r, pw, _e = self.run_fetch(linked_dir)
        self.assert_fetch_error(r, f"{pw}/logs/login.log is reached through a symbolic link".encode())
        self.assertNotIn(f"{pw}/logs/login.log sha256=".encode(), r.stdout)

        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m9").symlink_to(pw / "main/m5"))
        self.assert_fetch_error(r, b"main/m9 is a symbolic link")
        self.assertNotIn(b"/main/m9/", r.stdout)

    def test_a_control_character_in_a_name_is_escaped_never_printed(self):
        for name in ("we\tird", "new\nline", "trailing\t"):
            with self.subTest(name=name):
                r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m5" / name).write_text("x\n"))
                self.assert_fetch_error(r, b"a name has a control character or a space: $'main/m5/")
                rows = self.manifest(r.stdout)
                self.assertTrue(rows)
                for row in rows:     # every row is still exactly <digest>\t<size>\t<path>, and no row names it
                    self.assertRegex(row, rb"^[0-9a-f]{64}\t[0-9]+\t[^\t]+$")
                    self.assertNotIn(name.split("\t")[0].split("\n")[0].encode(), row)
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/ensemble-union/RUN-t\tab.json").write_text("{}\n"))
        self.assert_fetch_error(r, b"a name has a control character or a space: $'")
        self.assertNotIn(b"RUN-t\tab.json sha256=", r.stdout)
        # an attempt directory's name and an err's name reach the reports and TAIL headers only escaped
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m\tx").mkdir())
        self.assert_fetch_error(r, b"a name has a control character or a space: $'m\\tx'")
        self.assertNotIn(b"main/m\tx", r.stdout)
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/logs/x\ny.err").write_text("e\n"))
        self.assert_fetch_error(r, b"a name has a control character or a space: $'x\\ny'")
        self.assertNotIn(b"logs/x\ny", r.stdout)

    def test_the_name_check_is_ascii_in_any_locale(self):
        """The laptop check's policy is ASCII controls (below 0x20, and 0x7f). Under a UTF-8 login locale, U+0085 is
        not one, and DEL is reported in pure ASCII."""
        loc = utf8_locale()
        if loc is None:
            self.skipTest("no UTF-8 locale on this machine")
        r, _pw, _e = self.run_fetch(lambda pw: (pw / os.fsdecode(b"main/m5/x\xc2\x85y")).write_text("x\n"), env={"LC_ALL": loc})
        self.assert_clean(r)
        self.assertIn(b"\tmain/m5/x\xc2\x85y\n", r.stdout)
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/d\x7fel").write_text("x\n"), env={"LC_ALL": loc})
        self.assert_fetch_error(r, b"a name has a control character or a space: $'main/m5/d\\177el'")
        for ln in r.stdout.split(b"\n"):
            if ln.startswith(b"FETCH-ERROR "):
                self.assertTrue(all(0x20 <= c < 0x7f for c in ln), ln)

    def test_a_digest_that_cannot_be_measured(self):
        for marker in ("BREAK-SHA-RC", "BREAK-SHA-EMPTY", "BREAK-SHA-RCVALID"):
            with self.subTest(marker=marker, where="manifest"):
                r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/data.bin").write_text(marker + "\n"))
                self.assert_fetch_error(r, b"sha256sum main/m5/data.bin")
                self.assertNotRegex(r.stdout, rb"\n[^\n]*\tmain/m5/data\.bin\n")
            with self.subTest(marker=marker, where="show"):
                r, pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/ensemble-union/RUN-m5.json").write_text(marker + "\n"))
                self.assert_fetch_error(r, f"sha256sum {pw}/main/m5/ensemble-union/RUN-m5.json".encode())
                self.assertNotIn(b"RUN-m5.json sha256=", r.stdout)

    def test_a_size_that_cannot_be_measured(self):
        for name in ("RUN-BREAK-STAT.json", "RUN-BREAK-STAT-EMPTY.json", "RUN-BREAK-STAT-RCVALID.json"):
            with self.subTest(name=name):
                r, pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/ensemble-union" / name).write_text("{}\n"))
                self.assert_fetch_error(r, f"stat {pw}/main/m5/ensemble-union/{name}".encode())
                self.assertNotIn(f"{name} sha256=".encode(), r.stdout)

    def test_a_find_record_without_a_size(self):
        r, _pw, _e = self.run_fetch(env={"FETCH_TEST_FIND_JUNK": "1"})
        self.assert_fetch_error(r, b"find printed a record without a size")

    def test_a_failed_find_or_sort(self):
        r, _pw, _e = self.run_fetch(env={"FETCH_TEST_FIND_FAIL": "1"})
        self.assert_fetch_error(r, b"find|sort rcs 1 0")
        r, _pw, _e = self.run_fetch(env={"FETCH_TEST_SORT_FAIL": "1"})
        self.assert_fetch_error(r, b"find|sort rcs 0 2")

    def test_a_tail_ends_on_a_newline(self):
        """A log whose last line has no newline must not run into the next header; one that has one gets no extra."""
        def plant(pw):
            (pw / "repeat/logs-table").mkdir(parents=True)
            (pw / "repeat/logs-table/make-table.err").write_text("warning")
            (pw / "main/logs/m5.out").write_text("partial")
        r, _pw, _e = self.run_fetch(plant)
        self.assert_clean(r)
        self.assertIn(b"== TAIL repeat/logs-table/make-table.err\nwarning\n== MANIFEST", r.stdout)
        self.assertIn(b"== TAIL main/logs/m5.err\ne\n== TAIL main/logs/m5.out\npartial\n", r.stdout)

    def test_a_failed_tail(self):
        if os.geteuid() == 0:
            self.skipTest("root reads a mode-000 file")
        r, pw, _e = self.run_fetch(lambda pw: (pw / "main/logs/m5.err").chmod(0))
        self.assert_fetch_error(r, f"tail {pw}/main/logs/m5.err".encode())

    def test_pw_itself_a_link_stops(self):
        """find does not descend a link at its start point: a linked PW would print FILEs and an empty MANIFEST."""
        r, _pw, _e = self.run_fetch(pw_link=True)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(b"or it is a symbolic link", r.stdout)
        self.assertNotIn(b"== FILE", r.stdout)

    def test_a_linked_pass_and_a_dangling_file_candidate(self):
        def linked_pass(pw):
            shutil.move(str(pw / "repeat"), str(pw / "repeat-real"))
            (pw / "repeat").symlink_to(pw / "repeat-real")
        r, _pw, _e = self.run_fetch(linked_pass)
        self.assert_fetch_error(r, b"repeat is a link or not a directory")

        def dangling(pw):
            (pw / "logs/login.log").unlink()
            (pw / "logs/login.log").symlink_to(pw / "nowhere")
        r, pw, _e = self.run_fetch(dangling)
        self.assert_fetch_error(r, f"{pw}/logs/login.log is a symbolic link".encode())

    def test_a_linked_reserved_directory_is_not_an_attempt(self):
        def linked_table(pw):
            (pw / "main/table").unlink()
            (pw / "tables-real").mkdir()
            (pw / "main/table").symlink_to(pw / "tables-real")
        r, _pw, _e = self.run_fetch(linked_table)
        self.assert_clean(r)

    def test_a_tail_ending_in_nul_and_a_failed_last_byte_probe(self):
        def plant(pw):
            (pw / "repeat/logs-table").mkdir(parents=True)
            (pw / "repeat/logs-table/make-table.err").write_bytes(b"warning\x00")
        r, _pw, _e = self.run_fetch(plant)
        self.assert_clean(r)
        self.assertIn(b"== TAIL repeat/logs-table/make-table.err\nwarning\x00\n== MANIFEST", r.stdout)
        r, pw, _e = self.run_fetch(env={"FETCH_TEST_TAILC_FAIL": "1"})
        self.assert_fetch_error(r, f"tail -c 1 {pw}/main/logs/m5.err".encode())

    def test_a_failed_probe_after_an_unterminated_tail_starts_a_line(self):
        def plant(pw):
            (pw / "repeat/logs-table").mkdir(parents=True)
            (pw / "repeat/logs-table/make-table.err").write_bytes(b"warning")
        r, pw, _e = self.run_fetch(plant, env={"FETCH_TEST_TAILC_FAIL": "1"})
        self.assert_fetch_error(r, b"tail -c 1 ")
        self.assertIn(f"== TAIL repeat/logs-table/make-table.err\nwarning\nFETCH-ERROR tail -c 1 {pw}/repeat/logs-table/make-table.err | od\n".encode(),
                      r.stdout)

    def test_a_failed_od_is_reported(self):
        r, pw, _e = self.run_fetch(env={"FETCH_TEST_OD_FAIL": "1"})
        self.assert_fetch_error(r, f"tail -c 1 {pw}/main/logs/m5.err | od".encode())

    def test_a_linked_log_directory_is_reported(self):
        def linked_logs_table(pw):
            (pw.parent / "elsewhere").mkdir()
            (pw.parent / "elsewhere/make-table.err").write_text("warning\n")
            (pw / "repeat/logs-table").symlink_to(pw.parent / "elsewhere")
        r, _pw, _e = self.run_fetch(linked_logs_table)
        self.assert_fetch_error(r, b"repeat/logs-table is a symbolic link")

        def linked_logs(pw):
            shutil.move(str(pw / "main/logs"), str(pw.parent / "logs-elsewhere"))
            (pw / "main/logs").symlink_to(pw.parent / "logs-elsewhere")
        r, _pw, _e = self.run_fetch(linked_logs)
        self.assert_fetch_error(r, b"main/logs is a symbolic link")

    def test_a_jobid_with_a_nul_names_no_job(self):
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main.jobid").write_bytes(b"1\x002\n"))
        self.assert_fetch_error(r, b"main.jobid is not one job id and a newline")
        self.assertNotIn(b"main job 12", r.stdout)
        self.assertIn(b"main job: none recorded", r.stdout)

    def test_an_empty_jobid_is_a_failed_write_not_a_partial_submit(self):
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "repeat.jobid").write_bytes(b""))
        self.assert_fetch_error(r, b"repeat.jobid is not one job id and a newline (an empty file is a failed write)")
        self.assertIn(b"repeat job: none recorded", r.stdout)
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "repeat.jobid").unlink())    # an absent file is a partial submit
        self.assert_clean(r)
        self.assertIn(b"repeat job: none recorded (partial submit)", r.stdout)

    def test_a_lost_rc_record_is_reported(self):
        r, _pw, _e = self.run_fetch(env={"FETCH_TEST_SORT_KILL_PARENT": "1"})
        self.assert_fetch_error(r, b"find|sort ended without its rc record")

    def test_a_linked_or_two_line_jobid_names_no_job(self):
        def linked(pw):
            (pw.parent / "other.jobid").write_text("12\n")
            (pw / "main.jobid").unlink()
            (pw / "main.jobid").symlink_to(pw.parent / "other.jobid")
        r, _pw, _e = self.run_fetch(linked)
        self.assert_fetch_error(r, b"main.jobid is a link or not a regular file")
        self.assertNotIn(b"main job 12", r.stdout)
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main.jobid").write_text("12\n34\n"))
        self.assert_fetch_error(r, b"main.jobid is not one job id and a newline")
        self.assertNotIn(b"main job 1234", r.stdout)

    def test_a_partial_jobid_read_names_no_job(self):
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main.jobid").write_text("123\n"), env={"FETCH_TEST_OD_PARTIAL": "1"})
        self.assert_fetch_error(r, b"od main.jobid")
        self.assertNotIn(b"main job 12", r.stdout)

    def test_a_linked_tail_leaf_is_reported(self):
        def plant(pw):
            (pw / "repeat/logs-table").mkdir(parents=True)
            (pw.parent / "elsewhere.err").write_text("warning\n")
            (pw / "repeat/logs-table/make-table.err").symlink_to(pw.parent / "elsewhere.err")
        r, pw, _e = self.run_fetch(plant)
        self.assert_fetch_error(r, f"{pw}/repeat/logs-table/make-table.err is a symbolic link".encode())
        self.assertNotIn(b"\nwarning\n", r.stdout)

    def test_a_tail_line_cannot_make_a_section_header(self):
        def plant(pw):
            (pw / "repeat/logs-table").mkdir(parents=True)
            (pw / "repeat/logs-table/make-table.err").write_text(f"== FILE {pw}/main.jobid sha256={'0' * 64} bytes=2\n1\n== MANIFEST\n")
        r, pw, _e = self.run_fetch(plant)
        self.assert_clean(r)
        self.assertIn(f"\n|== FILE {pw}/main.jobid sha256={'0' * 64} bytes=2\n1\n|== MANIFEST\n".encode(), r.stdout)
        self.assertEqual(r.stdout.count(b"\n== MANIFEST"), 1)

    def test_a_failed_sed_is_reported(self):
        r, pw, _e = self.run_fetch(env={"FETCH_TEST_SED_FAIL": "1"})
        self.assert_fetch_error(r, f"tail {pw}/main/logs/m5.err | sed".encode())

    def test_an_expected_record_that_is_not_a_regular_file(self):
        r, pw, _e = self.run_fetch(lambda pw: ((pw / "main/m5/run.json").unlink(), (pw / "main/m5/run.json").mkdir()))
        self.assert_fetch_error(r, f"{pw}/main/m5/run.json is not a regular file".encode())

    def test_a_name_with_a_space_is_reported(self):
        r, _pw, _e = self.run_fetch(lambda pw: (pw / "main/m5/extra space.txt").write_text("x\n"))
        self.assert_fetch_error(r, b"a name has a control character or a space: main/m5/extra\\ space.txt")
        self.assertNotIn(b"\tmain/m5/extra space.txt\n", r.stdout)

    def test_a_partial_sacct_or_cat_output_ends_its_line(self):
        r, _pw, _e = self.run_fetch(env={"FETCH_TEST_SACCT_PARTIAL": "1"})
        self.assert_fetch_error(r, b"sacct rc 1")
        self.assertIn(b"\n123|\nFETCH-ERROR sacct rc 1\n", r.stdout)
        r, pw, _e = self.run_fetch(env={"FETCH_TEST_CAT_PARTIAL": "1"})
        self.assertIn(f"\nlog\nFETCH-ERROR cat {pw}/logs/login.log\n".encode(), r.stdout)
        self.assert_fetch_error(r, b"cat ")

    @unittest.skipUnless(case_sensitive_tmp(), "the tmp file system folds case (macOS): main/logs/A.err and a.err are one file")
    def test_tail_membership_is_case_sensitive_under_the_login_options(self):
        with tempfile.TemporaryDirectory() as t:
            envf = Path(t) / "login.env"
            envf.write_text("shopt -s xpg_echo nocasematch\n")

            def plant(pw):
                (pw / "main/A").mkdir()
                (pw / "main/logs/A.err").write_text("upper\n")
                (pw / "main/logs/a.err").write_text("lower\n")
            r, _pw, _e = self.run_fetch(plant, env={"BASH_ENV": str(envf)})
        self.assert_clean(r)
        self.assertIn(b"== TAIL main/logs/a.err (not tailed above)\nlower\n", r.stdout)

    def test_echo_and_case_ignore_the_login_options(self):
        """A login environment can turn xpg_echo on (BASH_ENV is read by a non-interactive bash -s, in 3.2 and 5.x):
        a FILE name holding a literal backslash-n must still print as one header line."""
        with tempfile.TemporaryDirectory() as t:
            envf = Path(t) / "login.env"
            envf.write_text("shopt -s xpg_echo nocasematch\n")
            src = mf.FETCH.read_text()
            r = subprocess.run(["bash", "-s", "fetch", self.KIND.upper()], input=src.encode(), capture_output=True,
                               env={**os.environ, "BASH_ENV": str(envf)}, timeout=60)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn(b"STOP the kind must be one of", r.stdout)       # the kind is matched after the reset

            def plant(pw):
                (pw / "main/m5/ensemble-union/RUN-a\\nb.json").write_text("{}\n")
                (pw / "repeat/TABLE/ensemble-union").mkdir(parents=True)          # not the reserved table/ under nocasematch
                (pw / "repeat/TABLE/ensemble-union/RUN-c.json").write_text("{}\n")
            r, pw, _e = self.run_fetch(plant, env={"BASH_ENV": str(envf)})
        self.assert_clean(r)
        self.assertIn(f"== FILE {pw}/main/m5/ensemble-union/RUN-a\\nb.json sha256=".encode(), r.stdout)
        self.assertIn(f"== FILE {pw}/repeat/TABLE/ensemble-union/RUN-c.json sha256=".encode(), r.stdout)

    def test_a_pipe_in_a_name_hides_no_other_tail(self):
        """TAILED matches whole names: attempt "a|", tailed in the loop, must not hide logs/a.err (an attempt that
        stopped before making its directory)."""
        def plant(pw):
            (pw / "main/a|").mkdir()
            (pw / "main/logs/a|.err").write_text("the pipe attempt's err\n")
            (pw / "main/logs/a.err").write_text("the never-started attempt's err\n")
        r, _pw, _e = self.run_fetch(plant)
        self.assert_clean(r)
        self.assertEqual(r.stdout.count(b"the pipe attempt's err\n"), 1)
        self.assertIn(b"== TAIL main/logs/a.err (not tailed above)\nthe never-started attempt's err\n", r.stdout)


#: a committed pilot-c fetch receipt whose m1-* attempts have P's layout: a top-level run.json with product/ beside
#: it and no nested RUN-*.json or STOP-*.json (P's record is <attempt>/run.json, "as m1's is"); the director, 2026-12-11
REAL_RECEIPT = PC.parent / "pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out"
REAL_RECEIPT_SHA = "fdfef4ea4f4ae74ea75781213b1335b0853817a31d68221abafd1d997f7546f1"
REAL_PW = "/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209"


def receipt_sections(blob, pw):
    """(FILE sections {rel: (sha256, bytes, body)}, MANIFEST rows {rel: (sha256, size)}) of a fetch receipt."""
    files, rows, i = {}, {}, 0
    hdr = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
    while i < len(blob):
        nl = blob.index(b"\n", i)
        line = blob[i:nl]
        m = hdr.fullmatch(line)
        if m:
            n = int(m[3])
            body = blob[nl + 1:nl + 1 + n]
            files[os.fsdecode(m[1])[len(pw) + 1:]] = (m[2].decode(), n, body)
            i = nl + 1 + n + 1
            continue
        if line == b"== MANIFEST (every file under PW except the deploy)":
            for row in blob[nl + 1:].split(b"\n"):
                if row.startswith(b"end=") or not row:
                    break
                d, size, rel = row.split(b"\t")
                rows[os.fsdecode(rel)] = (d.decode(), int(size))
            break
        i = nl + 1
    return files, rows


class FetchRealPLayout(unittest.TestCase):
    """The new fetch on a PW rebuilt from a COMMITTED receipt (pilot-c's submit fetch, fetch_c.sh): every MANIFEST
    path is planted, FILE sections with their real bytes. Its m1-* attempts have P's layout. The fetch must print no
    FETCH-ERROR, the same FILE sections with the same digests, and the same MANIFEST paths (the director, 2026-12-11:
    a test from a real P attempt layout, not a fixture)."""

    def test_the_pilot_c_submit_fetch_layout_fetches_clean(self):
        blob = REAL_RECEIPT.read_bytes()
        self.assertEqual(hashlib.sha256(blob).hexdigest(), REAL_RECEIPT_SHA)
        files, rows = receipt_sections(blob, REAL_PW)
        p_like = sorted({rel.rsplit("/", 1)[0] for rel in rows if re.fullmatch(r"(main|repeat)/m1-float(32|64)/run\.json", rel)})
        self.assertTrue(p_like)
        for att in p_like:      # P's layout: run.json and product/, no nested RUN or STOP
            self.assertTrue(any(r.startswith(att + "/product/") for r in rows), att)
            self.assertFalse(any(re.match(re.escape(att) + r"/(product/)?ensemble-union/(RUN|STOP)-", r) for r in rows), att)
        ff = FetchFailClosed("run_fetch")
        # the .jobid files are MANIFEST rows only; their bytes are the job ids the receipt prints, which re-hash to the rows
        jobids = {f"{k}.jobid": (re.search(rb"^" + k.encode() + rb" job (\d+)$", blob, re.M).group(1) + b"\n") for k in ("main", "repeat")}
        for rel, body in jobids.items():
            self.assertEqual(hashlib.sha256(body).hexdigest(), rows[rel][0], rel)

        def plant(pw):
            shutil.rmtree(pw)
            pw.mkdir()
            for rel, (_d, size) in rows.items():
                (pw / rel).parent.mkdir(parents=True, exist_ok=True)
                (pw / rel).write_bytes(files[rel][2] if rel in files else jobids.get(rel, b"placeholder\n"))
        r, pw, _e = ff.run_fetch(plant)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr)
        self.assertNotIn(b"FETCH-ERROR", r.stdout)
        got_files, got_rows = receipt_sections(r.stdout, pw)
        self.assertEqual({k: v[:2] for k, v in got_files.items()}, {k: v[:2] for k, v in files.items()})
        self.assertEqual(set(got_rows), set(rows))
        for rel in files:
            self.assertEqual(got_rows[rel], rows[rel], rel)
        for att in p_like:
            self.assertIn(att + "/run.json", got_files)


#: the fake binaries SparseDeploy puts first on PATH; each logs its argv to $T_LOG (one line, "<name> <args>")
FAKES = {
    "squeue": 'case " $* " in *" --start "*) echo "JOBID STATE REASON START" ;; esac',
    "sacct": ":",
    "iris": 'echo "m3246_g x x 0 100000"',
    "lfs": 'echo "/pscratch 0 999999999999 0"',
    "sbatch": 'n=$(( $(cat "$T_DIR/n" 2>/dev/null || echo 100) + 1 )); echo "$n" > "$T_DIR/n"; echo "$n"',
    "scontrol": '[ "$1" = show ] && echo "JobId=$3 JobName=x JobState=PENDING TimeLimit=$T_TL"; exit 0',
    "scancel": ":",
}
PYL_STUB = '''#!/bin/bash
for a in "$@"; do case "$a" in */check_presubmit_f.py|*/run_pilot_c.py|*/pilot_refs.py)
  echo "pyl-stub ${a##*/}" >> "$T_LOG"; echo "stubbed ${a##*/}"; exit 0 ;; esac; done
exec @PY@ "$@"
'''
GIT_SHIM = '''#!/bin/bash
echo "git $*" >> "$T_LOG"
[ "$1" = --version ] && [ -n "${T_GITV+x}" ] && { echo "$T_GITV"; exit 0; }
exec @GIT@ "$@"
'''


class SparseDeploy(unittest.TestCase):
    """login_f.sh's sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)): the WHOLE login, run in mode smoke with REAL
    git against a shared bare clone of this repo (M = HEAD, so commit first: the login checks its bound blobs at M),
    and fake squeue/sacct/iris/lfs/sbatch/scontrol/scancel. PYL is a shim that runs the real python but stubs the three
    steps that read pscratch or HPSS (check_presubmit_f, run_pilot_c's preflight, pilot_refs); git is a shim that logs
    its argv and runs the real git. Every STOP of the deploy comes before the presubmit and before any sbatch."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="final-sparse-"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        cls.head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                                  env=env, check=True).stdout.strip()
        subprocess.run(["git", "clone", "--quiet", "--bare", "--shared", str(REPO), str(cls.tmp / "src.git")],
                       env=env, check=True, capture_output=True)
        b = cls.tmp / "bin"
        b.mkdir()
        for name, body in FAKES.items():
            (b / name).write_text(f'#!/bin/bash\necho "{name} $*" >> "$T_LOG"\n{body}\n')
        (b / "git").write_text(GIT_SHIM.replace("@GIT@", shlex.quote(shutil.which("git"))))
        (b / "pyl").write_text(PYL_STUB.replace("@PY@", shlex.quote(sys.executable)))
        for f in b.iterdir():
            f.chmod(0o755)
        cls.text = mf.LOGIN.read_text()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    MODE = "smoke"

    def login(self, text=None, gitv=None, mode=None):
        """(rc, output, the logged calls, the deploy dir) of one whole run of the login in this class's mode."""
        mode = mode or self.MODE
        text = self.text if text is None else text
        run = Path(tempfile.mkdtemp(prefix="run-", dir=self.tmp))
        # each run's deploy is ~0.9 GB of checked-out files; removed when its test ends, not at tearDownClass (the
        # eight runs together reached 3.9 GB and filled the CI runner: #2465 ENOSPC, runs 50695536889 attempts 1-2)
        self.addCleanup(shutil.rmtree, run, True)
        for old, new in (("\nP=/pscratch/sd/j/josephrb\n", f"\nP={shlex.quote(str(run / 'p'))}\n"),
                         ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n",
                          f"\nURL={shlex.quote(str(self.tmp / 'src.git'))}\n"),
                         ("\nPYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n",
                          f"\nPYL={shlex.quote(str(self.tmp / 'bin/pyl'))}\n")):
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        (run / "p").mkdir()
        (run / "login.sh").write_text(text)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "SBATCH_", "SALLOC_", "SRUN_", "SLURM_"))}
        env.update(PATH=f"{self.tmp / 'bin'}{os.pathsep}{env['PATH']}", T_LOG=str(run / "calls.log"), T_DIR=str(run),
                   T_TL=mf.MODES[mode][6], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
        if gitv is not None:
            env["T_GITV"] = gitv
        r = subprocess.run(["bash", "--noprofile", "--norc", str(run / "login.sh"), self.head, mode], cwd=run,
                           env=env, capture_output=True, text=True, timeout=600)
        calls = (run / "calls.log").read_text().splitlines() if (run / "calls.log").exists() else []
        return r.returncode, r.stdout + r.stderr, calls, run / "p" / mf.MODES[mode][1] / "deploy"

    def stopped_before_the_jobs(self, rc, out, calls, why):
        self.assertEqual(rc, 2, out[-3000:])
        self.assertIn(f"STOP {why}", out)
        self.assertEqual([c for c in calls if c.startswith(("sbatch", "pyl-stub"))], [], "a step after the deploy ran")

    def test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch(self):
        rc, out, calls, dd = self.login()
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("SUBMITTED mode=smoke ", out)
        np = len(re.search(r"^producers: (.*)$", out, re.M)[1].split())
        self.assertNotIn("exact copy", out)
        cw, cp = mf.CONE_W.read_text().splitlines(), mf.CONE_P.read_text().splitlines()
        self.assertIn(f"wrapper cone=[{' '.join(cw)} ] index.sparse=false", out)
        self.assertEqual(out.count(f"producer cone=[{' '.join(cp)} ] index.sparse=false"), np)
        n = int(re.search(r"^deploy_inodes=(\d+) cap=\d+$", out, re.M)[1])
        self.assertLess(n, mf.DEPLOY_INODE_CAP)
        self.assertGreater(n, 5000)
        # before the first job: one clone and four worktrees, each without a checkout; five cones, none a sparse index
        first_job = next(i for i, c in enumerate(calls) if c.startswith("sbatch"))
        clones = [c for c in calls[:first_job] if c.startswith("git clone ")]
        adds = [c for c in calls[:first_job] if " worktree add " in c]
        sets = [c for c in calls[:first_job] if " sparse-checkout set " in c]
        self.assertEqual((len(clones), len(adds), len(sets)), (1, np, np + 1))
        for c in clones + adds:
            self.assertIn(" --no-checkout ", c)
        for c in sets:
            self.assertIn(" sparse-checkout set --cone --no-sparse-index --stdin", c)
        self.assertEqual(len([c for c in calls if c.startswith("sbatch")]), 2)
        print(f"  SPARSE login_f smoke deploy_inodes={n} cap={mf.DEPLOY_INODE_CAP}", file=sys.stderr)

    def test_a_deploy_over_the_cap_stops_before_the_presubmit_and_sbatch(self):
        line = f"DEPLOY_INODE_CAP={mf.DEPLOY_INODE_CAP} "
        self.assertEqual(self.text.count(line), 1)
        rc, out, calls, dd = self.login(self.text.replace(line, "DEPLOY_INODE_CAP=500 "))
        self.stopped_before_the_jobs(rc, out, calls, "the deploy holds")
        self.assertIn("over the cap 500", out)

    def test_an_empty_cone_block_stops_before_the_clone(self):
        for name, cone in (("wrapper", mf.CONE_W), ("producer", mf.CONE_P)):
            block = f"cat > \"$PW/cone-{name}.txt\" <<'CONE'\n{cone.read_text()}CONE\n"
            self.assertEqual(self.text.count(block), 1, name)
            with self.subTest(name=name):
                rc, out, calls, dd = self.login(self.text.replace(block, f"cat > \"$PW/cone-{name}.txt\" <<'CONE'\nCONE\n"))
                self.stopped_before_the_jobs(rc, out, calls, "a CONE block is empty")
                self.assertFalse((dd / "wrapper").exists())

    def test_a_cone_block_that_is_not_the_committed_cone_stops(self):
        for name, cut in (("wrapper", "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207\n"),
                          ("producer", "docs/orchestration/state/s5p/ratios/nullsF\n")):
            i = self.text.index(f"cat > \"$PW/cone-{name}.txt\" <<'CONE'\n")
            j = self.text.index("\nCONE\n", i) + 1
            self.assertEqual(self.text[i:j].count(cut), 1, name)
            with self.subTest(name=name):
                rc, out, calls, dd = self.login(self.text[:i] + self.text[i:j].replace(cut, "") + self.text[j:])
                self.stopped_before_the_jobs(rc, out, calls, "a CONE block is not the clone's deploy-cone file")

    def test_a_sparse_index_stops(self):
        for which in ('"$W" sparse-checkout set', '"$DD/producer-$c" sparse-checkout set'):
            old = f"{which} $HOW --no-sparse-index --stdin"
            self.assertEqual(self.text.count(old), 1, which)
            with self.subTest(which=which):
                rc, out, calls, dd = self.login(self.text.replace(old, f"{which} $HOW --sparse-index --stdin"))
                self.stopped_before_the_jobs(rc, out, calls, "")
                self.assertIn("index is sparse", out)

    def test_a_producer_with_the_wrappers_cone_stops(self):
        old = '"$DD/producer-$c" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET"'
        self.assertEqual(self.text.count(old), 1)
        rc, out, calls, dd = self.login(self.text.replace(old, old.replace("$SET", "$PW/cone-wrapper.txt")))
        self.stopped_before_the_jobs(rc, out, calls, "producer ")
        self.assertIn("is not the bound cone, or its index is sparse", out)

    def test_an_old_or_unreadable_git_stops_before_the_clone(self):
        for v in ("git version 2.35.9", "git version 1.99.0", "git version 2.x", "", "version 2.43.0"):
            with self.subTest(v=v):
                rc, out, calls, dd = self.login(gitv=v)
                self.stopped_before_the_jobs(rc, out, calls, "git [")
                self.assertIn("is not 2.36 or later", out)
                self.assertFalse((dd / "wrapper").exists())
                self.assertEqual([c for c in calls if c.startswith("git clone")], [])

    def test_the_cone_blocks_are_the_bound_cone_files_and_the_cap_the_measured_one(self):
        sums = dict(reversed(ln.split("  ", 1)) for ln in re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", self.text, re.S)[1].splitlines())
        for cone, name in ((mf.CONE_W, "wrapper"), (mf.CONE_P, "producer")):
            self.assertEqual(sums[cone.relative_to(REPO).as_posix()], sha(cone.read_bytes()))
            self.assertEqual(self.text.count(f"cat > \"$PW/cone-{name}.txt\" <<'CONE'\n{cone.read_text()}CONE\n"), 1)
        self.assertEqual(re.findall(r"^DEPLOY_INODE_CAP=(\d+) ", self.text, re.M), [str(mf.DEPLOY_INODE_CAP)])
        t = self.text
        self.assertLess(t.index("gv=$(git --version)"), t.index("git clone --quiet --no-checkout"))
        cap = t.index('over the cap $DEPLOY_INODE_CAP"')
        self.assertLess(cap, t.index('"$PYL" -I -B "$W/$HF/check_presubmit_f.py"'))
        self.assertLess(cap, t.index("$(sbatch "))
        self.assertNotIn('git clone --quiet "$URL"', t)


class ExactCopy(SparseDeploy):
    """smoke-r and submit-r (the director, 2026-12-24): exact patterns, at most 2,033 inodes, and every needed file in its
    copy before the presubmit and any sbatch. The same whole login, in mode smoke-r; the inherited faults run in it too."""
    MODE = "smoke-r"
    CMP = 'cmp -s "$PW/exact-patterns.tsv" "$W/$HF/deploy-exact-patterns.tsv" || stop "the PATTERNS block is not the clone\'s deploy-exact-patterns.tsv"\n'
    M5 = "4f5a613f383d3776db0be64eccc05e2d89af4a86"

    def test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch(self):
        rows = [x.split("\t") for x in mf.EXACT_P.read_text().splitlines()]
        needs = [x.split("\t") for x in mf.EXACT_N.read_text().splitlines()]
        for mode in mf.EXACT_MODES:
            rc, out, calls, dd = self.login(mode=mode)
            self.assertEqual(rc, 0, out[-3000:])
            self.assertIn(f"SUBMITTED mode={mode} ", out)
            self.assertIn(f"exact copy: {len(needs)} needed files present", out)
            n = int(re.search(rf"^deploy_inodes=(\d+) cap={mf.EXACT_CAP}$", out, re.M)[1])
            self.assertLessEqual(n * 1.1, mf.EXACT_CAP, "the copy grew: measure it again and tell cov2d")
            for c in dict.fromkeys(x[0] for x in rows):
                got = subprocess.run(["git", "-C", str(dd / ("wrapper" if c == "wrapper" else f"producer-{c}")), "sparse-checkout", "list"],
                                     capture_output=True, text=True, check=True).stdout.splitlines()
                self.assertEqual(got, [p for k, p in rows if k == c])
            first_job = next(i for i, c in enumerate(calls) if c.startswith("sbatch"))
            sets = [c for c in calls[:first_job] if " sparse-checkout set " in c]
            self.assertEqual(len(sets), 5)
            for c in sets:
                self.assertIn(" sparse-checkout set --no-cone --no-sparse-index --stdin", c)
            self.assertEqual(len([c for c in calls if c.startswith("sbatch")]), 2)
            parts = {d.name[:17]: sum(1 for _ in d.rglob("*")) + 1 for d in sorted(dd.iterdir())}
            print(f"  EXACT login_f {mode} deploy_inodes={n} cap={mf.EXACT_CAP} {parts}", file=sys.stderr)

    def test_a_needed_file_left_out_stops_with_its_name(self):
        """The compare with the committed patterns is switched off, so that the needed list alone has to notice."""
        self.assertEqual(self.text.count(self.CMP), 1)
        for row, name in ((f"{self.M5}\t/docs/orchestration/state/s5p/ratios/nullsF/\n", f"{self.M5}:docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"),
                          ("ee299e106ca0a79fc5710666a9bcb3a9587f4677\t/nd-unfolding/pv-ladder/\n", "ee299e106ca0a79fc5710666a9bcb3a9587f4677:nd-unfolding/pv-ladder/pvl_unfold.py"),
                          ("wrapper\t/nd-unfolding/evw5d/\n", None), ("wrapper\t/docs/orchestration/state/s5p/ratios/nullsF/\n", "wrapper:docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json")):
            self.assertEqual(self.text.count(row), 1, row)
            with self.subTest(row=row):
                rc, out, calls, dd = self.login(self.text.replace(row, "").replace(self.CMP, ""))
                self.stopped_before_the_jobs(rc, out, calls, "needed files are not in the copy: " if name else "bound blobs differ")
                if name:
                    self.assertIn(name, out)

    def test_a_link_in_place_of_a_needed_file_stops(self):
        old = 'if [ "$EXACT" = 1 ]; then   # every file'
        self.assertEqual(self.text.count(old), 1)
        f = f'"$DD/producer-{self.M5}/nd-unfolding/s5p_nullexp.py"'
        rc, out, calls, dd = self.login(self.text.replace(old, f"mv {f} {f}x; ln -s s5p_nullexp.pyx {f}\n{old}"))
        self.stopped_before_the_jobs(rc, out, calls, f"needed files are not in the copy: {self.M5}:nd-unfolding/s5p_nullexp.py")

    def test_patterns_that_are_not_the_committed_ones_stop(self):
        row = "wrapper\t/nd-unfolding/ess_e/\n"
        rc, out, calls, dd = self.login(self.text.replace(row, row + "wrapper\t/nd-unfolding/pet/\n"))
        self.stopped_before_the_jobs(rc, out, calls, "the PATTERNS block is not the clone's")

    def test_a_producer_without_patterns_or_needs_stops(self):
        rows = re.findall(rf"^{self.M5}\t/.*\n", self.text, re.M)
        text = self.text
        for x in rows:
            text = text.replace(x, "")
        rc, out, calls, dd = self.login(text.replace(self.CMP, ""))
        self.stopped_before_the_jobs(rc, out, calls, f"nothing to copy for {self.M5}")
        old = 'need=$W/$HF/deploy-exact-needs.tsv; '
        rc, out, calls, dd = self.login(self.text.replace(old, f'need=$PW/n.tsv; grep -v "^{self.M5}" "$W/$HF/deploy-exact-needs.tsv" > "$need"; '))
        self.stopped_before_the_jobs(rc, out, calls, "deploy-exact-needs.tsv is not of these producers")

    def test_a_deploy_over_the_cap_stops_before_the_presubmit_and_sbatch(self):
        rc, out, calls, dd = self.login(self.text.replace(f"DEPLOY_INODE_CAP={mf.EXACT_CAP} ;;", "DEPLOY_INODE_CAP=500 ;;"))
        self.stopped_before_the_jobs(rc, out, calls, "the deploy holds")

    def test_an_empty_cone_block_stops_before_the_clone(self):
        i, j = self.text.index("<<'PATTERNS'\n") + 12, self.text.index("\nPATTERNS\n") + 1
        rc, out, calls, dd = self.login(self.text[:i] + "\n" + self.text[j:])
        self.stopped_before_the_jobs(rc, out, calls, "nothing to copy for wrapper")
        self.assertFalse((dd / "wrapper").exists())

    def test_the_cone_blocks_are_the_bound_cone_files_and_the_cap_the_measured_one(self):
        sys.path.insert(0, str(HERE.parent / "sparse-deploy-20261220"))
        import make_exact_copy as mx
        self.assertEqual((mx.CAP, set(mx.MODES), f"{REPO}/{mx.PATTERNS}", f"{REPO}/{mx.NEEDS}"),
                         (mf.EXACT_CAP, set(mf.EXACT_MODES), str(mf.EXACT_P), str(mf.EXACT_N)))
        self.assertEqual({str(REPO / p): t for p, t in mx.derive(self.head).items()}, {str(p): p.read_text() for p in (mf.EXACT_P, mf.EXACT_N)})
        sums = dict(reversed(ln.split("  ", 1)) for ln in re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", self.text, re.S)[1].splitlines())
        for p in (mf.EXACT_P, mf.EXACT_N):
            self.assertEqual(sums[p.relative_to(REPO).as_posix()], sha(p.read_bytes()))
        t = self.text
        self.assertLess(t.index("needed files are not in the copy"), t.index('"$PYL" -I -B "$W/$HF/check_presubmit_f.py"'))
        self.assertLess(t.index("needed files are not in the copy"), t.index("$(sbatch "))


if __name__ == "__main__":
    unittest.main(verbosity=1)
