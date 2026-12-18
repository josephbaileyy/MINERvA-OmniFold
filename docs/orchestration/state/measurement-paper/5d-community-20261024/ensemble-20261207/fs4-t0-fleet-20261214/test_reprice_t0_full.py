#!/usr/bin/env python3
"""Tests of reprice_t0_full.py: the T0 full run's repricing from a committed smoke fetch receipt.

Each case commits a fixture receipt into a private temp git repo and runs the tool with --repo there and --m-src the
real checkout (it archives step-A's M from it and regenerates the real queue; the test's python must import numpy).
The smoke stamps are synthetic: every smoke row of the real smoke-2-k.tsv gets a .start and an .end at a chosen rate.
--write goes to a temp --out-dir, never this package.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
TOOL = HERE / "reprice_t0_full.py"
_rp = importlib.util.spec_from_file_location("reprice_t0_full", TOOL)
rp = importlib.util.module_from_spec(_rp)
_rp.loader.exec_module(rp)
REL = "docs/orchestration/state/x/smoke-fetch"
JOB = "987654"
EDGE_PASS, EDGE_FAIL = 1408.0, 1410.0   # s/unfold, uniform: worst lane 0.7823 / 0.7834 node-h against 0.9 / 1.15 = 0.7826
A2_RECEIPT = f"{HERE.relative_to(REPO)}/receipts/fetch-smoke-20261218T022149Z"   # the A2 smoke 63392854's fetch
T0 = 1765900000.0   # an epoch like the job's python3 time.time() stamps


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


class Reprice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="rpt-"))
        os.chmod(cls.tmp, 0o700)
        (cls.tmp / "regen").mkdir()
        cls.nd, cls.q = rp.regenerate_queue(REPO, cls.tmp / "regen")
        cls.smoke = {k: [l.split("\t")[0] for l in (cls.q / f"smoke-2-{k}.tsv").read_text().splitlines()
                         if l and not l.startswith("#")] for k in range(2)}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def receipt(self, rate=450.0, rates=None, drop=(), extra=(), readout="0", done=None, passcheck=None, stop=None,
                out=True, raw=None):
        """A fixture repo with one committed smoke receipt; returns (repo, out_dir)."""
        d = Path(tempfile.mkdtemp(prefix="r-", dir=self.tmp))
        repo = d / "repo"
        root = repo / REL / "root"
        for k in range(2):
            (root / f"log-smoke/node-{k}").mkdir(parents=True)
        (repo / REL / "pass-check.txt").write_text(
            passcheck or "pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=40\n")
        (root / "log-smoke/READOUT").write_text(readout + "\n")
        (root / "log-smoke/DONE").write_text(
            done or f'{{"mode": "smoke", "tasks": 16, "ended": 16, "rc": 0, "job": "{JOB}"}}\n')
        if out:
            (root / f"fs4_t0_smoke_{JOB}.out.txt").write_text("x\n")
        if stop:
            (root / stop).parent.mkdir(parents=True, exist_ok=True)
            (root / stop).write_text('{"reason": "planted"}\n')
        for k, ids in self.smoke.items():
            for t in ids:
                if t in drop:
                    continue
                r = (rates or {}).get(t, rate)
                (root / f"log-smoke/node-{k}/{t}.start").write_text(f"{T0}\n")
                (root / f"log-smoke/node-{k}/{t}.end").write_text(f"{T0 + r}\n")
        for k, t in extra:
            (root / f"log-smoke/node-{k}/{t}.start").write_text(f"{T0}\n")
            (root / f"log-smoke/node-{k}/{t}.end").write_text(f"{T0 + 400}\n")
        for rel, text in (raw or {}).items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        run(["git", "-C", str(repo), "init", "-q"])
        run(["git", "-C", str(repo), "add", "-A"])
        c = run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=fixture", "commit", "-qm", "fx"])
        self.assertEqual(c.returncode, 0, c.stderr)
        o = d / "out"
        o.mkdir()
        return repo, o

    def tool(self, repo, out, *extra, receipt=REL):
        return run([sys.executable, "-B", str(TOOL), "--receipt", receipt, "--repo", str(repo), "--m-src", str(REPO),
                    "--out-dir", str(out), *extra])

    # ---------------------------------------------------------------------------------------------- passing and gate
    def test_a_passing_smoke_prices_and_writes_only_with_write(self):
        repo, out = self.receipt(rate=450.0)
        r = self.tool(repo, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(list(out.iterdir()), [])
        rec = json.loads(r.stdout)
        self.assertTrue(rec["gate"]["pass"])
        self.assertEqual(rec["smoke_job"], JOB)
        self.assertEqual(rec["full_unfolds_per_candidate_kind"],
                         {"B0/closure": 40, "control/closure": 10, "control/stability": 51})
        r = self.tool(repo, out, "--write")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["full-go.txt", f"reprice-{JOB}.txt"])
        go = (out / "full-go.txt").read_text()
        self.assertEqual(go, f"M={rp.M}\nsmoke_job={JOB}\nreceipt={REL}\ntotal_nodeh={rec['total_nodeh']:.4f}\n"
                             f"worst_node_nodeh={rec['worst_node_nodeh']:.4f}\n"
                             f"gate=pre_t0_300s_plus_1.15x_worst_plus_readout_600s_within_tl_4200s_and_cap_node_0.9h\n")
        self.assertEqual(json.loads((out / f"reprice-{JOB}.txt").read_text()), rec)
        blob = run(["git", "hash-object", str(out / "full-go.txt")]).stdout.strip()
        self.assertEqual(rec["full_go_blob"], blob)
        self.assertEqual(self.tool(repo, out, "--check").returncode, 0)
        record = (out / f"reprice-{JOB}.txt").read_bytes()
        for name, data in (("full-go.txt", go.replace("total_nodeh=", "total_nodeh=0").encode()),
                           ("full-go.txt", go.replace("\n", "\r\n").encode()),
                           (f"reprice-{JOB}.txt", record.replace(b'"schema"', b'"schema" ')),
                           (f"reprice-{JOB}.txt", record.replace(b"\n", b"\r\n"))):
            with self.subTest(name=name, data=data[:30]):
                (out / "full-go.txt").write_text(go)
                (out / f"reprice-{JOB}.txt").write_bytes(record)
                (out / name).write_bytes(data)
                r = self.tool(repo, out, "--check")
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertIn("CHECK FAIL", r.stderr)

    def test_full_go_is_the_form_the_launchers_full_gate_accepts(self):
        repo, out = self.receipt(rate=450.0)
        self.assertEqual(self.tool(repo, out, "--write").returncode, 0)
        src = (HERE / "connect_fs4_t0.sh").read_text()
        gre = next(l for l in src.splitlines() if l.strip().startswith("GRE=$'"))
        awk = re.search(r"/usr/bin/awk -v t=\"\$gt\" -v x=\"\$gx\" '([^']+)'", src).group(1)
        go = (out / "full-go.txt").read_text().rstrip("\n")
        script = (f"{gre.strip()}\ngo=$(cat \"$1\")\n[[ \"$go\" =~ $GRE ]] || exit 3\n"
                  f"awk -v t=\"${{BASH_REMATCH[4]}}\" -v x=\"${{BASH_REMATCH[6]}}\" '{awk}' || exit 4\n")
        r = run(["bash", "-c", script, "_", str(out / "full-go.txt")])
        self.assertEqual(r.returncode, 0, (go, r.stderr))

    def test_a_slow_smoke_fails_the_gate_and_writes_nothing(self):
        repo, out = self.receipt(rate=1500.0)
        r = self.tool(repo, out, "--write")
        self.assertEqual(r.returncode, 8, r.stderr)
        self.assertIn("GATE FAIL", r.stderr)
        self.assertEqual(list(out.iterdir()), [])
        self.assertFalse(json.loads(r.stdout)["gate"]["pass"])

    def test_the_gate_edge_is_1_15_x_the_worst_lane_against_the_cap(self):
        """DIR-RULING-T0-FULL-SHAPE-1218 (replaces 1.4 x total <= 5.5): at CAP_LEFT 7.2 the job's per-node cap 0.9
        node-h is the binding bound, so the edge is worst <= 0.9 / 1.15 = 0.7826; (a) holds on both sides of it."""
        a, b = (json.loads(self.tool(*self.receipt(rate=r)).stdout) for r in (EDGE_PASS, EDGE_FAIL))
        self.assertLessEqual(a["worst_node_nodeh"], 0.7826)
        self.assertEqual((a["gate"]["a"], a["gate"]["b"], a["gate"]["c"], a["gate"]["pass"]), (True, True, True, True))
        self.assertGreater(b["worst_node_nodeh"], 0.7826)
        self.assertEqual((b["gate"]["a"], b["gate"]["b"], b["gate"]["c"], b["gate"]["pass"]), (True, False, True, False))
        self.assertEqual(self.tool(*self.receipt(rate=EDGE_FAIL)).returncode, 8)

    def test_the_a2_smoke_fails_at_tl_0045_and_passes_at_0110(self):
        """The director's gate test on the real receipt (smoke 63392854, committed): its worst lane fails the gate at
        the old shape (TL 00:45:00, CAP_LEFT 4.0) and passes at 01:10:00 / 7.2; the superseded 1.4 x total <= 5.5
        and per node <= 0.5 fail on it too (the rc 8 that sent the full back, receipts/reprice-gate-fail-63392854.txt)."""
        r = run([sys.executable, "-B", str(TOOL), "--receipt", A2_RECEIPT, "--repo", str(REPO), "--out-dir", str(self.tmp)])
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads(r.stdout)
        self.assertEqual(rec["smoke_job"], "63392854")
        self.assertEqual(rec["gate"], rp.gate(rec["worst_node_nodeh"]))
        self.assertTrue(rec["gate"]["pass"])
        old = rp.gate(rec["worst_node_nodeh"], tl_s=45 * 60, cap_node_s=4.0 / 8 * 3600)
        self.assertEqual((old["a"], old["b"], old["c"], old["pass"]), (False, False, True, False))
        self.assertGreater(1.4 * rec["total_nodeh"], 5.5)
        self.assertGreater(rec["max_node_nodeh"], 0.5)
        self.assertEqual(rec["reserve_gpu_node_h"], 9.3333)
        self.assertGreater(rec["worst_node_nodeh"], rec["max_node_nodeh"])   # slowest rates, not the means

    def test_each_gate_clause_on_its_own(self):
        g = rp.gate
        self.assertTrue(g(0.7826)["pass"])
        self.assertEqual((g(0.7827)["b"], g(0.7827)["a"]), (False, True))
        self.assertEqual(g(0.5, tl_s=2000)["a"], False)            # (a): 300 + 2070 + 600 > 2000
        self.assertEqual(g(0.5, cap_node_s=3301)["c"], False)      # (c): the job's fits() at T0 refuses a cap past TL - 900
        self.assertEqual(g(0.5, cap_node_s=3300)["c"], True)
        self.assertEqual(g(0.5)["a_pre_t0_plus_margin_x_worst_plus_reserve_s"], round(300 + 1.15 * 0.5 * 3600 + 600, 3))

    def test_b0_closure_is_priced_at_the_slowest_smoke_c3_rate(self):
        c3 = [t for ids in self.smoke.values() for t in ids if rp.family(t) == "C3"]
        self.assertEqual(len(c3), 2)
        repo, out = self.receipt(rate=450.0, rates={c3[0]: 500.0, c3[1]: 610.0})
        rec = json.loads(self.tool(repo, out).stdout)
        self.assertEqual(rec["unmeasured_priced_at"]["B0/closure"],
                         {"rate_s": 610.0, "row": c3[1], "family": "C3"})
        slow = json.loads(self.tool(*self.receipt(rate=450.0, rates={c3[0]: 900.0, c3[1]: 900.0})).stdout)
        self.assertGreater(slow["total_nodeh"], rec["total_nodeh"])

    def test_no_same_family_smoke_row_fails_the_gate_without_the_prior(self):
        """R1: with no measured C3 smoke row, B0/closure has no rate: NoRate (exit 8), never UNIT_S."""
        q2 = Path(tempfile.mkdtemp(prefix="q2-", dir=self.tmp))
        for f in self.q.iterdir():
            q2.joinpath(f.name).write_text(f.read_text().replace("_w_C3_s", "_w_X3_s"))
        stamps = {k: {} for k in range(2)}
        for k, ids in self.smoke.items():
            for t in ids:
                t2 = t.replace("_w_C3_s", "_w_X3_s")
                stamps[k][f"{t2}.start"] = f"{T0}\n"
                stamps[k][f"{t2}.end"] = f"{T0 + 450}\n"
        with self.assertRaises(rp.NoRate) as cm:
            rp.price(self.nd, q2, stamps)
        self.assertIn("family C3", str(cm.exception))
        self.assertEqual(rp.price(self.nd, self.q, {k: {n.replace("_w_X3_s", "_w_C3_s"): v for n, v in s.items()}
                                                    for k, s in stamps.items()})["unmeasured_priced_at"]["B0/closure"]["rate_s"], 450.0)

    def test_the_family_of_a_row(self):
        self.assertEqual(rp.family("fs4_T0R_w_C3_s800000"), "C3")
        self.assertEqual(rp.family("fs4_T0B0_C3_s800008"), "C3")
        self.assertEqual(rp.family("fs4_T0B0_B_A7_genie_cv"), "B_A7_genie_cv")
        self.assertEqual(rp.family("fs4_T0B0_stability_j01"), "stability_j01")

    def test_total_and_max_are_rounded_up_after_summing(self):
        rec = json.loads(self.tool(*self.receipt(rate=451.3)).stdout)
        raw = list(rec["node_node_h"].values())
        self.assertAlmostEqual(rec["total_node_h_raw"], sum(raw), places=12)
        self.assertEqual(rec["total_nodeh"], rp.ceil4(rec["total_node_h_raw"]))   # one rounding of the sum, not eight
        self.assertEqual(rec["max_node_nodeh"], rp.ceil4(max(raw)))
        self.assertTrue(any(rp.ceil4(v) != v for v in raw))   # the fixture's node values are not already on the grid

    def test_the_reserve_is_the_cap_8_x_70_over_60(self):
        """DIR-RULING-T0-FULL-SHAPE-1218: reserve = cap = 8 x 70/60, whatever the smoke's rate."""
        for rate in (450.0, EDGE_PASS):
            with self.subTest(rate=rate):
                self.assertEqual(json.loads(self.tool(*self.receipt(rate=rate)).stdout)["reserve_gpu_node_h"], 9.3333)

    def test_the_expected_charge_formula(self):
        rec = json.loads(self.tool(*self.receipt(rate=450.0)).stdout)
        wmax = max(rec["node_wall_node_h"].values()) * 3600
        charge = 8 * min(4200, 300 + wmax + 600) / 3600
        self.assertAlmostEqual(rec["charge_node_h"], round(charge, 4), places=4)

    def test_constants_match_the_login_and_the_job_script_at_m(self):
        login = (HERE / "login_t0.sh").read_text()
        for pat in (rf"(?m)^OUT={re.escape(rp.OUT_ROOT)}$", rf"(?m)^LANES={rp.LANES}(\s|$)",
                    r'submit fs4_t0_full gpu_regular 8 01:10:00 "\$\{SB\[@\]\}" -N 8 -q regular --time=01:10:00',
                    r'(?m)"\$OUT" 7\.2 gpu_regular 01:10:00$',
                    r'submit fs4_t0_smoke gpu_debug 2 00:30:00 "\$\{SB\[@\]\}" -N 2 '):
            self.assertTrue(re.search(pat, login), f"login_t0.sh has no line matching {pat}")
        job = run(["git", "-C", str(REPO), "show", f"{rp.M}:nd-unfolding/sbatch_fs4_t0.sh"]).stdout
        self.assertRegex(job, r"full\)\s+Q=\"\$OUT/queue.tsv\";.*RESERVE_S=600;")
        self.assertEqual(rp.RESERVE_S, 600)
        self.assertEqual(rp.TL_S, 4200)
        self.assertEqual(rp.PRE_T0_S, 300)
        self.assertEqual(rp.MARGIN, 1.15)
        self.assertEqual((rp.CAP_LEFT, rp.CAP_NODE_S), (7.2, 7.2 / rp.NODES * 3600))
        self.assertRegex(job, r"CAP_NODE=\$\(awk -v c=\"\$CAP_LEFT\" -v n=\"\$NODES\" 'BEGIN \{ print c / n \}'\)")
        self.assertIn("fits() { awk -v c=\"$CAP_NODE\" -v tl=\"$TL_S\" -v e=\"$SECONDS\" -v r=\"$RESERVE_S\" "
                      "'BEGIN { exit !(c * 3600 <= tl - e - r) }'; }", job)

    # ---------------------------------------------------------------------------------------------- refusals
    def assertRefused(self, res, words):
        self.assertEqual(res.returncode, 3, (res.stdout[-300:], res.stderr))
        self.assertIn(words, res.stderr)
        self.assertEqual(res.stdout, "")

    def test_a_failed_pass_check_refuses(self):
        self.assertRefused(self.tool(*self.receipt(passcheck="pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=39\n")), "pass-check")
        self.assertRefused(self.tool(*self.receipt(passcheck="pass-check: ssh_rc=255 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=40\n")), "pass-check")

    def test_a_readout_other_than_0_refuses(self):
        self.assertRefused(self.tool(*self.receipt(readout="1")), "READOUT")

    def test_a_done_not_16_of_16_refuses(self):
        self.assertRefused(self.tool(*self.receipt(done=f'{{"mode": "smoke", "tasks": 16, "ended": 15, "rc": 0, "job": "{JOB}"}}\n')), "DONE")
        self.assertRefused(self.tool(*self.receipt(done=f'{{"mode": "full", "tasks": 16, "ended": 16, "rc": 0, "job": "{JOB}"}}\n')), "DONE")

    def test_a_stop_or_failed_refuses(self):
        self.assertRefused(self.tool(*self.receipt(stop="log-smoke/STOP")), "STOP")
        self.assertRefused(self.tool(*self.receipt(stop="log-smoke/node-1/STOP")), "STOP")
        self.assertRefused(self.tool(*self.receipt(stop="log-smoke/FAILED")), "FAILED")

    def test_a_stop_deeper_under_a_node_refuses(self):
        self.assertRefused(self.tool(*self.receipt(stop="log-smoke/node-0/archive/STOP")), "STOP or FAILED")

    def test_no_job_out_refuses(self):
        self.assertRefused(self.tool(*self.receipt(out=False)), ".out.txt")

    def test_a_smoke_row_without_an_end_has_no_rate_exit_8_and_nothing_written(self):
        """R1 at the CLI: with neither C3 smoke row finished there is no C3 rate: exit 8, --write writes nothing."""
        c3 = tuple(t for ids in self.smoke.values() for t in ids if rp.family(t) == "C3")
        every = tuple(t for ids in self.smoke.values() for t in ids)
        for drop in (c3, (self.smoke[1][3],), every):
            with self.subTest(drop=drop):
                repo, out = self.receipt(drop=drop)
                r = self.tool(repo, out, "--write")
                self.assertEqual(r.returncode, 8, r.stderr)
                self.assertIn("no measured rate", r.stderr)
                self.assertEqual(list(out.iterdir()), [])

    def test_a_stamp_that_is_not_one_epoch_number_refuses(self):
        t = self.smoke[0][0]
        for bad in ("nan\n", "inf\n", "1000.0\n", f"{T0} {T0}\n", ""):
            with self.subTest(bad=bad):
                self.assertRefused(self.tool(*self.receipt(raw={f"log-smoke/node-0/{t}.end": bad})), "not one epoch number")

    def test_a_node_directory_alias_refuses(self):
        t = self.smoke[0][0]
        self.assertRefused(self.tool(*self.receipt(raw={f"log-smoke/node-00/{t}.end": f"{T0 + 1}\n"})),
                           "smoke node directory node-00")
        self.assertRefused(self.tool(*self.receipt(raw={"log-smoke/node-2/x.start": f"{T0}\n"})),
                           "smoke node directory node-2")

    def test_readout_and_done_are_read_as_the_launcher_reads_them(self):
        self.assertRefused(self.tool(*self.receipt(readout=" 0 ")), "READOUT")
        self.assertRefused(self.tool(*self.receipt(done=f' {{"mode": "smoke", "tasks": 16, "ended": 16, "rc": 0, "job": "{JOB}"}}\n')), "DONE")
        self.assertEqual(self.tool(*self.receipt(readout="0\n")).returncode, 0)

    def test_a_task_outside_the_nodes_smoke_shard_refuses(self):
        self.assertRefused(self.tool(*self.receipt(extra=((0, self.smoke[1][0]),))), "outside smoke-2-0")

    def test_an_uncommitted_receipt_is_not_read(self):
        repo, out = self.receipt(readout="1")
        (repo / REL / "root/log-smoke/READOUT").write_text("0\n")  # the working tree says 0; HEAD says 1
        self.assertRefused(self.tool(repo, out), "READOUT")

    def test_a_receipt_path_that_is_not_plain_refuses(self):
        repo, out = self.receipt()
        self.assertRefused(self.tool(repo, out, receipt="docs/orchestration/state/x/../x/smoke-fetch"), "plain repo path")
        self.assertRefused(self.tool(repo, out, receipt="notdocs/smoke-fetch"), "plain repo path")


if __name__ == "__main__":
    unittest.main()
