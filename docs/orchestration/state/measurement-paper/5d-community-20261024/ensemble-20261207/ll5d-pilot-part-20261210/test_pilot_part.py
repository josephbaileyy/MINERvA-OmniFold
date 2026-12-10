"""Tests of the LL5D pilot part's package (make_pilot_part.py and the files it derives; DESIGN.md is the spec).

    python3 -B test_pilot_part.py

Nothing here touches NERSC. The driver is imported from the committed file; the launch package's gates are faked only
where they would read staged inputs, and the REAL ``run_ll5d_launch.pilot_part_gate`` judges the record the driver's
own ``run_waves`` writes.
"""
import argparse
import ast
import hashlib
import importlib.util
import inspect
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_pilot_part as mpp  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rpp = load("run_pilot_part", HERE / "run_pilot_part.py")
rll = rpp.rll


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Generation(unittest.TestCase):
    """Every committed file is the generator's output, byte for byte; the regenerated tables match SHA256SUMS."""

    @classmethod
    def setUpClass(cls):
        cls.out = mpp.build()

    def test_committed_files_are_regenerated_exactly(self):
        for rel in (*mpp.COMMITTED, "tables/SHA256SUMS"):
            self.assertEqual((HERE / rel).read_bytes(), self.out[rel], rel)
        self.assertEqual(mpp.main(["--check"]), 0)

    def test_the_regenerated_tables_are_never_committed(self):
        tracked = subprocess.run(["git", "ls-files", "--", *(f"{HERE}/{r}" for r in mpp.REGENERATED)], cwd=HERE,
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual(tracked, "")
        sums = dict(reversed(l.split()) for l in (HERE / "tables/SHA256SUMS").read_text().splitlines())
        self.assertEqual(sums, {Path(r).name: sha(self.out[r]) for r in mpp.REGENERATED})

    def test_out_writes_the_tables_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(mpp.main(["--out", d]), 0)
            for rel in mpp.REGENERATED:
                self.assertEqual((Path(d) / Path(rel).name).read_bytes(), self.out[rel])
            self.assertEqual(mpp.main(["--out", d]), 2)

    def test_the_launcher_pins_the_login_and_fetch_it_ships(self):
        src = self.out["connect_part.sh"].decode()
        self.assertIn(f"\nSL_SHA={sha(self.out['login_part.sh'])}\n", src)
        self.assertIn(f"\nSF_SHA={sha(self.out['fetch_part.sh'])}\n", src)

    def test_the_login_binds_this_checkout_and_the_roster_is_the_tables(self):
        login = self.out["login_part.sh"].decode()
        body = login.split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0]
        rows = [l.split("  ", 1) for l in body.splitlines()]
        self.assertGreater(len(rows), 20)
        for digest, rel in rows:
            self.assertEqual(sha((mpp.REPO / rel).read_bytes()), digest, rel)
        for rel in ("run_pilot_part.py", "sbatch_part.sh", "make_pilot_part.py", "tables/SHA256SUMS"):
            self.assertIn(f"{mpp.REL}/{rel}", [r for _, r in rows])
        doc = json.loads(self.out["tables/pilot-part-members.json"])
        roster = [l for l in login.splitlines() if l.startswith("ROSTER=")]
        self.assertEqual(roster, [f"ROSTER={mpp.roster()}"])
        self.assertEqual(sorted(mpp.roster().split(",")), sorted(a["attempt"] for a in doc["attempts"]))

    def test_the_login_and_job_script_guards_are_present(self):
        """String checks on the shell side (no fake-shell harness here): each guard line the design names."""
        login, sbatch = self.out["login_part.sh"].decode(), self.out["sbatch_part.sh"].decode()
        for line in ('[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }',
                     'mkdir -m 0700 "$SEALED" || stop',
                     '(cd "$PW/tables/class" && sha256sum -c "$W/$HL/tables/SHA256SUMS") || stop',
                     '(cd "$PW/tables/part" && sha256sum -c "$W/$HPP/tables/SHA256SUMS") || stop',
                     '--class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight" \\\n  --s1-npz "$S1NPZ") || stop "the preflight"',
                     '"$W/$HPP/s7_refs.py" --tables "$S7T" --dest "$PW/refs-s7" --work "$PW/refs-s7-tar") \\\n  || stop',
                     'for s in "$csha" "$esha" "$msha" "$ssha"; do',
                     '"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)',
                     '"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)'):
            self.assertEqual(login.count(line), 1, line)
        self.assertLess(login.index('mkdir -m 0700 "$SEALED"'), login.index("git clone"))
        self.assertLess(login.index("sha256sum -c \"$W/$HPP/tables/SHA256SUMS\""), login.index('"$W/$HPP/run_pilot_part.py" --pass preflight'))
        self.assertLess(login.index('"$W/$HPP/s7_refs.py"'), login.index('"$W/$HPP/run_pilot_part.py" --pass preflight'))
        for line in ('stop "$s is not <PW>/tables/...:<sha256>"', '[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop',
                     'PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6'):
            self.assertEqual(sbatch.count(line), 1, line)
        self.assertEqual(sbatch.count('"${T[@]}" "${X[@]}"'), 2)
        member = json.loads(self.out["tables/s7-inputs.json"])["attempts"][0]["reference_tape"]["member"]
        self.assertEqual(sbatch.count(f'--s1-npz "$PW/refs-s7/{member}")'), 1)
        self.assertEqual(login.count(f'S1NPZ=$PW/refs-s7/{member}\n'), 1)

    def test_the_sealed_directory_is_outside_every_fetched_root(self):
        fetch, sbatch = self.out["fetch_part.sh"].decode(), self.out["sbatch_part.sh"].decode()
        self.assertNotIn(".sealed\"", fetch.split("\n# ", 1)[-1].split("[ \"$1\" = fetch ]", 1)[1])
        self.assertIn('--sealed "$PW.sealed/$PASS"', sbatch)
        self.assertIn('find "$PW" -path "$PW/deploy" -prune', fetch)     # the manifest walks PW only


