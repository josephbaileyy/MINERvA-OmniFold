"""Tests of the combined re-pilot package (make_pilot_c.py, check_input_roots.py and the files they bind).

    python3 -B test_pilot_c.py
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
import check_input_roots as cir  # noqa: E402
import check_packing as cpk  # noqa: E402
import gpu_free  # noqa: E402
import make_pilot_c as mpc  # noqa: E402
import run_pilot_c as rpc  # noqa: E402
import wrapper_delta_check as wdc  # noqa: E402

ROOTS = cir.ROOTS
STAGE = cir.STAGE


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def sums_rows(script_text):
    block = re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", script_text, re.S)[1]
    return [line.split("  ", 1) for line in block.splitlines()]


class Generator(unittest.TestCase):
    def test_check_is_clean(self):
        self.assertEqual(mpc.main(["--check"]), 0)

    def test_tables_differ_from_the_pilot_only_by_the_roots(self):
        pilot = json.loads((PILOT / "tables/pilot-members.json").read_text())
        full = json.loads((HERE / "tables/pilot-members.json").read_text())
        pairs = [x for r in ROOTS for x in ("--input-root", r)]

        def strip(cmd):
            i = cmd.index("--input-root")
            self.assertEqual(cmd[i:i + 8], pairs)
            self.assertEqual(cmd[i + 8], "--producer-repo")
            return cmd[:i] + cmd[i + 8:]
        back = copy.deepcopy(full)
        del back["note"]
        back["table"]["cmd"] = strip(back["table"]["cmd"])
        for a in back["attempts"]:
            a["cmd"] = strip(a["cmd"])
        self.assertEqual(back, pilot)

    def test_smoke_is_the_table_step_and_m1_float32(self):
        full = json.loads((HERE / "tables/pilot-members.json").read_text())
        smoke = json.loads((HERE / "tables/smoke-members.json").read_text())
        self.assertEqual([a["attempt"] for a in smoke["attempts"]], ["m1-float32"])
        self.assertEqual(smoke["attempts"][0], full["attempts"][0])
        for k in ("table", "fence", "schema", "commit", "receipt", "staging_root", "flux_addendum"):
            self.assertEqual(smoke[k], full[k], k)
        lr = json.loads((PILOT / "tables/lr-members.json").read_text())
        kinds = {a["cmd"][0] for a in smoke["attempts"] + lr["attempts"]}
        self.assertEqual(kinds, {f"{{W}}/nd-unfolding/ensemble/{w}.py" for w in
                                 ("ensemble_data", "ens_s5p_nullexp", "ens_s5n_pseudo", "ens_pvl_unfold")})

    def test_the_lr_wrappers_install_no_read_guard(self):
        # m5-m7 carry no --input-root: only ensemble_data.main installs the ESS guard and the fence
        hits = []
        for p in sorted((REPO / "nd-unfolding/ensemble").glob("*.py")):
            if not p.name.startswith("test_"):
                for n, line in enumerate(p.read_text().splitlines(), 1):
                    if re.search(r"install_guard\(|install_fence\(|addaudithook\(", line):
                        hits.append((p.name, line.strip().split("(")[0]))
        self.assertEqual({h[0] for h in hits}, {"ensemble_data.py"}, hits)


class InputRoots(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-c-roots-"))
        self.doc = json.loads((HERE / "tables/pilot-members.json").read_text())

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_check(self, doc=None, *more):
        p = self.d / "t.json"
        p.write_text(json.dumps(self.doc if doc is None else doc))
        return cir.main([str(p), *more])

    def test_committed_tables_pass(self):
        self.assertEqual(cir.main([str(HERE / "tables/pilot-members.json"), str(PILOT / "tables/lr-members.json")]), 0)
        self.assertEqual(cir.main([str(HERE / "tables/smoke-members.json")]), 0)

    def test_the_pilots_committed_tables_are_refused(self):
        # REPORT-11: the tables of the failed pilot carry no --input-root; this check stops them at login
        self.assertEqual(cir.main([str(PILOT / "tables/pilot-members.json")]), 1)

    def edit_cmd(self, which, fn):
        doc = copy.deepcopy(self.doc)
        target = doc["table"] if which == "table" else next(a for a in doc["attempts"] if a["attempt"] == which)
        target["cmd"] = fn(target["cmd"])
        return doc

    def test_root_set_order_and_form(self):
        def drop(n):
            def f(cmd):
                i = cmd.index(ROOTS[n])
                return cmd[:i - 1] + cmd[i + 1:]
            return f
        for which in ("table", "m1-float32", "m4-float32"):
            self.assertEqual(self.run_check(self.edit_cmd(which, drop(3))), 1, which)
        self.assertEqual(self.run_check(self.edit_cmd("m2-float32", drop(0))), 1)
        swap = self.edit_cmd("m3-float32", lambda c: [ROOTS[1] if t == ROOTS[0] else ROOTS[0] if t == ROOTS[1] else t for t in c])
        self.assertEqual(self.run_check(swap), 1)
        extra = self.edit_cmd("m1-float64", lambda c: c[:1] + ["--input-root", STAGE] + c[1:])
        self.assertEqual(self.run_check(extra), 1)
        def join(cmd):
            i = cmd.index(ROOTS[2])
            return cmd[:i - 1] + [f"--input-root={ROOTS[2]}"] + cmd[i + 1:]
        self.assertEqual(self.run_check(self.edit_cmd("table", join)), 1)

    def test_paths_outside_the_roots(self):
        for field, value in (("producer_argv", ["--npz", f"{STAGE}/.tape/x.npz"]),
                             ("producer_argv", ["--npz", f"{STAGE}/other/x.npz"]),
                             ("producer_argv", [f"--bank={STAGE}/bank/../.tape"]),
                             ("relocation", {"bank": {"/old": f"{STAGE}/bankx"}}),
                             ("read_pins", {f"{STAGE}/inputs-flux/../.tape/f.root": "0" * 64})):
            doc = copy.deepcopy(self.doc)
            doc["attempts"][1][field] = value
            self.assertEqual(self.run_check(doc), 1, (field, value))

    def test_committed_argv_file_is_read(self):
        # the --argv-json file is checked, not only the inline copy: a cmd naming another committed file is refused
        doc = self.edit_cmd("m1-float32", lambda c: [t.replace("m1-float32/argv.json", "missing/argv.json") for t in c])
        self.assertEqual(self.run_check(doc), 1)

    def test_no_entry_and_a_root_on_another_wrapper(self):
        self.assertEqual(cir.main([str(PILOT / "tables/lr-members.json")]), 1)
        lr = json.loads((PILOT / "tables/lr-members.json").read_text())
        lr["attempts"][0]["cmd"] += ["--input-root", ROOTS[0]]
        p = self.d / "lr.json"
        p.write_text(json.dumps(lr))
        self.assertEqual(cir.main([str(HERE / "tables/smoke-members.json"), str(p)]), 1)
        self.assertEqual(cir.main([]), 1)


    def test_another_spelling_of_ensemble_data_is_refused(self):
        # read 1 B1: a non-canonical spelling of the entry escaped the check and still ran ensemble_data
        def respell(spelling):
            def f(cmd):
                i = cmd.index("--input-root")
                return [spelling] + cmd[1:i] + cmd[i + 8:]
            return f
        for spelling in ("{W}/nd-unfolding/ensemble/./ensemble_data.py", "{W}/nd-unfolding//ensemble/ensemble_data.py",
                         "{W}/nd-unfolding/ensemble/../ensemble/ensemble_data.py"):
            self.assertEqual(self.run_check(self.edit_cmd("m1-float32", respell(spelling))), 1, spelling)
        mod = self.edit_cmd("m2-float32", lambda c: ["-m", "ensemble_data"] + c[1:])
        self.assertEqual(self.run_check(mod), 1)

    def test_a_relative_file_option_is_refused(self):
        # read 1 B1: the node refuses a relative producer file operand; so does the login check
        for argv in (["--npz", "relative.npz"], ["--npz=relative.npz"], ["--bank"], ["--weights-dir", "bank_detector"]):
            doc = copy.deepcopy(self.doc)
            doc["attempts"][3]["producer_argv"] = argv
            self.assertEqual(self.run_check(doc), 1, argv)

    def test_file_options_are_ensemble_datas(self):
        src = (REPO / "nd-unfolding/ensemble/ensemble_data.py").read_text()
        self.assertEqual(cir.FILE_OPTIONS, eval(re.search(r"^FILE_OPTIONS = (\(.*?\))$", src, re.M)[1]))

    def test_the_committed_files_contents_are_checked(self):
        # the --argv-json, --relocation and --read-pins FILES are read and checked, not only their inline copies
        w = self.d / "w"
        for name in ("m2-float32/argv.json", "m2-float32/relocation.json", "m3-float32/read-pins.json",
                     "m1-float32/argv.json", "m1-float64/argv.json", "m3-float32/argv.json",
                     "m3-float32/relocation.json", "m4-float32/argv.json", "m4-float32/relocation.json"):
            src = PILOT / "tables/attempts" / name
            dst = w / src.relative_to(REPO)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        att = w / (PILOT / "tables/attempts").relative_to(REPO)
        with unittest.mock.patch.object(cir, "WRAPPER", w):
            self.assertEqual(self.run_check(), 0)
            for name, edit in (("m2-float32/argv.json", lambda d: d + ["--extra", f"{STAGE}/other/x"]),
                               ("m2-float32/relocation.json", lambda d: {**d, "bank": {"/old": f"{STAGE}/elsewhere"}}),
                               ("m3-float32/read-pins.json", lambda d: {f"{STAGE}/other.root": "0" * 64})):
                p = att / name
                keep = p.read_text()
                p.write_text(json.dumps(edit(json.loads(keep))))
                self.assertEqual(self.run_check(), 1, name)
                p.write_text(keep)


class Pins(unittest.TestCase):
    """REPORT-12: every inner pin of the login is the blob at the checked-out commit (M, once merged)."""

    def test_every_inner_pin_is_the_blob_at_head(self):
        rows = sums_rows((HERE / "login_c.sh").read_text())
        self.assertGreater(len(rows), 20)
        for want, rel in rows:
            blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"HEAD:{rel}"], capture_output=True)
            self.assertEqual(blob.returncode, 0, rel)
            self.assertEqual(sha(blob.stdout), want, f"{rel}: the login pins {want}, HEAD has {sha(blob.stdout)}")

    def test_the_bound_set(self):
        rel = {r for _, r in sums_rows((HERE / "login_c.sh").read_text())}
        want = set(mpc.pilot_fill.bound_files()) | {f"{REL}/tables/pilot-members.json", f"{REL}/tables/smoke-members.json",
                                                    f"{REL}/tables/smoke-lr-members.json", f"{REL}/run_pilot_c.py",
                                                    f"{REL}/sbatch_c.sh", f"{REL}/check_input_roots.py"}
        self.assertEqual(rel, want)
        for f in ("nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ens_capture.py",
                  "nd-unfolding/ess_e/ess_capture.py", f"{REL}/sbatch_c.sh", f"{REL}/run_pilot_c.py",
                  f"{mpc.PREL}/tables/lr-members.json", f"{REL}/tables/smoke-lr-members.json"):
            self.assertIn(f, rel)


class Login(unittest.TestCase):
    M = "c" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-c-login-"))
        src = (HERE / "login_c.sh").read_text()
        src = src.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n", 1)
        src = src.replace("FLUX=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/", f"FLUX={self.d}/", 1)
        (self.d / "flux_integral_universes_MEFHC.root").write_bytes(b"stand-in flux")
        flux_sha = re.search(r"\nFLUX_SHA=([0-9a-f]{64})\n", src)[1]
        src = src.replace(f"FLUX_SHA={flux_sha}\n", f"FLUX_SHA={sha(b'stand-in flux')}\n", 1)
        src = src.replace("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy", 1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        self.log = self.d / "calls.log"
        self.clone_src = self.d / "src"
        files = [r for _, r in sums_rows(src)]
        self.clone_src.mkdir()
        for r in files:
            (self.clone_src / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.clone_src / r)
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$4"; (cd {self.clone_src} && tar cf - .) | (cd "$4" && tar xf -); exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) ;;
  worktree) mkdir -p "$5" ;;
esac''')
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {log}; [ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit 0')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; exit 0')
        fake_bin(self.d, "iris", 'echo "m3246_g x y 100 1000"')
        fake_bin(self.d, "lfs", 'echo "/pscratch 1000 21474836480 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
case "$*" in *_main*) echo 101;; *) echo 102;; esac''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = show ] && echo "JobId=$3 TimeLimit=${{T_TL}} JobState=PENDING"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *check_input_roots.py*) echo "inputroots $*" >> {log} ;;
  *run_pilot_c.py*) echo "preflight $*" >> {log}; exit 0 ;;
  *run_pilot.py*) echo "WRONG-DRIVER $*" >> {log}; exit 9 ;;
  *pilot_refs.py*) echo "refs $*" >> {log}; exit 0 ;;
esac
exec {sys.executable} "$@"''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, mode, **env):
        tl = {"submit": "01:30:00", "smoke": "00:30:00"}.get(mode, "x")
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_TL=tl, **env)
        return subprocess.run(["bash", str(self.script), self.M, mode], capture_output=True, text=True, env=e,
                              timeout=180)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def test_submit(self):
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit main=101 repeat=102", r.stdout)
        self.assertIn("input roots: 6 ensemble_data entries", r.stdout)
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 2)
        self.assertIn("-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t 01:30:00", sb[0])
        self.assertIn("--hold", sb[0])
        self.assertIn("-J enspilotc_main", sb[0])
        self.assertIn("--dependency=afterany:101", sb[1])
        self.assertIn(f"{self.d}/ps/ensemble-pilot-c-20261209/job/sbatch_c.sh", sb[0])
        self.assertIn("m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7", sb[0])
        self.assertIn(f"{REL}/tables/pilot-members.json:", sb[0])
        self.assertIn(f"{mpc.PREL}/tables/lr-members.json:", sb[0])          # the submit keeps the pilot's waves
        self.assertNotIn("smoke-lr-members.json", sb[0])
        self.assertIn(f"preflight -I -B {self.d}/ps/ensemble-pilot-c-20261209/deploy/wrapper/{REL}/run_pilot_c.py",
                      self.calls())
        calls = self.calls()
        self.assertLess(calls.index("inputroots"), calls.index("preflight"))
        self.assertLess(calls.index("preflight"), calls.index("sbatch"))
        self.assertRegex(r.stdout, r"(?m)^flux [0-9a-f]{64}$")         # member 3 is scheduled
        self.assertIn("squeue-start rc=0", r.stdout)

    def test_smoke(self):
        r = self.go("smoke")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=smoke main=101 repeat=102", r.stdout)
        self.assertIn("input roots: 2 ensemble_data entries", r.stdout)   # the table step and m1-float32
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 2)
        self.assertIn("-A m3246_g -q debug -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t 00:30:00", sb[0])
        self.assertIn("-J enspilotcs_main", sb[0])
        self.assertIn(f"{self.d}/ps/{mpc.PW_SMOKE}/job/sbatch_c.sh", sb[0])
        self.assertIn(" main m1-float32,m5,m6,m7 ", sb[0])
        self.assertIn(f"{REL}/tables/smoke-members.json:", sb[0])
        self.assertIn(f"{REL}/tables/smoke-lr-members.json:", sb[0])         # m7 in wave 1
        self.assertNotIn(f"{mpc.PREL}/tables/lr-members.json", sb[0])
        job = (self.d / "ps" / mpc.PW_SMOKE / "job/sbatch_c.sh").read_text()
        self.assertEqual(job, (HERE / "sbatch_c.sh").read_text())
        self.assertNotRegex(r.stdout, r"(?m)^flux [0-9a-f]{64}$")      # member 3 is not in the smoke
        self.assertFalse((self.d / "ps/ensemble-pilot-c-20261209").exists())

    def test_other_mode_and_queued_jobs(self):
        r = self.go("regular")
        self.assertEqual(r.returncode, 2)
        self.assertIn("mode must be submit or smoke", r.stdout)
        for queued in ("enspilot_main", "enspilotcs_repeat", "enspilotc_main"):
            r = self.go("submit", T_QUEUED=queued)
            self.assertEqual(r.returncode, 2, queued)
            self.assertIn("an enspilot* job is queued", r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_a_bound_table_without_input_roots_stops_at_login(self):
        # a committed table that matches its pins but lacks the roots: the login-time check stops before the preflight
        rel = f"{REL}/tables/pilot-members.json"
        doc = json.loads((self.clone_src / rel).read_text())
        cmd = doc["attempts"][2]["cmd"]
        i = cmd.index("--input-root")
        doc["attempts"][2]["cmd"] = cmd[:i] + cmd[i + 8:]
        raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
        old = sha((self.clone_src / rel).read_bytes())
        (self.clone_src / rel).write_bytes(raw)
        self.script.write_text(self.script.read_text().replace(old, sha(raw)))
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("REFUSED: input roots: pilot-members.json: m2-float32", r.stdout)
        self.assertIn("STOP the committed tables' --input-root pairs", r.stdout)
        self.assertNotIn("preflight", self.calls())
        self.assertNotIn("sbatch", self.calls())

    def test_a_stale_inner_pin_stops_before_sbatch(self):
        (self.clone_src / "nd-unfolding/ensemble/ensemble_data.py").write_bytes(b"# another revision\n")
        r = self.go("smoke")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP bound blobs differ", r.stdout)
        self.assertNotIn("sbatch", self.calls())


class Launcher(unittest.TestCase):
    M = "d" * 40
    TAG = "a" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-c-conn-")).resolve()
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_c.sh", "fetch_c.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_c.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""', GIT=f"{self.d}/bin/git",
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.src = src[:b0] + blk + src[b1:]
        self.write_launcher(self.src)
        (self.d / "priv").mkdir(mode=0o700)
        for sub_ in ("pilot-20261208/tables", "pilot-20261208/lr", "pilot-c-20261209/tables"):
            shutil.copytree(HERE.parent / sub_, self.d / "repo" / HERE.parent.relative_to(REPO) / sub_)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit 0')
        # git: M is the only commit; a blob at M is the file in this checkout, except T_CHANGED's
        fake_bin(self.d, "git", f'''[ "$1" = -C ] && shift 2
case "$1 $2" in
  "cat-file -t") case "$3" in {self.M}) echo commit ;; {self.TAG}) echo tag ;; *) exit 128 ;; esac ;;
  "ls-files --error-unmatch") [ -f "{self.pkg}/$3" ] && [ -z "${{T_UNTRACKED:-}}" ] ;;
  "status --porcelain") [ -n "${{T_DIRTY:-}}" ] && echo " M smoke-pass.txt"; exit 0 ;;
  "cat-file blob") [ "${{3%%:*}}" = "{self.M}" ] || [ "${{3%%:*}}" = "{self.TAG}" ] || exit 128; f={REPO}/${{3#*:}}; [ -f "$f" ] || exit 128
                   if [ "${{3#*:}}" = "${{T_CHANGED:-}}" ]; then echo changed; else cat "$f"; fi ;;
  *) exit 2 ;;
esac''')

    def write_launcher(self, src):
        (self.pkg / "connect_c.sh").write_text(src)
        self.sha = sha(src.encode())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_c.sh"), self.sha, "ACK-COV2D-T1", *args],
                              capture_output=True, text=True, env=e, timeout=120)

    def test_modes(self):
        (self.pkg / "smoke-pass.txt").write_text(f"smoke PASS M={self.M}\nfetch OUT ...\n")
        for mode in ("submit", "smoke"):
            r = self.go(mode, self.M, "--check-only")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r"pins: the \d+ bound files are their blobs at M")
            self.assertIn("blinding: ", r.stdout)
        self.assertEqual(self.go("fetch", "smoke", "--check-only").returncode, 0)
        self.assertEqual(self.go("fetch", "--check-only").returncode, 2)
        self.assertEqual(self.go("fetch", "main", "--check-only").returncode, 2)
        self.assertEqual(self.go("other", self.M).returncode, 2)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_mode(self):
        r = self.go("smoke", self.M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} smoke", (self.d / "ssh.log").read_text())
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_c.sh").read_bytes())
        r = self.go("fetch", "submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("bash -s fetch submit", (self.d / "ssh.log").read_text())

    def test_inner_pins_against_m(self):
        r = self.go("submit", "e" * 40, "--check-only")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertIn("is not an object", r.stdout)
        for changed in ("nd-unfolding/ensemble/ens_capture.py", f"{REL}/check_input_roots.py",
                        f"{mpc.PREL}/sbatch_pilot.sh"):
            r = self.go("smoke", self.M, T_CHANGED=changed)
            self.assertEqual(r.returncode, 7, (changed, r.stdout))
            self.assertIn(f"REFUSED: pins: {changed} at M is", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        self.assertFalse((self.d / "out").exists())

    def test_submit_needs_a_committed_passing_smoke_at_the_same_m(self):
        # read 1 B2: no submit before a passing smoke, nor at another M
        r = self.go("submit", self.M, "--check-only")
        self.assertEqual(r.returncode, 8, r.stdout)
        self.assertIn("no committed smoke-pass.txt", r.stdout)
        sp = self.pkg / "smoke-pass.txt"
        for text, env in ((f"smoke PASS M={'e' * 40}\n", {}), (f"smoke FAIL M={self.M}\n", {}),
                          (f"smoke PASS M={self.M}\n", {"T_UNTRACKED": "1"}), (f"smoke PASS M={self.M}\n", {"T_DIRTY": "1"}),
                          (f"x\nsmoke PASS M={self.M}\n", {})):
            sp.write_text(text)
            r = self.go("submit", self.M, **env)
            self.assertEqual(r.returncode, 8, (text, env, r.stdout))
        sp.write_text(f"smoke PASS M={self.M}\n")
        self.assertFalse((self.d / "ssh.log").exists())
        r = self.go("submit", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("smoke: passed at this M", r.stdout)
        self.assertEqual(self.go("smoke", self.M, "--check-only").returncode, 0)   # the smoke needs no record

    def test_pin_check_takes_no_tag_and_checks_the_hasher(self):
        # read 1 B4: an annotated tag is refused; a hasher that fails is refused even if it prints the right digest
        r = self.go("smoke", self.TAG, "--check-only")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertIn("is a tag, not a commit", r.stdout)
        real = shutil.which("shasum")
        fake_bin(self.d, "shasum", f'''out=$({real} "$@"); rc=$?; echo "$out"
case "${{@: -1}}" in */blob) exit 1 ;; esac; exit $rc''')
        r = self.go("smoke", self.M, "--check-only")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertIn("REFUSED: pins: cannot hash", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_power_ac_or_battery_at_25_percent(self):
        # the director (2026-12-09): AC, or battery >= 25%; an unreadable source or percentage refuses
        def pmset(text):
            fake_bin(self.d, "pmset", "cat <<'BATT'\n" + text + "\nBATT")
        batt = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=8781923)\t{}; discharging; 3:10 remaining present: true"
        for text, rc, said in ((batt.format("87%"), 0, "battery 87%"), (batt.format("25%"), 0, "battery 25%"),
                               ("Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true", 0, ", AC,"),
                               (batt.format("24%"), 3, "REFUSED: on battery at [24]%"),
                               (batt.format("5%"), 3, "REFUSED: on battery"),
                               (batt.format("x%"), 3, "REFUSED: on battery at []%"),
                               ("Now drawing from 'Battery Power'", 3, "REFUSED: on battery"),
                               ("Now drawing from 'UPS Power'", 3, "power source is unreadable"),
                               ("", 3, "power source is unreadable")):
            pmset(text)
            r = self.go("smoke", self.M, "--check-only")
            self.assertEqual(r.returncode, rc, (text, r.stdout))
            self.assertIn(said, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def certleft_stub(self, values):
        # certleft prints the values in turn, one per call: the gate's call, then step()'s
        src = re.sub(r"certleft\(\) \{\n.*?\n\}\n", lambda m: (
            "certleft() {\n  local n; n=$(cat \"$CNT\"); echo $((n + 1)) >| \"$CNT\"\n"
            "  case $n in " + " ".join(f"{i}) echo '{v}' ;;" for i, v in enumerate(values)) + " esac\n}\n"), self.src,
            count=1, flags=re.S)
        self.assertNotEqual(src, self.src)
        self.write_launcher(src)
        (self.d / "cnt").write_text("0")
        return dict(CNT=str(self.d / "cnt"))

    def test_cert_gate_fails_closed(self):
        for bad in ("", "abc", "-1", "1000", "9223372036854775808", "1234567890"):
            env = self.certleft_stub([bad])
            r = self.go("submit", self.M, **env)
            self.assertEqual(r.returncode, 4, (bad, r.stdout))
            self.assertIn("REFUSED: the NERSC cert", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_step_cert_gate_fails_closed(self):
        for bad in ("", "abc", "12x", "100", "9223372036854775808", "1234567890"):
            shutil.rmtree(self.d / "out", ignore_errors=True)    # the OUT is named by the second
            env = self.certleft_stub(["99999", bad])
            r = self.go("smoke", self.M, **env)
            self.assertEqual(r.returncode, 4, (bad, r.stdout))
            self.assertIn("STOP before step s", r.stdout)
            self.assertFalse((self.d / "ssh.log").exists(), bad)
        shutil.rmtree(self.d / "out", ignore_errors=True)
        env = self.certleft_stub(["99999", "99999"])
        self.assertEqual(self.go("smoke", self.M, **env).returncode, 0)
        self.assertTrue((self.d / "ssh.log").exists())


def pilot_srun():
    return json.loads(re.search(r"\nSRUN = (\[.*?\])\n", (PILOT / "run_pilot.py").read_text())[1])


class Packing(unittest.TestCase):
    """The smoke of 2026-12-09: a step with no GRES option took the job's four GPUs, so each wave ran one step at a
    time. run_pilot_c.py's steps carry --gres=none and launch() STOPs a launcher without it (the director's ruling)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-c-pack-"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_srun_is_the_pilots_plus_gres_none(self):
        self.assertEqual(rpc.SRUN, pilot_srun() + ["--gres=none"])
        self.assertNotIn("--gres=none", pilot_srun())

    def test_run_pilot_c_is_the_pilots_but_for_the_flag_and_the_guard(self):
        src = (HERE / "run_pilot_c.py").read_text()
        head, sep, rest = src.partition("\n\nThe ENSEMBLE pilot's job driver")
        self.assertTrue(sep and head.startswith('"""GENERATED by pilot-c-20261209/make_pilot_c.py'))
        back = '"""The ENSEMBLE pilot\'s job driver' + rest
        self.assertEqual(back.count(', "--gres=none"]\n'), 1)
        back = back.replace(', "--gres=none"]\n', ']\n', 1)
        guard = re.search(r'\n    if "--gres=none" not in srun:\n.*?\n        raise Refused\([^\n]*\n', back, re.S)
        self.assertIsNotNone(guard)
        back = back[:guard.start()] + "\n" + back[guard.end():]
        self.assertEqual(back, (PILOT / "run_pilot.py").read_text())

    def stub_srun(self):
        rec = self.d / "srun-argv.txt"
        fake_bin(self.d, "srun", "printf '%s\\n' \"$*\" >> " + str(rec) + "\n"
                 "while [ \"$#\" -gt 0 ] && [ \"$1\" != \"$T_PY\" ]; do shift; done\n"
                 "exec \"$@\"")
        return rec

    def test_every_step_argv_carries_it(self):
        rec = self.stub_srun()
        env = dict(os.environ, PATH=f"{self.d}/bin:{os.environ['PATH']}", T_PY=sys.executable)
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            for name in ("make-table", "m1-float32", "m7"):
                proc, argv, files = rpc.launch(["-c", "print('ran')"], self.d / name, rpc.SRUN, sys.executable, name)
                self.assertEqual(proc.wait(), 0)
                for fh in files:
                    fh.close()
                self.assertEqual(argv[:len(rpc.SRUN)], rpc.SRUN)
                self.assertEqual((self.d / f"{name}.out").read_text(), "ran\n")
        lines = rec.read_text().splitlines()
        self.assertEqual(len(lines), 3)
        for line in lines:
            self.assertIn(" --gres=none ", f" {line} ")

    def test_a_launcher_without_it_stops_before_any_step(self):
        for srun in (pilot_srun(), [], ["srun", "--gres=gpu:1"]):
            with self.assertRaisesRegex(rpc.Refused, "lacks --gres=none"):
                rpc.launch(["-c", "print(1)"], self.d / "x", srun, sys.executable, "m5")
            self.assertFalse((self.d / "x.out").exists())
        # main() turns a Refused into STOP, rc 2; the main pass's first launch is the table step
        self.assertIn('    except (Refused, OSError, ValueError, KeyError) as exc:\n        print(f"STOP: {exc}"',
                      (HERE / "run_pilot_c.py").read_text())

    def test_every_step_goes_through_launch(self):
        src = (HERE / "run_pilot_c.py").read_text()
        self.assertEqual(src.count("subprocess.Popen("), 1)
        self.assertLess(src.index("def launch("), src.index("subprocess.Popen("))
        self.assertEqual(len(re.findall(r"= launch\(cmd, ", src)), 2)       # the members' steps and the table step
        self.assertEqual(src.count("a.srun, a.python"), 2)

    def test_sbatch_c_runs_run_pilot_c(self):
        ours = [l for l in (HERE / "sbatch_c.sh").read_text().splitlines() if not l.startswith("#")]
        theirs = [l for l in (PILOT / "sbatch_pilot.sh").read_text().splitlines() if not l.startswith("#")]
        self.assertEqual(len(ours), len(theirs))
        diff = [(a, b) for a, b in zip(ours, theirs) if a != b]
        self.assertEqual(diff, [(f"RUN={REL}/run_pilot_c.py", f"RUN={mpc.PREL}/run_pilot.py")])

    def test_smoke_waves(self):
        lr = json.loads((PILOT / "tables/lr-members.json").read_text())
        slr = json.loads((HERE / "tables/smoke-lr-members.json").read_text())
        back = copy.deepcopy(slr)
        del back["note"]
        for a in back["attempts"]:
            if a["attempt"] == "m7":
                self.assertEqual(a["wave"], 1)
                a["wave"] = 2
        self.assertEqual(back, lr)
        smoke = json.loads((HERE / "tables/smoke-members.json").read_text())
        waves = {a["attempt"]: a["wave"] for a in smoke["attempts"] + slr["attempts"]}
        self.assertEqual(waves, {"m1-float32": 1, "m7": 1, "m5": 2, "m6": 2})
        self.assertEqual(cpk.waves([HERE / "tables/smoke-members.json", HERE / "tables/smoke-lr-members.json"]), waves)


