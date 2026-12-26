"""Tests of the MODEL SPREAD (B) package (make_ms.py and what it writes).

    python3 -I -B test_ms.py

Each check is computed from committed records independently of make_ms.py's own code where it can be: the
roster, the archive manifest lines, the prep digests and run_pilot's LANES are re-read here, not imported.
"""
import contextlib
import copy
import csv
import difflib
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
FM = ENS / "final-members-20261210"
FINAL = ENS / "repilot-lr-20261209/tables/final-members.json"
TASKS = ["L-5D-PV_e_tune_v1", "L-5D-PV_e_genie_mec", "L-5D-PV_e_nuwro", "L-5D-PV_e_gibuu",
         "L-5D-PV_e_closure_tune_v1", "L-5D-PV_e_closure_nuwro"]
ARCHIVE = HERE.parents[1] / "fd/referee-sensitivity-20261111/hpss/run-20261112"
PREP = REPO / "nd-unfolding/pv-ladder/prep-SHA256SUMS"
PVL_TAR = "/home/j/josephrb/mnv-rsn-inputs-20261111/pvl_products.tar"


def load_ms():
    spec = importlib.util.spec_from_file_location("make_ms_under_test", HERE / "make_ms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def table(name="model-spread.json"):
    return json.loads((HERE / "tables" / name).read_text())


def templates():
    by = {a["attempt"]: a for a in json.loads(FINAL.read_text())["attempts"]}
    return by["m7b"], by["m7g"]


def rerun_block_now():
    ms = load_ms()
    return ms.rerun_block({"submit": (HERE / "tables/model-spread.json").read_bytes(),
                           "smoke": (HERE / "tables/smoke-ms.json").read_bytes()})


class Generated(unittest.TestCase):
    def test_check_is_clean(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_ms.py"), "--check"], capture_output=True,
                           text=True, cwd=REPO)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "model-spread: OK"), r.stderr)

    def test_shell_syntax(self):
        for name in ("login_ms.sh", "fetch_ms.sh", "connect_ms.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / name)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}")

    def test_copies_are_byte_identical(self):
        for name in ("check_presubmit_f.py", "check_smoke_receipt_f.py"):
            self.assertEqual((HERE / name).read_bytes(), (FM / name).read_bytes(), name)

    def test_launcher_pins_the_login_fetch_and_smoke_check(self):
        src = (HERE / "connect_ms.sh").read_text()
        sha = lambda n: hashlib.sha256((HERE / n).read_bytes()).hexdigest()  # noqa: E731
        self.assertIn(f"\nSL_SHA={sha('login_ms.sh')}\n", src)
        self.assertIn(f"\nSF_SHA={sha('fetch_ms.sh')}\n", src)
        self.assertIn(f'[ "${{sc%% *}}" = {sha("check_smoke_receipt_f.py")} ]', src)

    def test_login_binds_the_tables_it_runs(self):
        src = (HERE / "login_ms.sh").read_text()
        sums = re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", src, flags=re.S)[1]
        bound = dict(reversed(line.split("  ", 1)) for line in sums.splitlines())
        rel = HERE.relative_to(REPO).as_posix()
        for name in ("tables/model-spread.json", "tables/smoke-ms.json", "tables/carrier-members.json",
                     "check_input_roots_f.py", "check_presubmit_f.py"):
            self.assertEqual(bound.get(f"{rel}/{name}"), hashlib.sha256((HERE / name).read_bytes()).hexdigest(), name)
        for line in src.splitlines():
            if line.startswith("TABLES_"):
                for spec in line.split("=", 1)[1].strip('"').split():
                    path, digest = spec.rsplit(":", 1)
                    self.assertEqual(hashlib.sha256((REPO / path).read_bytes()).hexdigest(), digest, path)
        self.assertNotIn("final-members-20261210/tables/period-members.json", src)
        self.assertNotIn("submit-p", src.split("# --- TABLES")[1])
        for name in ("TABLES_SUBMITP=", "TABLES_PONLY=", "TABLES_SMOKEP="):
            self.assertFalse(any(ln.startswith(name) for ln in src.splitlines()), name)

    def test_the_blinding_scan_covers_this_packages_tables(self):
        self.assertIn('index($2, "/model-spread-b-20261211/tables/")', (HERE / "connect_ms.sh").read_text())


def final_members_own():
    """{file: patterns} of the lines that only final-members' login and launcher have since 2026-12-24 (the exact copy of its
    re-validation modes, their wait for the result, the stop file): the very lines its own test lists, so they can't drift."""
    spec = importlib.util.spec_from_file_location("test_final_c_lines", FM / "test_final_c.py")
    t = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t)
    return {"login_f.sh": [*(re.escape(x) for x in t.SPARSE_LINES + t.EXACT_LINES), r"(wrapper|[0-9a-f]{40})\t/[A-Za-z0-9_./*-]+",
                           r"# --- (PATTERNS \(written by make_final_c\.py .*|end PATTERNS)", r"#      smoke-r and submit-r \(the director, 2026-12-24\): .*",
                           r"#      bound\), a cap of their own, and every file of deploy-exact-needs\.tsv .*"],
            "connect_f.sh": [f"{x}.*" for x in t.RESULT_LINES]}


