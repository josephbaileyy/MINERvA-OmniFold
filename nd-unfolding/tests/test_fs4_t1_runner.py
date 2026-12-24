"""Tests of step (iv) T1's runner and queue (STEP4-T1-INTERFACE-SPEC.md §6 W-T1d; T1 erratum E2 and the
compute-director's conditions on it): sbatch_fs4_t1.sh, its derivation table tests/fs4_t1_derived.py, and
fs4_t1_queue.py. tests/fs4_t1_runner_mutation.py plants, for each test, a defect the named test must catch.

T1Derived: the job is T0's bound job at its sha256 with only the table's rows changed, and every row's classes are
E2's (a hunk outside them fails). T2Queue: the committed queue sums, the counts, the shards, the rows and the
readout's lists. T3Job: the job run locally on a stand-in deploy (the real gate; stand-ins for srun, scontrol, the
entry and fs4-readout's two scripts), prep, the run jobs and the readout job, and each refusal E2 names.
Run: python3 -B nd-unfolding/tests/test_fs4_t1_runner.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
sys.path.insert(0, str(ND / "tests"))
import estimator_stability_probe as esp  # noqa: E402
import fs4_t0_queue as Q0  # noqa: E402
import fs4_t1_derived as DV  # noqa: E402
import fs4_t1_queue as Q  # noqa: E402

for _m in (Q, DV):
    if not Path(_m.__file__).resolve().is_relative_to(ND.resolve()):
        raise SystemExit(f"{_m.__name__} was imported from {_m.__file__}, not this tree's {ND}")
ROOT = Q.ROOT


def rows_of(path: Path) -> list[list[str]]:
    return [l.split("\t") for l in path.read_text().splitlines() if l and not l.startswith("#")]


def opt(cols, name):
    return cols[cols.index(name) + 1]


# ------------------------------------------------------------------------------------------- 1. the derivation
class T1Derived(unittest.TestCase):
    def test_the_job_is_its_bound_parent_with_only_the_tables_lines_changed(self):
        parent = (ND / DV.PARENT).read_bytes()
        self.assertEqual(esp.sha256_path(ND / DV.PARENT), DV.PARENT_SHA256, "the parent is #2225's bound job (E5)")
        self.assertEqual((ND / DV.DERIVED).read_text(), DV.derive(parent.decode(), DV.SBATCH_T1))

    def test_every_changed_line_is_in_an_allowlisted_class(self):
        self.assertEqual(DV.problems((ND / DV.PARENT).read_text(), DV.SBATCH_T1), [])
        self.assertEqual(set(DV.CLS), set(DV.SBATCH_T1), "every row has its classes")

    def test_a_hunk_outside_the_classes_is_refused(self):
        parent = (ND / DV.PARENT).read_text()
        rogue = {**DV.SBATCH_T1, 30: (("tuning",), "tokens", [("# NOT set -u", "")])}
        self.assertTrue(any("not all allowlisted" in p for p in DV.problems(parent, rogue)))
        code_as_docs = {**DV.SBATCH_T1, 30: (("docs",), "tokens", [("set -o pipefail", "set -eo pipefail")])}
        self.assertTrue(any("docs row changes code" in p for p in DV.problems(parent, code_as_docs)))
        docs_into_code = {**DV.SBATCH_T1, 26: (("docs",), "lines", ["exit 0"])}
        self.assertTrue(any("docs row changes code" in p for p in DV.problems(parent, docs_into_code)))
        self.assertTrue(any("not all allowlisted" in p for p in DV.problems(parent, {5: ((), "lines", ["x"])})))
        planted = (ND / DV.DERIVED).read_text().replace("set -o pipefail   # NOT set -u", "set -o pipefail", 1)
        self.assertNotEqual(planted, DV.derive(parent, DV.SBATCH_T1), "an unlisted change breaks the replay")

    def test_the_lanes_are_the_parents_pipeline_but_for_the_row_exit(self):
        """T1-EXIT-1224: one line differs, and only by the wrapper in front of the row's program"""
        def lanes(text):
            lines = text.split("\n")
            start = lines.index("IFS= read -r -d '' LANES <<'EOF'") + 1
            return lines[start:lines.index("EOF", start)]
        job = lanes((ND / DV.DERIVED).read_text())
        parent = lanes((ND / DV.PARENT).read_text())
        self.assertEqual(sum(a != b for a, b in zip(job, parent)), 1)
        self.assertEqual("\n".join(job).count("fs4_row_exit.py"), 1)
        self.assertEqual([l.replace('python3 nd-unfolding/fs4_row_exit.py "nd-unf', 'python3 "nd-unf') for l in job], parent)
        self.assertGreater(len(job), 10)
        self.assertIn('estimator_stability_probe.py" gate --task "$id"', "\n".join(job), "the bound gate")

    def test_the_header_is_debug_8_nodes_30_minutes(self):
        head = [l for l in (ND / DV.DERIVED).read_text().splitlines() if l.startswith("#SBATCH")]
        for want in ("#SBATCH --qos=debug", "#SBATCH --nodes=8", "#SBATCH --time=00:30:00", "#SBATCH --exclusive"):
            self.assertIn(want, head)
        self.assertFalse(any("regular" in l for l in head))

    def test_the_names_are_t1s(self):
        job = (ND / DV.DERIVED).read_text()
        for name in ("fs4_t1_queue.sha256", "fs4t1_manifest.py", "fs4t1_readout.py", "fs4_t1_entry.py members",
                     "fs4_t1_queue.py list", "fs4t1_*"):
            self.assertIn(name, job)
        for t0 in ("fs4_t0_queue.sha256", "fs4_manifest.py", "fs4_readout.py", "fs4_t0_entry.py", "log-smoke",
                   "truth-control"):
            self.assertNotIn(t0, job)