def sacct(*rows):
    head = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"
    return "== sacct 1,2\n" + head + "\n" + "\n".join(rows) + "\n== FILE x\nmore\n"


def step(job, i, name, start, tres="cpu=32,mem=56G,node=1"):
    return f"{job}.{i}|{name}|COMPLETED|0:0|{start}|2026-12-09T13:00:00|1|nid1||{tres}"


GPU4 = "billing=128,cpu=128,gres/gpu:a100=4,gres/gpu=4,mem=229802M,node=1"


class PackingCheck(unittest.TestCase):
    """check_packing.py: the steps of one wave start within TOL_S seconds; no numbered step holds a GPU."""

    T = [str(HERE / "tables/smoke-members.json"), str(HERE / "tables/smoke-lr-members.json")]

    def packed(self, job="7", name="enspilotcs_main", m7="2026-12-09T12:00:02", m6="2026-12-09T12:15:03", tres=None):
        rows = [f"{job}|{name}|COMPLETED|0:0|2026-12-09T11:59:00|2026-12-09T12:30:00|1|nid1||{GPU4}",
                f"{job}.batch|batch|COMPLETED|0:0|2026-12-09T11:59:00|2026-12-09T12:30:00|1|nid1||{GPU4}",
                f"{job}.extern|extern|COMPLETED|0:0|2026-12-09T11:59:00|2026-12-09T12:30:00|1|nid1||{GPU4}"]
        rows += [step(job, 0, "make-table", "2026-12-09T11:59:40"),
                 step(job, 1, "m1-float32", "2026-12-09T12:00:00"), step(job, 2, "m7", m7),
                 step(job, 3, "m5", "2026-12-09T12:15:00"), step(job, 4, "m6", m6, tres or "cpu=32,mem=56G,node=1")]
        return rows

    def test_packed_main_and_repeat_pass(self):
        ok, lines = cpk.check(sacct(*self.packed(), *self.packed("8", "enspilotcs_repeat")), self.T)
        self.assertTrue(ok, lines)
        self.assertEqual(lines[-1], "PACKING PASS")
        self.assertEqual(sum(1 for l in lines if l.startswith("ok")), 4)

    def test_a_serialized_wave_fails(self):
        ok, lines = cpk.check(sacct(*self.packed(m6="2026-12-09T12:23:00")), self.T)
        self.assertFalse(ok)
        self.assertIn("FAIL enspilotcs_main wave 2: starts spread 480 s", "\n".join(lines))
        ok, _ = cpk.check(sacct(*self.packed(m7="2026-12-09T12:00:06")), self.T)      # 6 s > TOL_S
        self.assertFalse(ok)
        ok, _ = cpk.check(sacct(*self.packed(m7="2026-12-09T12:00:05")), self.T)      # 5 s = TOL_S
        self.assertTrue(ok)

    def test_a_step_holding_gpus_fails(self):
        ok, lines = cpk.check(sacct(*self.packed(tres="cpu=32,gres/gpu:a100=4,gres/gpu=4,mem=56G,node=1")), self.T)
        self.assertFalse(ok)
        self.assertIn("step 7.4 (m6) holds GPUs", "\n".join(lines))

    def test_a_missing_or_unstarted_step_fails(self):
        rows = [r for r in self.packed() if "|m5|" not in r]
        ok, lines = cpk.check(sacct(*rows), self.T)
        self.assertFalse(ok)
        self.assertIn("wave 2: no step for m5", "\n".join(lines))
        rows = [r.replace("2026-12-09T12:15:00|", "Unknown|") for r in self.packed()]
        ok, lines = cpk.check(sacct(*rows), self.T)
        self.assertFalse(ok)
        self.assertIn("a step never started", "\n".join(lines))

    def test_no_pass_job_and_unreadable_input(self):
        ok, lines = cpk.check(sacct(*[r.replace("enspilotcs_main", "other") for r in self.packed()]), self.T)
        self.assertFalse(ok)
        self.assertIn("no pass job", lines[0])
        d = Path(tempfile.mkdtemp(prefix="pilot-c-pk-"))
        try:
            (d / "s.out").write_text("no sacct here\n")
            self.assertEqual(cpk.main([str(d / "s.out"), *self.T]), 2)
            (d / "s.out").write_text(sacct(*self.packed()))
            self.assertEqual(cpk.main([str(d / "s.out"), *self.T]), 0)
            self.assertEqual(cpk.main([str(d / "s.out")]), 2)
        finally:
            shutil.rmtree(d)

    def test_the_red_receipt_is_the_failed_smoke(self):
        red = (HERE / "packing-red-62927881.txt").read_text()
        self.assertIn("FAIL enspilotcs_main wave 2: starts spread 845 s", red)
        self.assertIn("PACKING FAIL\nrc=1\n", red)