class DerivedDiffs(unittest.TestCase):
    """Every line that differs from final-members' generated file is on this file's allowlist."""
    ALLOW = {
        ("login_f.sh", "login_ms.sh"): [
            r"# The (FINAL-MEMBERS|MODEL SPREAD \(B\)) job's login step .*", r"# model-spread-b-20261211/make_ms.py .*",
            r"# and their lines removed\)\. Below, final-members' description: mode one of",
            r"# submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?\. GENERATED by final-members-20261210/make_final_c.py .*",
            r"HF=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/(final-members-20261210|model-spread-b-20261211)",
            r'TABLES_(SUBMIT|SUBMITP|PONLY|SMOKE|SMOKEP|SUBMITR|SMOKER)=".*"',
            # final-members' re-validation modes (DIR-RULING-F0-SAMECODE-REF-1220 (i)); model spread has none
            r"  submit-r\) J=enspilotfr; PW=\$P/ensemble-final-reval-20261220; ROSTER=m5,m6,m7,m4e",
            r"          TABLES=\$TABLES_SUBMITR; QOS=regular; THIS=2\.0; TL=01:00:00 ;;",
            r"  smoke-r\) J=enspilotfsr; PW=\$P/ensemble-final-smoke-reval-20261220; ROSTER=m5,m6,m7,m4e",
            r"          TABLES=\$TABLES_SMOKER; QOS=debug; THIS=1\.0; TL=00:30:00 ;;",
            r"  (submit|submit-p|p-only|smoke|smoke-p)\) J=enspilot(f|fp|fo|fs|fsp|m|ms); PW=\$P/ensemble-(final|ms)[-a-z]*-2026121[12]; ROSTER=.*",
            r"          TABLES=\$TABLES_(SUBMITP|PONLY|SMOKEP); QOS=(regular|debug); THIS=[12]\.0; TL=0[01]:[03]0:00 ;;",
            r'  \*\) echo "STOP mode must be one of submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?"; exit 2 ;;',
            r'\[ -n "\$TABLES" \] \|\| \{ echo "STOP mode \$MODE has no tables( \(P is not staged: no committed stage receipt at generation\))?"; exit 2; \}',
            r'\[ "\$MODE" = submit-p \] && \[ -e "\$P/ensemble-final-20261211" \] .*',
            r"[0-9a-f]{64}  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/(final-members-20261210|model-spread-b-20261211|repilot-lr-20261209)/.*",
            # final-members' sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)); model spread keeps its full clone
            r"#      commit the tables schedule, each clean at its commit;( all SPARSE \(DIR-RULING-F0-REVAL-INODES-1220 \(B\), in)?",
            r"#      (DIR-OK-SPARSE-DEPLOY-DESIGN-1220's shape\)|deploy-cone-wrapper\.txt and each worktree's|are their bytes\), set before each checkout).*",
            r"DEPLOY_INODE_CAP=\d+ +# the sparse deploy \(wrapper \+ producer worktrees\) at most: \d+",
            r" +# \(submit-p: wrapper \d+ \+ 4 producers\) at [0-9a-f]{8} \(sparse-deploy-20261220/receipts\), \+30%,", r" +# rounded up; more: STOP",
            r'gv=\$\(git --version\) \|\| stop "git --version"', r'echo "git: \$gv"', r"\[\[ \$gv =~ \^git\\ version\\ .*",
            r'  && \{ \[ "\$\{BASH_REMATCH\[1\]\}" -gt 2 \] .*', r'  \|\| stop "git \[\$gv\] is not 2\.36 or later \(the sparse deploy needs it\)"',
            r"# --- (CONE \(written by make_final_c\.py .*|end CONE)", r"cat > \"\$PW/cone-(wrapper|producer)\.txt\" <<'CONE'", r"CONE",
            r"(2d-unfolding|nd-unfolding|docs/orchestration/state/(measurement-paper/5d-community-20261024/[A-Za-z0-9_./-]+|s5p/ratios/nullsF))",
            r'\[ -s "\$PW/cone-wrapper\.txt" \] && \[ -s "\$PW/cone-producer\.txt" \] \|\| stop "a CONE block is empty .*',
            r'git clone --quiet( --no-checkout)? "\$URL" "\$W"( && git -C "\$W" checkout --quiet --detach "\$M" \|\| stop clone| \\)',
            r'  && git -C "\$W" (sparse-checkout set --cone --no-sparse-index --stdin < "\$PW/cone-wrapper\.txt" \\|checkout --quiet --detach "\$M" \|\| stop clone)',
            r' *sl=\$\(git -C "\$(W|DD/producer-\$c)" sparse-checkout list\) .*', r' *xs=\$\(git -C "\$(W|DD/producer-\$c)" config --get index\.sparse\) .*',
            r' *echo "(wrapper|producer) cone=\[.*', r' *\[ "\$sl" = "\$\(cat "\$PW/cone-(wrapper|producer)\.txt"\)" \] && \[ "\$xs" = false \] .*',
            r'cmp -s "\$PW/cone-wrapper\.txt" "\$W/\$HF/deploy-cone-wrapper\.txt" .*', r"  \|\| stop \"a CONE block is not the clone's deploy-cone file\"",
            r'  git -C "\$W" worktree add --quiet( --no-checkout)? --detach "\$DD/producer-\$c" "\$c"( \|\| stop "worktree \$c"| \\)',
            r'    && git -C "\$DD/producer-\$c" (sparse-checkout set --cone --no-sparse-index --stdin < "\$PW/cone-producer\.txt" \\|checkout --quiet --detach "\$c" \|\| stop "worktree \$c")',
            r'ni=\$\(set -o pipefail; find "\$DD" -xdev \| wc -l\) .*', r'echo "deploy_inodes=\$ni cap=\$DEPLOY_INODE_CAP"', r'\[ "\$ni" -le "\$DEPLOY_INODE_CAP" \] .*',
        ],
        ("fetch_f.sh", "fetch_ms.sh"): [
            r"# The (FINAL-MEMBERS|MODEL SPREAD \(B\)) job's fetch .*", r"# model-spread-b-20261211/make_ms.py .*",
            r"# section \(the one write: PW/rerun/\)\. Below, final-members':",
            r"# GENERATED by",
            r"  (submit|submit-p|p-only|smoke|smoke-p)\) PW=/pscratch/sd/j/josephrb/ensemble-(final|ms)[-a-z]*-2026121[12] ;;",
            r"  (submit-r|smoke-r)\) PW=/pscratch/sd/j/josephrb/ensemble-final(-smoke)?-reval-20261220 ;;",
            r'  \*\) echo "STOP the kind must be one of submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?"; exit 2 ;;',
        ],
        ("connect_f.sh", "connect_ms.sh"): [
            r"# The (FINAL-MEMBERS|MODEL SPREAD \(B\)) job's laptop launcher.*", r"# model-spread-b-20261211/make_ms.py .*",
            r"# a submit needs the smoke line\)\. Below, final-members' description: GENERATED by",
            r"# final-members-20261210/make_final_c.py from pilot-c-20261209/connect_c.sh: the modes \(submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?\), a submit's",
            r"# smoke-pass lines? \(submit: smoke(; p-only: smoke-p; submit-p: both)?\), the blinding scan's table dirs\. Below,",
            r"OUTROOT=/Users/josephbailey/lr-data/ensemble-(final|ms)", r"S[LF]=\$HERE/(login|fetch)_(f|ms)\.sh",
            r"S[LF]_SHA=[0-9a-f]{64}",
            r'  submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?\) \[ "\$#" -eq 4 \] .*',
            r'          case "\$KIND" in submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?\) ;; .*',
            r'  \*\) echo "REFUSED: usage: <sha> <token> <mode> <M> \| fetch <kind> \[--check-only\], mode and kind one of submit(\|submit-p\|p-only)?\|smoke(\|smoke-p)?(\|submit-r\|smoke-r)?"; exit 2 ;;',
            r'.*index\(\$2, "/repilot-lr-20261209/tables/"\)( \|\| index\(\$2, "/model-spread-b-20261211/tables/"\))?\)\' "\$SNAP"\).*',
            r'  (submit-p|p-only)\) NEED=".*" ;;',
            r'  submit-r\) NEED="smoke-r" ;;',
            r"      smoke-r\) KJ=enspilotfsr; KPW=/pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220; KROSTER=m5,m6,m7,m4e",
            r"      smoke(-p)?\) KJ=enspilot(fs|fsp|ms); KPW=/pscratch/sd/j/josephrb/ensemble-(final|ms)[-a-z]*-2026121[12]; KROSTER=.*",
            r'        KTABLES=".*" ;;',
        ],
        ("check_input_roots_f.py", "check_input_roots_f.py"): [
            r'"""GENERATED by (final-members-20261210/make_final_c.py from pilot-c-20261209/check_input_roots.py: ROOTS gains|model-spread-b-20261211/make_ms.py through .*)',
            r"pilot-c-20261209/check_input_roots.py: ROOTS gains",
        ],
        ("tables/carrier-members.json", "tables/carrier-members.json"): [r' "note": "GENERATED by .*'],
    }

    def test_only_allowlisted_lines_differ(self):
        block, own = rerun_block_now(), final_members_own()
        for (old, new), allow in self.ALLOW.items():
            allow = allow + own.get(old, [])
            self.assertFalse(set(own.get(old, [])) & {"", ".*"})
            a = (FM / old).read_text().splitlines()
            text = (HERE / new).read_text()
            if new == "fetch_ms.sh":       # the RERUN-CHECK section: exactly make_ms's block, once, then the rest as before
                self.assertEqual(text.count(block), 1, "fetch_ms.sh does not hold the generated RERUN-CHECK block once")
                text = text.replace(block, "")
            b = text.splitlines()
            changed = [ln[2:] for ln in difflib.ndiff(a, b) if ln[:2] in ("- ", "+ ")]
            self.assertTrue(changed, f"{new}: no line differs from {old}")
            bad = [ln for ln in changed if not any(re.fullmatch(p, ln) for p in allow)]
            self.assertEqual(bad, [], f"{new} vs {old}")

    def test_the_period_modes_are_gone(self):
        for name in ("login_ms.sh", "fetch_ms.sh", "connect_ms.sh"):
            src = (HERE / name).read_text()
            for word in (r"submit-p\b", r"p-only\b", r"smoke-p\b", r"enspilotf", r"ensemble-final-", r"login_f\.sh",
                         r"fetch_f\.sh"):
                hit = re.search(word, src)
                self.assertIsNone(hit, f"{name}: {word} at offset {hit and hit.start()}")