class Allowlist(unittest.TestCase):
    """run_pilot_part.py is run_pilot_c.py plus exactly the step-2 change classes: undoing them, last first, gives
    pilot-c's bytes back; any other byte is refused."""

    @staticmethod
    def undo(text):
        for old, new, count in [*reversed(mpp.s7_fill_pairs()), *reversed(mpp.RUN_PAIRS)]:
            if text.count(new) != count:
                raise AssertionError(f"a change class occurs {text.count(new)} times, not {count}: {new[:60]!r}")
            text = text.replace(new, old)
        return text

    def test_undoing_the_change_classes_gives_pilot_c(self):
        self.assertEqual(self.undo((HERE / "run_pilot_part.py").read_text()), (mpp.PILOT_C / "run_pilot_c.py").read_text())

    def test_a_planted_hunk_is_refused(self):
        src = (HERE / "run_pilot_part.py").read_text()
        for planted in (src.replace("    return checked\n", "    checked += 0\n    return checked\n", 1),
                        src.replace('which="debug"', 'which="main"', 1),
                        src.replace("LANES = 4", "LANES = 5", 1)):
            self.assertNotEqual(planted, src)
            with self.assertRaises(AssertionError):
                self.assertEqual(self.undo(planted), (mpp.PILOT_C / "run_pilot_c.py").read_text())

    def test_which_debug_means_exactly_no_plan_in_gates(self):
        """run_ll5d_launch.gates: the ONLY use of a.which is the guard around the plan's load and check."""
        fn = ast.parse(inspect.getsource(rll.gates)).body[0]
        uses = [n for n in ast.walk(fn) if isinstance(n, ast.Attribute) and n.attr == "which"]
        guards = [n for n in fn.body if isinstance(n, ast.If) and "a.which" in ast.unparse(n.test)]
        self.assertEqual(len(guards), 1)
        self.assertEqual(ast.unparse(guards[0].test), "a.which != 'debug'")
        self.assertEqual(guards[0].orelse, [])
        inner = ast.unparse(guards[0])
        self.assertIn("load_named(a.plan", inner)
        self.assertIn("check_plan(", inner)
        # inside the guard: the test itself and check_plan's slurm= argument
        self.assertEqual(len(uses), 2, [ast.unparse(u) for u in uses])


class CentralArgv(unittest.TestCase):
    """tables/central/argv.json re-derived from s2-num-tasks.tsv:2 by the rule that also gives m1's argv from :6."""

    @staticmethod
    def derive(line, staged):
        tok = line.rstrip("\n").split("\t")[2:]
        out = []
        for t in tok:
            if t.startswith("--pairs="):
                t = "--pairs=" + t.split("=", 1)[1].split(",")[0]
            out.append(t)
        for opt in ("--npz", "--bkg"):
            out[out.index(opt) + 1] = staged[staged.index(opt) + 1]
        out[out.index("--out") + 1] = "$OUT/product"
        return out

    def test_both_lines(self):
        lines = mpp.S2_TASKS.read_text().splitlines(keepends=True)
        m1 = json.loads((mpp.PILOT / "tables/attempts/m1-float32/argv.json").read_text())
        self.assertTrue(lines[1].startswith("n1_data_ctrl\t") and lines[5].startswith("n1_data_rep0\t"))
        self.assertEqual(self.derive(lines[5], m1), m1)
        self.assertEqual(self.derive(lines[1], m1), json.loads((HERE / "tables/central/argv.json").read_text()))


def fake_fence(root, real=None):
    roots = [f"/fenced/root{i}" for i in range(36)]
    if real is not None:
        roots[7] = str(real)
    p = root / "fence.json"
    p.write_text(json.dumps({"cov2d_protected_paths": roots}))
    return {"path": "fence.json", "sha256": sha(p.read_bytes())}