# ------------------------------------------------------------------------------------------------- 2. the queue
class T2Queue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "q"
        cls.q = Q.build(REPO, ROOT)
        cls.summary = Q.write(cls.q, cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_committed_queue_sums_are_this_generators_output_at_the_gos_root(self):
        self.assertEqual((ND / Q.SUMS).read_text(), Q0.sums(self.out, self.summary["files"]))

    def test_the_counts(self):
        s = self.summary
        self.assertEqual((s["prep"], s["run"], s["fallback"], s["products"]), (60, 202, 20, 222))
        self.assertEqual(s["jobs"], [50, 50, 57, 45])
        self.assertEqual(s["nodes"], {"prep": 8, "jobs": [10, 10, 10, 8], "fallback": 5})

    # T1 erratum 8: the two memory classes, the rule and the layout. The classes and peaks are written out again here,
    # and read from the row's own command, so that a wrong peak or a wrong class in the generator fails.
    PEAK = {("R", True): 44.0, ("R", False): 29.3, ("B0", True): 44.0, ("B0", False): 29.3}

    def node_files(self, job):
        k = 0
        while (self.out / f"{job}-node-{k}.tsv").exists():
            yield [(opt(c, "--install"), "_stability_" in c[0]) for c in rows_of(self.out / f"{job}-node-{k}.tsv")]
            k += 1

    def test_e7_every_node_is_within_the_memory_rule(self):
        nodes = [n for k in range(4) for n in self.node_files(f"job-{k}")]
        fallback = list(self.node_files("job-fallback"))
        self.assertEqual((len(nodes), len(fallback)), (38, 5))
        for n in nodes + fallback:
            self.assertTrue(1 <= len(n) <= 8, n)
            self.assertLessEqual(1.25 * sum(self.PEAK[c] for c in n), 240.0, n)
        self.assertEqual(Q.PEAKS_GIB, {"stability": 44.0, "other": 29.3})
        self.assertEqual((Q.MARGIN, Q.NODE_GIB, Q.LANES), (1.25, 240.0, 8))

    def test_e7_the_layout_and_the_class_totals(self):
        shape = lambda n: tuple(sum(stab is s for _, stab in n) for s in (True, False))
        nodes = [n for k in range(4) for n in self.node_files(f"job-{k}")]
        self.assertEqual([shape(n) for n in nodes], [(3, 2)] * 23 + [(1, 5)] * 12 + [(1, 4)] * 3)
        order = [("R", True), ("B0", True), ("R", False), ("B0", False)]
        self.assertEqual([sum(n.count(c) for n in nodes) for c in order], [32, 52, 59, 59])
        self.assertEqual([shape(n) for n in self.node_files("job-fallback")], [(4, 0)] * 5)

    def test_e7_the_rows_are_the_ones_before_the_layout_changed(self):
        """The 202 main and 20 fallback rows, compared as sets with a digest of the rows the queue held before erratum 7
        (#2458's generator, its root written as ROOT)."""
        import hashlib
        for name, n, want in (("run", 202, "ae22eb28a9bb4293cf503459739028d8a0802159956fc88061592985522c481f"), ("job-fallback", 20, "737df688b9f3bd28e66ffbcd8c1498d90bab52fac959dfda101b5f61a0e88f0b")):
            rows = sorted((self.out / f"{name}.tsv").read_text().replace(ROOT, "ROOT").splitlines())
            self.assertEqual((len(rows), len(set(rows))), (n, n))
            self.assertEqual(hashlib.sha256("\n".join(rows).encode()).hexdigest(), want, name)

    def refuses_and_writes_nothing(self, q, why):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "q"
            with self.assertRaisesRegex(Q.Refusal, why):
                Q.write(q, out)
            self.assertFalse(out.exists(), "a refusal writes nothing")

    def planted(self):
        """The queue with fresh node lists, to plant a defect in."""
        return {**self.q, "jobs": [[list(n) for n in j] for j in self.q["jobs"]],
                "fallback_nodes": [list(n) for n in self.q["fallback_nodes"]]}

    def test_e7_a_node_over_the_rule_is_refused(self):
        q = self.planted()  # a row of node 0 that isn't stability and one of node 1 that is change places
        a, b = q["jobs"][0][0], q["jobs"][0][1]
        a[3], b[2] = b[2], a[3]
        self.refuses_and_writes_nothing(q, "job 0 node 0 needs 256.6 GiB with the margin")
        tasks = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                        "fs4-t1-fleet-20261220/receipts/fetch-pilot-20261223T052137Z/root/records/tasks.tsv")
        q = self.planted()  # the first pilot's node (erratum 7's layout), which ran out of memory
        q["jobs"][0][0] = [ln.split("\t")[:1] for ln in tasks.read_text().splitlines()[1:]]
        self.assertEqual(len(q["jobs"][0][0]), 7)
        self.refuses_and_writes_nothing(q, "job 0 node 0 needs 329.9 GiB")
        q = self.planted()  # eight R rows on one node: what stopped the first root
        r = [x for j in q["jobs"] for n in j for x in n if x[0].startswith("fs4_T1R_")][:8]
        q["jobs"][0][0] = r
        self.refuses_and_writes_nothing(q, "job 0 node 0 needs")
        q = self.planted()
        q["fallback_nodes"] = [q["fallback"][:5], *[q["fallback"][i:i + 4] for i in range(5, 20, 4)]]
        self.refuses_and_writes_nothing(q, "job 0 node 0 needs 275.0 GiB")

    def test_e7_a_node_of_nine_rows_is_refused(self):
        q = self.planted()
        small = [x for j in q["jobs"] for n in j for x in n if q["classes"][x[0]] == "other"]
        q["jobs"][3][0] = small[:9]  # in the 45-row job: the node is refused for its row count
        self.refuses_and_writes_nothing(q, "job 3 node 0 has 9 rows")

    def test_e7_a_job_over_64_rows_is_refused(self):
        q = self.planted()
        q["jobs"][2] += [q["jobs"][3].pop(), q["jobs"][3].pop()]
        self.refuses_and_writes_nothing(q, "job 2 has 67 rows, more than 64")

    def test_e7_a_missing_or_repeated_row_is_refused(self):
        for case in ("missing", "repeated", "swapped for a copy"):
            with self.subTest(case=case):
                q = self.planted()
                n = q["jobs"][3][7]  # five rows, so that one more keeps the memory rule
                if case == "missing":
                    n.pop()
                elif case == "repeated":
                    n.append(q["jobs"][3][0][-1])
                else:
                    n[-1] = n[-2]
                self.refuses_and_writes_nothing(q, "do not hold every row exactly once")

    def test_e7_a_layout_that_does_not_fit_the_rows_is_refused(self):
        rows, cls = self.q["run"], self.q["classes"]
        with self.assertRaisesRegex(Q.Refusal, "needs more stability rows"):
            Q.place(rows, cls, ((29, (3, 0)),))
        with self.assertRaisesRegex(Q.Refusal, "leaves rows without a node"):
            Q.place(rows, cls, Q.LAYOUT[:2])

    def test_the_node_shards_are_disjoint_and_their_union_is_the_job(self):
        jobs = [f"job-{k}" for k in range(len(self.q["jobs"]))] + ["job-fallback", "prep"]
        for j in jobs:
            whole = (self.out / f"{j}.tsv").read_text().splitlines()
            parts, k = [], 0
            while (self.out / f"{j}-node-{k}.tsv").exists():
                part = (self.out / f"{j}-node-{k}.tsv").read_text().splitlines()
                self.assertTrue(1 <= len(part) <= Q.LANES, (j, k))
                parts += part
                k += 1
            self.assertEqual(parts, whole, j)
            self.assertLessEqual(len(whole), Q.MAX_JOB, j)
        run = (self.out / "run.tsv").read_text().splitlines()
        self.assertEqual(sum(((self.out / f"job-{k}.tsv").read_text().splitlines()
                              for k in range(len(self.q["jobs"]))), []), run)

    def test_every_row_enters_through_the_t1_entry(self):
        prep = rows_of(self.out / "prep.tsv")
        keys = [c[0] for c in prep]
        for c in prep:
            self.assertEqual(c[1:5] + [opt(c, "--root"), opt(c, "--key")], ["1", "fs4_t1_entry.py", "prep", "--root",
                                                                             ROOT, c[0]])
            self.assertEqual("--reuse-step3" in c, c[0] == "S", c[0])
            self.assertIn("--candidate", c, "the bound gate reads the row's candidate")
        run = rows_of(self.out / "run.tsv") + rows_of(self.out / "job-fallback.tsv")
        for c in run:
            self.assertEqual(c[1:5] + [opt(c, "--root"), opt(c, "--task-id")], ["1", "fs4_t1_entry.py", "run", "--root",
                                                                                ROOT, c[0]])
            self.assertIn("--candidate", c)
        rows = json.loads((self.out / "rows.json").read_text())
        self.assertEqual(sorted(rows), sorted(c[0] for c in run))
        self.assertLessEqual(set(rows.values()), set(keys))

    def test_the_products_and_their_roles(self):
        p = rows_of(self.out / "products.tsv")
        self.assertEqual(len(p), 222)
        self.assertTrue(all(len(c) == 7 for c in p))
        w = [c for c in p if c[3] == "witness"]
        self.assertEqual([c[:3] + [c[6]] for c in w],
                         [["T1R", "S", "base", f"{Q.STEP3_ROOT}/runs/E1/pfb_E1_b-_j-.npz"]])
        self.assertEqual([c[6] for c in p if c[3] != "witness"], [""] * 221, "only the witness names a reuse")
        self.assertEqual(sorted((c[0], c[2]) for c in p if c[3] == "E_bkg"), [("T1B0", "nominal"), ("T1R", "nominal")])
        self.assertEqual(sorted((c[0], c[1], c[2]) for c in p if c[3] == "E_sig"),
                         [("T1B0", "E", "E_sig"), ("T1R", "E", "E_sig")])
        self.assertEqual(sorted(c[4] for c in p), sorted(c[0] for c in rows_of(self.out / "run.tsv")
                                                         + rows_of(self.out / "job-fallback.tsv")))

    def test_the_readouts_lists(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for n in ("products.tsv", "run.tsv"):
                shutil.copy(self.out / n, root / n)
            rows = json.loads((self.out / "rows.json").read_text())
            members = {k: {"edges": f"sets/{k}" if k != "S" else Q.STEP3_ROOT + "/edges"} for k in set(rows.values())}
            doc = {"members": {f"{k:0>64}"[:64]: v for k, v in members.items()},
                   "rows": {t: f"{k:0>64}"[:64] for t, k in rows.items()}}
            (root / "members.json").write_text(json.dumps(doc))
            main = [l.split("\t") for l in Q.product_list(root, "main").splitlines()]
            fb = [l.split("\t") for l in Q.product_list(root, "fallback").splitlines()]
            self.assertEqual((len(main), len(fb)), (202, 222))
            self.assertTrue(all(len(c) == 9 for c in main + fb))
            self.assertEqual([c[2] for c in main if c[3] == "witness"], ["base"])
            self.assertFalse([c for c in main if c[:2] == ["T1R", "S"] and c[2] in [f"j{j}" for j in range(1, 21)]],
                             "the 21 are credited in main, not listed")
            self.assertEqual([c for c in fb if c[3] == "witness" or c[6]], [], "the 222 line has no witness")
            self.assertEqual(sorted(c[2] for c in fb if c[:2] == ["T1R", "S"]),
                             sorted(["base"] + [f"j{j}" for j in range(1, 52)]))
            for c in main + fb:
                self.assertEqual(c[7:], [doc["rows"][c[4]], doc["members"][doc["rows"][c[4]]]["edges"]], c[4])
            with self.assertRaises(Q.Refusal):
                Q.product_list(root, "other")
            doc["rows"].pop("fs4_T1B0_E_sig")
            (root / "members.json").write_text(json.dumps(doc))
            with self.assertRaises(Q.Refusal):
                Q.product_list(root, "main")


class T2Build(unittest.TestCase):
    """Apart from T2Queue, whose setUpClass a refused build would stop before any test runs."""
    def test_e7_the_generator_accepts_its_own_layout(self):
        q = Q.build(REPO, ROOT)
        self.assertEqual([len(j) for j in q["jobs"]], [10, 10, 10, 8])


# -------------------------------------------------------------------------------------------------- 3. the job
STUB_ENTRY = r'''import hashlib, json, os, pathlib, sys, time
a = sys.argv[1:]
root = pathlib.Path(a[a.index("--root") + 1])
line = " ".join(a)
if os.environ.get("FS4_FAIL") and os.environ["FS4_FAIL"] in line:
    exec(os.environ.get("FS4_FAIL_HOW", "sys.exit(1)"))
if os.environ.get("FS4_EXIT_CRASH") and os.environ["FS4_EXIT_CRASH"] in line:   # ROOT's crash of job 63796800
    import atexit, signal
    atexit.register(lambda: os.kill(os.getpid(), signal.SIGSEGV))
if a[0] == "prep":
    key = a[a.index("--key") + 1]
    if "--reuse-step3" not in a:
        d = root / "sets" / key
        d.mkdir(parents=True, exist_ok=True)
        (d / "INDEX.json").write_text(json.dumps({"key": key}))
    (root / "prep").mkdir(exist_ok=True)
    (root / "prep" / (key + ".json")).write_text(json.dumps({"key": key, "argv": a}))
elif a[0] == "members":
    rc = int(os.environ.get("FS4_MEMBERS_RC", "0"))
    if rc:
        sys.exit(rc)
    rows = json.loads(pathlib.Path(a[a.index("--rows") + 1]).read_text())
    dig = {k: hashlib.sha256(k.encode()).hexdigest() for k in set(rows.values())}
    doc = {"schema": "fs4-t1-members/1", "members": {dig[k]: {"edges": "sets/" + k} for k in dig},
           "rows": {t: dig[k] for t, k in rows.items()}}
    (root / "members.json").write_text(json.dumps(doc))
elif a[0] == "run":
    tid = a[a.index("--task-id") + 1]
    json.loads((root / "members.json").read_text())["rows"][tid]
    rel = next(l.split("\t")[5] for l in (root / "products.tsv").read_text().splitlines() if l.split("\t")[4] == tid)
    if tid not in os.environ.get("FS4_NO_PRODUCT", ""):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"argv": a, "cpus": os.environ.get("SLURM_CPUS_PER_TASK")}))
else:
    sys.exit(9)
'''
STUB_READ = r'''import os, pathlib, sys
a = sys.argv[1:]
need = {"fs4t1_manifest.py": (["build"], ["--root", "--products", "--members", "--t0-manifest"]),
        "fs4t1_readout.py": (["t1"], ["--manifest", "--t0-readout"])}[pathlib.Path(__file__).name]
if a[:1] != need[0] or any(not pathlib.Path(a[a.index(o) + 1]).exists() for o in need[1]):
    sys.exit(5)
pathlib.Path(a[a.index("--out") + 1]).write_text(" ".join(a))
sys.exit(int(os.environ.get("FS4_" + pathlib.Path(__file__).stem.upper() + "_RC", "0")))
'''


class T3Job(unittest.TestCase):
    """sbatch_fs4_t1.sh run locally on a stand-in deploy, through the chain prep -> run jobs -> readout. The chain is
    run once (setUpClass); each test starts from a copy of the root at one of its stages, at the same path."""
    CAPS = {"prep": 2.4, "run": 2.4, "readout": 0.3}
    # T1 erratum 6: a run job is regular (GPU readback gpu_regular), 0:45; prep and the readout stay debug, 0:30
    QOS = {"prep": "debug", "run": "gpu_regular", "readout": "debug"}
    TL = {"prep": "00:30:00", "run": "00:45:00", "readout": "00:30:00"}
    STEP = "13"  # STEP_LEFT for the chain, in node-hours
    ELAPSED = 600  # every stand-in job's sacct ElapsedRaw: 600 s x its nodes

    @classmethod
    def setUpClass(cls):
        if not shutil.which("git") or not shutil.which("bash"):
            raise unittest.SkipTest("needs git and bash")
        cls.tmp = tempfile.TemporaryDirectory()
        r = cls.r = Path(cls.tmp.name)
        cls.D, cls.OUT, cls.T0OUT = r / "deploy", r / "out", r / "t0"
        nd = cls.D / "nd-unfolding"
        nd.mkdir(parents=True)
        (nd / "estimator_stability_probe.py").write_text(
            f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport estimator_stability_probe as p\n"
            "sys.exit(p.main(sys.argv[1:]))\n")
        (nd / "fs4_t1_queue.py").write_text(
            f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport fs4_t1_queue as q\nsys.exit(q.main(sys.argv[1:]))\n")
        (nd / "fs4_t1_entry.py").write_text(STUB_ENTRY)
        shutil.copy(ND / "fs4_row_exit.py", nd)
        for name in ("fs4t1_manifest.py", "fs4t1_readout.py"):
            (nd / name).write_text(STUB_READ)
        (nd / "s5c_coverage.py").write_text("")
        (nd / "s1_assemble.py").write_text("")
        (cls.D / "setup_salloc_env.sh").write_text(f"export PYTHONPATH={str(r / 'mods')!r}\n")
        (r / "mods").mkdir()
        for m in ("lightgbm", "scipy"):
            (r / "mods" / f"{m}.py").write_text("")
        b = r / "bin"
        b.mkdir()
        stubs = {
            "fake_time": '#!/bin/bash\nshift 3\nexec "$@"\n',
            "sha256sum": '#!/bin/bash\nexec shasum -a 256 "$@"\n',
            # Slurm's readback; "show hostnames" lists the job's hosts nid0 .. nid<n-1>, as T0's stand-in does
            "scontrol": '#!/bin/bash\n'
                        'if [ "$1 $2" = "show hostnames" ]; then\n'
                        '  [ "$3" = "$SLURM_JOB_NODELIST" ] || exit 1\n'
                        '  for i in $(seq 0 $((SLURM_JOB_NUM_NODES - 1))); do echo "nid$i"; done; exit 0\n'
                        'fi\n[ "$1 $2" = "show job" ] || exit 1\n'
                        'echo "JobId=$3 JobName=$SLURM_JOB_NAME QOS=${FS4_QOS:-debug} TimeLimit=${FS4_TL:-00:30:00}"\n',
            # records its argv; exports SLURM_CPUS_PER_TASK as srun -c does and the --nodelist host as the step's
            # hostname (T0's node-step placement check, #2011); runs the step here
            "srun": '#!/bin/bash\nf=$(mktemp "$FS4_SRUN_LOG/call.XXXXXX")\nprintf "%s\\037" "$@" > "$f"\nc=""; h=""\n'
                    'while [ "${1#--}" != "$1" ]; do\n'
                    '  case "$1" in --cpus-per-task=*) c="${1#*=}";; --nodelist=*) h="${1#*=}";; esac; shift\ndone\n'
                    'export SLURM_CPUS_PER_TASK="$c" FS4_STEP_HOST="$h"\nexec "$@"\n',
            "hostname": '#!/bin/bash\necho "${FS4_STEP_HOST:-laptop}"\n',
            "nproc": '#!/bin/bash\necho 16\n',
            # the accounting readback: exactly `-j <id> -X -n -P -o State,ElapsedRaw,NNodes`, else rc 1; prints the
            # row job_ recorded for the id. FS4_SACCT_FAIL: rc 1, no row. FS4_SACCT_RC1: the row, then rc 1.
            # FS4_SACCT_STATE: that state. FS4_SACCT_TWICE: the row twice. FS4_SACCT_LAG=N (counts in
            # FS4_SACCT_LAG_DIR): each id reads RUNNING N times first, as accounting does just after a job ends.
            "sacct": '#!/bin/bash\n[ -z "$FS4_SACCT_FAIL" ] || exit 1\n'
                     '[ "$1 $3 $4 $5 $6 $7" = "-j -X -n -P -o State,ElapsedRaw,NNodes" ] && [ "$#" -eq 7 ] || exit 1\n'
                     'r=$(cat "$FS4_SACCT_DIR/$2") || exit 1\ns="${FS4_SACCT_STATE:-${r%%|*}}"\n'
                     'if [ -n "$FS4_SACCT_LAG" ]; then c="$FS4_SACCT_LAG_DIR/$2"; k=$(cat "$c" 2>/dev/null || echo 0)\n'
                     '  echo $((k + 1)) > "$c"; [ "$k" -ge "$FS4_SACCT_LAG" ] || s=RUNNING; fi\n'
                     'echo "$s|${r#*|}"\n[ -z "$FS4_SACCT_TWICE" ] || echo "$s|${r#*|}"\n[ -z "$FS4_SACCT_RC1" ] || exit 1\n',
            # the guard's re-reads of sacct (sleep 10) skip the wait; every other sleep is real, so the node barrier
            # polls once a second as on Slurm (E5 read 2: a no-op sleep let an early step spend its 120 polls at once)
            "sleep": '#!/bin/bash\n[ "$*" = 10 ] && exit 0\nexec /bin/sleep "$@"\n',
        }
        for name, text in stubs.items():
            (b / name).write_text(text)
            (b / name).chmod(0o755)
        summary = Q.write(Q.build(REPO, str(cls.OUT)), cls.OUT)
        (nd / Q.SUMS).write_text(Q0.sums(cls.OUT, summary["files"]))
        g = ["git", "-C", str(cls.D), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(cls.D)], check=True)
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "x"], check=True)
        cls.pin = subprocess.run(["git", "-C", str(cls.D), "rev-parse", "HEAD"], capture_output=True,
                                 text=True).stdout.strip()
        (cls.T0OUT / "read").mkdir(parents=True)
        for n in ("fs4-manifest-full.json", "fs4-readout-full.json"):
            (cls.T0OUT / "read" / n).write_text(json.dumps({"t0": n}))
        cls.t0_shas = [esp.sha256_path(cls.T0OUT / "read" / n) for n in ("fs4-manifest-full.json",
                                                                          "fs4-readout-full.json")]
        (r / "sacct").mkdir()
        # STAB_BARRIER_S: no test here waits the barrier out (the stand-in srun creates every step), so it is generous:
        # on a shared host under load a node step can take more than 20 s just to start (seen on omni-fleet at load 25)
        cls.env0 = {**os.environ, "STAB_TIME_BIN": str(b / "fake_time"), "PATH": f"{b}:{os.environ['PATH']}",
                    "FS4_SACCT_DIR": str(r / "sacct"), "STAB_BARRIER_S": "120"}
        cls.tpl = {}
        cls.tpl["empty"] = cls.snapshot("empty")
        cls.chain = {"prep": cls.job_(cls, "prep", 8)}
        cls.tpl["prep"] = cls.snapshot("prep")
        for k, n in enumerate((10, 10, 10, 8)):
            cls.chain[f"run-{k}"] = cls.job_(cls, "run", n, str(k), cap=f"{0.6 * n:g}")  # 0.6 per node (E6 item 5)
        cls.tpl["run"] = cls.snapshot("run")

    @classmethod
    def snapshot(cls, name):
        dst = cls.r / f"tpl-{name}"
        shutil.copytree(cls.OUT, dst, symlinks=True)
        return dst

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.env = dict(self.env0)
        self.at("empty")

    def at(self, stage):
        shutil.rmtree(self.OUT)
        shutil.copytree(self.tpl[stage], self.OUT, symlinks=True)

    @staticmethod
    def job_(self, mode, nodes, arg=None, cap=None, qos=None, tl=None, name=None, t0=None, env=None, step=None, limit=None):
        """One job: a fresh job id, and afterwards the sacct row of an ended job of ``nodes`` x ELAPSED s."""
        script = os.environ.get("FS4_SBATCH", str(ND / "sbatch_fs4_t1.sh"))  # the harness's mutant
        jid = str(100 + len(list(self.r.glob("srun-*"))))
        srun = self.r / f"srun-{mode}-{arg}-{jid}"
        srun.mkdir()
        e = {**(env if env is not None else self.env0), "SLURM_JOB_NUM_NODES": str(nodes), "SLURM_JOB_ID": jid,
             "SLURM_JOB_NODELIST": f"nid[0-{nodes - 1}]",
             "SLURM_JOB_NAME": name or f"fs4t1_{mode}", "FS4_QOS": qos or self.QOS.get(mode, "debug"),
             "FS4_TL": tl or self.TL.get(mode, "00:30:00"),
             "FS4_SRUN_LOG": str(srun)}
        extra = ([] if arg is None else [arg]) + ([] if limit is None else [limit])  # limit: a run job's TimeLimit (E7)
        if mode == "readout":
            extra += t0 if t0 is not None else [str(self.T0OUT), *self.t0_shas]
        p = subprocess.run(["bash", script, mode, str(self.D), self.pin, str(self.OUT),
                            str(self.CAPS[mode] if cap is None else cap), self.STEP if step is None else step] + extra,
                           capture_output=True, text=True, env=e, timeout=900)
        p.srun = [f.read_text().split("\x1f")[:-1] for f in sorted(srun.iterdir())]
        p.jid = jid
        (self.r / "sacct" / jid).write_text(f"COMPLETED|{self.ELAPSED}|{nodes}")
        return p

    def job(self, *a, **kw):
        return self.job_(self, *a, env=self.env, **kw)

    def refused(self, p, log):
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertFalse((self.OUT / log).exists(), "a refusal at start leaves no trace")

    def ids(self, name):
        return [c[0] for c in rows_of(self.OUT / name)]

    # ---------------------------------------------------------------------------------------- the whole chain
    def test_prep_then_every_run_job_then_the_readout(self):
        for k, p in self.chain.items():
            self.assertEqual(p.returncode, 0, f"{k}: {p.stderr[-2000:]}")
        self.at("run")
        P = self.OUT / "log-prep"
        done = json.loads((P / "DONE").read_text())
        self.assertEqual((done["tasks"], done["ended"], done["mode"]), (60, 60, "prep"))
        self.assertEqual(done["members_sha256"], esp.sha256_path(self.OUT / "members.json"))
        self.assertEqual(done["sums_sha256"], esp.sha256_path(P / "SHA256SUMS"))
        for k in range(8):
            self.assertEqual(sorted(x.stem for x in (P / f"node-{k}").glob("*.end")),
                             sorted(self.ids(f"prep-node-{k}.tsv")), f"prep node {k} ran its shard")
        self.assertEqual(sorted(f.name for f in (self.OUT / "charge").iterdir()),
                         sorted(p.jid for p in self.chain.values()), "every job is in the charge ledger")
        calls = self.chain["prep"].srun
        steps = [c for c in calls if "bash" in c and len(c) > c.index("bash") + 3]  # lane steps carry args after -c <script>
        checks = [c for c in calls if c not in steps]  # each node's host check first: bash -c 'echo $(hostname) ...'
        # E5: #2225's --gres=none on both srun lines (T1 steps are CPU-shaped: LightGBM on CPU, no GPU device)
        self.assertTrue(calls and all(c[5] == "--gres=none" for c in calls), calls)
        self.assertEqual(sorted(c[6] for c in checks), [f"--nodelist=nid{k}" for k in range(8)], "one check per node")
        # each step: srun ... --nodelist=<host> bash -c <step> _ <shard> <log> <cap> <k> <host> (T0's placement, #2011)
        self.assertEqual(sorted(c[6] for c in steps), [f"--nodelist=nid{k}" for k in range(8)], "one lane step per node")
        self.assertTrue(all(c[6] == f"--nodelist={c[-1]}" and c[-1] == f"nid{c[-2]}" for c in steps), steps)
        self.assertIn("lanes=8", self.chain["prep"].stdout, "T0_LANES unset is 8 lanes")
        self.assertEqual({c[-3] for c in steps}, {"0.3"}, "each node's gate cap is CAP_LEFT/8")
        self.assertIn("cap_node=0.3", self.chain["prep"].stdout)
        for k in range(4):  # E6 item 5: the plan's run caps are 0.6 per node (6.0 at 10 nodes, 4.8 at 8)
            self.assertIn("cap_node=0.6", self.chain[f"run-{k}"].stdout, f"run job {k}")
        prep_sums = (P / "SHA256SUMS").read_text()
        self.assertNotIn("sets/S/", prep_sums, "S's set is reused in place, not built")
        self.assertEqual(prep_sums.count("prep/"), 60)
        for k, n in enumerate((10, 10, 10, 8)):
            J = self.OUT / f"log-run-{k}"
            d = json.loads((J / "DONE").read_text())
            want = self.ids(f"job-{k}.tsv")
            self.assertEqual((d["tasks"], d["run"], d["members_sha256"]), (len(want), str(k), done["members_sha256"]))
            self.assertEqual(sorted(x.stem for x in J.glob("node-*/*.end")), sorted(want), f"run job {k}")
            self.assertEqual(len(list(J.glob("node-*"))), n)
            self.assertFalse((J / "READOUT").exists(), "no run job writes READOUT")
            rel = {c[4]: c[5] for c in rows_of(self.OUT / "products.tsv")}
            self.assertEqual(sorted(l.split()[1] for l in (J / "SHA256SUMS").read_text().splitlines()),
                             sorted(rel[t] for t in want), f"run job {k}'s SHA256SUMS is its own rows' products")
        self.assertFalse(list(self.OUT.glob("read*")), "nothing is read before the readout job")
        p = self.job("readout", 1, "main")
        self.assertEqual(p.returncode, 0, p.stderr)
        R = self.OUT / "log-readout-main"
        self.assertEqual((R / "READOUT").read_text().strip(), "0")
        self.assertEqual([c for c in p.srun if "bash" in c and len(c) > c.index("bash") + 3], [],
                         "the readout job runs no lanes (only its one node's host check)")
        self.assertEqual([c[5:7] for c in p.srun], [["--gres=none", "--nodelist=nid0"]])  # E5: --gres=none
        lst = (self.OUT / "read" / "products-main.tsv").read_text().splitlines()
        self.assertEqual(len(lst), 202)
        man = (self.OUT / "read" / "fs4t1-manifest-main.json").read_text().split(" ")
        self.assertEqual([opt(man, o) for o in ("--products", "--members", "--t0-manifest")],
                         [str(self.OUT / "read/products-main.tsv"), str(self.OUT / "members.json"),
                          str(self.T0OUT / "read/fs4-manifest-full.json")])
        rd = (self.OUT / "read" / "fs4t1-readout-main.json").read_text().split(" ")
        self.assertEqual(rd[0], "t1")
        self.assertEqual(opt(rd, "--t0-readout"), str(self.T0OUT / "read/fs4-readout-full.json"))
        f = self.job("run", 5, "fallback", cap=3.0)
        self.assertEqual(f.returncode, 0, f.stderr)
        self.assertEqual(json.loads((self.OUT / "log-run-fallback" / "DONE").read_text())["tasks"], 20)
        p = self.job("readout", 1, "fallback")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len((self.OUT / "read" / "products-fallback.tsv").read_text().splitlines()), 222)
        cpus = {json.loads(x.read_text())["cpus"] for x in (self.OUT / "runs").rglob("*.npz")}
        self.assertEqual(cpus, {None}, "the lanes unset srun's SLURM_CPUS_PER_TASK")

    # -------------------------------------------------------------------------------- a run job needs prep's
    def test_a_run_job_refuses_without_preps_done(self):
        p = self.job("run", 8, "3", cap=2.4)
        self.refused(p, "log-run-3")
        self.assertIn("no DONE receipt from prep", p.stderr)

    def test_a_run_job_refuses_after_a_prep_stop_or_failure(self):
        for f in ("STOP", "FAILED"):
            with self.subTest(f=f):
                self.at("prep")
                (self.OUT / "log-prep" / f).write_text("planted")
                self.refused(self.job("run", 8, "3", cap=2.4), "log-run-3")

    def test_a_run_job_refuses_members_json_off_its_sha(self):
        self.at("prep")
        m = self.OUT / "members.json"
        m.write_text(m.read_text().replace("sets/", "sets//", 1))
        p = self.job("run", 8, "3", cap=2.4)
        self.refused(p, "log-run-3")
        self.assertIn("members.json", p.stderr)
        self.at("prep")
        (self.OUT / "members.json").unlink()
        self.refused(self.job("run", 8, "3", cap=2.4), "log-run-3")

    def test_a_run_job_refuses_if_a_prep_task_never_ended(self):
        self.at("prep")
        next((self.OUT / "log-prep" / "node-5").glob("*.end")).unlink()
        p = self.job("run", 8, "3", cap=2.4)
        self.refused(p, "log-run-3")
        self.assertIn("never ended", p.stderr)

    def test_a_run_job_refuses_a_prep_done_that_does_not_count_its_tasks(self):
        self.at("prep")
        d = self.OUT / "log-prep" / "DONE"
        d.write_text(d.read_text().replace('"tasks": 60,', '"tasks": 59,'))
        self.refused(self.job("run", 8, "3", cap=2.4), "log-run-3")

    def test_a_run_job_holds_at_most_64_rows(self):
        self.at("prep")
        big = (self.OUT / "job-2.tsv").read_text() + "".join((self.OUT / "job-3.tsv").read_text().splitlines(True)[:8])
        self.assertEqual(len(big.splitlines()), 65)
        p = self.with_extra_job(big)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("at most 64 rows", p.stderr)

    def with_extra_job(self, text):
        """Run job 9 holding ``text``, its queue files committed to a second deploy's sums."""
        rows = text.splitlines(True)
        (self.OUT / "job-9.tsv").write_text(text)
        for i in range(0, len(rows), 8):
            (self.OUT / f"job-9-node-{i // 8}.tsv").write_text("".join(rows[i:i + 8]))
        D2 = self.r / f"deploy2-{len(list(self.r.glob('deploy2-*')))}"
        shutil.copytree(self.D, D2, symlinks=True)
        names = sorted(p.name for p in self.OUT.iterdir() if p.is_file() and p.suffix in (".tsv", ".json")
                       and p.name != "members.json")
        (D2 / "nd-unfolding" / Q.SUMS).write_text(Q0.sums(self.OUT, names))
        g = ["git", "-C", str(D2), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(g + ["commit", "-qam", "y"], check=True)
        pin = subprocess.run(["git", "-C", str(D2), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        script = os.environ.get("FS4_SBATCH", str(ND / "sbatch_fs4_t1.sh"))
        n = -(-len(rows) // 8)
        e = {**self.env, "SLURM_JOB_NUM_NODES": str(n), "SLURM_JOB_ID": "99", "SLURM_JOB_NODELIST": f"nid[0-{n - 1}]",
             "SLURM_JOB_NAME": "fs4t1_run", "FS4_SRUN_LOG": str(self.r), "FS4_QOS": "gpu_regular", "FS4_TL": "00:45:00"}
        return subprocess.run(["bash", script, "run", str(D2), pin, str(self.OUT), "2.4", self.STEP, "9"],
                              capture_output=True,
                              text=True, env=e, timeout=900)

    # ------------------------------------------- serial: earlier jobs' measured charge + its own bound fit STEP_LEFT
    # Every stand-in job is charged 600 s x its nodes: prep 8/6, run jobs 0-2 10/6 each, run job 3 8/6 node-h.
    def test_prep_refuses_unless_its_own_bound_fits_step_left(self):
        p = self.job("prep", 8, step="3.99")  # 8 x 0:30 = 4.0
        self.refused(p, "log-prep")
        self.assertIn("STOP to the compute-director", p.stderr)
        self.at("empty")
        self.assertEqual(self.job("prep", 8, step="4.0").returncode, 0)

    def test_a_run_job_adds_the_charge_before_it_to_its_own_bound(self):
        for step, rc in (("8.83", 2), ("8.84", 0)):  # prep's 4800 s + run job 0's 10 x 0:45 = 31800 s = 8.833 node-h
            with self.subTest(step=step):
                self.at("prep")
                p = self.job("run", 10, "0", cap=3.0, step=step)
                self.assertEqual(p.returncode, rc, p.stderr[-2000:])
                self.assertEqual((self.OUT / "log-run-0").exists(), rc == 0)

    def test_the_readout_sums_every_earlier_jobs_charge(self):
        for step, rc in (("8.16", 2), ("8.17", 0)):  # prep + run jobs 0-3 = 23/3 node-h, + 1 x 0:30
            with self.subTest(step=step):
                self.at("run")
                p = self.job("readout", 1, "main", step=step)
                self.assertEqual(p.returncode, rc, p.stderr[-2000:])

    def test_a_job_refused_at_start_is_charged_to_the_next(self):
        for step, rc in (("10.49", 2), ("10.5", 0)):  # prep, the refused attempt (8 and 10 x 600 s), + 10 x 0:45
            with self.subTest(step=step):
                self.at("prep")
                self.refused(self.job("run", 10, "0", cap=3.0, qos="debug"), "log-run-0")  # E6: a run job is regular
                p = self.job("run", 10, "0", cap=3.0, step=step)
                self.assertEqual(p.returncode, rc, p.stderr[-2000:])

    def test_accounting_lag_is_read_again_not_refused(self):
        self.at("prep")
        lag = self.r / f"lag-{len(list(self.r.glob('lag-*')))}"
        lag.mkdir()
        self.env.update(FS4_SACCT_LAG="3", FS4_SACCT_LAG_DIR=str(lag))
        p = self.job("run", 10, "0", cap=3.0)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        self.assertEqual(sorted((f.name, f.read_text().strip()) for f in lag.iterdir()),
                         [(self.ids_in_ledger()[0], "4")], "prep's row was read until it showed an ended state")

    def ids_in_ledger(self):
        return sorted(f.name for f in (self.OUT / "charge").iterdir())

    def test_the_charge_guard_fails_closed(self):
        for case, env in (("sacct fails", {"FS4_SACCT_FAIL": "1"}), ("a row, then rc 1", {"FS4_SACCT_RC1": "1"}),
                          ("two rows", {"FS4_SACCT_TWICE": "1"}), ("a job still running", {"FS4_SACCT_STATE": "RUNNING"}),
                          ("a ledger entry that is not a job id", None)):
            with self.subTest(case=case):
                self.at("prep")
                if env is None:
                    (self.OUT / "charge" / "x1").write_text("")
                else:
                    self.env.update(env)
                self.refused(self.job("run", 10, "0", cap=3.0), "log-run-0")
                self.env = dict(self.env0)
        self.at("prep")
        self.assertEqual(self.job("run", 10, "0", cap=3.0).returncode, 0, "the same job runs when sacct answers")

    def test_step_left_is_a_positive_decimal(self):
        for step in ("", "0", "1e9", "-3", "11 "):
            with self.subTest(step=step):
                self.refused(self.job("prep", 8, step=step), "log-prep")

    # ------------------------------------------------------------------------------------- the job's own limits
    def test_the_node_count_is_the_shard_files(self):
        self.at("prep")
        self.refused(self.job("run", 2, "3", cap=0.6), "log-run-3")
        self.at("empty")
        self.refused(self.job("prep", 1, cap=0.3), "log-prep")

    def test_the_run_and_readout_arguments(self):
        self.at("prep")
        for arg in ("x", "", "4;", "-1"):
            with self.subTest(arg=arg):
                self.refused(self.job("run", 8, arg, cap=2.4), f"log-run-{arg}")
        for arg in ("fallback-node-0", "3-node-1"):  # queue files that exist and are not a run job
            with self.subTest(arg=arg):
                self.refused(self.job("run", 0, arg, cap=0.6), f"log-run-{arg}")
        self.refused(self.job("smoke", 1, cap=0.3), "log-smoke")
        self.at("run")
        self.refused(self.job("readout", 1, "other"), "log-readout-other")

    def test_the_job_must_be_in_the_fs4t1_family(self):
        p = self.job("prep", 8, name="fs4_t0_full")
        self.refused(p, "log-prep")
        self.assertIn("fs4t1_", p.stderr)

    def test_prep_qos_and_timelimit_are_debug_and_0_30(self):
        self.refused(self.job("prep", 8, qos="regular_1"), "log-prep")
        self.refused(self.job("prep", 8, tl="01:00:00"), "log-prep")
        self.assertEqual(self.job("prep", 8, qos="debug_preempt").returncode, 0, "debug_* is debug")

    def test_e5_gpu_debug_is_the_only_gpu_qos(self):
        """E5 (#2225 in kind): prep (and the readout) are debug 0:30, as T0's smoke, so they accept the smoke's gpu_debug
        readback and no other GPU QOS. Since erratum 6 the run jobs are regular 0:45 (test_e6_*)."""
        self.refused(self.job("prep", 8, qos="gpu_regular"), "log-prep")
        self.refused(self.job("prep", 8, qos="gpu_debugx"), "log-prep")
        self.refused(self.job("prep", 8, qos="gpu_debug_extra"), "log-prep")  # binding read 1: no gpu_debug_* suffix
        self.assertEqual(self.job("prep", 8, qos="gpu_debug").returncode, 0, "gpu_debug is the GPU debug readback")

    def test_e6_a_run_job_is_regular_and_0_45(self):
        """T1 erratum 6: a run job's QOS and TimeLimit are literals, regular (GPU readback gpu_regular) and 00:45:00;
        it refuses debug, gpu_debug, 0:30 and 1:10 (T0 FULL's limit) at readback, before anything is written."""
        self.at("prep")
        for kw in ({"qos": "debug"}, {"qos": "debug_preempt"}, {"qos": "gpu_debug"}, {"qos": "gpu_regularx"},
                   {"qos": "gpu_regular_extra"}, {"tl": "00:30:00"}, {"tl": "01:10:00"}, {"tl": "00:45:01"}):
            with self.subTest(**kw):
                p = self.job("run", 10, "0", cap=3.0, **kw)
                self.refused(p, "log-run-0")
                self.assertRegex(p.stderr, "QOS .*, not regular|TimeLimit .*, not 00:45:00")
        for qos in ("regular_1", "gpu_regular"):
            with self.subTest(accepts=qos):
                self.at("prep")
                p = self.job("run", 10, "0", cap=6.0, qos=qos)  # 0.6 per node: over 0:30's 1500 s, within 0:45's 2400
                self.assertEqual(p.returncode, 0, p.stderr[-2000:])

    def test_e7_a_run_jobs_limit_is_0_45_or_1_00(self):
        """T1 erratum 7: the eighth argument, 00:45:00 or 01:00:00. Slurm's readback must be the one it names, and any other
        value is refused, whatever Slurm shows."""
        for want, tl in (("01:00:00", "01:00:00"), ("00:45:00", "00:45:00"), ("", "00:45:00")):
            with self.subTest(accepts=want):
                self.at("prep")
                cap = 9.0 if want == "01:00:00" else 6.0  # 0.9 per node: 3240 s, over 0:45's 2400, within 1:00's 3300
                p = self.job("run", 10, "0", cap=cap, tl=tl, limit=want)
                self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        self.at("prep")
        for want, tl in (("01:00:00", "00:45:00"), ("00:45:00", "01:00:00"), (None, "01:00:00")):
            with self.subTest(named=want, slurm=tl):
                p = self.job("run", 10, "0", cap=3.0, tl=tl, limit=want)
                self.refused(p, "log-run-0")
                self.assertIn("TimeLimit " + tl, p.stderr)
        for want in ("00:30:00", "01:10:00", "1:00:00", "00:45:01", "02:00:00", "00:45:00 ", "x"):
            with self.subTest(refuses=want):
                p = self.job("run", 10, "0", cap=3.0, tl=want, limit=want)
                self.refused(p, "log-run-0")
                self.assertIn("a run job's TimeLimit is 00:45:00 or 01:00:00", p.stderr)

    def test_e7_the_charge_guard_counts_a_1_00_run_job_at_1_00(self):
        for step, rc in (("11.33", 2), ("11.34", 0)):  # prep's 4800 s + 10 x 1:00 = 40800 s = 11.333 node-h
            with self.subTest(step=step):
                self.at("prep")
                p = self.job("run", 10, "0", cap=3.0, tl="01:00:00", limit="01:00:00", step=step)
                self.assertEqual(p.returncode, rc, p.stderr[-2000:])

    def test_e6_prep_and_the_readout_refuse_regular(self):
        """T1 erratum 6 changes the run jobs only: prep and the readout still refuse regular and 0:45, alone and as a
        run job's full readback (QOS and TimeLimit together, so a widened mode cannot pass on the other default)."""
        for kw in ({"qos": "regular"}, {"qos": "gpu_regular"}, {"tl": "00:45:00"},
                   {"qos": "regular", "tl": "00:45:00"}, {"qos": "gpu_regular", "tl": "00:45:00"}):
            with self.subTest(mode="prep", **kw):
                self.at("empty")
                self.refused(self.job("prep", 8, **kw), "log-prep")
            with self.subTest(mode="readout", **kw):
                self.at("run")
                self.refused(self.job("readout", 1, "main", **kw), "log-readout-main")

    def test_e5_t0_lanes_is_an_integer_from_1_to_8(self):
        """E5 (#2225 in kind): P=${T0_LANES-8}, checked by the parent's own line before any queue read; env.log records
        the lanes and MemTotal (a STOP test, as T0's: no 'unreadable' fallback)."""
        for bad in ("", "9", "4x"):
            with self.subTest(T0_LANES=bad):
                self.env["T0_LANES"] = bad
                p = self.job("prep", 8)
                self.refused(p, "log-prep")
                self.assertIn("T0_LANES", p.stderr)
                # binding read 1: the charge rule (E4, the compute-director) records the job before ANY refusal, so a
                # job refused for its lane count is in the ledger, charged to the next; nothing else is written
                self.assertEqual(sorted(f.name for f in (self.OUT / "charge").iterdir() if f.name == p.jid), [p.jid])
        self.env["T0_LANES"] = "4"
        p = self.job("prep", 8)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:] + "".join(
            f"\n{f.relative_to(self.OUT)}: {f.read_text()}" for f in sorted((self.OUT / "log-prep").glob("**/STOP"))))
        self.assertIn("lanes=4", p.stdout)
        log = (self.OUT / "log-prep" / "env.log").read_text()
        self.assertIn("lanes: P=4 (T0_LANES 4)", log)
        self.assertRegex(log, r"(?m)^MemTotal:\s+\d+ kB$")
        self.assertNotIn("MemTotal: unreadable", log)

    def test_a_cap_that_does_not_fit_the_mode_reserve_refuses(self):
        self.refused(self.job("prep", 8, cap=3.4), "log-prep")  # 1530 s per node > 1800 - 300
        self.at("run")
        self.refused(self.job("readout", 1, "main", cap=0.35), "log-readout-main")  # 1260 s > 1800 - 600
        self.at("prep")
        self.refused(self.job("run", 10, "0", cap=6.75), "log-run-0")  # E6: 2430 s per node > 2700 - 300

    def test_queue_files_other_than_the_committed_sums_refuse(self):
        self.at("prep")
        f = self.OUT / "job-3-node-1.tsv"
        f.write_text(f.read_text().replace("--install\tB0", "--install\tR", 1))
        self.refused(self.job("run", 8, "3", cap=2.4), "log-run-3")

    # ----------------------------------------------------------------------------------- prep's own failures
    def test_a_failed_members_compose_fails_prep(self):
        self.env["FS4_MEMBERS_RC"] = "3"
        p = self.job("prep", 8)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertTrue((self.OUT / "log-prep" / "FAILED").read_text().startswith("members rc=3"))
        self.assertFalse((self.OUT / "log-prep" / "DONE").exists())

    def test_a_missing_product_fails_its_run_job(self):
        self.at("prep")
        self.env["FS4_NO_PRODUCT"] = self.ids("job-3.tsv")[4]
        p = self.job("run", 8, "3", cap=2.4)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertTrue((self.OUT / "log-run-3" / "FAILED").read_text().startswith("SHA256SUMS"))
        self.assertFalse((self.OUT / "log-run-3" / "DONE").exists())

    # ------------------------------------------------------------------------------------ T1-EXIT-1224: a row's end
    def test_a_row_that_crashes_in_an_exit_routine_is_done(self):
        """job 63796800: a row had written its product and left with 0, then an exit routine crashed. The job goes on."""
        self.at("prep")
        self.env["FS4_EXIT_CRASH"] = tid = self.ids("job-3-node-1.tsv")[2]
        p = self.job("run", 8, "3", cap=2.4)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        J = self.OUT / "log-run-3"
        self.assertTrue((J / "node-1" / f"{tid}.end").exists())
        self.assertEqual(json.loads((J / "DONE").read_text())["ended"], len(self.ids("job-3.tsv")))

    def test_a_row_that_fails_still_stops_the_job(self):
        """a number, a text, an exception, a signal, and a failure whose exit routine crashes too"""
        for how in ("sys.exit(5)", "sys.exit(256)", "sys.exit('refusing: x')", "raise ValueError('broken row')",
                    "os.kill(os.getpid(), 9)", "os.kill(os.getpid(), 11)",
                    "import atexit; atexit.register(lambda: os.kill(os.getpid(), 11)); sys.exit(5)"):
            with self.subTest(how=how):
                self.at("prep")
                self.env["FS4_FAIL"], self.env["FS4_FAIL_HOW"] = (tid := self.ids("job-3-node-1.tsv")[2]), how
                p = self.job("run", 8, "3", cap=2.4)
                self.assertEqual(p.returncode, 1, p.stderr[-2000:])
                J = self.OUT / "log-run-3"
                self.assertFalse((J / "DONE").exists())
                self.assertFalse((J / "node-1" / f"{tid}.end").exists())
                self.assertIn("a task failed on node 1", (J / "node-1" / "STOP").read_text())
                log = (J / "node-1" / "tasks" / f"{tid}.log").read_text()
                self.assertEqual("refusing: x\n" in log, "refusing" in how, log)
                self.assertEqual("ValueError: broken row\n" in log, "ValueError" in how, log)

    # ------------------------------------------------------------------------------------------- the readout
    def test_the_readout_refuses_without_every_run_jobs_done(self):
        self.at("run")
        (self.OUT / "log-run-2" / "DONE").unlink()
        p = self.job("readout", 1, "main")
        self.refused(p, "log-readout-main")
        self.assertIn("run job 2", p.stderr)
        self.at("run")
        self.refused(self.job("readout", 1, "fallback"), "log-readout-fallback")  # the fallback job never ran

    def test_the_readout_refuses_a_run_job_stop_or_failure(self):
        for f in ("STOP", "FAILED", "node-1/STOP"):
            with self.subTest(f=f):
                self.at("run")
                (self.OUT / "log-run-1" / f).write_text("planted")
                self.refused(self.job("readout", 1, "main"), "log-readout-main")

    def test_the_readout_refuses_a_changed_product(self):
        self.at("run")
        rel = (self.OUT / "log-run-0" / "SHA256SUMS").read_text().splitlines()[3].split()[1]
        (self.OUT / rel).write_text("changed")
        self.refused(self.job("readout", 1, "main"), "log-readout-main")

    def test_the_readout_refuses_sums_other_than_the_done_records(self):
        self.at("run")
        s = self.OUT / "log-run-0" / "SHA256SUMS"
        rel = s.read_text().splitlines()[3].split()[1]
        (self.OUT / rel).write_text("changed")
        s.write_text(subprocess.run(["shasum", "-a", "256", *[l.split()[1] for l in s.read_text().splitlines()]],
                                    cwd=self.OUT, capture_output=True, text=True, check=True).stdout)
        p = self.job("readout", 1, "main")
        self.refused(p, "log-readout-main")
        self.assertIn("SHA256SUMS its DONE records", p.stderr)

    def test_the_readout_refuses_a_run_done_at_another_members_sha(self):
        self.at("run")
        d = self.OUT / "log-run-3" / "DONE"
        doc = json.loads(d.read_text())
        d.write_text(d.read_text().replace(doc["members_sha256"], "0" * 64))
        self.refused(self.job("readout", 1, "main"), "log-readout-main")

    def test_the_readout_refuses_a_run_done_that_does_not_count_its_tasks(self):
        self.at("run")
        d = self.OUT / "log-run-3" / "DONE"
        d.write_text(d.read_text().replace('"tasks": 45,', '"tasks": 44,'))
        self.refused(self.job("readout", 1, "main"), "log-readout-main")

    def test_the_readout_refuses_changed_prep_files(self):
        self.at("run")
        (self.OUT / "sets" / "B_nominal" / "INDEX.json").write_text("{}")
        p = self.job("readout", 1, "main")
        self.refused(p, "log-readout-main")
        self.assertIn("prep's files", p.stderr)
        s = self.OUT / "log-prep" / "SHA256SUMS"  # the sums rewritten to the changed file: not the ones DONE records
        s.write_text(subprocess.run(["shasum", "-a", "256", *[l.split()[1] for l in s.read_text().splitlines()]],
                                    cwd=self.OUT, capture_output=True, text=True, check=True).stdout)
        self.refused(self.job("readout", 1, "main"), "log-readout-main")

    def test_the_readout_refuses_t0s_files_off_their_sha(self):
        self.at("run")
        for t0 in ([str(self.T0OUT), "0" * 64, self.t0_shas[1]], [str(self.T0OUT), self.t0_shas[0], "0" * 64],
                   [str(self.T0OUT), self.t0_shas[0]], [str(self.r / "nowhere"), *self.t0_shas]):
            with self.subTest(t0=t0[1:]):
                self.refused(self.job("readout", 1, "main", t0=t0), "log-readout-main")

    def test_a_failed_readout_fails_the_job(self):
        self.at("run")
        self.env["FS4_FS4T1_MANIFEST_RC"] = "3"
        p = self.job("readout", 1, "main")
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual((self.OUT / "log-readout-main" / "READOUT").read_text().strip(), "3")


if __name__ == "__main__":
    unittest.main()