class ClassTable(unittest.TestCase):
    def setUp(self):
        self.doc = table()
        self.m7b, self.m7g = templates()

    def test_rows_are_the_tasks_in_order_each_model_spread(self):
        self.assertEqual([a["product"] for a in self.doc["attempts"]], [f"{t}.npz" for t in TASKS])
        self.assertEqual(set(self.doc["classes"].values()), {"model spread"})
        self.assertEqual(sorted(self.doc["classes"]), sorted(a["attempt"] for a in self.doc["attempts"]))
        for a in self.doc["attempts"]:
            self.assertEqual(a["cmd"][a["cmd"].index("--class") + 1], "model spread")
            self.assertEqual(a["producer_commit"], "ee299e106ca0a79fc5710666a9bcb3a9587f4677")

    def test_tasks_tsv_rows(self):
        rows = (REPO / "nd-unfolding/pv-ladder/tasks.tsv").read_text().splitlines()[25:31]
        got = [(r.split("\t")[0], r.split("\t")[5]) for r in rows]
        self.assertEqual([g[0] for g in got], TASKS)
        for (task, mode), a in zip(got, self.doc["attempts"]):
            self.assertEqual("--closure" in a["cmd"], mode == "closure", task)
            self.assertEqual(a["wave"], 3 if mode == "closure" else 2, task)

    def test_each_row_differs_from_its_template_only_where_allowed(self):
        prep = dict(reversed(line.split("  ", 1)) for line in PREP.read_text().splitlines())
        for a in self.doc["attempts"]:
            closure = "--closure" in a["cmd"]
            tpl, tv = (self.m7b, "nuwro") if closure else (self.m7g, "genie_mec")
            task, vertex = a["product"][:-4], a["product"][:-4].split("_e_")[1].removeprefix("closure_")
            changed = {k for k in set(a) | set(tpl) if a.get(k) != tpl.get(k)}
            self.assertLessEqual(changed, {"attempt", "member", "cmd", "product", "wave", "reads", "reference_tape",
                                           "stop_file", "repeat", "note"}, task)
            self.assertEqual(len(a["cmd"]), len(tpl["cmd"]), task)
            diffs = [(i, x, y) for i, (x, y) in enumerate(zip(tpl["cmd"], a["cmd"])) if x != y]
            allowed = {tpl["cmd"].index("--code-reference") + 1, tpl["cmd"].index("--out") + 1,
                       tpl["cmd"].index("--ratio") + 1, tpl["cmd"].index("--expect-ratio-sha256") + 1}
            self.assertLessEqual({i for i, *_ in diffs}, allowed, task)
            c = a["cmd"]
            self.assertTrue(c[c.index("--code-reference") + 1].endswith(f"/products/{task}.npz"), task)
            self.assertEqual(c[c.index("--out") + 1], f"{{OUT}}/{task}.npz", task)
            ratio = c[c.index("--ratio") + 1]
            self.assertEqual(ratio, f"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/{vertex}.json")
            self.assertEqual(c[c.index("--expect-ratio-sha256") + 1], prep[f"./ratios/L-5D-PV/{vertex}.json"], task)
            self.assertEqual(a["reads"][ratio], prep[f"./ratios/L-5D-PV/{vertex}.json"], task)
            self.assertEqual(len(a["reads"]), 3, task)
            self.assertEqual({k: v for k, v in a["reads"].items() if k != ratio},
                             {k: v for k, v in tpl["reads"].items() if not k.endswith(f"/{tv}.json")}, task)
            self.assertEqual(a["stop_file"], f"ensemble-union/STOP-{task}.npz.json")
            self.assertEqual(a["repeat"], {"record": f"ensemble-union/RUN-pvl_unfold-{task}-*-*.json",
                                           "products": [f"{task}.npz"], "bitwise": tpl["repeat"]["bitwise"]})

    def test_references_are_the_archive_lines_13_to_18_and_the_frozen_roster(self):
        sums = (ARCHIVE / "manifests/SHA256SUMS.pvl_products").read_text().splitlines()[12:18]
        arch = {line.split("  ", 1)[1].rsplit("/", 1)[1]: line.split("  ", 1)[0] for line in sums}
        self.assertEqual(sorted(arch), sorted(f"{t}.npz" for t in TASKS))
        roster = [r for r in csv.DictReader(io.StringIO((HERE.parents[1] / "release-finegrid-20261207/RELEASE-MANIFEST.tsv")
                                                         .read_text()), delimiter="\t")
                  if r["ensemble"] == "model spread" and r["content"] == "fine-grid unfold"]
        self.assertEqual(len(roster), 6)
        ros = {r["file_name"]: r for r in roster}
        for a in self.doc["attempts"]:
            rt = a["reference_tape"]
            self.assertEqual(rt["sha256"], arch[a["product"]], a["product"])
            self.assertEqual(rt["sha256"], ros[a["product"]]["sha256"], a["product"])
            self.assertEqual(rt["bytes"], int(ros[a["product"]]["bytes"]), a["product"])
            self.assertEqual(f"hpss:{rt['hpss_tar']}#{rt['member']}", ros[a["product"]]["location"], a["product"])
            self.assertEqual(rt["hpss_tar"], PVL_TAR)

    def test_templates_cross_check(self):
        by = {a["product"]: a for a in self.doc["attempts"]}
        self.assertEqual(by["L-5D-PV_e_closure_nuwro.npz"]["reference_tape"]["sha256"], self.m7b["reference_tape"]["sha256"])
        self.assertEqual(by["L-5D-PV_e_genie_mec.npz"]["reference_tape"], self.m7g["reference_tape"])
        self.assertEqual(by["L-5D-PV_e_genie_mec.npz"]["cmd"], self.m7g["cmd"])
        self.assertEqual(by["L-5D-PV_e_closure_nuwro.npz"]["cmd"], self.m7b["cmd"])

    def test_waves_fit_run_pilots_lanes(self):
        lanes = int(re.search(r"^LANES = (\d+)$", (ENS / "pilot-20261208/run_pilot.py").read_text(), flags=re.M)[1])
        for doc in (self.doc, table("smoke-ms.json")):
            for w in {a["wave"] for a in doc["attempts"]}:
                self.assertLessEqual(sum(a["wave"] == w for a in doc["attempts"]), lanes)

    def test_smoke_is_the_two_tune_v1_rows_in_one_wave(self):
        smoke = table("smoke-ms.json")
        self.assertEqual([a["attempt"] for a in smoke["attempts"]], ["ms_tune_v1", "ms_closure_tune_v1"])
        by = {a["attempt"]: a for a in self.doc["attempts"]}
        for a in smoke["attempts"]:
            self.assertEqual(a["wave"], 2)
            self.assertEqual({**a, "wave": by[a["attempt"]]["wave"]}, by[a["attempt"]])
        self.assertEqual({k: v for k, v in smoke.items() if k not in ("attempts", "classes", "note")},
                         {k: v for k, v in self.doc.items() if k not in ("attempts", "classes", "note")})