class Gates(unittest.TestCase):
    """S4: rll.gates() whole with which=debug and set=rerun; each ll5d_b attempt's cmd is the class table's; the ten
    endpoints are re-hashed in place."""

    @classmethod
    def setUpClass(cls):
        cls.table, cls.table_sha, _ = mpp.class_table()
        cls.attempts = json.loads(mpp.build()["tables/pilot-part-members.json"])["attempts"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.fence = fake_fence(self.d)
        for c in {a["producer_commit"] for a in self.attempts}:
            (self.d / "prods" / f"producer-{c}").mkdir(parents=True)
        rows = []
        for i in range(10):
            f = self.d / "ep" / f"e{i}.union.npz"
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"endpoint %d" % i)
            rows.append({"endpoint": f"E{i}_0", "path": str(f), "sha256": sha(f.read_bytes()), "line": i})
        self.rows = rows
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, rows):
        p = self.d / "endpoints.json"
        p.write_text(json.dumps({"schema": rpp.ENDPOINTS_SCHEMA, "endpoints": rows}))
        return f"{p}:{sha(p.read_bytes())}"

    def fake_gates(self, ns, out_reloc):
        self.calls.append((ns.which, ns.set, ns.table))
        Path(out_reloc).write_text("{}")
        return {"table": self.table, "table_ref": {"sha256": self.table_sha},
                "members": [m for m in self.table["members"] if m["set"] == "rerun"], "n_reads": 3,
                "relocation_verdict": "PASS"}

    def run_gates(self, attempts=None, rows=None):
        a = argparse.Namespace(class_table="T:" + "0" * 64, endpoints=self.spec(rows or self.rows), refs=self.d / "refs",
                               producers=self.d / "prods", python=sys.executable)
        with mock.patch.object(rll, "gates", self.fake_gates):
            return rpp.ll5d_gates(a, self.d, attempts or self.attempts, self.fence, self.d / "reloc.json")

    def test_passes_and_calls_gates_with_debug_and_rerun(self):
        g, ns, rec, ends = self.run_gates()
        self.assertEqual(self.calls, [("debug", "rerun", "T:" + "0" * 64)])
        self.assertEqual(rec["which"], "debug")
        self.assertEqual(rec["relocation_verdict"]["sha256"], sha(b"{}"))
        self.assertEqual(len(ends["endpoints"]), 10)
        self.assertEqual(sorted(rec["attempts"]), sorted(a["attempt"] for a in self.attempts if a.get("writer") == "ll5d_b"))

    def test_a_changed_cmd_is_refused(self):
        att = json.loads(json.dumps(self.attempts))
        att[0]["cmd"] = att[0]["cmd"] + ["--extra"]
        with self.assertRaises(rpp.Refused):
            self.run_gates(attempts=att)

    def test_an_endpoint_that_changed_is_refused(self):
        Path(self.rows[3]["path"]).write_bytes(b"other")
        with self.assertRaises(rpp.Refused):
            self.run_gates()

    def test_a_symlinked_or_fenced_or_short_endpoint_list_is_refused(self):
        link = self.d / "ep" / "link.npz"
        os.symlink(self.rows[0]["path"], link)
        for rows in ([{**self.rows[0], "path": str(link)}, *self.rows[1:]],
                     [{**self.rows[0], "path": "/fenced/root7/x.npz"}, *self.rows[1:]],
                     self.rows[:9]):
            with self.assertRaises(rpp.Refused):
                self.run_gates(rows=rows)

    def test_a_real_endpoint_under_a_protected_path_is_refused_by_the_fence(self):
        """Only the fence can refuse this row: the file exists, is regular and re-hashes to the manifest."""
        prot = self.d / "prot"
        f = prot / "sub" / "e0.union.npz"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"endpoint 0")
        rows = [{**self.rows[0], "path": str(f)}, *self.rows[1:]]
        self.assertEqual(rows[0]["sha256"], sha(f.read_bytes()))
        self.run_gates(rows=rows)  # the same row passes when its directory is not protected
        self.fence = fake_fence(self.d, real=prot)
        with self.assertRaisesRegex(rpp.Refused, r"^endpoint E0_0: .* lies under a cov2d protected path$"):
            self.run_gates(rows=rows)


