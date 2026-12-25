"""Tests of the LL5D data-central M' check (README.md): the generator and its derived files, and ens_data_delta.py
against the REAL ensemble_data functions it wraps (code_pins, verify_pins, check_binding, publish_verdict), on the
producer's real bytes at both commits (git show). Expected values are computed here independently of make_dc.py.

    python3 -B -m unittest test_dc
"""
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
ENS_DIR = HERE.parent
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
import ens_data_delta as dd  # noqa: E402
import make_dc  # noqa: E402

ed, ec = dd.ed, dd.ec
DELTA_RAW = (HERE / "tables/code-delta.json").read_bytes()
DELTA = json.loads(DELTA_RAW)
DELTA_SHA = hashlib.sha256(DELTA_RAW).hexdigest()
RS4 = ENS_DIR / "ll5d-pilot-part-run-20261211/fetch-smoke-20261212T054149Z/s.out"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], capture_output=True, check=True).stdout


def flip(hexsha):
    """The same sha256 with its last hex digit changed: a one-character variant."""
    return hexsha[:-1] + ("0" if hexsha[-1] != "0" else "1")


_BUILD = None


def build():
    global _BUILD
    if _BUILD is None:
        _BUILD = make_dc.build()
    return _BUILD


class Generator(unittest.TestCase):
    def test_the_committed_files_are_this_generation(self):
        out = build()
        for rel in make_dc.COMMITTED:
            self.assertEqual((HERE / rel).read_bytes(), out[rel], rel)

    def test_the_regenerated_table_is_its_sha256sums_row(self):
        out = build()
        self.assertEqual((HERE / "tables/SHA256SUMS").read_text(),
                         f"{sha(out['tables/dc-members.json'])}  dc-members.json\n")
        self.assertFalse((HERE / "tables/dc-members.json").exists(), "the regenerated table must not be committed")

    def test_the_delta_rows_are_git_show_at_both_commits(self):
        self.assertEqual(len(DELTA["files"]), 5)
        for r in DELTA["files"]:
            self.assertEqual(r["old_sha256"], sha(show(DELTA["old_commit"], r["path"])), r["path"])
            self.assertEqual(r["new_sha256"], sha(show(DELTA["new_commit"], r["path"])), r["path"])
            self.assertNotEqual(r["old_sha256"], r["new_sha256"])
        for r in DELTA["unchanged"]:
            self.assertEqual(r["old_sha256"], sha(show(DELTA["old_commit"], r["path"])), r["path"])
            self.assertEqual(r["new_sha256"], sha(show(DELTA["new_commit"], r["path"])), r["path"])

    def test_the_old_shas_are_rs4s_recorded_reference_code(self):
        text = RS4.read_text()
        for r in [*DELTA["files"], *DELTA["unchanged"]]:
            old = r["old_sha256"]
            self.assertEqual(len(re.findall(rf'^  "{re.escape(Path(r["path"]).name)}": "{old}",?$', text, re.M)), 2,
                             f"{r['path']} at {old} is not RS4's recorded reference code in both run.json blocks")

    def test_the_commits_are_the_rs4_producer_and_m_prime(self):
        pc = json.loads((ENS_DIR / "pilot-c-20261209/tables/pilot-members.json").read_text())
        self.assertEqual(DELTA["old_commit"], [a for a in pc["attempts"] if a["attempt"] == "m1-float32"][0]
                         ["producer_commit"])
        merge = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%s", DELTA["new_commit"]],
                               capture_output=True, text=True, check=True).stdout
        self.assertIn("#2116", merge, "M' is the KNOWN_ISSUES 113 fix's merge (#2116)")

    def test_the_identity_is_rs4s_at_both_cited_lines(self):
        lines = RS4.read_text().splitlines()
        ident = DELTA["rs4"]["product_identity_sha256"]
        for n in (DELTA["rs4"]["main_line"], DELTA["rs4"]["repeat_line"]):
            self.assertEqual(lines[n - 1], f' "product_identity_sha256": "{ident}",')
        for n, kind in ((DELTA["rs4"]["main_line"], "main"), (DELTA["rs4"]["repeat_line"], "repeat")):
            heads = [i for i in range(n) if lines[i].startswith("== FILE ")]
            self.assertTrue(lines[heads[-1]].split()[2].endswith(f"/{kind}/data-central/run.json"), lines[heads[-1]])

    def test_the_row_is_the_pilot_parts_with_the_listed_changes_only(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertEqual([a["attempt"] for a in doc["attempts"]], ["data-central"])
        row = doc["attempts"][0]
        pp = make_dc.pp
        base = pp.central_row(f"{pp.REL}/tables/central/argv.json", sha(pp.central_argv()), pp.central_reference())
        at = row["cmd"].index("--")
        self.assertEqual(row["cmd"][:at], ["{W}/" + f"{REL}/ens_data_delta.py", "--code-delta",
                                           f"{{W}}/{REL}/tables/code-delta.json", "--expect-code-delta-sha256",
                                           DELTA_SHA, "--expect-identity", DELTA["rs4"]["product_identity_sha256"]])
        self.assertEqual(row["cmd"][at + 1:], base["cmd"][1:], "the ensemble_data argv is the pilot part's, unchanged")
        self.assertEqual(base["cmd"][0], "{W}/nd-unfolding/ensemble/ensemble_data.py")
        self.assertEqual(row["producer_commit"], DELTA["new_commit"])
        self.assertEqual(row["code_sha256"], {k: sha(show(DELTA["new_commit"], k)) for k in base["code_sha256"]})
        changed = {k for k in set(row) | set(base) if row.get(k) != base.get(k)}
        self.assertEqual(changed, {"cmd", "producer_commit", "code_sha256", "inputs_sha256", "note"})
        self.assertEqual(row["inputs_sha256"], {**base["inputs_sha256"],
                                                f"{REL}/ens_data_delta.py": sha((HERE / "ens_data_delta.py").read_bytes()),
                                                f"{REL}/tables/code-delta.json": DELTA_SHA})
        for k in ("table", "fence", "staging_root", "receipt", "commit", "flux_addendum"):
            self.assertEqual(doc[k], json.loads((ENS_DIR / "pilot-c-20261209/tables/pilot-members.json")
                                                .read_text())[k], k)

    def test_the_table_schedules_one_data_central_row(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertEqual([(a["attempt"], bool(a.get("deferred"))) for a in doc["attempts"]], [("data-central", False)])
        self.assertTrue(doc["table"]["producer_commit"])

    def test_the_argv_file_is_the_pilot_parts_committed_one(self):
        row = json.loads(build()["tables/dc-members.json"])["attempts"][0]
        argv = row["cmd"][row["cmd"].index("--argv-json") + 1]
        self.assertEqual(argv, "{W}/" + f"{make_dc.pp.REL}/tables/central/argv.json")

    def test_the_real_pilot_c_driver_loads_the_table(self):
        spec = importlib.util.spec_from_file_location("run_pilot_c", ENS_DIR / "pilot-c-20261209/run_pilot_c.py")
        rpc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rpc)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "dc-members.json"
            raw = build()["tables/dc-members.json"]
            t.write_bytes(raw)
            got = rpc.load_tables([f"{t}:{sha(raw)}"], ["data-central"])
            attempts = got[0] if isinstance(got, tuple) else got
            self.assertIn("data-central", json.dumps(attempts, default=str))
            with self.assertRaises(rpc.Refused):
                rpc.load_tables([f"{t}:{flip(sha(raw))}"], ["data-central"])


class Scripts(unittest.TestCase):
    def test_each_script_parses(self):
        for f in ("sbatch_dc.sh", "login_dc.sh", "fetch_dc.sh", "connect_dc.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")

    def test_nothing_of_the_ll5d_b_classes_is_left(self):
        for f in ("sbatch_dc.sh", "login_dc.sh"):
            text = (HERE / f).read_text()
            for gone in ("$CT", "$EP", "SEALED", ".sealed", "s7_refs", "run_pilot_part", "make_launch_tables",
                         "S1NPZ", "--class-table", "--endpoints", "enspilotp", "HPP=", "COMMIT=", "PRODUCER="):
                self.assertNotIn(gone, text.split("\nM=$1", 1)[-1] if f == "login_dc.sh" else text, f"{f}: {gone}")

    def test_the_table_and_spec_gates_are_in_place(self):
        login, sb = (HERE / "login_dc.sh").read_text(), (HERE / "sbatch_dc.sh").read_text()
        for line in ('"$PYL" -I -B "$W/$HDC/make_dc.py" --out "$PW/tables/dc" || stop "the data-central table"\n',
                     '(cd "$PW/tables/dc" && sha256sum -c "$W/$HDC/tables/SHA256SUMS") || stop ',
                     '[[ $msha =~ ^[0-9a-f]{64}$ ]] || stop ',
                     '"$PYL" -I -B "$W/$HDC/check_input_roots_dc.py" --ref-root "$PW/refs" "${TF[@]}" || stop ',
                     '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n'):
            self.assertEqual(login.count(line), 1, line)
        self.assertEqual(sb.count('for s in "$@"; do [[ $s == "$PW"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || '
                                  'stop "$s is not <PW>/tables/...:<sha256>"; done\n'), 1)

    def test_the_job_is_one_gpu_node_for_45_minutes(self):
        text = (HERE / "login_dc.sh").read_text()
        self.assertEqual(re.findall(r"^  run\) J=(\w+); PW=(\S+); QOS=(\w+); THIS=([\d.]+); TL=([\d:]+) ;;$", text, re.M),
                         [("ensdcm", make_dc.PW, "regular", "1.5", "00:45:00")])
        self.assertIn('SB=(-A m3246_g -q "$QOS" -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")', text)

    def test_the_driver_is_pilot_c_frozen_and_bound(self):
        rows = dict(reversed(l.split("  ", 1)) for l in
                    (HERE / "login_dc.sh").read_text().split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0].splitlines())
        for rel in (f"{REL}/ens_data_delta.py", f"{REL}/make_dc.py", f"{REL}/tables/code-delta.json",
                    f"{REL}/sbatch_dc.sh", f"{REL}/check_input_roots_dc.py", f"{REL}/tables/SHA256SUMS",
                    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/run_pilot_c.py",
                    "nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/fixval/fixval_core.py"):
            self.assertIn(rel, rows)
        for rel, digest in rows.items():
            self.assertEqual(sha((REPO / rel).read_bytes()), digest, rel)
        self.assertIn("RUN=" + "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                      "pilot-c-20261209/run_pilot_c.py\n", (HERE / "sbatch_dc.sh").read_text())

    def queue_gate(self):
        lines = (HERE / "login_dc.sh").read_text().splitlines()
        i = [n for n, l in enumerate(lines) if l.startswith("qj=$(printf '%s\\n' \"$sq\" | awk ")]
        self.assertEqual(len(i), 1)
        self.assertTrue(lines[i[0] + 1].startswith('[ -z "$qj" ] || stop '), lines[i[0] + 1])
        return "\n".join(lines[i[0]:i[0] + 2])

    def run_gate(self, gate, sq, path=None):
        env = dict(os.environ, PATH=path) if path else None
        return subprocess.run(["/bin/bash", "-c", 'stop() { echo "STOP $*"; exit 2; }; sq=$1\n' + gate + "\necho OPEN",
                               "g", sq], capture_output=True, text=True, env=env)

    def test_the_queue_gate_refuses_this_checks_and_a_pilots_jobs(self):
        gate = self.queue_gate()
        for sq, ok in (("1 ensdcm_main PENDING 45:00 1", False), ("2 enspilotp_main RUNNING 1:30:00 1", False),
                       ("3 enspilotps_repeat PENDING 1:00:00 1", False), ("4 ensll5d_x RUNNING 1:00 1", True),
                       ("5 xensdcm RUNNING 1:00 1", True), ("", True)):
            r = self.run_gate(gate, sq)
            self.assertEqual((r.returncode, r.stdout.endswith("OPEN\n")), (0, True) if ok else (2, False), (sq, r.stdout))

    def test_a_failing_queue_filter_stops(self):
        """read 2 finding 6: an awk that fails (here a stub that prints nothing and exits 1) must not read as empty"""
        gate = self.queue_gate()
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "awk"
            stub.write_text("#!/bin/sh\nexit 1\n")
            stub.chmod(0o755)
            r = self.run_gate(gate, "", path=f"{tmp}:/usr/bin:/bin")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP the queue filter failed", r.stdout)

    def test_the_login_lists_the_table_steps_producer(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertNotEqual(doc["table"]["producer_commit"], doc["attempts"][0]["producer_commit"])
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "dc-members.json"
            t.write_bytes(build()["tables/dc-members.json"])
            listed = make_dc.table_producers([str(t)])
        self.assertEqual(listed, {doc["table"]["producer_commit"], doc["attempts"][0]["producer_commit"]})

    def test_the_login_gates_pass(self):
        lines = make_dc.login_gates(build())
        self.assertEqual([l.split(" ", 3)[2] for l in lines], ["L1", "L2", "L3", "L4", "L5", "L6", "L7"])
        self.assertTrue(all(l.endswith(": PASS") for l in lines))

    def test_check_runs_the_seven_login_gates(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = make_dc.main(["--check"])
        lines = out.getvalue().splitlines()
        self.assertEqual(rc, 0, out.getvalue()[-600:])
        self.assertEqual(sum(1 for l in lines if re.fullmatch(r"login gate L[1-7] .*: PASS", l)), 7)
        self.assertEqual(lines[-1], "CHECK PASS")

    def test_l7_refuses_a_login_that_lists_only_the_attempts_producer(self):
        out = dict(build())
        old = ('c = {a["producer_commit"] for t in sys.argv[1:] for a in json.load(open(t))["attempts"] '
               'if not a.get("deferred")}\n')
        login = out["login_dc.sh"].decode()
        self.assertEqual(login.count(make_dc.PRODUCERS_PY), 1)
        out["login_dc.sh"] = login.replace(make_dc.PRODUCERS_PY, old).encode()
        with self.assertRaisesRegex(SystemExit, "L7"):
            make_dc.login_gates(out)

    def test_l2_refuses_a_tables_argument_other_than_the_regenerated_tables_sha(self):
        """read 2 finding 4: RT is what the preflight and the jobs receive"""
        out = dict(build())
        login = out["login_dc.sh"].decode()
        old = '  TF+=("${t%:*}"); RT+=(--tables "$t")\n'
        self.assertEqual(login.count(old), 1)
        out["login_dc.sh"] = login.replace(old, '  TF+=("${t%:*}"); RT+=(--tables "${t%:*}:' + "0" * 64 + '")\n').encode()
        with self.assertRaisesRegex(SystemExit, "L2 the table stanza: RT"):
            make_dc.login_gates(out)

    def test_the_wrapper_files_are_the_bytes_rs4_ran(self):
        """read 2 finding 5: a changed ensemble_data.py or ensemble_common.py (1 byte) is refused against RS4's
        records, and the committed files pass"""
        runs = make_dc.rs4_runs()
        make_dc.check_frozen(runs)
        for name in ("ensemble_data.py", "ensemble_common.py"):
            real = lambda rel: (make_dc.REPO / rel).read_bytes()
            read = lambda rel, n=name: real(rel) + (b"#" if rel.endswith(n) else b"")
            with self.assertRaisesRegex(SystemExit, f"{name} is not the"):
                make_dc.check_frozen(runs, read=read)

    def test_an_edited_rs4_fetch_is_refused(self):
        """read 3 finding 5: the RS4 fetch is pinned by sha256 (one byte appended is refused)"""
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "s.out"
            f.write_bytes(make_dc.RS4.read_bytes() + b"\n")
            real = make_dc.RS4
            make_dc.RS4 = f
            try:
                with self.assertRaisesRegex(SystemExit, "not the pinned RS4 fetch"):
                    make_dc.rs4_runs()
            finally:
                make_dc.RS4 = real

    def test_the_frozen_wrapper_map_must_name_exactly_the_two_files(self):
        runs = copy.deepcopy(make_dc.rs4_runs())
        for r in runs.values():
            r["doc"]["wrapper_code_sha256"].pop("ensemble_data.py")
        with self.assertRaisesRegex(SystemExit, "exactly ensemble_common.py and ensemble_data.py"):
            make_dc.check_frozen(runs)

    def test_l2_refuses_call_sites_that_drop_or_move_what_it_checked(self):
        """read 3 finding 4: RT cleared after the stanza; the preflight given PW as its producers; an sbatch line
        without $TABLES"""
        base = build()["login_dc.sh"].decode()
        loop_end = '  TF+=("${t%:*}"); RT+=(--tables "$t")\ndone\n'
        pre = '(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight'
        for old, new in ((pre, "RT=()\n" + pre),
                         ('--producers "$DD"', '--producers "$PW"'),
                         ('main "$ROSTER" $TABLES)', 'main "$ROSTER")'),
                         (pre, "TABLES=\n" + pre),
                         (pre, 'unset "RT"\n' + pre),                                   # read 4 finding 3
                         ('echo "repeat $rep (after $main)"\n',
                          'echo "repeat $rep (after $main)"\nTABLES+=:bad\n')):
            self.assertEqual(base.count(old), 1, old)
            out = dict(build())
            out["login_dc.sh"] = base.replace(old, new).encode()
            with self.assertRaisesRegex(SystemExit, "L2 the call sites", msg=new):
                make_dc.login_gates(out)
        out = dict(build())
        out["login_dc.sh"] = base.replace(loop_end, loop_end + "RT=()\n").encode()
        with self.assertRaisesRegex(SystemExit, "L2 the table stanza: RT"):
            make_dc.login_gates(out)

    def test_a_failing_cov2d_filter_stops(self):
        """read 3 finding 6"""
        lines = (HERE / "login_dc.sh").read_text().splitlines()
        cv = [l for l in lines if l.startswith("cv=$(")]
        self.assertEqual(len(cv), 1)
        self.assertTrue(cv[0].endswith(' || stop "the cov2d filter failed"'), cv[0])
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "awk"
            stub.write_text("#!/bin/sh\nexit 1\n")
            stub.chmod(0o755)
            r = subprocess.run(["/bin/bash", "-c", 'stop() { echo "STOP $*"; exit 2; }; sa="1|cov2d_x|RUNNING"\n'
                                + cv[0] + "\necho OPEN"], capture_output=True, text=True,
                               env=dict(os.environ, PATH=f"{tmp}:/usr/bin:/bin"))
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP the cov2d filter failed", r.stdout)

    def test_the_entrypoints_table_sha_is_the_generated_tables(self):
        delta = make_dc.dump(make_dc.code_delta())
        text = (HERE / "ens_data_delta.py").read_text()
        make_dc.check_frozen(make_dc.rs4_runs(), entry=(text, sha(delta)))
        self.assertEqual(dd.TABLE_SHA256, sha(delta))
        with self.assertRaisesRegex(SystemExit, "TABLE_SHA256"):
            make_dc.check_frozen(make_dc.rs4_runs(), entry=(text, flip(sha(delta))))

    def test_the_connect_pins_the_login_and_fetch_it_sends(self):
        text = (HERE / "connect_dc.sh").read_text()
        self.assertIn(f"SL_SHA={sha((HERE / 'login_dc.sh').read_bytes())}\n", text)
        self.assertIn(f"SF_SHA={sha((HERE / 'fetch_dc.sh').read_bytes())}\n", text)
        self.assertNotIn("SP=$HERE/smoke-pass.txt", text)
        self.assertNotIn('if [ "$MODE" = submit ]', text)
        self.assertIn('"$HERE/make_dc.py" --check', text)


class ConnectGates(unittest.TestCase):
    """cov2d's fence of this package (2026-12-13): the power gate is AC-only, and certleft is the director's Option A
    form (eav139's connect_f0_stage.sh at 6427c175, the C10 exact-shape from-date): unpiped, so ssh-keygen's own rc gates; "Valid:" exactly once,
    on its own line; only the seconds left leave the function."""

    def setUp(self):
        self.src = (HERE / "connect_dc.sh").read_text()
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "bin").mkdir()
        # a stand-in for BSD `date -j -f FMT STR +%s`, so the gate runs the same on macOS and on the VM's GNU date
        self.fake("date", '#!/bin/bash\nif [ "$1" = -j ]; then exec %s -I -c "import calendar, sys, time; '
                          'print(calendar.timegm(time.strptime(sys.argv[1], sys.argv[2])))" "$4" "%%Y-%%m-%%dT%%H:%%M:%%S"; fi\n'
                          'exec /bin/date "$@"\n' % sys.executable)

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, name, body):
        f = self.d / "bin" / name
        f.write_text(body)
        f.chmod(0o700)

    def certleft(self, keygen_out, keygen_rc=0):
        self.fake("ssh-keygen", "#!/bin/bash\ncat <<'K'\n%sK\nexit %d\n" % (keygen_out, keygen_rc))
        fn = re.search(r"^certleft\(\) \{.*?^\}\n", self.src, re.M | re.S)[0]
        r = subprocess.run(["bash", "-c", self.pf_epoch() + fn + "certleft"], capture_output=True, text=True, timeout=30,
                           env={"PATH": f"{self.d}/bin:/usr/bin:/bin", "CERT": str(self.d / "cert")})
        return r.stdout, r.stderr

    def pf_epoch(self):
        """this host's arm of the fleet portability block's pf_epoch, which the rendered certleft calls in place of
        BSD date -j (docs/orchestration/fleet-power/portable.sh, the director's ruling 2026-12-14)"""
        b = self.src[self.src.index(make_dc.render_power.render_portable.P_PREFIX):]
        arm = b[b.index("\nDarwin)\n"):b.index("\nLinux)\n")] if sys.platform == "darwin" else \
            b[b.index("\nLinux)\n"):b.index("\n*) echo")]
        return re.search(r"^pf_epoch\(\) \{(?: .*?\}\n|\n.*?^\}\n)", arm, re.M | re.S)[0]

    def test_certleft_is_the_option_a_form(self):
        raw = make_dc.render_power.render_portable.unrender(self.src)      # date -j before the portability render
        self.assertEqual(raw.count(make_dc.CERT_NEW), 1)
        self.assertNotIn(make_dc.CERT_OLD, raw)
        self.assertEqual(self.src.count('pf_epoch "$end"'), 1)
        piped = re.search(r"ssh-keygen[^\n]*(?<!\|)\|(?!\|)", self.src)   # a lone |, not ||
        self.assertIsNone(piped, piped and piped[0])
        self.assertEqual(self.src.count("ssh-keygen -L"), 1)                  # one cert read, the function's

    @staticmethod
    def expiry(days=30):
        """An expiry ~30 days out: its seconds-left fits the callers' 9-digit integer, so a mutant that wrongly
        accepts a line yields an integer the fail-closed test sees (an expiry decades out would not)."""
        import datetime
        return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")

    def test_certleft_prints_only_the_seconds_left(self):
        end = self.expiry()
        out, err = self.certleft(f"cert.pub:\n        Type: x\n        Valid: from 2026-12-13T05:15:00 to {end}\n")
        self.assertRegex(out, r"^[0-9]{1,9}\n$")
        self.assertTrue(29 * 86400 < int(out) <= 30 * 86400, out)
        self.assertEqual(err, "")
        self.assertNotIn(end[:10], out)

    def test_certleft_fails_closed(self):
        end = self.expiry()
        valid = f"        Valid: from 2026-12-13T05:15:00 to {end}\n"
        out, _ = self.certleft(valid)
        self.assertRegex(out, r"^[0-9]{1,9}\n$", "the positive control")
        for name, text, rc in (("ssh-keygen fails", valid, 1),
                               ("Valid twice", valid + valid, 0),
                               ("Valid not on its own line", f"x Valid: from 2026-12-13T05:15:00 to {end}\n", 0),
                               ("no Valid", "        Type: x\n", 0),
                               ("a bad date", "        Valid: from 2026-12-13T05:15:00 to 2099-13-45T99:00:00\n", 0),
                               ("a from field not a date (C10)", f"        Valid: from forever to {end}\n", 0)):
            with self.subTest(name):
                out, err = self.certleft(text, rc)
                self.assertFalse(re.fullmatch(r"[0-9]{1,9}\n", out), (name, out))
                self.assertNotIn(end[:10], out + err)

    def test_the_power_gate_is_ac_only(self):
        self.assertEqual(self.src.count(make_dc.POWER_NEW), 1)
        self.assertNotIn("Battery Power", self.src)
        line = make_dc.POWER_NEW + 'echo "power=$power"\n'
        for batt, rc, want in (("Now drawing from 'AC Power'\n -InternalBattery-0 100%; charged;", 0, "power=AC"),
                               ("Now drawing from 'Battery Power'\n -InternalBattery-0 92%; discharging;", 3,
                                "REFUSED: not on AC power"),
                               ("", 3, "REFUSED: not on AC power")):
            with self.subTest(batt[:30]):
                r = subprocess.run(["bash", "-c", line], capture_output=True, text=True, timeout=30,
                                   env={"PATH": "/usr/bin:/bin", "batt": batt})
                self.assertEqual(r.returncode, rc, r.stdout)
                self.assertIn(want, r.stdout)


class QueueRead(unittest.TestCase):
    def test_the_queue_read_sees_every_partition(self):
        """cov2d's fence (R4/R5, 2026-12-12): squeue without --all omits a hidden partition's job."""
        src = (HERE / "login_dc.sh").read_text()
        self.assertEqual(src.count(make_dc.SQ_NEW), 1)
        self.assertNotIn(make_dc.SQ_OLD, src)
        reads = [l for l in src.splitlines() if re.search(r"(^|[(\s])squeue ", l) and "--start" not in l]
        self.assertEqual(reads, [make_dc.SQ_NEW.rstrip("\n")])

    def test_a_job_in_a_hidden_partition_stops_the_login(self):
        """The fake squeue lists the job only when --all is given (a hidden partition): the login's own queue lines,
        as rendered, must STOP on it; without it the queue is empty and they pass."""
        src = (HERE / "login_dc.sh").read_text()
        gate = src[src.index("sq=$(squeue "):src.index("\n", src.index('[ -z "$qj" ] || stop')) + 1]
        with tempfile.TemporaryDirectory() as tmp:
            b = Path(tmp) / "bin"
            b.mkdir()
            (b / "squeue").write_text('#!/bin/bash\ncase " $* " in *" --all "*) echo "63100001 ensdcm_main PENDING 45:00 1" ;; esac\n'
                                      '[ "${T_HIDDEN_ONLY:-}" = 0 ] && echo "63100002 other PENDING 1:00 1"\nexit 0\n')
            (b / "squeue").chmod(0o700)
            prog = 'stop() { echo "STOP $*"; exit 2; }\n' + gate + 'echo "queue clear"\n'
            env = {"PATH": f"{b}:/usr/bin:/bin"}
            r = subprocess.run(["bash", "-c", prog], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("STOP an ensdcm* or enspilot* job is queued or running: 63100001 ensdcm_main", r.stdout)
            r = subprocess.run(["bash", "-c", prog.replace(" --all ", " ")], capture_output=True, text=True, timeout=30,
                               env=env)
            self.assertEqual(r.returncode, 0, "the control: without --all the hidden job is unseen")
            self.assertIn("queue clear", r.stdout)


class Roots(unittest.TestCase):
    def run_check(self, doc, ref="/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213/refs"):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "t.json"
            t.write_text(json.dumps(doc))
            return subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_input_roots_dc.py"), "--ref-root", ref,
                                   str(t)], capture_output=True, text=True)

    def test_the_table_passes_with_the_central_checked(self):
        r = self.run_check(json.loads(build()["tables/dc-members.json"]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("input roots: 2 ensemble_data entries", r.stdout)

    def test_a_second_separator_is_refused(self):
        doc = json.loads(build()["tables/dc-members.json"])
        doc["attempts"][0]["cmd"].append("--")
        r = self.run_check(doc)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_a_missing_ref_root_is_refused(self):
        doc = json.loads(build()["tables/dc-members.json"])
        cmd = doc["attempts"][0]["cmd"]
        i = cmd.index("{REF}")
        del cmd[i - 1:i + 1]
        r = self.run_check(doc)
        self.assertEqual(r.returncode, 1, r.stdout)


def producer_tree(tmp, commit):
    """A producer checkout's code files at ``commit`` (git show), plus s5p_stage1_inspect.py, which code_pins pins."""
    root = Path(tmp) / "prod"
    for r in [*DELTA["files"], *DELTA["unchanged"], {"path": "nd-unfolding/s5p_stage1_inspect.py"}]:
        p = root / r["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(show(commit, r["path"]))
    return root


def ref_meta():
    code = {Path(r["path"]).name: r["old_sha256"] for r in DELTA["files"]}
    code.update({Path(r["path"]).name: r["old_sha256"] for r in DELTA["unchanged"]})
    code.update({"candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}})
    return {"code_sha256": code}


class CodePins(unittest.TestCase):
    """make_code_pins around the REAL ensemble_data.code_pins, then the REAL verify_pins on M' bytes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = producer_tree(self.tmp.name, DELTA["new_commit"])

    def tearDown(self):
        self.tmp.cleanup()

    def pins(self, delta=DELTA, meta=None):
        return dd.make_code_pins(delta)(meta or ref_meta(), self.repo, "s5p_numerics")

    def test_the_m_prime_deploy_passes_with_the_delta_at_its_new_shas(self):
        pins = self.pins()
        for r in DELTA["files"]:
            self.assertEqual(pins[self.repo / r["path"]], r["new_sha256"])
        for r in DELTA["unchanged"]:
            self.assertEqual(pins[self.repo / r["path"]], r["new_sha256"])
        ed.verify_pins(pins)

    def test_the_original_refuses_the_m_prime_deploy(self):
        with self.assertRaises(ed.Stop):
            ed.verify_pins(dd.ORIGINAL["code_pins"](ref_meta(), self.repo, "s5p_numerics"))

    def test_a_sixth_changed_module_one_byte_is_refused(self):
        p = self.repo / DELTA["unchanged"][0]["path"]
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins())

    def test_a_delta_file_one_byte_off_its_m_prime_sha_is_refused(self):
        p = self.repo / DELTA["files"][0]["path"]
        raw = bytearray(p.read_bytes())
        raw[-2] ^= 1
        p.write_bytes(bytes(raw))
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins())

    def test_a_table_with_a_wrong_m_prime_sha_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"][1]["new_sha256"] = flip(bad["files"][1]["new_sha256"])
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins(delta=bad))

    def test_a_reference_off_the_old_sha_is_refused(self):
        meta = ref_meta()
        name = Path(DELTA["files"][2]["path"]).name
        meta["code_sha256"][name] = flip(meta["code_sha256"][name])
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_reference_off_an_unchanged_sha_is_refused_before_any_hash(self):
        meta = ref_meta()
        name = Path(DELTA["unchanged"][0]["path"]).name
        meta["code_sha256"][name] = flip(meta["code_sha256"][name])
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_sixth_code_key_in_the_reference_is_refused(self):
        meta = ref_meta()
        meta["code_sha256"]["s5p_truths.py"] = "0" * 64
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_reference_missing_a_delta_key_is_refused(self):
        meta = ref_meta()
        del meta["code_sha256"][Path(DELTA["files"][0]["path"]).name]
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_missing_delta_file_is_refused(self):
        (self.repo / DELTA["files"][3]["path"]).unlink()
        with self.assertRaises(ed.Stop):
            self.pins()

    def test_a_symlinked_delta_file_is_refused(self):
        p = self.repo / DELTA["files"][3]["path"]
        real = p.with_name("real.py")
        p.rename(real)
        p.symlink_to(real)
        with self.assertRaises(ed.Stop):
            self.pins()


class LoadDelta(unittest.TestCase):
    def write(self, doc):
        f = Path(self.tmp.name) / "d.json"
        raw = json.dumps(doc).encode()
        f.write_bytes(raw)
        return f, sha(raw)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_committed_table_loads(self):
        self.assertEqual(dd.load_delta(HERE / "tables/code-delta.json", DELTA_SHA)["files"], DELTA["files"])

    def test_other_bytes_are_refused(self):
        with self.assertRaises(ed.Stop):
            dd.load_delta(HERE / "tables/code-delta.json", flip(DELTA_SHA))

    def test_a_row_with_equal_shas_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"][0]["new_sha256"] = bad["files"][0]["old_sha256"]
        with self.assertRaises(ed.Stop):
            dd.load_delta(*self.write(bad))

    def test_a_sixth_delta_row_is_refused(self):
        bad = copy.deepcopy(DELTA)
        moved = bad["unchanged"].pop(0)
        bad["files"].append({**moved, "new_sha256": flip(moved["old_sha256"])})
        with self.assertRaisesRegex(ed.Stop, "6 changed files"):
            dd.load_delta(*self.write(bad))

    def test_four_delta_rows_are_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"].pop()
        with self.assertRaisesRegex(ed.Stop, "4 changed files"):
            dd.load_delta(*self.write(bad))

    def test_a_basename_twice_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["unchanged"].append({"path": "2d-unfolding/s5c_unfold.py", "old_sha256": "0" * 64, "new_sha256": "0" * 64})
        with self.assertRaises(ed.Stop):
            dd.load_delta(*self.write(bad))


def products(rng_seed=7):
    """A saved (reference) product and its remade twin at M': the same arrays; the remade meta has the delta's keys at
    their new shas and other per-run values."""
    rng = np.random.default_rng(rng_seed)
    xs = rng.random(24).astype(np.float32)
    smeta = {"schema": "s5p-numerics/1", "config": "R", "iters": 5, "construction": "data", "threads": 32,
             "input_npz_sha256": "a" * 64, "bkg_dump_sha256": "b" * 64, **ref_meta(),
             "slurm_job": "1", "slurm_step": "0", "seconds_load": 1.0, "seconds_unfold": 2.0}
    rmeta = copy.deepcopy(smeta)
    rmeta.update(slurm_job="2", slurm_step="4", seconds_load=3.0, seconds_unfold=4.0)
    for r in DELTA["files"]:
        rmeta["code_sha256"][Path(r["path"]).name] = r["new_sha256"]
    shape = np.array([4, 6])
    saved = {"xsec_flat": xs, "shape": shape, "meta": ed.meta_array(smeta)}
    remade = {"xsec_flat": xs.copy(), "shape": shape.copy(), "meta": ed.meta_array(rmeta)}
    return saved, remade, smeta, rmeta


class Binding(unittest.TestCase):
    """make_check_binding around the REAL ensemble_data.check_binding (ensemble_common.check_rerun)."""

    def run_binding(self, saved, remade, expect=None, captured=None):
        state = {}
        expect = expect or ec.product_identity_sha256(saved)
        cb = dd.make_check_binding(DELTA, state, expect)
        if captured is None:
            captured = remade["xsec_flat"].reshape(tuple(remade["shape"]))
        res = cb("s5p_numerics", remade, saved, captured, {})
        return res, state

    def test_one_ulp_only_in_the_captured_array_fails_c_bind_with_no_final_pass(self):
        """read 2 finding 16: saved and remade files agree, so lines (i)-(iii) pass, and the in-memory capture is one
        ULP off; the original C-BIND clause must fail the result (run_member then STOPs before publication) and no
        DELTA-VERDICT line is printed here"""
        saved, remade, *_ = products()
        cap = remade["xsec_flat"].reshape(4, 6).copy()
        cap[1, 2] = np.nextafter(cap[1, 2], np.float32(2), dtype=np.float32)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            res, state = self.run_binding(saved, remade, captured=cap)
        self.assertTrue(state["verdict"]["pass"], "the file-level lines alone cannot see the capture")
        self.assertFalse(res["pass"], res)
        self.assertNotIn("DELTA-VERDICT", out.getvalue())

    def test_the_same_arrays_at_m_prime_pass_all_three_lines(self):
        saved, remade, *_ = products()
        res, state = self.run_binding(saved, remade)
        self.assertTrue(res["pass"], res)
        v = state["verdict"]
        self.assertTrue(v["pass"])
        self.assertTrue(v["i_arrays_identity"]["pass"])
        self.assertTrue(v["ii_normalized_identity"]["pass"])
        self.assertTrue(v["iii_raw_identity"]["differs_from_expected"])
        self.assertEqual(v["iii_raw_identity"]["remade"], ec.product_identity_sha256(remade))

    def test_the_original_c_bind_fails_the_same_arrays_at_m_prime(self):
        saved, remade, *_ = products()
        captured = remade["xsec_flat"].reshape(4, 6)
        self.assertFalse(dd.ORIGINAL["check_binding"]("s5p_numerics", remade, saved, captured, {})["pass"])

    def test_one_ulp_in_one_array_element_fails_c_bind_and_line_i(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[5] = np.nextafter(x[5], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_a_non_code_meta_field_changed_fails(self):
        saved, _, _, rmeta = products()
        rmeta["iters"] = 6
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertTrue(state["verdict"]["i_arrays_identity"]["pass"])

    def test_a_normalized_key_off_its_m_prime_sha_fails(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["files"][4]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["pass"])

    def test_a_sixth_code_key_in_the_remade_meta_fails(self):
        saved, _, _, rmeta = products()
        rmeta["code_sha256"]["s5p_truths.py"] = "c" * 64
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["key_sets_equal"])

    def test_an_unchanged_code_key_moved_fails(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["unchanged"][0]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, _ = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])

    def test_a_reference_not_at_the_old_shas_fails(self):
        saved, remade, smeta, _ = products()
        name = Path(DELTA["files"][0]["path"]).name
        smeta["code_sha256"][name] = DELTA["files"][0]["new_sha256"]
        saved = {**saved, "meta": ed.meta_array(smeta)}
        res, _ = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["reference_holds_old"])

    def test_line_ii_passing_without_line_i_fails_the_verdict(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[0] = np.nextafter(x[0], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        rmeta, _ = dd.normalized_meta(ed.metadata(remade), ed.metadata(saved), DELTA)
        expect = ec.product_identity_sha256({**remade, "meta": ed.meta_array(rmeta)})
        _, state = self.run_binding(saved, remade, expect=expect)
        self.assertTrue(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_a_key_off_its_m_prime_sha_fails_the_verdict_although_ii_matches(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["files"][1]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            res, state = self.run_binding(saved, remade)
        self.assertTrue(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertTrue(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])
        self.assertIn("DELTA-PRODUCT FAIL", out.getvalue())
        self.assertFalse([l for l in out.getvalue().splitlines() if l.startswith("DELTA-VERDICT")])

    def test_the_c_bind_result_carries_the_three_digests(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[3] = np.nextafter(x[3], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        res, _ = self.run_binding(saved, remade)
        v = res["code_delta_verdict"]
        self.assertFalse(res["pass"])
        self.assertEqual(v["i_arrays_identity"]["reference"], dd.arrays_identity(saved))
        self.assertEqual(v["iii_raw_identity"]["remade"], ec.product_identity_sha256(remade))
        self.assertRegex(v["ii_normalized_identity"]["remade"], r"^[0-9a-f]{64}$")

    def test_a_wrong_expected_identity_fails_line_ii_only(self):
        saved, remade, *_ = products()
        res, state = self.run_binding(saved, remade, expect=flip(ec.product_identity_sha256(saved)))
        self.assertTrue(res["pass"])
        self.assertFalse(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_the_normalization_touches_only_the_delta_keys(self):
        _, _, smeta, rmeta = products()
        out, rec = dd.normalized_meta(rmeta, smeta, DELTA)
        self.assertTrue(rec["pass"])
        self.assertEqual({k for k in out if out[k] != rmeta[k]}, {"code_sha256"})
        moved = {k for k in out["code_sha256"] if out["code_sha256"][k] != rmeta["code_sha256"][k]}
        self.assertEqual(moved, {Path(r["path"]).name for r in DELTA["files"]})
        self.assertEqual(out["code_sha256"], smeta["code_sha256"])


class Publish(unittest.TestCase):
    """make_publish_verdict around the REAL ensemble_data.publish_verdict, writing to a temporary directory."""

    def publish(self, state, raw, verdict="PASS"):
        with tempfile.TemporaryDirectory() as tmp:
            pv = dd.make_publish_verdict(DELTA, state, {"table": "t", "table_sha256": DELTA_SHA})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = pv(Path(tmp), {"product_identity_sha256": raw, "controls": {}}, {}, verdict)
            self.printed = out.getvalue()
            return rc, json.loads((Path(tmp) / "run.json").read_text())

    def passing_state(self):
        saved, remade, *_ = products()
        state = {}
        dd.make_check_binding(DELTA, state, ec.product_identity_sha256(saved))(
            "s5p_numerics", remade, saved, remade["xsec_flat"].reshape(4, 6), {})
        return state, ec.product_identity_sha256(remade)

    def test_a_passing_verdict_is_recorded_and_kept(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, raw)
        self.assertEqual((rc, run["verdict"]), (0, "PASS"))
        self.assertTrue(run["controls"]["C-DELTA-VERDICT"]["pass"])
        self.assertEqual(self.printed.count("DELTA-VERDICT PASS record=PASS rc=0"), 1)
        self.assertEqual(run["code_delta"]["files"], DELTA["files"])

    def test_no_c_bind_state_fails(self):
        rc, run = self.publish({}, "0" * 64)
        self.assertEqual((rc, run["verdict"]), (ed.RC_FAIL, "FAIL"))

    def test_a_failing_line_fails_the_verdict(self):
        state, raw = self.passing_state()
        state["verdict"] = {**state["verdict"], "pass": False}
        rc, run = self.publish(state, raw)
        self.assertEqual(run["verdict"], "FAIL")

    def test_a_failing_original_verdict_prints_a_failing_final_line(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, raw, verdict="FAIL")
        self.assertEqual((rc, run["verdict"]), (ed.RC_FAIL, "FAIL"))
        self.assertIn("DELTA-VERDICT FAIL record=FAIL", self.printed)
        self.assertNotIn("DELTA-VERDICT PASS", self.printed)

    def test_a_raw_identity_other_than_the_records_fails(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, flip(raw))
        self.assertEqual(run["verdict"], "FAIL")


class Install(unittest.TestCase):
    def tearDown(self):
        for k, f in dd.ORIGINAL.items():
            setattr(ed, k, f)

    def test_the_wrapped_functions_are_what_ensemble_data_calls(self):
        dd.install(DELTA, "0" * 64, {"table": "t", "table_sha256": DELTA_SHA})
        g = ed.run_member.__globals__
        self.assertIs(g, vars(ed))
        self.assertIs(ed.prepare_attempt.__globals__["code_pins"], ed.code_pins)
        self.assertEqual(ed.code_pins.__qualname__, "make_code_pins.<locals>.code_pins")
        self.assertEqual(g["check_binding"].__qualname__, "make_check_binding.<locals>.check_binding")
        self.assertEqual(g["publish_verdict"].__qualname__, "make_publish_verdict.<locals>.publish_verdict")

    def test_ensemble_data_is_not_modified(self):
        """against a FROZEN digest: the pilot part's bound row (the bytes RS4 ran), not HEAD (read 1 finding 8)"""
        login = (ENS_DIR / "ll5d-pilot-part-20261210/login_part.sh").read_text()
        pinned = re.findall(r"^([0-9a-f]{64})  nd-unfolding/ensemble/ensemble_data\.py$", login, re.M)
        self.assertEqual(len(pinned), 1)
        self.assertEqual(sha(Path(ed.__file__).read_bytes()), pinned[0])


def inner_argv(prod="/pscratch/x/deploy/producer-p"):
    """the generated row's ensemble_data argv, its placeholders filled with absolute dummies"""
    cmd = json.loads(build()["tables/dc-members.json"])["attempts"][0]["cmd"]
    fill = {"{W}": "/w", "{REF}": "/refs", "{TABLE}": "/t/table.npz", "{OUT}": "/o/out", "{ROOT}": "/o", "{PROD}": prod}
    out = []
    for tok in cmd[cmd.index("--") + 1:]:
        for k, v in fill.items():
            tok = tok.replace(k, v)
        out.append(tok)
    return out


class Cli(unittest.TestCase):
    BASE = ["--code-delta", str(HERE / "tables/code-delta.json"), "--expect-code-delta-sha256", DELTA_SHA,
            "--expect-identity", DELTA["rs4"]["product_identity_sha256"], "--"]

    def tearDown(self):
        for k, f in dd.ORIGINAL.items():
            setattr(ed, k, f)

    def test_c_bind_mode_parses(self):
        a, rest, inner = dd.parse(self.BASE + inner_argv())
        self.assertEqual(rest, inner_argv())
        self.assertEqual(inner.producer_repo, Path("/pscratch/x/deploy/producer-p"))

    def test_the_effective_producer_repo_is_ensemble_datas(self):
        _, _, inner = dd.parse(self.BASE + inner_argv("/a") + ["--producer-repo=/b"])
        self.assertEqual(inner.producer_repo, Path("/b"))

    def test_other_modes_are_refused(self):
        argv = inner_argv()
        for bad in (argv + ["--reference-free"], argv + ["--make-table"],
                    [x for i, x in enumerate(argv) if "--reference" not in argv[max(i - 1, 0):i + 1]]):
            with self.assertRaises(SystemExit):
                dd.parse(self.BASE + bad)
        with self.assertRaises(SystemExit):
            dd.parse(self.BASE[:-1] + argv)

    def other_mode_argvs(self):
        """argvs ensemble_data's own parser ACCEPTS in its other two modes (read 2 finding 15): so the refusal tested
        below is this entrypoint's mode gate, not ensemble_data's"""
        argv = inner_argv()
        keep = {"--writer", "--argv-json", "--table", "--out-root", "--producer-repo"}
        base = [x for i in range(0, len(argv), 2) for x in argv[i:i + 2] if argv[i].split("=")[0] in keep]
        self.assertEqual(len(base), 2 * len(keep), argv)
        h = "a" * 64
        return {"make-table": base + ["--make-table"],
                "reference-free": base + ["--reference-free", "--definition", "135", "--input-manifest", "/m.json",
                                          "--expect-input-manifest-sha256", h, "--validation", "/v.done",
                                          "--expect-validation-sha256", h, "--roster", "/r.json",
                                          "--expect-roster-sha256", h, "--out", "/o/out"]}

    def test_valid_make_table_and_reference_free_argvs_are_refused_by_the_mode_gate(self):
        for mode, argv in self.other_mode_argvs().items():
            inner = ed.parse_cli(argv)
            self.assertIsNone(inner.reference, mode)
            err = io.StringIO()
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
                dd.parse(self.BASE + argv)
            self.assertIn("must be C-BIND mode", err.getvalue(), mode)

    def run_main(self, argv):
        calls = []
        real = ed.main
        ed.main = lambda rest: calls.append(rest) or 0
        try:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = dd.main(argv)
        finally:
            ed.main = real
        return rc, calls, err.getvalue()

    def git_repo(self, tmp, name="wrapper"):
        """the login's deploy layout in ``tmp``: a wrapper clone and one detached producer worktree beside it"""
        w = str(Path(tmp) / name)
        subprocess.run(["git", "init", "-q", w], check=True)
        subprocess.run(["git", "-C", w, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty",
                        "-m", "x"], check=True)
        prod = str(Path(tmp) / "producer-x")
        r = subprocess.run(["git", "-C", w, "worktree", "add", "-q", "--detach", prod, "HEAD"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"git worktree add: {r.stdout}{r.stderr}")
        return prod

    def head_err(self, repo):
        try:
            return dd.deploy_head(repo)
        except ed.Stop as e:
            return f"STOP {e}"

    def test_the_deploy_layouts_head_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            want = subprocess.run(["git", "-C", prod, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
            self.assertEqual(self.head_err(prod), want.strip())

    def test_a_plain_checkout_is_not_the_deploy(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.git_repo(tmp)
            self.assertIn("not a worktree root", self.head_err(str(Path(tmp) / "wrapper")))

    def test_a_subdirectory_of_the_producer_is_refused_not_resolved_to_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(self.git_repo(tmp)) / "sub"
            sub.mkdir()
            self.assertIn("not a worktree root", self.head_err(str(sub)))

    def test_a_worktree_of_another_wrapper_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.git_repo(tmp, name="other")
            subprocess.run(["git", "init", "-q", str(Path(tmp) / "wrapper")], check=True)
            self.assertIn("not a worktree of the deploy wrapper", self.head_err(str(Path(tmp) / "producer-x")))

    def test_a_common_directory_outside_the_wrapper_is_refused(self):
        """the worktree's git directory is the wrapper's, but its commondir names another repository"""
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            subprocess.run(["git", "init", "-q", str(Path(tmp) / "other")], check=True)
            gitdir = dd.link_target(Path(prod) / ".git", "gitdir: ", ())
            (gitdir / "commondir").write_text(str(Path(tmp) / "other" / ".git") + "\n")
            self.assertIn("common directory is not the deploy wrapper", self.head_err(prod))

    def fenced_head(self, prod, fenced):
        """deploy_head with ensemble_data's pinned cov2d list replaced by ``fenced`` (a temporary path, so no real
        protected path is named or touched)"""
        real = ed.pinned_bytes
        ed.pinned_bytes = lambda path, digest: json.dumps({"cov2d_protected_paths": [str(fenced)]}).encode()
        try:
            return self.head_err(prod)
        finally:
            ed.pinned_bytes = real

    def test_a_producer_under_a_protected_path_is_refused_before_git(self):
        """a valid deploy layout, all of it inside the (substituted) fence: refused on the producer path itself"""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "fenced"
            d.mkdir()
            prod = self.git_repo(str(d))
            self.assertRegex(self.fenced_head(prod, d), r"^STOP read or write intersects a cov2d protected path: "
                                                        + re.escape(prod) + "$")

    def test_a_wrapper_under_a_protected_path_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            self.assertIn("intersects a cov2d protected path", self.fenced_head(prod, Path(tmp) / "wrapper"))

    def test_a_copied_dot_git_file_in_another_directory_is_refused(self):
        """read 3 finding 2: a sibling holding a copy of the genuine worktree's .git file"""
        with tempfile.TemporaryDirectory() as tmp:
            prod = Path(self.git_repo(tmp))
            twin = Path(tmp) / "producer-y"
            twin.mkdir()
            (twin / ".git").write_bytes((prod / ".git").read_bytes())
            self.assertIn("belongs to another worktree", self.head_err(str(twin)))

    def test_a_symlinked_or_symbolic_head_and_a_symlinked_commondir_are_refused(self):
        """read 3 finding 3: no git runs; each metadata file is a regular file before it is read"""
        for case in ("head-link", "head-ref", "commondir-link"):
            with tempfile.TemporaryDirectory() as tmp:
                prod = self.git_repo(tmp)
                gitdir = dd.link_target(Path(prod) / ".git", "gitdir: ", ())
                name = "HEAD" if case.startswith("head") else "commondir"
                f = gitdir / name
                if case == "head-ref":
                    f.write_text("ref: refs/heads/x\n")
                else:
                    f.rename(gitdir / f"{name}.real")
                    f.symlink_to(gitdir / f"{name}.real")
                err = self.head_err(prod)
                self.assertTrue(err.startswith("STOP"), (case, err))
                self.assertIn("not one detached commit" if case == "head-ref" else "not a regular", err)

    def test_the_head_is_read_without_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            want = subprocess.run(["git", "-C", prod, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
            real = subprocess.run
            subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("git ran"))
            try:
                self.assertEqual(self.head_err(prod), want.strip())
            finally:
                subprocess.run = real

    def test_a_hard_linked_head_is_refused(self):
        """read 4 finding 5: a metadata name hard-linked to another file (a fenced one, in the scenario)"""
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            head = dd.link_target(Path(prod) / ".git", "gitdir: ", ()) / "HEAD"
            os.link(head, Path(tmp) / "elsewhere")
            self.assertIn("not a regular single-link file", self.head_err(prod))

    def test_a_link_target_spelled_inside_the_fence_is_refused_before_it_is_resolved(self):
        """read 4 finding 5: commondir names the wrapper through a path inside the fence"""
        with tempfile.TemporaryDirectory() as tmp:
            prod = self.git_repo(tmp)
            fenced = Path(tmp) / "fenced"
            fenced.mkdir()
            (fenced / "w").symlink_to(Path(tmp) / "wrapper")
            gitdir = dd.link_target(Path(prod) / ".git", "gitdir: ", ())
            (gitdir / "commondir").write_text(str(fenced / "w" / ".git") + "\n")
            self.assertEqual(self.head_err(prod) == subprocess.run(["git", "-C", prod, "rev-parse", "HEAD"],
                             capture_output=True, text=True).stdout.strip(), True, "unfenced: the alias resolves")
            self.assertIn("intersects a cov2d protected path", self.fenced_head(prod, fenced))

    def m_prime_repo(self, tmp):
        """a deploy-layout producer whose HEAD file names M' (deploy_head reads only that file)"""
        prod = self.git_repo(tmp)
        (dd.link_target(Path(prod) / ".git", "gitdir: ", ()) / "HEAD").write_text(DELTA["new_commit"] + "\n")
        return prod

    def test_a_producer_at_m_prime_reaches_ensemble_data(self):
        """the positive control: the real argv with a producer at M' calls ensemble_data.main with that argv"""
        with tempfile.TemporaryDirectory() as tmp:
            argv = inner_argv(self.m_prime_repo(tmp))
            rc, calls, err = self.run_main(self.BASE + argv)
        self.assertEqual((rc, calls), (0, [argv]), err)

    def test_a_symlinked_dot_git_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = Path(self.git_repo(tmp))
            (prod / ".git").rename(prod / "dotgit")
            (prod / ".git").symlink_to(prod / "dotgit")
            self.assertIn("not a worktree root", self.head_err(str(prod)))

    def test_a_producer_not_at_m_prime_stops_before_ensemble_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(self.BASE + inner_argv(self.git_repo(tmp)))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not M'", err)
        self.assertIs(ed.code_pins, dd.ORIGINAL["code_pins"], "nothing is installed after a STOP")

    def test_the_head_check_reads_the_producer_ensemble_data_will_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(self.BASE + inner_argv(self.git_repo(tmp))
                                           + ["--producer-repo=/nonexistent-dc-producer"])
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("/nonexistent-dc-producer", err)
        self.assertNotIn("not M'", err)

    def test_a_relative_producer_path_stops_before_git(self):
        rc, calls, err = self.run_main(self.BASE + inner_argv("relative/producer"))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("must be absolute", err)

    def test_a_copy_of_the_table_elsewhere_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "code-delta.json"
            t.write_bytes(DELTA_RAW)
            argv = ["--code-delta", str(t), *self.BASE[2:]] + inner_argv(self.git_repo(tmp))
            rc, calls, err = self.run_main(argv)
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not this package's committed table", err)

    def test_a_table_sha_other_than_the_pinned_one_stops(self):
        """read 2 finding 1: --expect-code-delta-sha256 must equal the entrypoint's own TABLE_SHA256, not only the
        table file's bytes (here the argument and the file agree, and the pin differs)"""
        real = dd.TABLE_SHA256
        try:
            dd.TABLE_SHA256 = flip(real)
            with tempfile.TemporaryDirectory() as tmp:
                rc, calls, err = self.run_main(self.BASE + inner_argv(self.git_repo(tmp)))
        finally:
            dd.TABLE_SHA256 = real
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not the committed table's", err)

    def test_a_reference_or_roster_other_than_rs4s_stops(self):
        """read 3 finding 1: --expect-reference-sha256 and the roster digest are bound to RS4's records"""
        argv = inner_argv()
        i = argv.index("--expect-reference-sha256") + 1
        self.assertEqual(argv[i], DELTA["rs4"]["reference_sha256"])
        bad = argv[:i] + [flip(argv[i])] + argv[i + 1:]
        h = "a" * 64
        for a in (bad, argv + ["--roster", "/r.json", "--expect-roster-sha256", h]):
            with tempfile.TemporaryDirectory() as tmp:
                prod = self.m_prime_repo(tmp)     # past the HEAD gate: only the binding can stop it (read 4 finding 8)
                a = [prod if x == "/pscratch/x/deploy/producer-p" else x for x in a]
                rc, calls, err = self.run_main(self.BASE + a)
            self.assertEqual((rc, calls), (ed.RC_STOP, []))
            self.assertIn("are not RS4's", err)

    def test_the_launchs_reference_and_default_roster_are_rs4s(self):
        """the binding cannot stop a correct launch: the row's reference digest and ensemble_data's default roster
        are the ones RS4 recorded"""
        inner = ed.parse_cli(inner_argv())
        self.assertEqual((inner.expect_reference_sha256, inner.expect_roster_sha256),
                         (DELTA["rs4"]["reference_sha256"], DELTA["rs4"]["roster_sha256"]))

    def test_an_identity_other_than_the_tables_stops(self):
        argv = list(self.BASE)
        argv[5] = flip(argv[5])
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(argv + inner_argv(self.git_repo(tmp)))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not the table's RS4 identity", err)



import verdict_dc as vd  # noqa: E402

RS4_PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke4-20261212"


def synth_out(edit=None):
    """A fetch OUT in fetch_dc.sh's format for this package's PW: the job logs (with the job's npz hash lines),
    c-repeat.json, per pass run.json (a passing C-DELTA-VERDICT and code_delta), ensemble_data.done, SHA256SUMS and
    the member's stdout tail, then the fetch-time MANIFEST and the footer. ``edit(parts)`` may change the parts first;
    every header and manifest row is computed from the bytes written (unless the edit sets them)."""
    raw_id, rs4 = "e" * 64, DELTA["rs4"]["product_identity_sha256"]
    parts = {"c-repeat": None, "footer": "end=2026-12-13T12:00:00Z rc=0", "top": [], "manifest_edit": {},
             "after_footer": "", "extra_files": [], "jobs": ["700", "701"]}
    norm_files = {Path(r["path"]).name: {"reference": r["old_sha256"], "remade": r["new_sha256"],
                                         "declared": r["new_sha256"], "pass": True} for r in DELTA["files"]}
    for k, pas in enumerate(("main", "repeat")):
        npz = {"product/data_b-_j-.npz": f"{k + 1}" * 64, "product/ensemble-columns/data_b-_j-.w.npz": "2" * 64,
               "product/ensemble-union/data_b-_j-.union.npz": "3" * 64}
        v = {"pass": True, "i_arrays_identity": {"remade": "4" * 64, "reference": "4" * 64, "pass": True},
             "ii_normalized_identity": {"remade": rs4, "expected": rs4, "pass": True},
             "iii_raw_identity": {"remade": raw_id, "differs_from_expected": True},
             "normalization": {"pass": True, "files": copy.deepcopy(norm_files), "key_sets_equal": True,
                               "reference_holds_old": True, "all_delta_keys": True}}
        run = {"verdict": "PASS", "product_sha256": npz["product/data_b-_j-.npz"], "product_identity_sha256": raw_id,
               "slurm_job": str(700 + k), "node": f"nid00{k}",
               "reference_sha256": DELTA["rs4"]["reference_sha256"], "roster_sha256": DELTA["rs4"]["roster_sha256"],
               "controls": {"C-DELTA-VERDICT": v, "C-BIND": {"pass": True, "captured_equals_remade": True,
                                                            "captured_shape_equals_remade": True,
                                                            "meta_equal_minus_per_run": True}},
               "code_delta": {"mode": dd.MODE, "table": "t", "table_sha256": DELTA_SHA, "files": DELTA["files"],
                              "old_commit": DELTA["old_commit"], "new_commit": DELTA["new_commit"]}}
        parts[pas] = {"run": run, "npz": npz, "joblog": dict(npz), "manifest": dict(npz), "done": {}, "sums": None,
                      "tail": ["DELTA-PRODUCT PASS ...", None, '{"out": "data_b-_j-.npz", "rc": 0}'], "logextra": "",
                      "sums_prefix": "", "rc_line": "run_pilot_c rc=0", "log_records": {}}
    parts["c-repeat"] = {"pass": True, "schema": "ensemble-pilot-c-repeat/1", "attempts": {"data-central": {
        "pass": True, "jobs": ["700", "701"], "nodes": ["nid000", "nid001"], "steps": [[0, "PASS"], [0, "PASS"]],
        "products": {"product/data_b-_j-.npz": {"pass": True, "members_equal": True,
                                                "meta_equal_minus_per_run": True}},
        "bitwise": {"product/ensemble-columns/data_b-_j-.w.npz": ["2" * 64, "2" * 64],
                    "product/ensemble-union/data_b-_j-.union.npz": ["3" * 64, "3" * 64]}}}}
    if edit:
        edit(parts)
    j0, j1 = parts["jobs"]
    head = (f"host=x start=y\nmain job {j0}\nrepeat job {j1}\n== sacct {j0},{j1}\n"
            "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
            + "".join(f"{j}|{vd.JOB}_{pas}|{parts.get('state_' + pas, 'COMPLETED|0:0')}|s|e|1|nid|1|x\n"
                      f"{j}.batch|batch|COMPLETED|0:0|s|e|1|nid|1|x\n" for j, pas in ((j0, "main"), (j1, "repeat"))))
    out, man = [(head + "".join(l + "\n" for l in parts["top"])).encode()], {}

    def put(path, raw):
        out.append(f"== FILE {path} sha256={sha(raw)} bytes={len(raw)}\n".encode() + raw + b"\n")
        man[path[len(vd.PW) + 1:]] = (sha(raw), len(raw))

    recs, rep_raw = {}, json.dumps(parts["c-repeat"]).encode()
    for pas in ("main", "repeat"):
        run_raw = json.dumps(parts[pas]["run"], indent=1).encode()
        prods = {**parts[pas]["npz"], "run.json": sha(run_raw)}
        sums_map = parts[pas]["sums"] or prods
        sums = (parts[pas]["sums_prefix"] + "".join(f"{d}  {rel}\n" for rel, d in sorted(sums_map.items()))).encode()
        done = {"products": prods, "schema": "ensemble-data/1", "sha256sums_sha256": sha(sums), "verdict": "PASS"}
        done.update(parts[pas]["done"])
        recs[pas] = {"run.json": run_raw, "ensemble_data.done": json.dumps(done, indent=1).encode(),
                     "SHA256SUMS": sums}
    for k, pas in enumerate(("main", "repeat")):
        base = f"{vd.PW}/{pas}/data-central"
        hashed = {f"{base}/{f}": sha(b) for f, b in recs[pas].items()}
        if pas == "repeat":
            hashed[f"{vd.PW}/repeat/c-repeat.json"] = sha(rep_raw)
        hashed.update({f"{base}/{rel}": d for rel, d in parts[pas]["joblog"].items()})
        hashed.update(parts[pas]["log_records"])
        log = "".join(f"{d}  {path}\n" for path, d in hashed.items()).encode()
        put(f"{vd.PW}/logs/{vd.JOB}_{pas}_{parts['jobs'][k]}.out",
            f"host=x\n{parts[pas]['rc_line']}\n".encode() + log + parts[pas]["logextra"].encode())
    for path, raw in parts["extra_files"]:
        put(path, raw)
    put(f"{vd.PW}/repeat/c-repeat.json", rep_raw)
    for pas in ("main", "repeat"):
        base = f"{vd.PW}/{pas}/data-central"
        for f, b in recs[pas].items():
            put(f"{base}/{f}", b)
        final = (f"DELTA-VERDICT PASS record=PASS rc=0 normalized={DELTA['rs4']['product_identity_sha256']} "
                 f"raw={parts[pas]['run']['product_identity_sha256']}")
        tail = [final if l is None else l for l in parts[pas]["tail"]]
        body = "".join(l + "\n" for l in tail).encode()
        out.append(f"== TAIL {pas}/logs/data-central.out bytes={len(body)}\n".encode() + body + b"\n")
        for rel, d in parts[pas]["manifest"].items():
            man[f"{pas}/data-central/{rel}"] = (d, 100)
    man.update(parts["manifest_edit"])
    out.append(b"== MANIFEST (every file under PW except the deploy; a file with another name is listed, not hashed)\n")
    out.append("".join(f"{h}\t{n}\t{rel}\n" for rel, (h, n) in sorted(man.items())).encode())
    out.append((parts["footer"] + "\n" + parts["after_footer"]).encode())
    return b"".join(out)


FETCH_ROW = "fetch complete: footer rc=0, no FETCH-ERROR, STOP, partial-submit or not-hashed line"
C_REPEAT_ROW = ("c-repeat.json is its MANIFEST row and the repeat job log's line; its data-central steps PASS, the unfold product equal, the two "
                "columns bitwise equal at the members' published digests")
RECS_ROW = "the record blocks are their MANIFEST rows and the job log's lines, and no other record is printed"
NORM_ROW = "normalization pass on the table's five files, reference at the old sha, remade at M'"


class Verdict(unittest.TestCase):
    """verdict_dc.py on synthetic OUTs in fetch_dc.sh's format and on RS4's real fetch (the same format)."""

    def verdict(self, edit=None):
        return vd.check(synth_out(edit), DELTA_RAW)

    def failing(self, edit):
        ok, rows = self.verdict(edit)
        self.assertFalse(ok)
        return {name for name, good, _ in rows if not good}

    def test_a_passing_out_passes(self):
        ok, rows = self.verdict()
        self.assertTrue(ok, [r for r in rows if not r[1]])
        self.assertEqual(len(rows), 1 + 2 * 15 + 3)

    def test_rs4s_real_fetch_parses_its_chain_and_fails_the_delta(self):
        ok, rows = vd.check(RS4.read_bytes(), DELTA_RAW, pw=RS4_PW, job="enspilotps", framed_tails=False)
        good = {name for name, g, _ in rows if g}
        self.assertFalse(ok)
        self.assertEqual(good, {f"{p} {n}" for p in ("main", "repeat") for n in (
            "run.json verdict PASS", "ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks",
            "the products are the three npz, each the MANIFEST's and the job log's digest",
            "the record blocks are their MANIFEST rows and the job log's lines, and no other record is printed",
            "the data central's directory holds exactly the three records and the three npz (fetch MANIFEST)",
            "one numeric job: the fetch's job line, the job log's name and the record's slurm_job",
            "C-BIND passed with the capture equal to the remade product, on RS4's reference and roster")}
            | {FETCH_ROW, C_REPEAT_ROW, "C-REPEAT pass, its data-central row on main's then repeat's job and node"})

    def test_a_normalized_identity_off_rs4s_fails(self):
        def e(p):
            p["repeat"]["run"]["controls"]["C-DELTA-VERDICT"]["ii_normalized_identity"]["remade"] = flip(
                DELTA["rs4"]["product_identity_sha256"])
        self.assertIn("repeat (ii) normalized identity is RS4's", self.failing(e))

    def test_a_failed_or_partial_normalization_fails(self):
        def off(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["normalization"]["pass"] = False

        def four(p):
            files = p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["normalization"]["files"]
            files.pop(sorted(files)[0])

        def declared(p):
            files = p["repeat"]["run"]["controls"]["C-DELTA-VERDICT"]["normalization"]["files"]
            k = sorted(files)[1]
            files[k]["declared"] = flip(files[k]["declared"])
        self.assertEqual(self.failing(off), {f"main {NORM_ROW}"})
        self.assertEqual(self.failing(four), {f"main {NORM_ROW}"})
        self.assertEqual(self.failing(declared), {f"repeat {NORM_ROW}"})

    def test_arrays_identity_off_or_absent_fails(self):
        def off(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["i_arrays_identity"]["remade"] = "5" * 64

        def absent(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["i_arrays_identity"] = {"pass": True}
        self.assertEqual(self.failing(off), {"main (i) arrays identity equal"})
        self.assertEqual(self.failing(absent), {"main (i) arrays identity equal"})

    def test_a_raw_identity_off_the_record_or_not_sha256_fails(self):
        def off(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["iii_raw_identity"]["remade"] = "f" * 64

        def nonhex(p):
            for pas in ("main", "repeat"):
                p[pas]["run"]["product_identity_sha256"] = "x"
                p[pas]["run"]["controls"]["C-DELTA-VERDICT"]["iii_raw_identity"]["remade"] = "x"
        self.assertIn("main (iii) raw identity is the record's and not RS4's", self.failing(off))
        self.assertIn("main (iii) raw identity is the record's and not RS4's", self.failing(nonhex))

    def test_a_product_off_the_fetch_time_manifest_fails(self):
        def e(p):
            p["repeat"]["manifest"]["product/data_b-_j-.npz"] = "9" * 64
        self.assertEqual(self.failing(e), {"repeat the products are the three npz, each the MANIFEST's and the job "
                                           "log's digest"})

    def test_a_product_off_the_job_log_fails(self):
        def e(p):
            p["main"]["joblog"]["product/ensemble-union/data_b-_j-.union.npz"] = "8" * 64
        self.assertEqual(self.failing(e), {"main the products are the three npz, each the MANIFEST's and the job "
                                           "log's digest"})

    def test_other_product_paths_fail(self):
        def e(p):
            for k in ("npz", "joblog", "manifest"):
                p["main"][k] = {"product/other.npz": p["main"][k]["product/data_b-_j-.npz"]}
        self.assertIn("main the products are the three npz, each the MANIFEST's and the job log's digest",
                      self.failing(e))

    def test_a_record_block_off_its_manifest_row_fails(self):
        def e(p):
            p["manifest_edit"]["repeat/data-central/run.json"] = ("7" * 64, 10)
        self.assertEqual(self.failing(e), {"repeat the record blocks are their MANIFEST rows and the job log's lines, and no other record is printed"})

    def test_done_and_sums_are_checked_separately(self):
        def done_run(p):
            p["main"]["done"] = {"products": {**p["main"]["npz"], "run.json": "6" * 64}}

        def sums_row(p):
            p["repeat"]["sums"] = {**p["repeat"]["npz"], "run.json": "6" * 64}
        name = "ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks"
        self.assertIn(f"main {name}", self.failing(done_run))
        self.assertEqual(self.failing(sums_row), {f"repeat {name}"})

    def test_a_missing_or_wrong_final_line_fails(self):
        def gone(p):
            p["repeat"]["tail"] = ["DELTA-PRODUCT PASS ..."]

        def wrong(p):
            p["main"]["tail"][1] = "DELTA-VERDICT FAIL record=FAIL rc=1 normalized=x raw=y"

        def twice(p):
            p["main"]["tail"].append(None)
        name = "the member printed one DELTA-VERDICT PASS for this record"
        self.assertEqual(self.failing(gone), {f"repeat {name}"})
        self.assertEqual(self.failing(wrong), {f"main {name}"})
        self.assertEqual(self.failing(twice), {f"main {name}"})

    def test_c_repeat_must_pass_on_both_jobs_and_nodes(self):
        name = "C-REPEAT pass, its data-central row on main's then repeat's job and node"
        for e in (lambda p: p["c-repeat"].update({"pass": False}),
                  lambda p: p["c-repeat"].update({"attempts": {}}),
                  lambda p: p["c-repeat"]["attempts"]["data-central"].update({"jobs": ["700", "702"]}),
                  lambda p: p["c-repeat"]["attempts"]["data-central"].update({"nodes": ["nid000", "nid000"]})):
            self.assertIn(name, self.failing(e))
        self.assertEqual(self.failing(lambda p: p["c-repeat"].update({"pass": False})), {name})

    def test_a_c_repeat_record_off_its_manifest_row_or_with_failed_steps_or_other_digests_fails(self):
        """read 3 finding 7: the repeat record must be the fetch-time file, its steps PASS, and its bitwise pairs the
        members' published column and union digests"""
        dc = lambda p: p["c-repeat"]["attempts"]["data-central"]
        w = "product/ensemble-columns/data_b-_j-.w.npz"
        for e in (lambda p: p["manifest_edit"].update({"repeat/c-repeat.json": ("0" * 64, 5)}),
                  lambda p: dc(p).update({"steps": [[0, "PASS"], [1, "FAIL"]]}),
                  lambda p: dc(p)["products"]["product/data_b-_j-.npz"].update({"members_equal": False}),
                  lambda p: dc(p)["bitwise"].update({w: ["9" * 64, "9" * 64]}),
                  lambda p: dc(p)["bitwise"].pop(w),
                  lambda p: p["c-repeat"].update({"schema": "x"})):
            self.assertEqual(self.failing(e), {C_REPEAT_ROW})

    def test_a_partial_submit_or_a_stop_record_fails(self):
        """read 3 finding 8"""
        self.assertEqual(self.failing(lambda p: p["top"].append("main job: none recorded (partial submit)")),
                         {FETCH_ROW})
        stop = f"{vd.PW}/main/data-central/STOP.json"
        names = self.failing(lambda p: p["extra_files"].append((stop, b'{"stage": "C-BIND"}\n')))
        self.assertEqual(names, {"main the data central's directory holds exactly the three records and the three npz "
                                 "(fetch MANIFEST)", f"main {RECS_ROW}"})

    def test_job_ids_must_be_numeric_and_agree(self):
        name = "one numeric job: the fetch's job line, the job log's name and the record's slurm_job"
        self.assertIn(f"main {name}", self.failing(lambda p: p["main"]["run"].update({"slurm_job": None})))
        self.assertIn(f"repeat {name}", self.failing(lambda p: p["repeat"]["run"].update({"slurm_job": "702"})))
        self.assertIn(f"main {name}", self.failing(lambda p: p["top"].append("main job 999")))
        self.assertIn("C-REPEAT pass, its data-central row on main's then repeat's job and node",
                      self.failing(lambda p: p["repeat"]["run"].update({"node": ""})))

    def test_contradictory_normalization_flags_or_digests_fail(self):
        """read 3 finding 9"""
        norm = lambda p: p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["normalization"]
        first = lambda p: norm(p)["files"][sorted(norm(p)["files"])[0]]
        for e in (lambda p: norm(p).update({"key_sets_equal": False}),
                  lambda p: norm(p).update({"reference_holds_old": False}),
                  lambda p: norm(p).pop("all_delta_keys"),
                  lambda p: first(p).update({"reference": flip(first(p)["reference"])}),
                  lambda p: first(p).update({"remade": flip(first(p)["remade"])})):
            self.assertEqual(self.failing(e), {f"main {NORM_ROW}"})

    def test_duplicate_sums_rows_and_an_extra_product_fail(self):
        """read 3 finding 11"""
        def dup(p):
            p["main"]["sums_prefix"] = f"{'0' * 64}  product/data_b-_j-.npz\n"
        extra = lambda p: p["manifest_edit"].update({"main/data-central/product/extra.npz": ("8" * 64, 9)})
        self.assertEqual(self.failing(dup), {"main ensemble_data.done verdict PASS, run.json and SHA256SUMS are the "
                                             "blocks"})
        self.assertEqual(self.failing(extra), {"main the data central's directory holds exactly the three records "
                                               "and the three npz (fetch MANIFEST)"})

    def test_a_failed_or_unfinished_slurm_job_fails(self):
        """read 4 finding 1: sacct's allocation row COMPLETED 0:0 and the job log's run_pilot_c rc=0"""
        name = "sacct: the job's allocation COMPLETED with exit 0:0, and its log printed run_pilot_c rc=0 once"
        for e, pas in ((lambda p: p.update(state_repeat="TIMEOUT|0:0"), "repeat"),
                       (lambda p: p.update(state_main="CANCELLED by 1|0:15"), "main"),
                       (lambda p: p.update(state_main="COMPLETED|1:0"), "main"),
                       (lambda p: p["repeat"].update(rc_line="run_pilot_c rc=3"), "repeat"),
                       (lambda p: p["main"].update(rc_line="run_pilot rc=0"), "main")):
            self.assertEqual(self.failing(e), {f"{pas} {name}"})

    def test_records_off_the_job_logs_hash_lines_fail(self):
        """read 4 findings 2 and 4: each record and c-repeat.json equal to the line the job printed"""
        base = f"{vd.PW}/main/data-central"
        for f in ("run.json", "ensemble_data.done", "SHA256SUMS"):
            self.assertEqual(self.failing(lambda p: p["main"]["log_records"].update({f"{base}/{f}": "0" * 64})),
                             {f"main {RECS_ROW}"})
        crep = f"{vd.PW}/repeat/c-repeat.json"
        self.assertEqual(self.failing(lambda p: p["repeat"]["log_records"].update({crep: "0" * 64})), {C_REPEAT_ROW})
        dc = lambda p: p["c-repeat"]["attempts"]["data-central"]
        self.assertEqual(self.failing(lambda p: dc(p)["products"]["product/data_b-_j-.npz"].update(
            {"meta_equal_minus_per_run": False})), {C_REPEAT_ROW})

    def test_a_framed_stop_record_fails_without_a_manifest_row(self):
        """read 4 finding 4: a member STOP.json printed by the fetch but absent from the manifest"""
        stop = f"{vd.PW}/main/data-central/STOP.json"
        raw = synth_out(lambda p: p["extra_files"].append((stop, b'{"stage": "C-BIND"}\n')))
        raw = b"".join(l for l in raw.splitlines(keepends=True) if not l.endswith(b"\tmain/data-central/STOP.json\n"))
        ok, rows = vd.check(raw, DELTA_RAW)
        self.assertEqual({n for n, g, _ in rows if not g}, {f"main {RECS_ROW}"})

    def test_a_contradictory_c_bind_record_fails(self):
        """read 4 finding 4"""
        name = "C-BIND passed with the capture equal to the remade product, on RS4's reference and roster"
        cb = lambda p: p["repeat"]["run"]["controls"]["C-BIND"]
        for e in (lambda p: cb(p).update({"pass": False}), lambda p: cb(p).update({"captured_equals_remade": False}),
                  lambda p: cb(p).pop("captured_shape_equals_remade"),
                  lambda p: cb(p).update({"meta_equal_minus_per_run": False}),
                  lambda p: p["repeat"]["run"].update({"reference_sha256": flip(DELTA["rs4"]["reference_sha256"])}),
                  lambda p: p["repeat"]["run"].update({"roster_sha256": "x"})):
            self.assertEqual(self.failing(e), {f"repeat {name}"})

    def test_an_empty_node_in_both_records_fails(self):
        """read 4 finding 7: the node blanked consistently in run.json and c-repeat.json"""
        def e(p):
            p["repeat"]["run"]["node"] = ""
            p["c-repeat"]["attempts"]["data-central"]["nodes"][1] = ""
        self.assertEqual(self.failing(e), {"C-REPEAT pass, its data-central row on main's then repeat's job and node"})

    def test_a_table_other_than_the_entrypoints_pin_is_refused(self):
        with self.assertRaisesRegex(vd.Refused, "pinned table"):
            vd.check(synth_out(), DELTA_RAW, expect_table_sha=flip(DELTA_SHA))
        self.assertEqual(vd.entry_table_sha(), DELTA_SHA)

    def test_main_and_repeat_raw_identities_differing_fails(self):
        def e(p):
            p["repeat"]["run"]["product_identity_sha256"] = "d" * 64
            p["repeat"]["run"]["controls"]["C-DELTA-VERDICT"]["iii_raw_identity"]["remade"] = "d" * 64
        self.assertEqual(self.failing(e), {"main and repeat identities equal (normalized, raw)"})

    def test_another_table_fails(self):
        def e(p):
            p["main"]["run"]["code_delta"]["table_sha256"] = flip(DELTA_SHA)
        self.assertEqual(self.failing(e), {"main code_delta is this package's table at M'"})

    def test_a_record_verdict_fail_fails(self):
        def e(p):
            p["repeat"]["run"]["verdict"] = "FAIL"
        self.assertEqual(self.failing(e), {"repeat run.json verdict PASS"})

    def test_a_fetch_error_or_nonzero_rc_fails(self):
        name = FETCH_ROW
        self.assertEqual(self.failing(lambda p: p.update(footer="end=2026-12-13T12:00:00Z rc=3")), {name})
        self.assertEqual(self.failing(lambda p: p["top"].append("FETCH-ERROR sacct rc 1")), {name})

    def test_a_truncated_or_ill_framed_out_is_refused(self):
        raw = synth_out()
        with self.assertRaisesRegex(vd.Refused, "footer"):
            vd.check(raw[:raw.index(b"== MANIFEST")], DELTA_RAW)
        with self.assertRaisesRegex(vd.Refused, "footer"):
            vd.check(raw[:raw.index(f"== TAIL repeat/".encode())], DELTA_RAW)
        with self.assertRaises(vd.Refused):
            vd.check(raw.replace(b'"verdict": "PASS"', b'"verdict": "PASs"', 1), DELTA_RAW)
        with self.assertRaisesRegex(vd.Refused, "after the footer"):
            vd.check(synth_out(lambda p: p.update(after_footer="more\n")), DELTA_RAW)
        with self.assertRaisesRegex(vd.Refused, "after the footer"):
            vd.check(synth_out(lambda p: p.update(after_footer=" \n")), DELTA_RAW)
        with self.assertRaisesRegex(vd.Refused, "no newline"):
            vd.check(raw[:-1], DELTA_RAW)
        with self.assertRaisesRegex(vd.Refused, "ill-formed header"):
            vd.check(raw.replace(b"== TAIL main/", b"== TAIL? main/", 1), DELTA_RAW)

    def test_a_tail_cannot_supply_the_manifest_and_footer(self):
        """read 3 finding 10: a member's stdout printing a manifest and a footer, the OUT cut right after them"""
        good = synth_out()
        rows = good[good.index(b"== MANIFEST"):].decode().splitlines()     # the real manifest: header, rows, footer
        fake = rows
        raw = synth_out(lambda p: p["repeat"]["tail"].extend(fake + ["a later stdout line"]))
        ok, rows = vd.check(raw, DELTA_RAW)
        self.assertTrue(ok, [r for r in rows if not r[1]])
        cut = raw[:raw.index(fake[1].encode() + b"\n") + len(fake[1]) + 1]
        with self.assertRaisesRegex(vd.Refused, "size"):
            vd.check(cut, DELTA_RAW)

    def test_the_generated_fetch_frames_a_tail_the_reader_reads_whole(self):
        """fetch_dc.sh's own tl(), run on a log whose lines look like framing (and one without a final newline)"""
        src = (HERE / "fetch_dc.sh").read_text()
        fns = src[src.index("fail() "):src.index("\n", src.index("fail() ")) + 1] + \
            src[src.index("one() "):src.index("\n", src.index("one() ")) + 1] + \
            src[src.index("tl() "):src.index("\n}\n", src.index("tl() ")) + 3]
        for text in ("a\n== MANIFEST (x)\nend=x rc=0\n\n\n", "== FILE /p sha256=" + "0" * 64 + " bytes=1\nno-eol"):
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "m.out"
                f.write_text(text)
                r = subprocess.run(["/bin/bash", "-c", fns + 'tl 20 "$1" "main/logs/m.out"', "t", str(f)],
                                   capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            raw = r.stdout + b"== MANIFEST (every file under PW except the deploy; a file with another name is " \
                b"listed, not hashed)\nend=x rc=0\n"
            got = vd.parse(raw)
            self.assertEqual(got["tails"], {"main/logs/m.out": text.splitlines()})
            self.assertEqual(got["files"], {})

    def test_a_file_name_with_a_space_is_framed(self):
        """read 3 finding 12"""
        body = b"STOP inside a diagnostic\n"
        raw = (f"== FILE /p/logs/diagnostic log.log sha256={sha(body)} bytes={len(body)}\n".encode() + body + b"\n"
               + b"== MANIFEST (every file under PW except the deploy; a file with another name is listed, not "
               b"hashed)\nend=x rc=0\n")
        got = vd.parse(raw)
        self.assertEqual(list(got["files"]), ["/p/logs/diagnostic log.log"])
        self.assertEqual(got["top"], [])

    def test_framing_inside_a_file_is_not_read_as_framing(self):
        """read 3 finding 14: LITERAL header-shaped lines inside a hashed job-log body"""
        lines = ("== FILE /x sha256=" + "0" * 64 + " bytes=3\nabc\n"
                 "== MANIFEST (every file under PW except the deploy; a file with another name is listed, not hashed)\n"
                 "end=x rc=0\n== TAIL main/logs/data-central.out bytes=1\n")

        def e(p):
            p["main"]["logextra"] = lines
        raw = synth_out(e)
        self.assertIn(b"\n" + lines.encode(), raw)
        ok, rows = vd.check(raw, DELTA_RAW)
        self.assertTrue(ok, [r for r in rows if not r[1]])

    def test_the_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "out.txt"
            for raw, want in ((synth_out(), 0), (synth_out(lambda p: p["c-repeat"].update({"pass": False})), 1),
                              (b"== FILE /x sha256=" + b"0" * 64 + b" bytes=3\nabc\n", 2)):
                f.write_bytes(raw)
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "verdict_dc.py"), str(f)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, want, r.stdout)

if __name__ == "__main__":
    unittest.main()
