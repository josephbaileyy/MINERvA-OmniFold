#!/usr/bin/env python3
"""Tests of the F0 launch driver's login step (local; no NERSC). Run: python3 -B tests/test_f0_launch.py [-v]

login_f0.sh runs under bash with fake git, Slurm, iris and lfs. f0_gates.py runs for real for `smoke`, `sbatch` and
`scan` (they read only the committed table and the job script); `postfetch` and `preflight` are canned (they read the
staged root). The clone at M is a snapshot of the BOUND files (plus the bank verdict); a test that needs a resolved
producer patches the snapshot's table and SHA256SUMS and re-fills the login's BOUND block from the patched bytes, so
the login's own `sha256sum -c` still binds what it runs. Each test asserts the exit code, the STOP that fired (its text
names the gate), the calls the fakes record and the files written.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LAUNCH = Path(__file__).resolve().parent.parent
REPO = LAUNCH.parents[7]
sys.path.insert(0, str(LAUNCH))
import fill_f0_launch_pins as fill  # noqa: E402

F0 = LAUNCH.parent.relative_to(REPO).as_posix()
GATES = f"{F0}/gates"
TABLE = f"{GATES}/tables/f0-members.json"
SUMS = f"{GATES}/tables/SHA256SUMS"
M = "c" * 40
A, B, D, E = "a" * 40, "b" * 40, "d" * 40, "e" * 40
PARAMS_PATH = f"{GATES}/tables/zz-step4-params.json"   # a committed params file in the clone snapshot
VERDICT_PATH = f"{GATES}/tables/zz-packsmoke-verdict.json"   # the packed smoke's committed verdict it pins
BANKV_PATH = f"{GATES}/README.md"           # any committed state file stands in for the stage's a.out
TS_RE = r"[0-9]{8}T[0-9]{6}Z"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


class Pins(unittest.TestCase):
    def test_fill_check_is_clean(self):
        r = subprocess.run([sys.executable, "-B", str(LAUNCH / "fill_f0_launch_pins.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_fill_check_refuses_a_missing_launcher_and_a_crlf_login(self):
        d = Path(tempfile.mkdtemp(prefix="f0-fill-")).resolve()
        saved = fill.LOGIN, fill.CONNECT
        try:
            fill.CONNECT = d / "connect_f0.sh"                       # absent: an error, never a skipped comparison
            with self.assertRaises(SystemExit) as e:
                fill.main(["--check"])
            self.assertIn("no connect_f0.sh", str(e.exception))
            fill.CONNECT = saved[1]
            crlf = d / "login_f0.sh"
            crlf.write_bytes(saved[0].read_bytes().replace(b"\n", b"\r\n"))
            fill.LOGIN = crlf
            try:
                rc = fill.main(["--check"])
            except SystemExit:
                rc = "exit"
            self.assertNotEqual(rc, 0)
        finally:
            fill.LOGIN, fill.CONNECT = saved
            shutil.rmtree(d)

    def test_the_bound_block_covers_the_job_the_table_and_the_writers(self):
        text = (LAUNCH / "login_f0.sh").read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
        names = {r.split("  ", 1)[1] for r in rows}
        for f in (f"{GATES}/sbatch_f0_member.sh", f"{GATES}/f0_gates.py", TABLE, SUMS,
                  f"{F0}/stage/tables/f0-read-set.tsv", "nd-unfolding/ensemble/ens_s5p_nullexp.py",
                  "nd-unfolding/ensemble/ens_s5n_pseudo.py", "nd-unfolding/ensemble/ens_pvl_unfold.py",
                  "setup_salloc_env.sh"):
            self.assertIn(f, names)
        for r in rows:
            h, f = r.split("  ", 1)
            self.assertEqual(h, sha((REPO / f).read_bytes()), f)

    def test_the_login_names_only_the_smoke_lines_job_names(self):
        sys.path.insert(0, str(REPO / GATES))
        import f0_gates as g
        t = json.loads((REPO / TABLE).read_text())
        names = {a[a.index("-J") + 1] for a in g.smoke_lines(t)["lines"].values()}
        names |= {g.packsmoke_lines(t, p)["name"] for p in ("cpu", "gpu")}
        self.assertEqual(names, {"eav139_f0s_cpu", "eav139_f0s_gpu", "eav139_f0k_cpu", "eav139_f0k_gpu"})
        text = (LAUNCH / "login_f0.sh").read_text()
        self.assertIn("NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'", text)
        rx = re.compile(r"^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$")
        for n in [*names, "eav139_f0p_cpu_000", "eav139_f0p_gpu_110"]:
            self.assertTrue(rx.fullmatch(n), n)
        for n in ("eav139_f0p_cpu_1", "eav139_f0s_knl", "eav139_f0x_cpu", "eav139_f0s_cpu ", "eav139_potread"):
            self.assertFalse(rx.fullmatch(n), n)


class Login(unittest.TestCase):
    PF_OK = ['{"name": "x", "pass": true}', '{"postfetch": "PASS", "n": 222, "failed": 0}']

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="f0-login-")).resolve()
        (self.d / "ps").mkdir()
        self.log = self.d / "calls.log"
        self.make_src({"f0r1": None, "f0r2": None, "f0r3": None, "f0r4": B})
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$4"; (cd {self.d}/src && tar cf - .) | (cd "$4" && tar xf -); exit ${{T_CLONE_RC:-0}}; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) [ -n "${{T_DIRTY:-}}" ] && [[ "$dir" == *"$T_DIRTY"* ]] && echo " M x" ;;
  worktree) mkdir -p "$5"; echo "worktree $5 $6" >> {log} ;;
  ls-tree) p=${{@: -1}}; [ "$p" = "${{T_UNCOMMITTED:-}}" ] && exit 0
    cur={self.d}/src; IFS=/ read -r -a parts <<< "$p"
    for ((i = 0; i < ${{#parts[@]}}; i++)); do cur=$cur/${{parts[$i]}}
      [ -L "$cur" ] && {{ [ "$i" = $((${{#parts[@]}} - 1)) ] && printf '120000 blob %s\t%s\n' "$(printf x | sha1sum | cut -c1-40)" "$p"; exit 0; }}; done
    [ -f "$cur" ] && printf '100644 blob %s\t%s\n' "$(sha1sum < "$cur" | cut -c1-40)" "$p" ;;
  cat-file) spec=${{@: -1}}; cat "{self.d}/src/${{spec#*:}}" ;;
esac
exit 0''')
        fake_bin(self.d, "squeue", f'''echo "squeue $*" >> {log}
case "$*" in *" -n "*) [ "$1 $2 $3 $4 $5" = "-u josephrb -h -o %i|%j|%T|" ] || {{ echo "unexpected squeue $*" >&2; exit 9; }}
  [ -n "${{T_SQN_RC:-}}" ] && exit $T_SQN_RC
  IFS=, read -r -a want <<< "${{@: -1}}"
  for f in {self.d}/q.*; do [ -f "$f" ] || continue; r=$(cat "$f"); n=${{r#*|}}; n=${{n%%|*}}
    for w in "${{want[@]}}"; do [ "$w" = "$n" ] && echo "$r"; done; done; exit 0 ;; esac
case "$*" in *--start*) echo "1 PENDING Priority 2026-12-15T00:00:00"; exit 0 ;; esac
[ "$*" = "--me -h -o %i|%T|%j|" ] || {{ echo "unexpected squeue $*" >&2; exit 9; }}
if [ -n "${{T_ARGVTAMPER:-}}" ] && [ -f {self.d}/sq.one ]; then
  for a in {self.d}/ps/eav139-f0-*/job/000.argv; do sed -i 's/eav139_f0s_gpu/eav139_f0s_cpu/' "$a"; done; fi
touch {self.d}/sq.one
[ -n "${{T_QUEUED:-}}" ] && echo "1|RUNNING|$T_QUEUED|"
[ -n "${{T_QROWS:-}}" ] && printf '%b\\n' "$T_QROWS" | sed 's/$/|/'
[ -n "${{T_QRAW:-}}" ] && printf '%b\\n' "$T_QRAW"
if [ -n "${{T_QLATE:-}}" ]; then [ -f {self.d}/sq.seen ] && printf '%b\\n' "$T_QLATE" | sed 's/$/|/'; touch {self.d}/sq.seen; fi
exit ${{T_SQ_RC:-0}}''')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV:-}}" ] && echo "9|cov2d_x|RUNNING"; '
                                  f'[ -n "${{T_F0P:-}}" ] && echo "8|eav139_f0p_cpu_000|COMPLETED"; exit 0')
        fake_bin(self.d, "iris", 'echo "user x y z"; echo "m3246 x y ${T_CUSED:-100} ${T_CALLOC:-1000}"; '
                                 'echo "m3246_g x y ${T_GUSED:-100} ${T_GALLOC:-1000}"')
        # the receipts' form (lateral-redump-20261209 run s.out:9): a padded /pscratch row of nine fields, then notes
        fake_bin(self.d, "lfs", '[ -n "${T_LFSRAW:-}" ] && { printf \'%b\\n\' "$T_LFSRAW"; exit 0; }\n'
                                'echo "      /pscratch ${T_KB:-1000}  ${T_QUOTA:-21474836480} 32212254720       - 1  10000000 11000000       -"\n'
                                'echo "uid 112498 is using default block quota setting"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
n=$(cat {self.d}/sb.n 2>/dev/null || echo 300); id=$((n + 1)); echo "$id" > {self.d}/sb.n
[ -n "${{T_SBFAIL:-}}" ] && [ "$id" = "$T_SBFAIL" ] && exit 1
name=; q=; tl=; nn=; acct=; feat=; why=Priority
while [ $# -gt 0 ]; do case "$1" in -J) name=$2; shift ;; -q) q=$2; shift ;; -t) tl=$2; shift ;; -N) nn=$2; shift ;;
  -A) acct=$2; shift ;; -C) feat=$2; shift ;; --hold) why=JobHeldUser ;; *.sh) break ;; esac; shift; done
echo "JobId=$id JobName=$name Account=$acct QOS=$q JobState=PENDING Reason=$why NumNodes=$nn TimeLimit=$tl Features=$feat" > {self.d}/job.$id
echo "$id|$name|PENDING|" > {self.d}/q.$id
[ -n "${{T_SBLOST:-}}" ] && [ "$id" = "$T_SBLOST" ] && exit 1     # accepted by Slurm, the reply lost
echo $id''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = release ] && exit ${{T_RELRC:-0}}
if [ "$1" = show ]; then rec=$(cat {self.d}/job.$3) || exit 1
  [ -f {self.d}/edit.$3 ] && rec=$(sed -f {self.d}/edit.$3 <<< "$rec"); echo "$rec"; [ "${{T_SPLIT:-}}" = "$3" ] && echo "$rec"; fi
exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; [ -n "${{T_STILLQ:-}}" ] && exit 0; '
                                    f'for i in "$@"; do rm -f {self.d}/q.$i; done; exit 0')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "date", '[ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && [ -n "${T_DATELIE:-}" ] && { /bin/date "$@"; exit 1; }\n'
                                  '[ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && [ -n "${T_DATEJUNK:-}" ] && { echo junk; exit 0; }\n'
                                  '[ -n "${T_DATEFAIL:-}" ] && [ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && exit 1; exec /bin/date "$@"')
        fake_bin(self.d, "cp", '/bin/cp "$@" || exit $?\n'
                               '[ -n "${T_CPTAMPER:-}" ] && [[ "${@: -1}" == */job/$T_CPTAMPER ]] && echo "# x" >> "${@: -1}"\n'
                               'exit 0')
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *f0_gates.py\\ postfetch*) echo "postfetch $*" >> {log}; printf '%b\\n' "$T_PF_OUT"; exit ${{T_PF_RC:-0}} ;;
  *f0_gates.py\\ preflight*) echo "preflight $*" >> {log}
    out=; prev=; for a in "$@"; do [ "$prev" = --out ] && out=$a; prev=$a; done
    [ -n "${{T_PREFLIGHT_RC:-}}" ] && exit $T_PREFLIGHT_RC
    printf '%s\\n' '{{"schema": "f0-census/1"}}' > "$out"
    h=${{T_CENSUS_SHA:-$(sha256sum "$out" | cut -d' ' -f1)}}
    echo "{{\\"preflight\\": \\"OK\\", \\"files\\": 3, \\"census\\": \\"$out\\", \\"census_sha256\\": \\"$h\\"}}"; exit 0 ;;
  *f0_gates.py\\ smoke*|*f0_gates.py\\ packsmoke*|*f0_gates.py\\ production*) if [ -n "${{T_SMOKE_SED:-}}" ]; then o=$({sys.executable} "$@") || exit $?
    sed -e "$T_SMOKE_SED" <<< "$o"; exit 0; fi ;;
esac
exec {sys.executable} "$@"''')

    def make_src(self, producers, extra_sums=(), params=None, verdict=None):
        """The clone's snapshot: the BOUND files and the bank verdict, with the table's producer map patched, and the
        login rewritten for this sandbox with its BOUND block filled from the snapshot's bytes."""
        src = self.d / "src"
        if src.exists():
            shutil.rmtree(src)
        text = (LAUNCH / "login_f0.sh").read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
        files = [r.split("  ", 1)[1] for r in rows] + [BANKV_PATH]
        for f in files:
            (src / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / f, src / f)
        if params is not None:
            (src / PARAMS_PATH).write_text(json.dumps(params))
        if verdict is not None:
            (src / VERDICT_PATH).write_text(json.dumps(verdict))
        t = json.loads((src / TABLE).read_text())
        t["producer_commit"] = producers
        (src / TABLE).write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
        sums = [l for l in (src / SUMS).read_text().splitlines() if not l.endswith("  f0-members.json")]
        sums.append(f"{sha((src / TABLE).read_bytes())}  f0-members.json")
        sums += list(extra_sums)
        (src / SUMS).write_text("\n".join(sorted(sums, key=lambda l: l.split("  ")[1])) + "\n")
        block = "".join(f"{sha((src / f).read_bytes())}  {f}\n" for f in files[:-1])
        i, j = text.index(fill.BEGIN) + len(fill.BEGIN), text.index(fill.END)
        text = text[:i] + block + text[j:]
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy")):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        self.script = self.d / "login.sh"
        self.script.write_text(text)

    def tearDown(self):
        shutil.rmtree(self.d)

    def bankv(self):
        return f"{BANKV_PATH}:{sha((REPO / BANKV_PATH).read_bytes())}"

    PARAMS = {"schema": "f0-step4-params/2", "pool": "cpu", "pack": 4, "time_limit": "01:30:00", "need_kib": 1048576,
              "smoke_verdict": VERDICT_PATH}

    def verdict(self, pool="cpu"):
        sys.path.insert(0, str(REPO / GATES))
        import f0_gates as g
        ms = g.packsmoke_lines(json.loads((REPO / TABLE).read_text()), pool)["members"]
        return {"schema": "f0-packsmoke-verdict/1", "verdict": "PASS", "pool": pool, "pack": len(ms), "members": ms,
                "walls_s": {m: 3000 for m in ms}, "fetch": "f" * 40 + ":docs/orchestration/state/x/fetch"}

    def submit_src(self, verdict=None, **kw):
        """All four classes resolved (distinct commits), a committed packed-smoke verdict and the params pinning it;
        returns the params' REPOPATH:SHA."""
        v = json.dumps(verdict or self.verdict()).encode()
        p = {**self.PARAMS, "smoke_verdict_sha256": sha(v), **kw}
        self.make_src({"f0r1": A, "f0r2": D, "f0r3": E, "f0r4": B}, params=p, verdict=json.loads(v))
        return f"{PARAMS_PATH}:{sha((self.d / 'src' / PARAMS_PATH).read_bytes())}"

    def reset(self):
        for p in (self.d / "ps").iterdir():
            shutil.rmtree(p)
        for f in [self.log, self.d / "sb.n", self.d / "sq.one", *self.d.glob("job.*"), *self.d.glob("edit.*"),
                  *self.d.glob("q.*")]:
            if f.exists():
                f.unlink()

    def go(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN" and not k.startswith(("SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_"))}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_PF_OUT="\\n".join(self.PF_OK))
        e.update(env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120,
                              stdin=subprocess.DEVNULL)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def sbatches(self):
        return [l for l in self.calls().splitlines() if l.startswith("sbatch ")]

    def pw(self, mode):
        pws = [p for p in (self.d / "ps").iterdir() if re.fullmatch(rf"eav139-f0-{mode}-{TS_RE}", p.name)]
        self.assertEqual(len(pws), 1, pws)
        return pws[0]

    def assert_stop(self, r, text):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP {text}", r.stdout + r.stderr)

    # ---------------------------------------------------------------- postfetch
    def test_postfetch_passes_and_submits_nothing(self):
        r = self.go(M, "postfetch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("POSTFETCH PASS PW=", r.stdout)
        self.assertEqual(self.sbatches(), [])
        self.assertIn("--receipt " + str(self.pw("postfetch") / "deploy/wrapper" / GATES / "tables/delete-receipt-1123db85.tsv"),
                      self.calls())
        self.assertNotIn("worktree", self.calls())

    def test_postfetch_fail_rc_stops(self):
        r = self.go(M, "postfetch", T_PF_RC="3", T_PF_OUT='{"postfetch": "FAIL", "n": 222, "failed": 1}')
        self.assert_stop(r, "postfetch did not PASS")

    def test_postfetch_pass_line_with_a_nonzero_rc_stops(self):
        r = self.go(M, "postfetch", T_PF_RC="3")                 # the canned PASS lines, but f0_gates.py exits 3
        self.assert_stop(r, "postfetch did not PASS")
        self.assertNotIn("POSTFETCH PASS", r.stdout)

    def test_postfetch_rc0_with_a_failed_row_stops(self):
        r = self.go(M, "postfetch", T_PF_OUT='{"postfetch": "PASS", "n": 222, "failed": 1}')
        self.assert_stop(r, "postfetch did not PASS")

    def test_postfetch_rc0_with_an_extra_key_or_zero_rows_stops(self):
        for out in ('{"postfetch": "PASS", "n": 222, "failed": 0, "x": 1}', '{"postfetch": "PASS", "n": 0, "failed": 0}',
                    '{"postfetch": "PASS", "n": true, "failed": 0}'):
            r = self.go(M, "postfetch", T_PF_OUT=out)
            self.assert_stop(r, "postfetch did not PASS")
            for p in (self.d / "ps").iterdir():
                shutil.rmtree(p)

    # ---------------------------------------------------------------- smoke
    def test_smoke_submits_one_leg_per_pool_and_publishes_last(self):
        for pool, acct, extra in (("gpu", "m3246_g", "--gpus-per-node=4 "), ("cpu", "m3246", "")):
            r = self.go(M, "smoke", self.bankv(), "-", pool)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            pw = self.pw("smoke")
            (sb,) = self.sbatches()
            job = f"{pw}/job/sbatch_f0_member.sh {pw} {M} {B} f4_genie_cv_half_s970000"
            self.assertEqual(sb, f"sbatch --parsable --hold -A {acct} -C {pool} -q debug -t 00:15:00 -N 1 --exclusive "
                                 f"--no-requeue {extra}-J eav139_f0s_{pool} -o {pw}/logs/%x_%j.out {job} {pool}")
            self.assertIn(f"worktree {pw}/deploy/producer-{B} {B}", self.calls())
            census = (pw / "census.json").read_bytes()
            self.assertEqual((pw / "census.sha256").read_text(), sha(census) + "\n")
            self.assertEqual(oct((pw / "census.json").stat().st_mode & 0o777), "0o444")
            for js in ("sbatch_f0_member.sh", "sbatch_f0_pack.sh"):
                self.assertEqual((pw / "job" / js).read_bytes(), (REPO / GATES / js).read_bytes())
            self.assertEqual((pw / "jobids.txt").read_text(), f"301 eav139_f0s_{pool}\n")
            tail = r.stdout.rstrip().splitlines()[-2:]
            self.assertEqual(tail, ["RELAYED tee_rc=0", f"SUBMITTED mode=smoke pool={pool} jobs=1 first=301 last=301 "
                                                        f"PW={pw} census={sha(census)}"])
            self.assertIn(f"{acct} balance_node_h=", r.stdout)
            self.assertNotIn("scancel", self.calls())
            self.assertIn("scontrol release 301\n", self.calls())
            self.assertEqual(oct(pw.stat().st_mode & 0o777), "0o700")          # umask 077 (read 3 finding 5)
            self.assertEqual((pw / "logs/submit-journal.txt").read_text().split("\n")[0].split()[1:],
                             ["intent", f"eav139_f0s_{pool}"])
            pf = [l for l in self.calls().splitlines() if l.startswith("preflight")][0]
            self.assertIn(f"--bank-verdict {pw}/job/bank-verdict.txt --expect-bank-verdict-sha256 "
                          f"{self.bankv().split(':')[1]}", pf)
            self.reset()

    def test_smoke_uses_the_smoke_classs_own_producer_never_another_classs(self):
        self.make_src({"f0r1": A, "f0r2": A, "f0r3": A, "f0r4": B})
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(f"producer-{A}", self.calls())
        self.assertTrue(all(f" {B} f4_genie_cv_half_s970000 " in s for s in self.sbatches()))

    def test_smoke_stops_when_the_smoke_class_has_no_producer_even_if_others_do(self):
        self.make_src({"f0r1": A, "f0r2": A, "f0r3": A, "f0r4": None})
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, "the producer binding")
        self.assertIn("class f0r4 has no producer commit", r.stdout + r.stderr)
        self.assertNotIn("worktree", self.calls())
        self.assertEqual(self.sbatches(), [])

    def test_smoke_stops_on_a_malformed_producer_map(self):
        for pm in ({"f0r1": None, "f0r2": None, "f0r4": B}, {"f0r1": None, "f0r2": None, "f0r3": None, "f0r4": "B" * 40},
                   {"f0r1": None, "f0r2": None, "f0r3": "x", "f0r4": B}):
            self.make_src(pm)
            r = self.go(M, "smoke", self.bankv(), "-", "gpu")
            self.assert_stop(r, "the producer binding")
            self.assertEqual(self.sbatches(), [])
            for p in (self.d / "ps").iterdir():
                shutil.rmtree(p)

    def test_a_dirty_producer_worktree_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_DIRTY=f"producer-{B}")
        self.assert_stop(r, f"producer {B} is not clean")
        self.assertEqual(self.sbatches(), [])

    def test_a_dirty_or_wrong_wrapper_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_DIRTY="wrapper")
        self.assert_stop(r, "the wrapper is not clean at M")

    def test_bound_drift_stops(self):
        (self.d / "src" / GATES / "f0_gates.py").write_text("# changed\n")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, "bound blobs differ")
        self.assertEqual(self.sbatches(), [])

    def test_the_table_must_be_its_sums_line(self):
        p = self.d / "src" / SUMS
        p.write_text(p.read_text() + "0" * 64 + "  f0-members.json\n")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.sbatches(), [])

    def test_a_table_named_twice_in_bound_sums_stops_at_the_once_gate(self):
        # SHA256SUMS bound WITH the duplicate (the BOUND block re-filled), so the bound check passes and the once-gate
        # must name it; the pre-fold code without its count line stops later, under the table-line message (mutant D3)
        sums = (self.d / "src" / SUMS).read_text()
        line = next(l for l in sums.splitlines() if l.endswith("  f0-members.json"))
        self.make_src({"f0r1": None, "f0r2": None, "f0r3": None, "f0r4": B}, extra_sums=(line,))
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, "tables/SHA256SUMS does not name f0-members.json exactly once")
        self.assertEqual(self.sbatches(), [])

    def test_a_smoke_line_the_sbatch_gate_refuses_stops_before_any_sbatch(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SMOKE_SED='s/"m3246_g"/"m3246"/')   # gpu line: -C gpu with -A m3246
        self.assert_stop(r, "line 000 fails f0_gates.py sbatch")
        self.assertEqual(self.sbatches(), [])

    def test_a_smoke_line_with_the_other_pools_name_stops_before_any_sbatch(self):
        # the sbatch gate does not read -J; the gpu line carrying the cpu name passes it and NAME_RE, not the name rule
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SMOKE_SED='s/"eav139_f0s_gpu"/"eav139_f0s_cpu"/')
        self.assert_stop(r, "line 000's -J [eav139_f0s_cpu] is not its name [eav139_f0s_gpu]")
        self.assertEqual(self.sbatches(), [])

    def test_an_eav139_f0_job_in_the_queue_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QUEUED="eav139_f0s_cpu")
        self.assert_stop(r, "an eav139_f0 job is queued or running (start)")
        self.assertEqual(os.listdir(self.d / "ps"), [])           # no PW, and the submit lock released

    def test_an_unended_cov2d_job_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_COV="1")
        self.assert_stop(r, "a cov2d job is unended")

    def test_a_foreign_live_job_not_exempt_stops_the_smoke(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QROWS="777|RUNNING|other_lane")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:other_lane")
        self.assertEqual(list((self.d / "ps").iterdir()), [])

    def test_exempt_pairs_pass_the_fence_by_id_and_name(self):
        rows = "777|RUNNING|other_lane\\n888_[0-4%5]|PENDING|arr_lane\\n999_3|RUNNING|one_task"
        r = self.go(M, "smoke", self.bankv(), "777:other_lane,888:arr_lane,999_3:one_task", "gpu", T_QROWS=rows)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for x in ("777 other_lane", "888_[0-4%5] arr_lane", "999_3 one_task"):
            self.assertIn(f"exempt by the cov2d ack: {x}", r.stdout)
        self.assertEqual(len(self.sbatches()), 1)

    def test_an_exempt_id_with_another_name_does_not_pass(self):
        r = self.go(M, "smoke", self.bankv(), "777:other_lane", "gpu", T_QROWS="777|RUNNING|renamed")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:renamed")
        self.assertEqual(self.sbatches(), [])

    def test_a_task_entry_covers_that_task_only(self):
        r = self.go(M, "smoke", self.bankv(), "999_3:one_task", "gpu", T_QROWS="999_4|RUNNING|one_task")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 999_4:one_task")
        self.assertEqual(self.sbatches(), [])

    def test_postfetch_takes_no_exempt_and_runs_beside_foreign_jobs(self):
        r = self.go(M, "postfetch", T_QROWS="777|RUNNING|other_lane")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)    # it submits nothing: only an F0 job of ours stops it

    def test_squeue_failure_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SQ_RC="1")
        self.assert_stop(r, "squeue failed (start)")

    def test_only_the_legs_own_pool_balance_is_gated(self):
        for pool, env, acct in (("cpu", {"T_CUSED": "999.6"}, "m3246"), ("gpu", {"T_GUSED": "999.6"}, "m3246_g")):
            r = self.go(M, "smoke", self.bankv(), "-", pool, **env)
            self.assert_stop(r, f"iris: this smoke's 900/3600 node-h is above half the {acct} balance")
            self.assertEqual(self.sbatches(), [])
            self.reset()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_CUSED="999.6")   # the other pool's balance: not read
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_balance_boundary_is_exact(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_GUSED="999.5")      # balance 0.5: 0.25 is exactly half
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_pscratch_headroom_is_gated(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QUOTA="20000000")
        self.assert_stop(r, "pscratch headroom")
        self.assertEqual(self.sbatches(), [])

    def test_the_cpu_packsmoke_need_covers_its_four_members(self):
        need = 10485760 * 5                                    # read 3 finding 12: the deploy + 4 members, 10 GiB each
        r = self.go(M, "packsmoke", self.bankv(), "-", "cpu", T_QUOTA=str(1000 + need - 1))
        self.assert_stop(r, f"pscratch headroom {need - 1} KiB is under {need}")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "packsmoke", self.bankv(), "-", "cpu", T_QUOTA=str(1000 + need))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_malformed_quota_row_stops(self):
        for raw in ("      /pscratch 1000  30000000junk 32212254720 - 1 0 0 -",     # read 3: awk coerced the junk
                    "      /pscratch 1000  30000000 32212254720 - 1 0 0",           # eight fields
                    "      /pscratch 1000  30000000 32212254720 - 1 0 0 -\\n      /pscratch 1 30000000 3 - 1 0 0 -",
                    "      /home 1000  30000000 32212254720 - 1 0 0 -",
                    "      /pscratch 10x0  30000000 32212254720 - 1 0 0 -"):
            r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_LFSRAW=raw)
            self.assert_stop(r, "could not read the pscratch quota")
            self.assertEqual(self.sbatches(), [])
            self.reset()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_LFSRAW="      /pscratch 1000*  30000000 32212254720 - 1 0 0 -")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)    # the '*' Lustre marks an over-quota usage with

    def test_a_tampered_job_script_copy_stops(self):
        for js in ("sbatch_f0_member.sh", "sbatch_f0_pack.sh"):
            r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_CPTAMPER=js)
            self.assert_stop(r, f"the job script copy {js} is not the bound one")
            self.assertEqual(self.sbatches(), [])
            self.reset()
        self.assertEqual(self.sbatches(), [])

    def test_a_preflight_failure_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_PREFLIGHT_RC="2")
        self.assert_stop(r, "the preflight (census)")
        self.assertEqual(self.sbatches(), [])

    def test_a_census_digest_that_is_not_the_written_census_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_CENSUS_SHA="0" * 64)
        self.assert_stop(r, "the preflight's census digest is not the written census")
        self.assertEqual(self.sbatches(), [])

    def test_submit_sbatches_every_production_line_with_its_classs_producer(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pw = self.pw("submit")
        sbs = self.sbatches()
        self.assertEqual(len(sbs), 56)
        pcs = {"f0r1": A, "f0r2": D, "f0r3": E, "f0r4": B}
        for pc in pcs.values():
            self.assertIn(f"worktree {pw}/deploy/producer-{pc} {pc}", self.calls())
        rows = [l.split("\t") for l in (pw / "job/jobs.tsv").read_text().splitlines()]
        self.assertEqual([k for k, _, _ in rows], [f"{i:03d}" for i in range(56)])
        members = []
        for (k, name, cls), sb in zip(rows, sbs):
            self.assertEqual(name, f"eav139_f0p_cpu_{k}")
            a = sb.split()
            self.assertEqual(a[a.index("-J") + 1], name)
            self.assertEqual(a[a.index("-q") + 1], "regular")
            self.assertEqual(a[a.index("-t") + 1], "01:30:00")
            self.assertEqual(a[a.index("-A") + 1], "m3246")
            i = a.index(f"{pw}/job/sbatch_f0_pack.sh")
            self.assertEqual(a[i + 1:i + 5], [str(pw), M, pcs[cls], "cpu"])
            self.assertTrue(1 <= len(a[i + 5:]) <= 4)
            members += a[i + 5:]
        self.assertEqual(len(members), 222)
        self.assertEqual(len(set(members)), 222)
        ids = (pw / "jobids.txt").read_text().splitlines()
        self.assertEqual(ids, [f"{301 + i} eav139_f0p_cpu_{i:03d}" for i in range(56)])
        self.assertIn("SUBMITTED mode=submit pool=cpu jobs=56 first=301 last=356 ", r.stdout)
        self.assertIn("m3246 balance_node_h=1000 - 100 this=302400/3600", r.stdout)    # 56 x 5400 s, exactly
        self.assertIn("scontrol release " + ",".join(str(301 + i) for i in range(56)) + "\n", self.calls())
        c = self.calls().splitlines()
        self.assertGreater(c.index("scontrol release " + ",".join(str(301 + i) for i in range(56))),
                           max(i for i, l in enumerate(c) if l.startswith("scontrol show")))   # after every read-back
        self.assertTrue(all(" --hold " in s for s in sbs))
        self.assertEqual((pw / "job/params.json").read_bytes(), (self.d / "src" / PARAMS_PATH).read_bytes())
        self.assertEqual((pw / "job/smoke-verdict.json").read_bytes(), (self.d / "src" / VERDICT_PATH).read_bytes())

    def test_submit_refuses_params_by_wrong_sha_unresolved_class_or_over_budget(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv.split(":")[0] + ":" + "0" * 64)
        self.assert_stop(r, "the params' smoke verdict path")
        self.assertIn("the params are not their sha256", r.stdout)
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", f"{GATES}/tables/nope.json:" + "0" * 64)
        self.assert_stop(r, f"the params {GATES}/tables/nope.json are not a regular file committed at M")
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_CUSED="900")   # balance 100: 84 node-h is above half
        self.assert_stop(r, "iris: this submit's 302400/3600 node-h is above half the m3246 balance")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_QUOTA=str(1000 + 1048575))   # headroom 1 KiB short
        self.assert_stop(r, "pscratch headroom 1048575 KiB is under 1048576")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        v = self.verdict()
        self.make_src({"f0r1": A, "f0r2": D, "f0r4": B}, verdict=v,        # f0r3 has no producer commit
                      params={**self.PARAMS, "smoke_verdict_sha256": sha(json.dumps(v).encode())})
        pv = f"{PARAMS_PATH}:{sha((self.d / 'src' / PARAMS_PATH).read_bytes())}"
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "f0_gates.py production")
        self.assertIn("no producer commit", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_submit_refuses_a_line_whose_producer_is_not_its_classs(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED=f"s/{D}/{E}/g")
        self.assert_stop(r, "line 030's producer commit is not class f0r2's")   # f0r1: 30 packs of 4, then f0r2
        self.assertEqual(self.sbatches(), [])

    def test_packsmoke_runs_one_full_pack_on_one_debug_node(self):
        r = self.go(M, "packsmoke", self.bankv(), "-", "gpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pw = self.pw("packsmoke")
        (sb,) = self.sbatches()
        a = sb.split()
        self.assertEqual(a[a.index("-J") + 1], "eav139_f0k_gpu")
        self.assertEqual(a[a.index("-q") + 1], "debug")
        self.assertEqual(a[a.index("-A") + 1], "m3246_g")
        self.assertIn("--gpus-per-node=4", a)
        i = a.index(f"{pw}/job/sbatch_f0_pack.sh")
        self.assertEqual(a[i + 1:i + 5], [str(pw), M, B, "gpu"])
        self.assertEqual(len(a[i + 5:]), 2)
        self.assertEqual(a[i + 5], "f4_genie_cv_half_s970000")
        self.assertIn(f"SUBMITTED mode=packsmoke pool=gpu jobs=1 first=301 last=301 PW={pw} ", r.stdout)

    def test_a_failed_second_sbatch_cancels_the_first_by_id_and_by_name(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302")
        self.assert_stop(r, "sbatch eav139_f0p_cpu_001")
        c = self.calls()
        self.assertIn("squeue -u josephrb -h -o %i|%j|%T| -n eav139_f0p_cpu_000,eav139_f0p_cpu_001\n", c)
        self.assertEqual([l for l in c.splitlines() if l.startswith("scancel")], ["scancel 301"])   # ONE scancel
        self.assertNotIn("scontrol release", c)
        self.assertIn("cancelled ids=[301]", (self.pw("submit") / "logs/cancel.txt").read_text())

    def test_a_job_whose_sbatch_reply_was_lost_is_found_by_name_and_cancelled(self):
        pv = self.submit_src()                                   # read 3 finding 4: 302 is queued, its id never printed
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBLOST="302")
        self.assert_stop(r, "sbatch eav139_f0p_cpu_001")
        c = self.calls()
        self.assertEqual([l for l in c.splitlines() if l.startswith("scancel")], ["scancel 301 302"])
        self.assertEqual(len([l for l in c.splitlines() if l.startswith(("squeue -u", "scancel"))]), 3)   # bounded
        self.assertIn("cancelled ids=[301 302]", (self.pw("submit") / "logs/cancel.txt").read_text())
        self.assertIn("intent eav139_f0p_cpu_001", (self.pw("submit") / "logs/submit-journal.txt").read_text())
        self.assertEqual((self.pw("submit") / "jobids.txt").read_text(), "301 eav139_f0p_cpu_000\n")

    def test_a_read_back_on_the_wrong_account_stops_and_cancels_every_job(self):
        pv = self.submit_src()
        (self.d / "edit.302").write_text("s/Account=m3246/Account=m3246_g/\n")
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "job 302 is not eav139_f0p_cpu_001 on m3246")
        self.assertIn("scancel " + " ".join(str(301 + i) for i in range(56)) + "\n", self.calls())
        self.assertNotIn("scontrol release", self.calls())      # held until every read-back passes (read 3 finding 2)

    def test_a_read_back_not_held_or_of_another_id_or_a_gpu_qos_on_cpu_stops_before_the_release(self):
        pv = self.submit_src()
        for edit, why in (("s/Reason=JobHeldUser/Reason=Priority/", "job 303 is not pending and held"),
                          ("s/JobState=PENDING/JobState=RUNNING/", "job 303 is not pending and held"),
                          ("s/^JobId=303 /JobId=3031 /", "job 303's record is not JobId=303"),
                          ("s/QOS=regular/QOS=gpu_regular/", "job 303's QOS is not regular for the cpu pool")):
            self.reset()
            (self.d / "edit.303").write_text(edit + "\n")
            r = self.go(M, "submit", self.bankv(), "-", pv)
            self.assert_stop(r, why)
            self.assertNotIn("scontrol release", self.calls())
            self.assertIn("scancel " + " ".join(str(301 + i) for i in range(56)) + "\n", self.calls())
        self.reset()
        (self.d / "edit.301").write_text("s/QOS=debug/QOS=gpu_debug/\n")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")        # the gpu pool's own QOS form passes
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_failed_release_stops_and_cancels(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_RELRC="1")
        self.assert_stop(r, "scontrol release of the 1 held jobs")
        self.assertIn("scancel 301\n", self.calls())

    def test_a_failed_name_lookup_still_cancels_the_recorded_ids(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302", T_SQN_RC="1")
        self.assert_stop(r, "sbatch eav139_f0p_cpu_001")
        self.assertEqual([l for l in self.calls().splitlines() if l.startswith("scancel")], ["scancel 301"])
        self.assertIn("CANCEL FAILED ids=[301]", r.stdout)

    def test_a_committed_link_is_not_a_regular_file(self):
        pv = self.submit_src()                                   # git ls-tree prints a link as mode 120000
        src = self.d / "src" / PARAMS_PATH
        real = src.with_name("zz-real-params.json")
        src.rename(real)
        src.symlink_to(real.name)
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, f"the params {PARAMS_PATH} are not a regular file committed at M")
        self.assertEqual(self.sbatches(), [])

    def test_a_second_step_4_is_refused(self):
        pv = self.submit_src()
        (self.d / "ps/eav139-f0-submit-20261201T000000Z").mkdir()
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "an earlier step-4 PW exists: eav139-f0-submit-20261201T000000Z")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_F0P="1")
        self.assert_stop(r, "sacct shows an eav139_f0p_ job in 14 days: 8|eav139_f0p_cpu_000|COMPLETED")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        (self.d / "ps/eav139-f0-smoke-20261201T000000Z").mkdir()             # a smoke PW is not a step 4
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_params_and_verdict_are_blobs_of_m_not_files_the_checkout_left(self):
        pv = self.submit_src()                                   # read 3 finding 13: present, right sha, not in M
        r = self.go(M, "submit", self.bankv(), "-", pv, T_UNCOMMITTED=PARAMS_PATH)
        self.assert_stop(r, f"the params {PARAMS_PATH} are not a regular file committed at M")
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_UNCOMMITTED=VERDICT_PATH)
        self.assert_stop(r, f"the smoke verdict {VERDICT_PATH} is not a regular file committed at M")
        self.reset()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_UNCOMMITTED=BANKV_PATH)
        self.assert_stop(r, f"the bank verdict {BANKV_PATH} is not a regular file committed at M")
        self.assertEqual(self.sbatches(), [])

    def test_a_production_without_a_passing_verdict_stops(self):
        v = self.verdict()
        for bad in ({**v, "verdict": "FAIL"}, {**v, "walls_s": {m: 4000 for m in v["members"]}}):   # 1.5 x 4000 > 5400
            pv = self.submit_src(verdict=bad)
            r = self.go(M, "submit", self.bankv(), "-", pv)
            self.assert_stop(r, "f0_gates.py production")
            self.assertEqual(self.sbatches(), [])
            self.reset()

    def test_the_argv_submitted_is_the_argv_checked(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_ARGVTAMPER="1")   # 000.argv rewritten after its check
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (sb,) = self.sbatches()
        self.assertIn(" -J eav139_f0s_gpu ", sb)                 # read 3 finding 5: from memory, not the file

    def test_a_read_back_with_an_array_a_long_limit_two_nodes_or_another_qos_stops(self):
        for edit, why in (("s/TimeLimit=00:15:00/TimeLimit=00:30:00/", "time limit is not 00:15:00"),
                          ("s/NumNodes=1/NumNodes=2/", "does not ask for exactly one node"),
                          ("s/$/ ArrayTaskId=0/", "is an array"),
                          ("s/QOS=debug/QOS=regular/", "QOS is not debug")):
            self.reset()
            (self.d / "edit.301").write_text(edit + "\n")
            r = self.go(M, "smoke", self.bankv(), "-", "gpu")
            self.assert_stop(r, f"job 301")
            self.assertIn(why, r.stdout)

    def test_a_read_back_with_two_records_stops(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SPLIT="302")
        self.assert_stop(r, "job 302 has 2 records, not one")
        self.assertIn("scancel 301 302 303", self.calls())
        self.assertNotIn("scontrol release", self.calls())

    # ---------------------------------------------------------------- the fence, the lock and cancel (read 1 of 917c2389)
    def test_a_name_with_spaces_is_never_cut_to_an_exempt_name(self):
        r = self.go(M, "smoke", self.bankv(), "777:other_lane", "gpu", T_QROWS="777|RUNNING|other_lane extra")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:other_lane extra")
        self.assertEqual(self.sbatches(), [])

    def test_the_fence_runs_again_just_before_the_first_sbatch(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QLATE="778|PENDING|late_lane")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (before sbatch): 778:late_lane")
        self.assertEqual(self.sbatches(), [])
        self.assertNotIn("scancel", self.calls())               # no name joins the cancel list before its sbatch
        self.assertFalse((self.d / "ps/eav139-f0-submit.lock").exists())

    def test_an_eav139_f0_job_queued_after_the_start_stops_before_any_sbatch(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QLATE="779|PENDING|eav139_f0s_gpu")
        self.assert_stop(r, "an eav139_f0 job is queued or running (before sbatch)")
        self.assertEqual(self.sbatches(), [])
        self.assertNotIn("scancel", self.calls())

    def test_a_held_submit_lock_stops_the_smoke_and_is_left_in_place(self):
        (self.d / "ps/eav139-f0-submit.lock").mkdir()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, f"the submit lock {self.d}/ps/eav139-f0-submit.lock exists")
        self.assertNotIn("squeue", self.calls())
        self.assertTrue((self.d / "ps/eav139-f0-submit.lock").is_dir())
        r = self.go(M, "postfetch")                              # postfetch submits nothing and takes no lock
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_submit_lock_is_released_after_a_submit_and_after_a_stop(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.d / "ps/eav139-f0-submit.lock").exists())
        self.reset()
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302")
        self.assert_stop(r, "sbatch eav139_f0p_cpu_001")
        self.assertFalse((self.d / "ps/eav139-f0-submit.lock").exists())

    def test_a_job_still_queued_after_the_cancel_is_reported_as_cancel_failed(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302", T_STILLQ="1")
        self.assert_stop(r, "sbatch eav139_f0p_cpu_001")
        self.assertIn("CANCEL FAILED ids=[301]", r.stdout)
        self.assertIn("still queued=[301|eav139_f0p_cpu_000|PENDING|]", (self.pw("submit") / "logs/cancel.txt").read_text())

    def test_a_fill_failure_stops_before_any_sbatch(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SMOKE_SED="s/{PW}/{PWX}/")
        self.assert_stop(r, "fill line 000")
        self.assertEqual(self.sbatches(), [])

    def test_a_bank_verdict_behind_a_linked_directory_stops(self):
        src = self.d / "src"
        bv = src / BANKV_PATH
        link = src / "docs/orchestration/state/zz-link"
        link.symlink_to(os.path.relpath(bv.parent, link.parent))
        rel = f"docs/orchestration/state/zz-link/{bv.name}"
        r = self.go(M, "smoke", f"{rel}:{sha(bv.read_bytes())}", "-", "gpu")
        self.assert_stop(r, f"the bank verdict {rel} is not a regular file committed at M")
        self.assertEqual(self.sbatches(), [])

    def test_a_failed_date_stops_before_any_write(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_DATEFAIL="1")
        self.assert_stop(r, "date gave []")
        self.assertEqual(os.listdir(self.d / "ps"), [])
        self.assertEqual(self.calls(), "")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_DATELIE="1")          # a good-looking stamp, but date failed
        self.assert_stop(r, "date gave [")
        self.assertEqual(os.listdir(self.d / "ps"), [])

    def test_a_date_that_succeeds_with_a_malformed_stamp_stops(self):
        # the status check passes here, so only the stamp's own form can refuse (mutant A6)
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_DATEJUNK="1")
        self.assert_stop(r, "date gave [junk]")
        self.assertEqual(os.listdir(self.d / "ps"), [])
        self.assertEqual(self.calls(), "")

    def test_a_trailing_space_in_a_name_is_kept(self):
        r = self.go(M, "smoke", self.bankv(), "777:other_lane", "gpu", T_QROWS="777|RUNNING|other_lane ")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:other_lane ")
        self.assertEqual(self.sbatches(), [])

    def test_a_leading_space_in_a_name_is_kept(self):
        r = self.go(M, "smoke", self.bankv(), "777:other_lane", "gpu", T_QROWS="777|RUNNING| other_lane")   # read 3 finding 9
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777: other_lane")
        self.assertEqual(self.sbatches(), [])

    def test_a_malformed_queue_id_or_row_stops(self):
        for row in ("888_x|PENDING|arr_lane", "888_[0-4]x|PENDING|arr_lane", " 777|RUNNING|other_lane",
                    "777|running|other_lane", "777|other_lane"):
            r = self.go(M, "smoke", self.bankv(), "888:arr_lane,777:other_lane", "gpu", T_QROWS=row)
            self.assert_stop(r, "squeue printed a row that is not <id>|<state>|<name>| (start)")
            self.assertEqual(self.sbatches(), [])
            self.reset()

    def test_a_queue_row_without_its_end_mark_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QRAW="777|RUNNING|other_lane")
        self.assert_stop(r, "squeue printed a row without its end mark (start): 777")
        self.assertEqual(self.sbatches(), [])

    def test_postfetch_publishes_after_the_tee_ends(self):
        r = self.go(M, "postfetch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.rstrip().splitlines()[-2:],
                         ["RELAYED tee_rc=0", f"POSTFETCH PASS PW={self.pw('postfetch')}"])

    # ---------------------------------------------------------------- arguments and environment
    def test_argument_refusals(self):
        bv = BANKV_PATH + ":" + "0" * 64
        for args, why in (((M,), "mode must be"), ((M, "launch"), "mode must be"), ((M, "postfetch", "x"), "usage"),
                          ((M, "smoke"), "usage"), (("c" * 39, "postfetch"), "M is not 40 hex"),
                          ((M, "smoke", bv), "usage"), ((M, "smoke", bv, "-"), "usage"), ((M, "submit", bv, "-"), "usage"),
                          ((M, "smoke", bv, "-", "gpu", "x"), "usage"),
                          ((M, "smoke", bv, "-", "knl"), "the smoke pool must be cpu or gpu"),
                          ((M, "packsmoke", bv, "-", "GPU"), "the packsmoke pool must be cpu or gpu"),
                          ((M, "submit", bv, "-", "gpu"), "the params are not"),
                          ((M, "submit", bv, "-", "docs/orchestration/state/../x:" + "0" * 64), "the params are not"),
                          ((M, "submit", bv, "-", "/etc/x:" + "0" * 64), "the params are not"),
                          ((M, "smoke", "docs/orchestration/state/../x:" + "0" * 64, "-", "gpu"), "the bank verdict is not"),
                          ((M, "smoke", "/etc/passwd:" + "0" * 64, "-", "gpu"), "the bank verdict is not"),
                          ((M, "smoke", BANKV_PATH + ":" + "0" * 63, "-", "gpu"), "the bank verdict is not"),
                          *(((M, "smoke", bv, x, "gpu"), "EXEMPT is not")
                            for x in ("", "123:x,", ",123:x", "123:x 456:y", "123", "x:abc", "123:x,,456:y", "123_[0-4]:x")),
                          ((M, "smoke", bv, "123:other,456:eav139_b3p", "gpu"), "EXEMPT may not exempt")):
            r = self.go(*args)
            self.assert_stop(r, why)
            self.assertEqual(self.calls(), "")

    def test_a_wrong_bank_verdict_digest_reaches_the_preflight_pin(self):
        r = self.go(M, "smoke", f"{BANKV_PATH}:{'0' * 64}", "-", "gpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)    # the canned preflight; the real one pins it
        self.assertIn(f"--expect-bank-verdict-sha256 {'0' * 64}", self.calls())

    def test_a_missing_bank_verdict_file_stops(self):
        r = self.go(M, "smoke", f"docs/orchestration/state/nope.txt:{'0' * 64}", "-", "gpu")
        self.assert_stop(r, "the bank verdict docs/orchestration/state/nope.txt is not a regular file committed at M")

    def test_dry_run_and_slurm_variables_stop_first(self):
        for env in ({"ENS_DRY_RUN": "1"}, {"SBATCH_ACCOUNT": "x"}, {"SLURM_JOB_ID": "1"}, {"SQUEUE_STATES": "RUNNING"},
                    {"SQUEUE_FORMAT": "%i"}, {"SACCT_FORMAT": "JobID"}, {"SCANCEL_STATE": "RUNNING"}, {"SCONTROL_ALL": "1"}):
            r = self.go(M, "smoke", self.bankv(), "-", "gpu", **env)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(self.calls(), "")


if __name__ == "__main__":
    unittest.main()