class Refusals(unittest.TestCase):
    """make_ms refuses, in-process, on each broken premise (fresh module per case)."""

    def refuses(self, ms, fn="class_table"):
        with self.assertRaises((ms.Refused, SystemExit)):
            getattr(ms, fn)()

    def test_tasks_tsv_out_of_order(self):
        ms = load_ms()
        lines = ms.TASKS_TSV.read_text().splitlines(keepends=True)
        lines[25], lines[26] = lines[26], lines[25]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "tasks.tsv"
            p.write_text("".join(lines))
            ms.TASKS_TSV = p
            self.refuses(ms)

    def test_template_with_another_class(self):
        ms = load_ms()
        doc = json.loads(ms.FINAL.read_text())
        doc["classes"]["m7g"] = "closure and coverage (F0, 8,545)"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "final-members.json"
            p.write_text(json.dumps(doc))
            ms.FINAL = p
            self.refuses(ms)

    def test_template_whose_reference_is_not_the_archives(self):
        ms = load_ms()
        orig = ms.templates

        def bent():
            doc, s, by = orig()
            by = copy.deepcopy(by)
            by["m7g"]["reference_tape"]["sha256"] = "0" * 64
            return doc, s, by
        ms.templates = bent
        self.refuses(ms)

    def test_roster_not_the_frozen_one(self):
        ms = load_ms()
        ms.ROSTER_SHA = "0" * 64
        self.refuses(ms)

    def test_a_read_in_the_fence(self):
        ms = load_ms()
        real = ms.mft.mpt.fenced            # mpt is a shared module: restore it for the later cases
        self.addCleanup(setattr, ms.mft.mpt, "fenced", real)
        ms.mft.mpt.fenced = lambda path, roots: path.endswith("/gibuu.json")
        self.refuses(ms)

    def test_a_prep_digest_that_moved(self):
        ms = load_ms()
        real = ms.mft.sums
        ms.mft.sums = lambda text, sep: {**real(text, sep), "./ratios/L-5D-PV/nuwro.json": "0" * 64} \
            if "./ratios/L-5D-PV/nuwro.json" in real(text, sep) else real(text, sep)
        self.refuses(ms)

    def test_a_reused_work_dir(self):
        ms = load_ms()
        m = dict(ms.MODES)
        m["smoke"] = (m["smoke"][0], "ensemble-final-smoke-20261211", *m["smoke"][2:])
        ms.MODES = m
        self.refuses(ms, "build")

    def _tasks_with(self, ms, edit):
        lines = ms.TASKS_TSV.read_text().splitlines(keepends=True)
        edit(lines)
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        p = Path(d) / "tasks.tsv"
        p.write_text("".join(lines))
        ms.TASKS_TSV = p

    def test_a_tasks_row_of_another_arm(self):
        ms = load_ms()
        self._tasks_with(ms, lambda ls: ls.__setitem__(26, ls[26].replace("\tL-5D-PV\te\tall\t", "\tL-5D-PV\tc\tall\t", 1)))
        self.refuses(ms)

    def test_a_tasks_row_of_another_job(self):
        ms = load_ms()
        self._tasks_with(ms, lambda ls: ls.__setitem__(26, ls[26].replace("\tdata\tJ5\t", "\tdata\tJ2\t", 1)))
        self.refuses(ms)

    def test_a_tasks_row_whose_name_is_not_its_vertex(self):
        ms = load_ms()
        self._tasks_with(ms, lambda ls: ls.__setitem__(27, ls[27].replace("\tall\tnuwro\tdata\t", "\tall\tgibuu\tdata\t", 1)))
        self.refuses(ms)

    def _final_with(self, ms, edit):
        doc = json.loads(ms.FINAL.read_text())
        edit({a["attempt"]: a for a in doc["attempts"]})
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        p = Path(d) / "final-members.json"
        p.write_text(json.dumps(doc))
        ms.FINAL = p

    def test_a_template_of_another_producer(self):
        ms = load_ms()
        self._final_with(ms, lambda by: by["m7b"].__setitem__("producer_commit", "0" * 40))
        self.refuses(ms)

    def test_a_closure_template_without_closure(self):
        ms = load_ms()
        self._final_with(ms, lambda by: by["m7b"].__setitem__("cmd", [t for t in by["m7b"]["cmd"] if t != "--closure"]))
        self.refuses(ms)

    def test_a_template_ratio_read_off_its_prep_digest(self):
        ms = load_ms()

        def bend(by):
            k = next(p for p in by["m7g"]["reads"] if p.endswith("/genie_mec.json"))
            by["m7g"]["reads"][k] = "0" * 64
        self._final_with(ms, bend)
        self.refuses(ms)

    def test_a_template_naming_its_task_a_third_time(self):
        ms = load_ms()
        self._final_with(ms, lambda by: by["m7g"]["cmd"].extend(["--note", "L-5D-PV_e_genie_mec"]))
        self.refuses(ms)

    def test_an_archive_log_without_the_tar(self):
        ms = load_ms()
        d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        (d / "manifests").mkdir()
        (d / "cluster/logs").mkdir(parents=True)
        for n in ("SHA256SUMS.pvl_products", "stat.pvl_products.tsv"):
            (d / "manifests" / n).write_bytes((ARCHIVE / "manifests" / n).read_bytes())
        (d / "cluster/logs/htar-pvl_products.log.txt").write_text("HTAR: nothing\n")
        ms.mft.ARCHIVE = str(d)
        self.refuses(ms)

    def test_a_roster_that_lacks_a_task(self):
        ms = load_ms()
        ms.TASKS = ms.TASKS + ("L-5D-PV_e_extra",)
        self.refuses(ms, "roster")

    def test_references_off_the_roster(self):
        ms = load_ms()
        real = ms.roster

        def bent():
            r = dict(real())
            k = "L-5D-PV_e_gibuu.npz"
            r[k] = (r[k][0], r[k][1] + 1, r[k][2])
            return r
        ms.roster = bent
        self.refuses(ms)

    def test_a_wave_over_the_lanes(self):
        ms = load_ms()
        ms.LANES = 3
        self.refuses(ms)

    def test_a_smoke_roster_out_of_table_order(self):
        ms = load_ms()
        ms.SMOKE_ROSTER = ("ms_closure_tune_v1", "ms_tune_v1")
        self.refuses(ms)

    def test_a_login_without_three_empty_period_lines_or_one_submit_p_line(self):
        ms = load_ms()
        base = re.sub(r'^(TABLES_(?:SUBMITP|PONLY|SMOKEP))=".*"$', r'\1=""', (FM / "login_f.sh").read_text(), flags=re.M)
        self.assertNotIn("TABLES_SUBMITP=", ms.post_login(base))     # the control: final-members' login, P emptied
        with self.assertRaises(ms.Refused):
            ms.post_login(base.replace('TABLES_SMOKEP=""', 'TABLES_SMOKEP="x:0"', 1))
        with self.assertRaises(ms.Refused):
            ms.post_login("".join(ln for ln in base.splitlines(keepends=True)
                                  if not ln.startswith('[ "$MODE" = submit-p ]')))

    def test_check_reports_a_drifted_copy(self):
        ms = load_ms()
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        src = Path(d) / "check_presubmit_f.py"        # the copy's source moved: --check must see the drift
        src.write_bytes(b"# not the copy\n")
        dst = HERE / "check_presubmit_f.py"
        before = dst.read_bytes()
        ms.COPIES = {dst: src}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = ms.main(["--check"])
        self.assertEqual((rc, out.getvalue().strip()), (1, "model-spread: DRIFT in check_presubmit_f.py"))
        self.assertEqual(dst.read_bytes(), before)



