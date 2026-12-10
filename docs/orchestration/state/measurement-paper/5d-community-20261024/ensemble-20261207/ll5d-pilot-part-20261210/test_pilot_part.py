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
                     '--class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight") || stop "the preflight"',
                     '"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)',
                     '"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)'):
            self.assertEqual(login.count(line), 1, line)
        self.assertLess(login.index('mkdir -m 0700 "$SEALED"'), login.index("git clone"))
        self.assertLess(login.index("sha256sum -c \"$W/$HPP/tables/SHA256SUMS\""), login.index('"$W/$HPP/run_pilot_part.py" --pass preflight'))
        for line in ('stop "$s is not <PW>/tables/...:<sha256>"', '[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop',
                     'PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6'):
            self.assertEqual(sbatch.count(line), 1, line)
        self.assertEqual(sbatch.count('"${T[@]}" "${X[@]}"'), 2)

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
        for old, new, count in reversed(mpp.RUN_PAIRS):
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
            "--class-table", "c:" + "0" * 64, "--endpoints", "e:" + "0" * 64]

    def test_sealed_is_absolute_and_outside_the_fetched_roots(self):
        self.assertEqual(rpp.parse(["--pass", "preflight", *self.BASE, "--sealed", "/S"]).sealed, Path("/S"))
        self.assertEqual(rpp.parse(["--pass", "main", *self.BASE, "--root", "/R", "--sealed", "/R.sealed/main"]).sealed,
                         Path("/R.sealed/main"))
        for bad in (["--pass", "main", "--root", "/R", "--sealed", "/R/s"], ["--pass", "main", "--root", "/R", "--sealed", "s"],
                    ["--pass", "repeat", "--root", "/R2", "--main-root", "/R", "--sealed", "/R/x"],
                    ["--pass", "main", "--root", "/R"]):
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                rpp.parse([*bad, *self.BASE])


if __name__ == "__main__":
    unittest.main()