class Record(unittest.TestCase):
    """S5 and S6 through the driver's own run_waves, judged by the REAL pilot_part_gate."""

    @classmethod
    def setUpClass(cls):
        cls.table, _, _ = mpp.class_table()
        cls.attempts = json.loads(mpp.build()["tables/pilot-part-members.json"])["attempts"]

    def fake_launch(self, root):
        def launch(cmd, log, srun, python, name):
            att = {a["attempt"]: a for a in self.attempts}[name]
            out = root / name
            out.mkdir(exist_ok=True)
            fo, fe = open(log.with_suffix(".out"), "x"), open(log.with_suffix(".err"), "x")
            if att.get("writer") == "ll5d_b":
                truth_role = att["repeat"]["record"].split("RUN-", 1)[1].split("-*", 1)[0]
                (out / "ensemble-union").mkdir()
                (out / "ensemble-union" / f"RUN-{truth_role}-x-y.json").write_text(json.dumps(
                    {"refused": None, "writer_rc": 0, "complete": {"pass": True}, "node": "nid1"}))
                fo.write(json.dumps({"ens_ll5d_b": "PASS"}) + "\n")
            else:
                (out / "run.json").write_text(json.dumps({"verdict": "PASS", "node": "nid1"}))
            fo.flush()
            return subprocess.Popen(["true"]), [*srun, name], (fo, fe)
        return launch

    def run_driver(self, checks_pass=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        root = d / "main"
        root.mkdir()
        for c in {a["producer_commit"] for a in self.attempts}:
            (d / "prods" / f"producer-{c}").mkdir(parents=True)
        members = [m for m in self.table["members"] if m["set"] == "rerun"]
        a = argparse.Namespace(producers=d / "prods", srun=list(rpp.SRUN), python=sys.executable,
                               ll5d=({"members": members}, argparse.Namespace()))
        record = {"schema": "ensemble-pilot-run/1", "pass": "main", "attempts": {}}
        values = {"W": d, "ROOT": root, "REF": d / "refs", "TABLE": d / "table.npz"}
        with mock.patch.object(rpp, "launch", self.fake_launch(root)), \
                mock.patch.object(rll, "member_checks", lambda g, ns, m, out, r: {"pass": checks_pass}):
            ok = rpp.run_waves(self.attempts, values, a, root, record)
        record["pass_all"] = ok
        return d, record

    def gate(self, d, record, names):
        (d / "rec").mkdir()
        (d / "rec" / "main.json").write_text(json.dumps(record))
        rep = {"schema": "ensemble-pilot-c-repeat/1", "pass": True, "attempts": {n: {"pass": True} for n in record["attempts"]}}
        (d / "rec" / "rep.json").write_text(json.dumps(rep))
        g = {"main_record": {"path": "rec/main.json", "sha256": sha((d / "rec/main.json").read_bytes())},
             "c_repeat": {"path": "rec/rep.json", "sha256": sha((d / "rec/rep.json").read_bytes())}, "attempts": names}
        return rll.pilot_part_gate(g, d)

    def names(self, *members):
        return [a["attempt"] for m in members for a in self.attempts if a["member"] == m]

    def test_the_real_gate_passes_the_driver_record_on_members_8_and_9(self):
        d, record = self.run_driver()
        self.assertTrue(record["pass_all"])
        self.assertEqual(sorted(record["attempts"]), sorted(a["attempt"] for a in self.attempts))
        for a in self.attempts:
            row = record["attempts"][a["attempt"]]
            self.assertEqual(row["verdict"], "PASS")
            self.assertEqual("checks" in row, a.get("writer") == "ll5d_b")
        self.assertEqual(self.gate(d, record, self.names(8, 9)), {"pass": True, "attempts": self.names(8, 9)})

    def test_the_real_gate_refuses_the_extra_in_place_of_a_member(self):
        d, record = self.run_driver()
        with self.assertRaises(rll.Refused):
            self.gate(d, record, self.names(8, "clipmean-extra"))

    def test_a_failed_member_check_is_a_stop_and_fails_the_gate(self):
        d, record = self.run_driver(checks_pass=False)
        self.assertFalse(record["pass_all"])
        self.assertEqual({record["attempts"][n]["verdict"] for n in self.names(8, 9, "clipmean-extra")}, {"STOP"})
        self.assertEqual(record["attempts"][self.names("data-central")[0]]["verdict"], "PASS")
        with self.assertRaises(rll.Refused):
            self.gate(d, record, self.names(8, 9))

    def test_a_member_check_that_raises_is_a_failed_check(self):
        g = {"members": [{"name": "x"}]}
        a = argparse.Namespace(ll5d=(g, argparse.Namespace()))
        with mock.patch.object(rll, "member_checks", side_effect=OSError("gone")):
            self.assertEqual(rpp.ll5d_member_checks(a, {"attempt": "x"}, Path("/o"), Path("/r")),
                             {"pass": False, "error": "OSError: gone"})


class Parse(unittest.TestCase):
    BASE = ["--wrapper", "/W", "--producers", "/P", "--roster", "a", "--tables", "x:" + "0" * 64,
            "--class-table", "c:" + "0" * 64, "--endpoints", "e:" + "0" * 64, "--s1-npz", "/S1/s1_assembly.npz"]

    def test_sealed_is_absolute_and_outside_the_fetched_roots(self):
        self.assertEqual(rpp.parse(["--pass", "preflight", *self.BASE, "--sealed", "/S"]).sealed, Path("/S"))
        self.assertEqual(rpp.parse(["--pass", "main", *self.BASE, "--root", "/R", "--sealed", "/R.sealed/main"]).sealed,
                         Path("/R.sealed/main"))
        for bad in (["--pass", "main", "--root", "/R", "--sealed", "/R/s"], ["--pass", "main", "--root", "/R", "--sealed", "s"],
                    ["--pass", "repeat", "--root", "/R2", "--main-root", "/R", "--sealed", "/R/x"],
                    ["--pass", "main", "--root", "/R"]):
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                rpp.parse([*bad, *self.BASE])


# ------------------------------------------------------------------------------------- S7: C-LAT and C-SURR (DESIGN.md)

import numpy as np  # noqa: E402

REPO = mpp.REPO
S7M = rpp.s7_modules(REPO)                       # the bound modules, from this checkout, as the job loads them


class S7World:
    """Union ingredients written as the job's files: the ten endpoint side files, member 8's toy product and side file,
    member 9's central-at-T, the data central's; S1's f and lat: blocks made from them, so the real reference
    reproduces; the REAL definition's 16-cell map. Every band has MIXED-sign 16-cell shifts (an asymmetric band: the
    pivot's sign is not every cell's). ``flip``: that band's endpoints swapped, its pivot negative. ``miss``: the
    toy's side file scaled by (1 + miss) in Ω, so ours and the reference differ by about miss."""

    def __init__(self, root, seed=7, flip=None, miss=0.0):
        lat, g, fs, sa = (S7M[n] for n in rpp.S7_MODULES)
        ec, rng = lat.ec, np.random.default_rng(seed)
        self.FE = [np.asarray(g.FINE[k], float) for k in g.AXES]
        self.UE = ec.union_edges(self.FE)
        ushape = tuple(len(e) - 1 for e in self.UE)
        om = g.omega_mask(g.UNION).reshape(ushape)
        dens = lambda lo, hi: np.where(om, rng.uniform(lo, hi, ushape), 0.0)  # noqa: E731
        self.fm = sa.fine_map(REPO / rpp.DEFINITION)
        self.U16 = sa.functional_matrix(self.fm)
        self.scale = rng.uniform(0.9, 1.1, (2, len(self.FE[0]) - 1))
        par = ec.union_to_fine_pt(self.UE, self.FE)
        lift = (slice(None),) + (None,) * (len(ushape) - 1)
        P = lambda xu: self.U16 @ lat.union_to_fine(xu, self.UE, self.FE)  # noqa: E731
        self.ends, self.delta16 = {}, {}
        for b in sa.LATERAL_BANDS:
            x0 = dens(1.0, 2.0)
            x1 = x0 * np.where(om, rng.uniform(0.97, 1.05, ushape), 1.0)
            if b == lat.MINOS:
                x1 = x1 * (self.scale[0] / self.scale[1])[par][lift]
            for _ in range(2):               # set the pivot's sign: positive, or negative for ``flip``
                sc = self.scale[:, par][(slice(None), *lift)] if b == lat.MINOS else np.ones((2, 1, 1, 1, 1)[:1 + len(ushape)])
                d = P(x1 * sc[1]) - P(x0 * sc[0])
                if (d[int(np.argmax(np.abs(d)))] < 0) == (b == flip):
                    break
                x0, x1 = x1, x0
            self.ends[b], self.delta16[b] = (x0, x1), d
        self.xT, self.f, self.raw = dens(1.0, 2.0), dens(0.8, 1.2), dens(1.0, 2.0)
        self.draw = {"lateral_s": {b: float(rng.choice([-1.0, 1.0])) for b in sa.LATERAL_BANDS},
                     "normalization_z": float(rng.normal())}
        self.s1 = {"f": P(self.f), "blocks": {f"lat:{b}": 0.25 * np.outer(d, d) for b, d in self.delta16.items()}}
        self.rows = [{"endpoint": f"{b}_{i}", "path": str(p), "sha256": sha(p.read_bytes())}
                     for b, ends in self.ends.items() for i, xu in enumerate(ends)
                     for p in [self.side(root / "ep" / f"{b}_{i}" / "ensemble-union" / f"lat_{b}_{i}.union.npz", xu)]]
        self.toy = self.product(root / "m8", "toy.npz", self.raw * np.where(om, 1.0 + miss, 1.0), self.raw, self.draw)
        self.ct = self.product(root / "m9", "central_T.npz", self.xT)
        self.dc = self.product(root / "dc" / "product", "data_b-_j-.npz", self.f)
        self.ins = {"s1": self.s1, "fm": self.fm, "U16": self.U16, "scale": self.scale, "delta16": self.delta16,
                    "files": {}}
        self.lat, self.sa = lat, sa

    def side(self, path, xu):
        ec = S7M["ens_ll5d_lat"].ec
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {"fine_edges_sha256": ec.edges_sha256(self.FE), "union_edges_sha256": ec.edges_sha256(self.UE)}
        np.savez(path, meta=json.dumps(meta), union_xsec=xu, **{f"union_edges_{k}": e for k, e in enumerate(self.UE)})
        return path

    def product(self, d, name, xu, fine=None, draw=None):
        d.mkdir(parents=True, exist_ok=True)
        p = d / name
        np.savez(p, xsec_flat=S7M["ens_ll5d_lat"].union_to_fine(xu if fine is None else fine, self.UE, self.FE),
                 meta=json.dumps({"draw": draw} if draw else {}))
        self.side(rpp.side_of(p), xu)
        return p

    def oracle_eps(self):
        """The test's own expectation of ε_b: the sign of Δ_b at its largest |cell| (= the argmax of diag ¼ΔΔᵀ)."""
        return {b: int(np.sign(d[int(np.argmax(np.abs(d)))])) for b, d in self.delta16.items()}


class S7(unittest.TestCase):
    """S7 through the package's own call site, with the REAL bound modules (C-LAT, the grader) and the REAL
    fd_1b_score.surrogate."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.sealed = self.d / "sealed" / "main"

    def run_c_surr(self, **kw):
        w = S7World(self.d / "w", **kw)
        return w, rpp.c_surr(S7M, w.ins, w.rows, w.toy, w.ct, w.dc, self.sealed)

    def test_clean_ingredients_pass_with_the_oracle_signs(self):
        w, r = self.run_c_surr()
        self.assertTrue(r["pass"] and not r["stop"], r)
        self.assertLess(r["max_rel"], 1e-13)
        self.assertEqual(r["N"], 1)
        self.assertEqual(r["eps"], w.oracle_eps())
        self.assertTrue(all(c["pass"] and c["max_rel"] < 1e-13 for c in r["c_lat"].values()), r["c_lat"])

    def test_a_negative_pivot_band_gets_minus_one_and_passes(self):
        w, r = self.run_c_surr(flip="MuonResolution")
        self.assertEqual(r["eps"]["MuonResolution"], -1)
        self.assertEqual(r["eps"], w.oracle_eps())
        self.assertTrue(r["pass"] and not r["stop"], r)

    def test_a_wrong_sign_is_a_c_surr_stop(self):
        g = S7M["v2_f2d_grade"]
        with mock.patch.object(g, "lateral_signs", lambda v, d, rtol=1e-12: {b: 1 for b in v}):
            w, r = self.run_c_surr(flip="MuonResolution", seed=11)
        if w.draw["lateral_s"]["MuonResolution"] == 0:
            self.fail("the fixture draws s = ±1")
        self.assertGreater(r["max_rel"], 1e-6)
        self.assertTrue(r["stop"] and not r["pass"])

    def test_a_miss_above_1e12_is_a_stop_not_a_crash(self):
        _, r = self.run_c_surr(miss=1e-9)
        self.assertGreater(r["max_rel"], 1e-12)
        self.assertTrue(r["stop"] and not r["pass"])

    def test_the_arrays_go_to_sealed_only(self):
        w, _ = self.run_c_surr()
        self.assertEqual(sorted(p.name for p in self.sealed.iterdir()), ["c_surr.npz"])
        self.assertEqual(self.sealed.stat().st_mode & 0o777, 0o700)
        self.assertEqual([p for p in (self.d / "w").rglob("c_surr*")], [])
        with np.load(self.sealed / "c_surr.npz") as z:
            self.assertEqual(sorted(k for k in z.files if k.startswith("delta16_")),
                             sorted(f"delta16_{b}" for b in w.sa.LATERAL_BANDS))

    def test_an_endpoint_changed_after_s4_is_refused(self):
        w = S7World(self.d / "w")
        Path(w.rows[2]["path"]).write_bytes(Path(w.rows[3]["path"]).read_bytes())
        with self.assertRaises(rpp.Refused):
            rpp.c_surr(S7M, w.ins, w.rows, w.toy, w.ct, w.dc, self.sealed)

    def test_c_lat_fails_on_a_wrong_16_cell_reference(self):
        w = S7World(self.d / "w")
        w.ins["delta16"] = {**w.delta16, "BeamAngleY": w.delta16["BeamAngleY"] * (1 + 1e-9)}
        w.s1["blocks"]["lat:BeamAngleY"] = 0.25 * np.outer(w.ins["delta16"]["BeamAngleY"], w.ins["delta16"]["BeamAngleY"])
        r = rpp.c_surr(S7M, w.ins, w.rows, w.toy, w.ct, w.dc, self.sealed)
        self.assertFalse(r["c_lat"]["BeamAngleY"]["pass"])
        self.assertTrue(r["stop"])


class S7Step(unittest.TestCase):
    """c_surr_step: after the rows are final, never raising; pass_all is the driver's, not S7's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.w = S7World(self.d / "w")
        self.attempts = [{"attempt": "m8", "member": 8, "writer": rll.WRITER}, {"attempt": "m9", "member": 9, "writer": rll.WRITER},
                         {"attempt": "x", "member": None, "writer": rll.WRITER}, {"attempt": "dc", "member": "data-central"}]
        root = self.d / "w"
        for name, src in (("m8", self.w.toy), ("m9", self.w.ct)):
            (root / name).mkdir(exist_ok=True)
            if src.parent != root / name:
                raise AssertionError(src)
        self.root = root
        self.a = argparse.Namespace(sealed=self.d / "sealed" / "main", s1_npz=self.d / "s1.npz",
                                    ll5d=({"table": {"world": {"files": {"--npz": "/staged/of_inputs_5d.npz"}}}}, None))
        self.record = {"attempts": {x["attempt"]: {"verdict": "PASS"} for x in self.attempts},
                       "endpoints": {"endpoints": self.w.rows}}

    def step(self, inputs):
        with mock.patch.object(rpp, "s7_inputs", inputs):
            return rpp.c_surr_step(self.a, REPO, self.attempts, self.root, self.record, mods=S7M)

    def test_the_step_finds_the_three_products_and_passes(self):
        seen = []
        r = self.step(lambda m, a, wrapper, root: seen.append(a.inputs_npz) or self.w.ins)
        self.assertTrue(r["pass"] and not r["stop"], r)
        self.assertEqual(seen, [Path("/staged/of_inputs_5d.npz")])          # the class table's staged --npz
        self.assertEqual((r["inputs"]["toy"], r["inputs"]["data_central"]), (str(self.w.toy), str(self.w.dc)))

    def test_a_refusal_by_systemexit_is_recorded_as_a_stop(self):
        def boom(*_):
            raise SystemExit("S1 assembly hashes to 00, not db00")
        r = self.step(boom)
        self.assertEqual((r["stop"], r["pass"]), (True, False))
        self.assertIn("SystemExit: S1 assembly", r["refused"])

    def test_it_is_skipped_unless_every_attempt_passed(self):
        self.record["attempts"]["x"]["verdict"] = "STOP"
        r = self.step(lambda *_: self.fail("S7 ran after a failed attempt"))
        self.assertEqual((r["stop"], r.get("skipped")), (True, "an attempt did not pass"))

    def test_the_driver_calls_s7_in_the_main_pass_before_pass_all(self):
        src = (HERE / "run_pilot_part.py").read_text()
        call = src.index('            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record)\n')
        self.assertLess(src.rindex('        if a.which == "main":\n', 0, call), call)
        self.assertLess(call, src.index('        record["pass_all"] = ok\n'))
        self.assertLess(src.index("        ok = run_waves(attempts, values, a, root, record)\n"), call)
        self.assertNotIn("c_surr", src[src.index('        record["pass_all"] = ok\n'):].split("\n", 1)[0])


class S7Bound(unittest.TestCase):
    """What S7 runs is what is bound: the mirror against the PRODUCER's blob, the import closure, the lateral manifest
    on the real committed copies, the S1 staging check."""

    OMITTED = ('blocks[f"lat:{b}"] = np.outer(v * g, v * g)',
               'laws.append((f"lat:{b}", fn.Discrete.two_point(2 * v * g), None))')

    def test_the_mirror_is_the_producers_remade_lines(self):
        """limitation-resolver's conditions (2026-12-10): ll5d_b.py from the PRODUCER commit the class table pins (its
        blob's sha256 = the table's producer_code_sha256), dedented lines compared, the two omitted lines named, and
        the span contiguous: a dropped, added or reordered line fails."""
        table, _, pins = mpp.class_table()
        blob = subprocess.run(["git", "-C", str(REPO), "show", f"{pins['PRODUCER']}:nd-unfolding/ll5d_b.py"],
                              capture_output=True, check=True).stdout
        self.assertEqual(sha(blob), table["producer_code_sha256"]["nd-unfolding/ll5d_b.py"])
        src = blob.decode()
        fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "remade"]
        self.assertEqual(len(fn), 1)
        prod = [ln.strip() for ln in ast.get_source_segment(src, fn[0]).splitlines()]
        mine = [ln.strip() for ln in inspect.getsource(rpp.remade_deltas).splitlines()]
        mine = mine[mine.index("deltas = {}"):mine.index("return deltas")]
        start = prod.index("deltas = {}")
        self.assertEqual(prod[start:start + len(mine) + 2], [*mine, *self.OMITTED])
        self.assertTrue(prod[start + len(mine) + 2].startswith('blocks["normalization"]'), prod[start + len(mine) + 2])
        self.assertEqual(len(mine), 6)

    def test_s7_bound_covers_the_import_closure(self):
        code = ("import sys, importlib, json; from pathlib import Path; R = Path(sys.argv[1]).resolve(); "
                "sys.path[:0] = [str(R / 'nd-unfolding'), str(R / 'nd-unfolding/ensemble')]; b = set(sys.modules); "
                "[importlib.import_module(n) for n in sys.argv[2:]]; "
                "print(json.dumps(sorted({str(Path(m.__file__).resolve().relative_to(R)) for k, m in sys.modules.items() "
                "if k not in b and getattr(m, '__file__', None) and Path(m.__file__).resolve().is_relative_to(R)})))")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(REPO), *rpp.S7_MODULES], capture_output=True,
                           text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        ens = {p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")}
        closure = set(json.loads(r.stdout))
        self.assertEqual(closure - set(mpp.S7_BOUND) - ens, set())
        self.assertIn(S7M["fd_1b_score"]._VL.resolve().relative_to(REPO).as_posix(), mpp.S7_BOUND)   # loaded by path
        rows = mpp.bound_rows({})
        self.assertTrue(set(mpp.S7_BOUND) <= set(rows))
        self.assertEqual(len([f for f in rows if f.startswith(mpp.S7_PATHS["LAT_DIR"] + "/lat_")]), 10)

    def test_the_lateral_manifest_lists_the_committed_copies_under_sf1s_digests(self):
        """Real inputs: s1_assemble's own manifest reader accepts every committed copy under the written manifest."""
        sa = S7M["s1_assemble"]
        with tempfile.TemporaryDirectory() as t:
            path, shas = rpp.lateral_manifest(REPO, Path(t))
            listed = sa.load_manifest(path)
            self.assertEqual(len(listed), 10)
            for b in sa.LATERAL_BANDS:
                for i in (0, 1):
                    p = REPO / rpp.LAT_DIR / f"lat_{b}_{i}_b-_j-.npz"
                    sa.require_listed(p, listed, "lateral")
                    self.assertEqual(shas[p.name], sha(p.read_bytes()))

    def test_the_tar_is_checked_against_its_record_before_extraction(self):
        refs = load("s7_refs", HERE / "s7_refs.py")
        import tarfile
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "src" / "pscratch").mkdir(parents=True)
            (t / "src" / "pscratch" / "s1.npz").write_bytes(b"S1 bytes")
            tar = t / "a.tar"
            with tarfile.open(tar, "w") as tf:
                tf.add(t / "src" / "pscratch" / "s1.npz", arcname="pscratch/s1.npz")
            good = {"hpss_tar": "/home/x/a.tar", "member": "pscratch/s1.npz", "sha256": sha(b"S1 bytes"), "bytes": 8,
                    "tar_bytes": tar.stat().st_size, "tar_md5": hashlib.md5(tar.read_bytes()).hexdigest()}
            refs.check_tar(tar, good)
            for bad in ({"tar_md5": "0" * 32}, {"tar_bytes": good["tar_bytes"] + 1}, {"tar_md5": None}):
                with self.assertRaises(refs.Refused):
                    refs.check_tar(tar, {**good, **bad})
            spec = t / "s7.json"
            hsi = t / "hsi"                         # hsi -q "get <local> : <tar>": copy the tar to <local>
            hsi.write_text(f"#!/bin/sh\nset -- $2\n[ \"$1\" = get ] && [ \"$3\" = : ] || exit 9\ncp {tar} \"$2\"\n")
            hsi.chmod(0o755)
            for md5, want_rc in ((good["tar_md5"], 0), ("f" * 32, 2)):
                spec.write_text(json.dumps({"attempts": [{"attempt": "s7", "reference_tape": {**good, "tar_md5": md5}}]}))
                dest, work = t / f"dest-{want_rc}", t / f"work-{want_rc}"
                err = io.StringIO()
                with mock.patch("sys.stderr", err), mock.patch("sys.stdout"):
                    rc = refs.main(["--tables", f"{spec}:{sha(spec.read_bytes())}", "--dest", str(dest), "--work",
                                    str(work), "--hsi", str(hsi)])
                self.assertEqual(rc, want_rc, err.getvalue())
                self.assertTrue((work / "0.tar").is_file())                  # the fake hsi did fetch the tar
                got = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
                if want_rc:
                    self.assertIn("md5 " + good["tar_md5"] + "; its archive record", err.getvalue())
                    self.assertEqual(got, [])                                # refused before any member was read
                else:
                    self.assertEqual(got, ["pscratch/s1.npz"])

    def test_the_preflight_refuses_a_fenced_a_linked_or_a_wrong_s1(self):
        """The module origin check has its own test; here the wrapper is a temporary dir holding only the fence."""
        with tempfile.TemporaryDirectory() as t, mock.patch.object(rpp, "s7_modules", lambda w: S7M):
            t = Path(t)
            (t / "prot").mkdir()
            f = t / "prot" / "s1_assembly.npz"
            f.write_bytes(b"not S1")
            link = t / "link.npz"
            os.symlink(f, link)
            fence = fake_fence(t, real=t / "prot")
            for p, why in ((f, "protected path"), (link, "regular file")):
                with self.assertRaisesRegex(rpp.Refused, why):
                    rpp.s7_preflight(argparse.Namespace(s1_npz=p), t, fence)
            other = t / "other.npz"
            other.write_bytes(b"not S1")
            with self.assertRaisesRegex(rpp.Refused, "not S1's"):
                rpp.s7_preflight(argparse.Namespace(s1_npz=other), t, fake_fence(t))

    def test_a_module_loaded_from_elsewhere_is_refused(self):
        fake = type(sys)("s1_assemble")
        fake.__file__ = "/elsewhere/nd-unfolding/s1_assemble.py"
        with mock.patch.dict(sys.modules, {"s1_assemble": fake}):
            with self.assertRaisesRegex(rpp.Refused, "not the wrapper checkout"):
                rpp.s7_modules(REPO)


if __name__ == "__main__":
    unittest.main()