class RerunRows(unittest.TestCase):
    """make_ms.rerun_rows: each attempt's saved side is its own product under the staged references."""

    def test_a_reference_of_another_product_is_refused(self):
        ms = load_ms()
        doc = table()
        k = doc["attempts"][1]["cmd"].index("--code-reference") + 1
        doc["attempts"][1]["cmd"][k] = doc["attempts"][1]["cmd"][k].replace("genie_mec", "gibuu")
        with self.assertRaises(ms.Refused) as cm:
            ms.rerun_rows(json.dumps(doc).encode(), "submit")
        self.assertIn("ms_genie_mec: its reference is not", str(cm.exception))

    def test_a_reference_digest_that_is_not_a_sha256(self):
        ms = load_ms()
        doc = table("smoke-ms.json")
        doc["attempts"][0]["reference_tape"]["sha256"] = "x" * 64
        with self.assertRaises(ms.Refused):
            ms.rerun_rows(json.dumps(doc).encode(), "smoke")


PYTHON_NUMPY = "/home/agent/miniconda3/bin/python3"     # the fleet's numpy interpreter, as the real wrapper needs
REAL_PW = {"smoke": "/pscratch/sd/j/josephrb/ensemble-ms-smoke-20261212", "submit": "/pscratch/sd/j/josephrb/ensemble-ms-20261212"}