class GpuFree(unittest.TestCase):
    """gpu_free.py: no member's code uses a GPU (the director's requirement 2 for --gres=none)."""

    def found(self, src):
        f = gpu_free.Finder()
        f.visit(gpu_free.ast.parse(src))
        return [(scope, what, fatal) for _, scope, what, fatal in f.found]

    def test_the_finder(self):
        self.assertEqual(self.found("import torch\n"), [("<module>", "import torch", True)])
        self.assertEqual(self.found("from tensorflow import keras\n"), [("<module>", "import tensorflow", True)])
        self.assertEqual(self.found("def f():\n    import cupy\n"), [("f", "import cupy", False)])
        self.assertEqual(self.found("class K:\n    def g(self):\n        x.cuda()\n"), [("K.g", ".cuda", False)])
        self.assertEqual(self.found("f(device='cuda')\n"), [("<module>", "device='cuda'", False)])
        self.assertEqual(self.found("f(device='cpu', kind='lgbm', estimator='lgbm')\nimport numpy\n"), [])
        self.assertEqual(self.found("f(kind='nn')\n"), [("<module>", "kind='nn'", False)])
        self.assertEqual(self.found("f(tree_method=m)\n"), [("<module>", "tree_method=<non-constant>", False)])

    def test_passes_at_head_and_fails_without_its_reasons(self):
        out = subprocess.run([sys.executable, "-I", "-B", str(HERE / "gpu_free.py")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout[-2000:] + out.stderr)
        self.assertIn("GPU-FREE PASS (0 unallowed findings)", out.stdout)
        self.assertIn("finding nd-unfolding/omnifold_nn_core.py:41 in _build_mlp: import tensorflow  => ALLOWED", out.stdout)
        buf = io.StringIO()
        with unittest.mock.patch.dict(gpu_free.ALLOW, clear=True), contextlib.redirect_stdout(buf):
            self.assertEqual(gpu_free.main([]), 1)
        self.assertIn("NOT ALLOWED", buf.getvalue())

    def test_the_committed_record_passes(self):
        rec = (HERE / "gpu-free.txt").read_text()
        self.assertTrue(rec.rstrip().endswith("GPU-FREE PASS (0 unallowed findings)"))
        self.assertNotIn("NOT ALLOWED", rec)
        self.assertNotIn("FATAL", rec)


class WrapperDelta(unittest.TestCase):
    """The director, 2026-12-09: the wrappers bound at the next M must not change any member's numeric output."""

    @staticmethod
    def world():
        """A product p.npz and its union side file, as wrapper_delta_check's driver reports them."""
        num = {"dtype": "float64", "shape": [3], "sha256": "a" * 64}
        product = {"xsec_flat": dict(num), "meta": {"meta": {"schema": "s", "seed": 1}}}
        side = {"h": dict(num, sha256="b" * 64),
                "meta": {"meta": {"product_identity_sha256": "1" * 64, "code_sha256": {"x": "c"}, "writer": "w"}}}
        return {"rcs": {"m5": 0}, "files": {"p.npz": product, "u/p.union.npz": side},
                "records": {"run.json": ["a", "b"]}, "links": {"u/p.union.npz": {"product": "p.npz", "ok": True}}}

    def verdict(self, new, old=None):
        bad, lines = wdc.compare(old or self.world(), new)
        return bad, "\n".join(lines)

    def test_identical_passes(self):
        bad, text = self.verdict(self.world())
        self.assertEqual(bad, 0, text)
        self.assertIn("WRAPPER-DELTA PASS", text)

    def test_a_numeric_array_change_fails(self):
        new = self.world()
        new["files"]["u/p.union.npz"]["h"]["sha256"] = "d" * 64
        self.assertGreater(self.verdict(new)[0], 0)
        new = self.world()
        new["files"]["p.npz"]["xsec_flat"]["dtype"] = "float32"
        self.assertGreater(self.verdict(new)[0], 0)

    def test_meta_may_only_gain_keys(self):
        new = self.world()
        new["files"]["p.npz"]["meta"]["meta"]["added"] = 2
        self.assertEqual(self.verdict(new)[0], 0)
        new = self.world()
        del new["files"]["p.npz"]["meta"]["meta"]["seed"]
        self.assertGreater(self.verdict(new)[0], 0)
        new = self.world()
        new["files"]["p.npz"]["meta"]["meta"]["seed"] = 2
        self.assertGreater(self.verdict(new)[0], 0)
        new = self.world()
        new["files"]["u/p.union.npz"]["meta"]["meta"]["code_sha256"] = {"x": "changed"}
        self.assertEqual(self.verdict(new)[0], 0)

    def test_a_changed_link_needs_its_product_rederived_and_passing(self):
        def moved(link_ok=True, product_meta_change=False, product=None, old_product=None):
            new, old = self.world(), self.world()
            new["files"]["p.npz"]["meta"]["meta"]["input_npz_sha256"] = "e" * 64
            if product_meta_change:
                new["files"]["p.npz"]["meta"]["meta"]["seed"] = 9
            new["files"]["u/p.union.npz"]["meta"]["meta"]["product_identity_sha256"] = "2" * 64
            new["links"]["u/p.union.npz"] = {"product": product or "p.npz", "ok": link_ok}
            if old_product:                       # a second product, passing in both trees
                for w in (new, old):
                    w["files"][old_product] = copy.deepcopy(w["files"]["p.npz"])
                old["links"]["u/p.union.npz"] = {"product": old_product, "ok": True}
            return self.verdict(new, old)
        unexplained = "FAIL u/p.union.npz:product_identity_sha256 changed and is not explained"
        bad, text = moved()
        self.assertEqual(bad, 0, text)
        self.assertIn("re-derived from p.npz", text)
        for case in ({"link_ok": False}, {"product_meta_change": True}, {"product": "other.npz"},
                     {"old_product": "q.npz"}):
            bad, text = moved(**case)
            self.assertGreater(bad, 0, case)
            self.assertIn(unexplained, text, case)

    def test_files_records_and_exit_codes(self):
        new = self.world()
        new["rcs"]["m5"] = 3
        self.assertGreater(self.verdict(new)[0], 0)
        old = self.world()
        old["rcs"]["m5"] = 3                          # the same nonzero code in both trees still fails
        self.assertGreater(self.verdict(copy.deepcopy(old), old)[0], 0)
        new = self.world()
        del new["files"]["p.npz"]
        self.assertGreater(self.verdict(new)[0], 0)
        new = self.world()
        new["records"]["run.json"] = ["a"]
        self.assertGreater(self.verdict(new)[0], 0)
        new = self.world()
        new["records"]["run.json"] = ["a", "b", "normalization"]
        self.assertEqual(self.verdict(new)[0], 0)

    def test_the_committed_record(self):
        text = (HERE / "wrapper-delta.txt").read_text()
        first, last = text.splitlines()[0], text.strip().splitlines()[-1]
        # the last wrapper code that ran on NERSC (re-smoke 62939309) against this package's merge of #1952's fix
        self.assertTrue(first.startswith("wrapper_delta_check: old 5b3316d546bdb71bc08b827c3324cf249e11523a new "),
                        first)
        self.assertEqual(last, "WRAPPER-CHECK PASS")
        self.assertIn("\nWRAPPER-DELTA PASS: numeric outputs unchanged, meta only added (0 failures)\n", text)
        self.assertIn("\nORIGINS PASS (0 failures)\n", text)
        self.assertIn("ok   ORIGINS ens_pvl_unfold: dirs ['nd-unfolding/pv-ladder', 'nd-unfolding', '2d-unfolding']; "
                      "after {'pass': True, ", text)
        for member in ("'m1-float32': 0", "'m5': 0", "'m6': 0", "'m7-closure': 0", "'m7-data': 0"):
            self.assertIn(member, text)
        self.assertIn("numeric arrays: all bit-identical", text)


class WorkDirs(unittest.TestCase):
    """The login STOPs on an existing PW, and smoke 62927881 created ensemble-pilot-c-smoke-20261209: no mode may name a
    used work dir again (the director, 2026-12-10)."""

    def test_no_mode_names_a_used_work_dir(self):
        self.assertIn("ensemble-pilot-c-smoke-20261209", mpc.USED_PW)
        self.assertIn("ensemble-pilot-c-smoke-20261210", mpc.USED_PW)     # re-smoke 62939309
        self.assertNotIn(mpc.PW_SMOKE, mpc.USED_PW)
        self.assertNotIn(mpc.PW_SUBMIT, mpc.USED_PW)
        for used in mpc.USED_PW:                     # nor contains one: a substring gate (cov2d's) would trip on it
            self.assertNotIn(used, mpc.PW_SMOKE)
            self.assertNotIn(used, mpc.PW_SUBMIT)
        self.assertNotEqual(mpc.PW_SMOKE, mpc.PW_SUBMIT)

    def test_the_generated_scripts_name_no_used_work_dir(self):
        login, fetch = (HERE / "login_c.sh").read_text(), (HERE / "fetch_c.sh").read_text()
        for used in mpc.USED_PW:
            self.assertNotIn(used, login)
            self.assertNotIn(used, fetch)
        self.assertIn(f"  smoke)  J=enspilotcs; PW=$P/{mpc.PW_SMOKE}; ", login)
        self.assertIn(f"  smoke)  PW=/pscratch/sd/j/josephrb/{mpc.PW_SMOKE} ;;", fetch)

    def test_the_generator_refuses_a_used_or_shared_work_dir(self):
        for attr, value in (("PW_SMOKE", "ensemble-pilot-c-smoke-20261209"), ("PW_SUBMIT", "ensemble-pilot-c-smoke-20261209"),
                            ("PW_SMOKE", mpc.PW_SUBMIT)):
            with unittest.mock.patch.object(mpc, attr, value), self.assertRaises(SystemExit) as cm:
                mpc.build()
            self.assertIn("REFUSED: work dir", str(cm.exception))


class Origins(unittest.TestCase):
    """Re-smoke 62939309: m7's after-run origins check refused on pvl's two-directory producer layout. wrapper_delta_check
    now runs every producer_first wrapper's own after-run expression on a stub checkout (the director, 2026-12-10)."""

    @staticmethod
    def results(**over):
        good = {"dirs": ["nd-unfolding", "2d-unfolding"], "after": {"pass": True, "error": None},
                "control": {"pass": False, "error": "Refused: producer tree: untracked"}}
        r = {name: copy.deepcopy(good) for name in wdc.WRAPPERS}
        r.update(over)
        return r

    def test_all_pass(self):
        bad, lines = wdc.origins_verdict(set(wdc.WRAPPERS), self.results())
        self.assertEqual(bad, 0, lines)
        self.assertEqual(lines[-1], "ORIGINS PASS (0 failures)")

    def test_a_refusing_after_check_fails(self):
        r = self.results(ens_pvl_unfold={"dirs": ["nd-unfolding/pv-ladder", "nd-unfolding"],
                                         "after": {"pass": False, "error": "Refused: not its own git top level"},
                                         "control": {"pass": False}})
        bad, lines = wdc.origins_verdict(set(wdc.WRAPPERS), r)
        self.assertEqual(bad, 1)
        self.assertTrue(any(l.startswith("FAIL ORIGINS ens_pvl_unfold") for l in lines), lines)

    def test_a_vacuous_check_fails(self):
        r = self.results()
        r["ens_s5n_pseudo"]["control"] = {"pass": True, "error": None}       # the untracked probe went unnoticed
        self.assertEqual(wdc.origins_verdict(set(wdc.WRAPPERS), r)[0], 1)

    def test_an_error_or_a_missing_result_fails(self):
        r = self.results()
        r["ens_ll5d_b"]["error"] = "NameError: name 'producer_root' is not defined"
        self.assertEqual(wdc.origins_verdict(set(wdc.WRAPPERS), r)[0], 1)
        r = self.results()
        del r["ens_s5p_nullexp"]
        self.assertEqual(wdc.origins_verdict(set(wdc.WRAPPERS), r)[0], 1)

    def test_the_wrapper_set_must_be_exact(self):
        self.assertEqual(wdc.origins_verdict(set(wdc.WRAPPERS) | {"ens_new"}, self.results())[0], 1)
        self.assertEqual(wdc.origins_verdict(set(wdc.WRAPPERS) - {"ens_ll5d_b"}, self.results())[0], 1)

    def test_the_tree_has_exactly_these_wrappers(self):
        self.assertEqual(wdc.wrappers_in(REPO), set(wdc.WRAPPERS))

    def test_the_stub_is_a_committed_checkout_with_the_pvl_layout(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            wdc.make_stub(root)
            r = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True)
            self.assertEqual(set(r.stdout.split()), set(wdc.STUBS))
            r = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True)
            self.assertEqual(r.stdout, "")
            self.assertTrue((root / "nd-unfolding/pv-ladder/pvl_unfold.py").is_file())

    def test_origins_pass_at_head(self):
        """The live check: every producer_first wrapper at HEAD passes its own after-run origins check (#1952)."""
        bad, lines = wdc.origins(REPO)
        self.assertEqual(bad, 0, "\n".join(lines))

    def test_the_red_record_at_5b3316d5(self):
        text = (HERE / "origins-red-at-5b3316d5.txt").read_text()
        self.assertTrue(text.startswith("wrapper_delta_check --origins: tree 5b3316d546bdb71bc08b827c3324cf249e11523a\n"))
        self.assertIn("FAIL ORIGINS ens_pvl_unfold: dirs ['nd-unfolding/pv-ladder', 'nd-unfolding', '2d-unfolding']",
                      text)
        self.assertIn("is not its own git top level", text)
        for name in ("ens_ll5d_b", "ens_s5n_pseudo", "ens_s5p_nullexp"):
            self.assertIn(f"ok   ORIGINS {name}: ", text)
        self.assertEqual(text.strip().splitlines()[-1], "ORIGINS FAIL (1 failures)")


class Shell(unittest.TestCase):
    def test_syntax_and_fetch_kind(self):
        for f in ("login_c.sh", "fetch_c.sh", "connect_c.sh"):
            self.assertEqual(subprocess.run(["bash", "-n", str(HERE / f)]).returncode, 0, f)
        r = subprocess.run(["bash", str(HERE / "fetch_c.sh"), "fetch", "main"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("kind must be submit or smoke", r.stdout)


if __name__ == "__main__":
    unittest.main()
