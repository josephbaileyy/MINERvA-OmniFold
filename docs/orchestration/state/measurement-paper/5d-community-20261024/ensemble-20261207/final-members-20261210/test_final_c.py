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
            "bkg_dump_sha256": mf.STAGED_SHA["lat_bkg"], **(meta_over or {})}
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
        self.assertEqual({m: (v[4], v[5], v[6]) for m, v in mf.MODES.items()},
                         {**{m: ("regular", "2.0", "01:00:00") for m in ("submit", "submit-p", "p-only")},
                          **{m: ("debug", "1.0", "00:30:00") for m in ("smoke", "smoke-p")}})
        self.assertEqual({m: v[7] for m, v in mf.MODES.items() if v[7]},
                         {"submit": ("smoke",), "submit-p": ("smoke", "smoke-p"), "p-only": ("smoke-p",)})


class Separable(unittest.TestCase):
    """Without the receipt: submit and smoke load; the P modes have no tables and STOP at login."""

    def test_submit_and_smoke_load_without_p(self):
        login = mf.LOGIN.read_text()
        for mode in ("submit", "smoke"):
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

        def perturbed(*a):
            child, rec, out = old(*a)
            i = child.index("--estimator-seed")
            return child[:i + 1] + ["43"] + child[i + 2:], rec, out
        mf.capture_child = perturbed
        try:
            with self.assertRaises(SystemExit):
                mf.build()
        finally:
            mf.capture_child = old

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
HERE=$1; M=$2; MODE=$3; GIT=/usr/bin/git
{gate}
echo GATE-OK
'''


class SmokeGate(unittest.TestCase):
    def gate(self, mode, lines, commit=True):
        src = mf.LAUNCHER.read_text()
        block = src[src.index('case "$MODE" in\n  submit) NEED='):src.index('echo "gates passed:')]
        with tempfile.TemporaryDirectory() as t:
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-q", t], check=True, env=env)
            Path(t, "smoke-pass.txt").write_text("".join(f"{x}\n" for x in lines))
            if commit:
                subprocess.run(["git", "-C", t, "add", "smoke-pass.txt"], check=True, env=env)
                subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "t"],
                               check=True, env=env)
            r = subprocess.run(["bash", "-c", GATE_RUN.format(gate=block), "gate", t, "a" * 40, mode],
                               capture_output=True, text=True, env=env)
        return r.returncode, r.stdout

    def test_each_submit_needs_its_smokes(self):
        m = "a" * 40
        self.assertEqual(self.gate("submit", [f"smoke PASS M={m}"])[0], 0)
        self.assertEqual(self.gate("submit", [f"smoke-p PASS M={m}"])[0], 8)
        self.assertEqual(self.gate("p-only", [f"smoke-p PASS M={m}"])[0], 0)
        self.assertEqual(self.gate("p-only", [f"smoke PASS M={m}"])[0], 8)
        self.assertEqual(self.gate("submit-p", [f"smoke PASS M={m}"])[0], 8)
        self.assertEqual(self.gate("submit-p", [f"smoke PASS M={m}", f"smoke-p PASS M={m}"])[0], 0)

    def test_another_m_or_uncommitted_refuses(self):
        self.assertEqual(self.gate("submit", [f"smoke PASS M={'b' * 40}"])[0], 8)
        self.assertEqual(self.gate("submit", [f"smoke PASS M={'a' * 40}"], commit=False)[0], 8)
        self.assertEqual(self.gate("submit", [f"smoke PASS M={'a' * 40} (not this one)"])[0], 8)   # a whole line

    def test_smokes_need_no_pass(self):
        self.assertEqual(self.gate("smoke", []), (0, "GATE-OK\n"))


ALLOW = {   # derived file: (parent, the regexes every changed line must match)
    "login_f.sh": ("login_c.sh", [
        r"^# ", r"^#$", r"^HF=", r"^TABLES_[A-Z]+=", r'^  [a-z-]+\) J=enspilotf', r"^          TABLES=\$TABLES_",
        r'^  \*\) echo "STOP mode must be one of', r'^\[ -n "\$TABLES" \]', r'^"\$PYL" -I -B "\$W/\$HF/check_input_roots_f.py"',
        r"^d = \[json.load", r'^c = \{a\["producer_commit"\] for t in d', r'^c \|= \{t\["table"\]\["producer_commit"\]',
        r"^FLUX_SCHEDULED=0$", r"^[0-9a-f]{64}  \S+$",
        # pilot-c lines that go: its mode block, TABLES block, FLUX check, check_input_roots call and producer line
        r'^  (submit|smoke)\) +J=enspilotc', r"^          TABLES=\$TABLES_(SUBMIT|SMOKE); FLUX_SCHEDULED",
        r'^  \*\) echo "STOP mode must be submit or smoke"', r"^FLUX_(SUBMIT|SMOKE)=", r"^\[\[ \$FLUX_SCHEDULED =~",
        r'^"\$PYL" -I -B "\$W/\$HC/check_input_roots.py"', r'^c = \{a\["producer_commit"\] for t in sys.argv'],
    ),
    "fetch_f.sh": ("fetch_c.sh", [r"^# ", r"^  [a-z-]+\) +PW=/pscratch/sd/j/josephrb/ensemble-(final|pilot-c)", r'^  \*\) echo "STOP the kind must be']),
    "connect_f.sh": ("connect_c.sh", [
        r"^# ", r"^OUTROOT=", r"^SL=\$HERE/login_", r"^SF=\$HERE/fetch_", r"^SL_SHA=", r"^SF_SHA=",
        r"^  (submit\|smoke|submit\|submit-p)", r'^          case "\$KIND" in', r'^  \*\) echo "REFUSED: usage:',
        r"^  fetch\)  \[", r"^                       on && \(index",
        # the smoke-pass gate: pilot-c's single-line check goes, the per-kind loop comes
        r'^case "\$MODE" in$', r"^  (submit|submit-p|p-only)\) NEED=", r"^  \*\) NEED= ;;$", r"^esac$",
        r'^if \[ -n "\$NEED" \]; then$', r'^if \[ "\$MODE" = submit \]; then$', r"^  # ",
        r"^  for k in \$NEED; do$", r'^    /usr/bin/grep -Fxq -- "\$k PASS M=\$M"', r"^  done$",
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
            b = (HERE / name).read_text().splitlines()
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


if __name__ == "__main__":
    unittest.main(verbosity=1)