@unittest.skipUnless(Path(PYTHON_NUMPY).exists(), "needs the fleet's numpy interpreter")
class RerunFetch(unittest.TestCase):
    """fetch_ms.sh's RERUN-CHECK section (DIR-RULING-MS139-VALIDATION-1218 (c)), run against a fake PW with the REAL
    wrapper (this checkout's nd-unfolding/ensemble/ens_pvl_unfold.py): only the PW, the interpreter, the deploy's
    wrapper root and the reference digests are rewritten; the products are synthetic npz with a ratio meta."""

    def rows(self, kind):
        doc = table("model-spread.json" if kind == "submit" else "smoke-ms.json")
        return [(a["attempt"], a["product"], a["reference_tape"]["sha256"]) for a in doc["attempts"]]

    def make_pw(self, kind, present=None, differ=()):
        import numpy as np            # noqa: F401  (only under the numpy interpreter; the class is skipped elsewhere)
        d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        pw = d / "pw"
        saved = pw / "refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products"
        saved.mkdir(parents=True)
        src = (HERE / "fetch_ms.sh").read_text()
        digests = {}
        for a, p, s in self.rows(kind):
            if present is not None and a not in present:
                continue
            (pw / "main" / a).mkdir(parents=True)
            meta = {"ratio_file": f"/x/{a}.json", "ratio_sha256": "a" * 64, "definition": "135"}
            for where, val in ((pw / "main" / a / p, 0.0), (saved / p, 1.0 if a in differ else 0.0)):
                np.savez(where, x=np.arange(4.0) + val, meta=np.array(json.dumps(meta)))
            digests[s] = hashlib.sha256((saved / p).read_bytes()).hexdigest()
        for s_old, s_new in digests.items():
            self.assertIn(src.count(s_old), (1, 2))      # the submit arm, and the smoke arm for the two tune rows
            src = src.replace(s_old, s_new)
        for old, new in ((f"PYL={load_ms().PYL}\n", f"PYL={PYTHON_NUMPY}\n"), ("RW=$PW/deploy/wrapper\n", f"RW={REPO}\n"),
                         (f"PW={REAL_PW[kind]} ;;", f"PW={pw} ;;")):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        (d / "fetch.sh").write_text(src)
        return pw, d / "fetch.sh"

    def fetch(self, script, kind, path="/usr/bin:/bin"):
        return subprocess.run(["/usr/bin/env", "-i", f"PATH={path}", "HOME=/tmp", "/bin/bash", str(script),
                               "fetch", kind], capture_output=True, text=True)

    def stub(self, script, body):
        """Replace the fetch's interpreter with a shell stub (the rc 0/9 branches the real wrapper never takes)."""
        st = script.parent / "stub.sh"
        st.write_text("#!/bin/bash\n" + body)
        st.chmod(0o755)
        src = script.read_text()
        self.assertEqual(src.count(f"PYL={PYTHON_NUMPY}\n"), 1)
        script.write_text(src.replace(f"PYL={PYTHON_NUMPY}\n", f"PYL={st}\n"))

    def test_the_block_holds_each_kinds_rows_from_its_table(self):
        src = (HERE / "fetch_ms.sh").read_text()
        for kind in ("submit", "smoke"):
            want = "".join(f"{a}\\t{p}\\t{s}\\n" for a, p, s in self.rows(kind))
            self.assertEqual(src.count(f"  {kind}) RR=$'{want}' ;;\n"), 1, kind)
        self.assertEqual([a for a, _, _ in self.rows("smoke")], ["ms_tune_v1", "ms_closure_tune_v1"])
        self.assertEqual(len(self.rows("submit")), 6)
        self.assertLess(src.index('echo "== RERUN-CHECK $RS"'), src.index('echo "== MANIFEST'))

    def stamp_dir(self, pw, r):
        """The ONE rerun/<UTC>/ this fetch made, named in its ``== RERUN-CHECK <UTC>`` line."""
        st = re.findall(r"(?m)^== RERUN-CHECK ([0-9]{8}T[0-9]{6}Z)$", r.stdout)
        self.assertEqual(len(st), 1, r.stdout[-2000:])
        return pw / "rerun" / st[0], st[0]

    def test_smoke_rerun_passes_and_prints_each_record(self):
        pw, script = self.make_pw("smoke")
        for a, _, _ in self.rows("smoke"):          # a main-pass done marker and run record, printed by the section
            (pw / "main" / a / f"RUN-pvl_unfold-x-1-{len(a)}.done").write_text(f"done {a}\n")
            (pw / "main" / a / "ensemble-union").mkdir()
            (pw / "main" / a / "ensemble-union" / f"RUN-pvl_unfold-x-1-{len(a)}.json").write_text(f"record {a}")
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        rd, st = self.stamp_dir(pw, r)
        for a, p, _ in self.rows("smoke"):
            self.assertIn(f"rerun {a} rc=0\n", r.stdout)
            doc = json.loads((rd / f"{a}.json").read_text())
            self.assertEqual((doc["schema"], doc["pass"], doc["n_checked"], doc["member_set"]),
                             ("ensemble-rerun/1", True, 1, {"missing": [], "extra": []}))
            self.assertEqual(doc["rows"][0]["remade_sha256"], hashlib.sha256((pw / "main" / a / p).read_bytes()).hexdigest())
            self.assertIsInstance(doc["rows"][0]["a3"], dict)
            self.assertEqual((rd / f"{a}.manifest").read_text(),
                             f"{p}\t{hashlib.sha256((pw / 'refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products' / p).read_bytes()).hexdigest()}\n")
            sha = hashlib.sha256((rd / f"{a}.json").read_bytes()).hexdigest()
            self.assertIn(f"== FILE {rd}/{a}.json sha256={sha} ", r.stdout)
            self.assertRegex(r.stdout, re.escape(f"{sha}\t") + r"[0-9]+\t" + re.escape(f"rerun/{st}/{a}.json") + "\n")
            # each printed ONCE (MS139 PR1 mutant run 3: the per-attempt loop already printed the run record, and a
            # second FILE section of one path is refused by make_ms139's one-section reader)
            for dm in (pw / "main" / a / f"RUN-pvl_unfold-x-1-{len(a)}.done",
                       pw / "main" / a / "ensemble-union" / f"RUN-pvl_unfold-x-1-{len(a)}.json", rd / f"{a}.json"):
                self.assertEqual(r.stdout.count(f"== FILE {dm} sha256="), 1, dm)
                self.assertIn(f"== FILE {dm} sha256={hashlib.sha256(dm.read_bytes()).hexdigest()} ", r.stdout)

    def test_a_second_fetch_recomputes_into_a_new_dir_and_leaves_the_first(self):
        pw, script = self.make_pw("smoke")
        r1 = self.fetch(script, "smoke")
        self.assertEqual(r1.returncode, 0)
        rd1, _ = self.stamp_dir(pw, r1)
        before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in rd1.iterdir()}
        time.sleep(1.1)
        r2 = self.fetch(script, "smoke")
        self.assertEqual(r2.returncode, 0, r2.stdout[-2000:])
        rd2, _ = self.stamp_dir(pw, r2)
        self.assertNotEqual(rd1, rd2)
        self.assertEqual(sorted(re.findall(r"(?m)^rerun (\w+) rc=0$", r2.stdout)), ["ms_closure_tune_v1", "ms_tune_v1"])
        self.assertEqual({f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in rd1.iterdir()}, before)
        self.assertNotIn(f"== FILE {rd1}/", r2.stdout)       # only this fetch's records are printed

    def test_a_product_that_changed_after_a_pass_is_compared_again(self):
        pw, script = self.make_pw("smoke")
        r1 = self.fetch(script, "smoke")
        self.assertEqual(r1.returncode, 0)
        import numpy as np
        p = pw / "main/ms_tune_v1/L-5D-PV_e_tune_v1.npz"
        np.savez(p, x=np.arange(4.0) + 5.0, meta=np.load(p, allow_pickle=True)["meta"])
        time.sleep(1.1)
        r2 = self.fetch(script, "smoke")
        rd2, _ = self.stamp_dir(pw, r2)
        self.assertEqual(r2.returncode, 0, r2.stdout[-2000:])
        self.assertRegex(r2.stdout, r"(?m)^rerun ms_tune_v1 rc=9$")
        self.assertIs(json.loads((rd2 / "ms_tune_v1.json").read_text())["pass"], False)

    def test_an_attempt_without_its_product_is_skipped(self):
        pw, script = self.make_pw("smoke", present={"ms_tune_v1"})
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn("rerun ms_closure_tune_v1: no main-pass product L-5D-PV_e_closure_tune_v1.npz\n", r.stdout)
        rd, _ = self.stamp_dir(pw, r)
        self.assertEqual(sorted(f.name for f in rd.iterdir()), ["ms_tune_v1.json", "ms_tune_v1.log", "ms_tune_v1.manifest"])

    def test_a_product_that_differs_is_a_failed_rerun_not_a_fetch_error(self):
        pw, script = self.make_pw("smoke", differ={"ms_closure_tune_v1"})
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn("rerun ms_tune_v1 rc=0\n", r.stdout)
        self.assertIn("rerun ms_closure_tune_v1 rc=9\n", r.stdout)
        rd, _ = self.stamp_dir(pw, r)
        self.assertIs(json.loads((rd / "ms_closure_tune_v1.json").read_text())["pass"], False)

    def test_a_comparison_that_did_not_complete_is_a_fetch_error(self):
        pw, script = self.make_pw("smoke")
        (pw / "refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_tune_v1.npz").unlink()
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 3, r.stdout[-2000:])
        self.assertRegex(r.stdout, r"(?m)^FETCH-ERROR rerun ms_closure_tune_v1 did not complete \(rc [0-9]+\)$")
        self.assertIn("rerun ms_tune_v1 rc=0\n", r.stdout)

    def test_an_empty_record_is_a_fetch_error(self):
        pw, script = self.make_pw("smoke")
        self.stub(script, 'while [ $# -gt 0 ]; do [ "$1" = --out ] && : > "$2"; shift; done; exit 0\n')
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 3, r.stdout[-2000:])
        self.assertIn("FETCH-ERROR rerun ms_tune_v1 rc=0 left no record\n", r.stdout)

    def test_a_verdict_rc_without_a_record_is_a_fetch_error(self):
        pw, script = self.make_pw("smoke")
        self.stub(script, "exit 9\n")
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 3, r.stdout[-2000:])
        self.assertIn("FETCH-ERROR rerun ms_closure_tune_v1 rc=9 left no record\n", r.stdout)

    def test_a_same_second_collision_fails_closed(self):
        pw, script = self.make_pw("smoke")
        fake = script.parent / "fakebin"
        fake.mkdir()
        (fake / "date").write_text("#!/bin/sh\necho 20261218T000000Z\n")
        (fake / "date").chmod(0o755)
        (pw / "rerun" / "20261218T000000Z").mkdir(parents=True)
        r = self.fetch(script, "smoke", path=f"{fake}:/usr/bin:/bin")
        self.assertEqual(r.returncode, 3, r.stdout[-2000:])
        self.assertIn("FETCH-ERROR mkdir rerun/20261218T000000Z\n", r.stdout)
        self.assertNotRegex(r.stdout, r"(?m)^rerun ms_")
        self.assertEqual(list((pw / "rerun" / "20261218T000000Z").iterdir()), [])

    def test_a_marker_without_its_product_is_still_printed(self):
        pw, script = self.make_pw("smoke", present={"ms_tune_v1"})
        (pw / "main/ms_closure_tune_v1").mkdir(parents=True)
        dm = pw / "main/ms_closure_tune_v1/RUN-pvl_unfold-x-1-2.done"
        dm.write_text("partial\n")
        r = self.fetch(script, "smoke")
        self.assertIn(f"== FILE {dm} sha256={hashlib.sha256(dm.read_bytes()).hexdigest()} ", r.stdout)
        self.assertIn("rerun ms_closure_tune_v1: no main-pass product L-5D-PV_e_closure_tune_v1.npz\n", r.stdout)

    def test_submit_reruns_all_six(self):
        pw, script = self.make_pw("submit")
        r = self.fetch(script, "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertEqual(sorted(re.findall(r"^rerun (ms_\w+) rc=0$", r.stdout, re.M)), sorted(a for a, _, _ in self.rows("submit")))

    def test_a_rerun_link_is_a_fetch_error_and_nothing_runs(self):
        pw, script = self.make_pw("smoke")
        other = pw.parent / "elsewhere"
        other.mkdir()
        (pw / "rerun").symlink_to(other)
        r = self.fetch(script, "smoke")
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR rerun is a link or not a directory\n", r.stdout)
        self.assertEqual(list(other.iterdir()), [])
        self.assertNotIn("rerun ms_", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
