#!/usr/bin/env python3
"""Tests of the F0 launch driver's login step (local; no NERSC). Run: python3 -B tests/test_f0_launch.py [-v]

login_f0.sh runs under bash with fake git, Slurm, iris and lfs. f0_gates.py runs for real for `smoke`, `sbatch` and
`scan` (they read only the committed table and the job script); `postfetch` and `preflight` are canned (they read the
staged root). The clone at M is a snapshot of the BOUND files (plus the bank verdict); a test that needs a resolved
producer patches the snapshot's table and SHA256SUMS and re-fills the login's BOUND block from the patched bytes, so
the login's own `sha256sum -c` still binds what it runs. Each test asserts the exit code, the STOP that fired (its text
names the gate), the calls the fakes record and the files written.
"""
import datetime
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
A, B, D, E, G = "a" * 40, "b" * 40, "d" * 40, "e" * 40, "6" * 40   # G: group f0r4-2's commit (make_src)
PARAMS_PATH = f"{GATES}/tables/zz-step4-params.json"   # a committed params file in the clone snapshot
VERDICT_PATH = f"{GATES}/tables/zz-packsmoke-verdict.json"   # the packed smoke's committed verdict it pins
FETCH_PATH = f"{GATES}/tables/zz-packsmoke-fetch.out"         # the packed smoke's committed fetch the verdict names
FETCHC = "9" * 40                                              # the commit the verdict names for it
TO_FAST = "TO_K=1; TO_Q=10; TO_SB=10"                          # the deadlines in the sandbox (a hung-call test: shorter)
BANKV_PATH = f"{GATES}/README.md"           # any committed state file stands in for the stage's a.out
TS_RE = r"[0-9]{8}T[0-9]{6}Z"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


# ---------------------------------------------------------------- the packed smoke's fetch (read 4 finding 1)
def fetch_text(pool, members, walls, jid="5001", state="COMPLETED", rcs=None, pack_rc=0, fetch_rc=0, error=False,
               pw="eav139-f0-packsmoke-20261217T070000Z", start_members=None):
    """fetch_f0.sh's output for a packed-smoke PW (its section form: header, exactly `bytes` bytes, a newline); the
    gates tests' builder (gates/test_f0_gates.py), copied so the mutant mirror needs no gates test module. The bound line
    is copied from the real packsmoke fetch (packsmoke-run-20261218/fetch-20261218T160255Z s.out:5;
    DIR-RULING-F0-FETCH-REGEX-1218)."""
    t0 = datetime.datetime(2026, 12, 17, 7, 0, 0)
    name = f"eav139_f0k_{pool}"

    def sec(rel, body):
        return f"== FILE {rel} sha256={'0' * 64} bytes={len(body.encode())}\n{body}\n"
    out = [f"host=login01 start=2026-12-17T08:00:00Z PW=/pscratch/sd/j/josephrb/{pw}\n",
           f"== FILE jobids.txt sha256={'1' * 64} lines=1\n{jid} {name}\n\n",
           f"job {jid} {name} bound to this PW (members {' '.join(f'{pool}:{m}' for m in members)})\n",   # fetch_f0.sh:129's form
           f"== sacct {jid}\nJobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
           f"{jid}|{name}|{state}|0:0|x|y|1|nid1||cpu=1\n"]
    sm = " ".join(start_members if start_members is not None else members)
    out.append(sec(f"logs/{name}_{jid}.out", f"host=nid1 node=nid1 job={jid} members={sm} pool={pool} "
                                            f"start={t0:%Y-%m-%dT%H:%M:%SZ}\nmember lines\npack rc={pack_rc} end=x\n"))
    for m in members:
        end = t0 + datetime.timedelta(seconds=walls[m])
        out.append(sec(f"status/member-{pool}-{m}.rc", f"rc={(rcs or {}).get(m, 0)} end={end:%Y-%m-%dT%H:%M:%SZ}\n"))
    if error:
        out.append("FETCH-ERROR job 9 x is not bound to this PW\n")
    out.append(f"end=2026-12-17T08:01:00Z rc={fetch_rc}\n")
    return "".join(out).encode()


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
        names |= {g.packsmoke_lines(t, "gpu")["name"]}            # packs are gpu only (DIR-RULING-F0-CPU-LEG-POOL-1217)
        self.assertEqual(names, {"eav139_f0s_cpu", "eav139_f0s_gpu", "eav139_f0k_gpu"})
        text = (LAUNCH / "login_f0.sh").read_text()
        self.assertIn("NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'", text)
        rx = re.compile(r"^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$")
        for n in [*names, "eav139_f0p_gpu_000", "eav139_f0p_gpu_110"]:
            self.assertTrue(rx.fullmatch(n), n)
        for n in ("eav139_f0p_gpu_1", "eav139_f0s_knl", "eav139_f0x_cpu", "eav139_f0s_cpu ", "eav139_potread"):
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
  merge-base) [ -n "${{T_NOTANC:-}}" ] && exit 1 ;;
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
                                  f'[ -n "${{T_F0P:-}}" ] && echo "8|eav139_f0p_gpu_000|COMPLETED"; exit 0')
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
case "$feat:$q" in cpu:regular) q=regular_1 ;; gpu:*) q=gpu_$q ;; esac   # the receipts' read-back forms
echo "JobId=$id JobName=$name Account=$acct QOS=$q JobState=PENDING Reason=$why NumNodes=$nn TimeLimit=$tl Features=$feat" > {self.d}/job.$id
echo "$id|$name|PENDING|" > {self.d}/q.$id
[ -n "${{T_SBHANG:-}}" ] && [ "$id" = "$T_SBHANG" ] && {{ echo $$ > {self.d}/hung.pid; trap '' TERM; exec sleep 60; }}
[ -n "${{T_SBWRONG:-}}" ] && [ "$id" = "${{T_SBWRONG%%:*}}" ] && {{ echo "${{T_SBWRONG#*:}}"; exit 0; }}   # another job's id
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
                               '[ -n "${T_PLANSED:-}" ] && [[ "${@: -1}" == */job/sbatch_f0_pack.sh ]] && '
                               '{ f=${@: -1}; f=${f%/*}/plan.json; chmod u+w "$f"; sed -i "$T_PLANSED" "$f"; }\n'
                               '[ -n "${T_TSVSED:-}" ] && [[ "${@: -1}" == */job/sbatch_f0_pack.sh ]] && '
                               '{ f=${@: -1}; f=${f%/*}/jobs.tsv; chmod u+w "$f"; sed -i "$T_TSVSED" "$f"; }\n'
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

    TO = TO_FAST

    def make_src(self, producers, extra_sums=(), params=None, verdict=None, fetch=None, raw=False):
        """The clone's snapshot: the BOUND files and the bank verdict, with the table's producer map patched, and the
        login rewritten for this sandbox with its BOUND block filled from the snapshot's bytes. The map is keyed by
        producer group (DIR-RULING-F0R4-TWO-PRODUCERS-1217); a class key "f0r4" is shorthand for the two f0r4 groups:
        f0r4-1 (the smoke's group) gets its value, f0r4-2 gets G when the value is a commit (else the same value).
        raw=True writes the map as given."""
        if not raw and "f0r4" in producers:
            producers = dict(producers)
            v = producers.pop("f0r4")
            producers["f0r4-1"] = v
            producers["f0r4-2"] = G if isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v) else v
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
        if fetch is not None:
            (src / FETCH_PATH).write_bytes(fetch)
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
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy"),
                         ("TO_K=5; TO_Q=20; TO_SB=60", self.TO)):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        self.script = self.d / "login.sh"
        self.script.write_text(text)

    def tearDown(self):
        shutil.rmtree(self.d)

    def bankv(self):
        return f"{BANKV_PATH}:{sha((REPO / BANKV_PATH).read_bytes())}"

    PARAMS = {"schema": "f0-step4-params/2", "pool": "gpu", "pack": 2, "time_limit": "01:30:00", "need_kib": 1048576,
              "smoke_verdict": VERDICT_PATH}

    WALL = 600

    def members(self, pool="gpu"):
        sys.path.insert(0, str(REPO / GATES))
        import f0_gates as g
        return g.packsmoke_lines(json.loads((REPO / TABLE).read_text()), pool)["members"]

    def verdict(self, pool="gpu", wall=None):
        ms = self.members(pool)
        return {"schema": "f0-packsmoke-verdict/1", "verdict": "PASS", "pool": pool, "pack": len(ms), "members": ms,
                "walls_s": {m: wall or self.WALL for m in ms}, "fetch": f"{FETCHC}:{FETCH_PATH}"}

    def fetch(self, pool="gpu", wall=None, **kw):
        """fetch_f0.sh's output for the packed smoke (the gates tests' builder): every member rc 0 after `wall` s."""
        ms = self.members(pool)
        return fetch_text(pool, ms, {m: wall or self.WALL for m in ms}, **kw)

    def submit_src(self, verdict=None, fetch=None, **kw):
        """All four classes resolved (distinct commits), a committed packed-smoke verdict, the fetch it names and the
        params pinning it; returns the params' REPOPATH:SHA."""
        v = json.dumps(verdict or self.verdict()).encode()
        p = {**self.PARAMS, "smoke_verdict_sha256": sha(v), **kw}
        self.make_src({"f0r1": A, "f0r2": D, "f0r3": E, "f0r4": B}, params=p, verdict=json.loads(v),
                      fetch=self.fetch() if fetch is None else fetch)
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
        for pool, acct, extra in (("gpu", "m3246_g", "--gpus-per-node=4 "), ("cpu", "m3246_g", "--gpus-per-node=4 ")):
            r = self.go(M, "smoke", self.bankv(), "-", pool)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            pw = self.pw("smoke")
            (sb,) = self.sbatches()
            job = f"{pw}/job/sbatch_f0_member.sh {pw} {M} {B} f4_genie_cv_half_s970000"
            self.assertEqual(sb, f"sbatch --parsable --hold -A {acct} -C gpu -q debug -t 00:15:00 -N 1 --exclusive "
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
        self.assertNotIn(f"producer-{G}", self.calls())                  # nor the other f0r4 group's
        self.assertTrue(all(f" {B} f4_genie_cv_half_s970000 " in s for s in self.sbatches()))

    def test_smoke_stops_when_the_smoke_class_has_no_producer_even_if_others_do(self):
        self.make_src({"f0r1": A, "f0r2": A, "f0r3": A, "f0r4": None})
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, "the producer binding")
        self.assertIn("group f0r4-1 has no producer commit", r.stdout + r.stderr)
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
        for pm in ({"f0r1": None, "f0r2": None, "f0r3": None, "f0r4": B},           # the class-keyed (/1) map
                   {"f0r1": None, "f0r2": None, "f0r3": None, "f0r4-1": B},         # one f0r4 group missing
                   {"f0r1": None, "f0r2": None, "f0r3": None, "f0r4-1": B, "f0r4-2": G, "f0r4-3": G}):
            self.make_src(pm, raw=True)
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
        self.assert_stop(r, "normalise the smoke lines")
        self.assertIn("eav139_f0s_gpu: the job script is not right after -J and -o", r.stdout)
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
        self.assert_stop(r, "squeue failed or timed out (start)")

    def test_only_the_gpu_balance_is_gated(self):
        # DIR-RULING-F0-CPU-LEG-POOL-1217: both legs run on a GPU node under m3246_g; m3246 CPU is never read
        for pool in ("cpu", "gpu"):
            r = self.go(M, "smoke", self.bankv(), "-", pool, T_GUSED="999.6")
            self.assert_stop(r, "iris: this smoke's 900/3600 node-h is above half the m3246_g balance")
            self.assertEqual(self.sbatches(), [])
            self.reset()
            r = self.go(M, "smoke", self.bankv(), "-", pool, T_CUSED="999.6")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("m3246 balance", r.stdout)
            self.reset()

    def test_the_balance_boundary_is_exact(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_GUSED="999.5")      # balance 0.5: 0.25 is exactly half
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_pscratch_headroom_is_gated(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QUOTA="20000000")
        self.assert_stop(r, "pscratch headroom")
        self.assertEqual(self.sbatches(), [])

    def test_the_packsmoke_need_covers_its_two_members(self):
        need = 10485760 * 3                                    # read 3 finding 12: the deploy + 2 members, 10 GiB each
        r = self.go(M, "packsmoke", self.bankv(), "-", "gpu", T_QUOTA=str(1000 + need - 1))
        self.assert_stop(r, f"pscratch headroom {need - 1} KiB is under {need}")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "packsmoke", self.bankv(), "-", "gpu", T_QUOTA=str(1000 + need))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_cpu_packsmoke_is_refused_before_any_sbatch(self):
        r = self.go(M, "packsmoke", self.bankv(), "-", "cpu")     # DIR-RULING-F0-CPU-LEG-POOL-1217
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("GPU nodes only", r.stdout + r.stderr)
        self.assertEqual(self.sbatches(), [])

    def test_a_malformed_quota_row_stops(self):
        for raw in ("      /pscratch 1000  30000000junk 32212254720 - 1 0 0 -",     # read 3: awk coerced the junk
                    "      /pscratch 1000  30000000 32212254720 - 1 0 0",           # eight fields
                    "      /pscratch 1000  30000000 32212254720 - 1 0 0 -\\n      /pscratch 1 30000000 3 - 1 0 0 -",
                    "      /home 1000  30000000 32212254720 - 1 0 0 -",
                    "      /pscratch 10x0  30000000 32212254720 - 1 0 0 -",
                    # read 4 finding 10: every field read, in the receipt's shape
                    "      /pscratch 1000  21474836480 3221225472x - 1  10000000 11000000       -",   # hard limit
                    "      /pscratch 1000  21474836480 32212254720 - 1  1e7 11000000       -",        # file quota
                    "      /pscratch 1000  21474836480 32212254720 - 1x  10000000 11000000       -",  # files
                    "      /pscratch 1000  21474836480 32212254720 - 1  10000000 11000000       ?",   # grace
                    "      /pscratch 1000  21474836480 32212254720 ? 1  10000000 11000000       -",   # grace
                    "      /pscratch 1000  21474836480 32212254720 - 1  10000000 11000000 - -"):  # ten fields
            r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_LFSRAW=raw)
            self.assert_stop(r, "could not read the pscratch quota")
            self.assertEqual(self.sbatches(), [])
            self.reset()
        for raw in ("      /pscratch 1000  21474836480 21474836479 - 1  10000000 11000000       -",
                    "      /pscratch 1000  21474836480 32212254720 - 1  10000000 9999999       -"):
            r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_LFSRAW=raw)
            self.assert_stop(r, "the pscratch quota row's hard limits")
            self.reset()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu",
                    T_LFSRAW="      /pscratch 1000*  21474836480 32212254720 6d23h 5*  10000000 11000000       2d")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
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
        # per producer GROUP (DIR-RULING-F0R4-TWO-PRODUCERS-1217): f0r1 60 packs of 2, f0r2 10, f0r3 1, f0r4-1 8,
        # f0r4-2 32 = 111 jobs; every line on a GPU node under m3246_g (DIR-RULING-F0-CPU-LEG-POOL-1217)
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pw = self.pw("submit")
        sbs = self.sbatches()
        self.assertEqual(len(sbs), 111)
        pcs = {"f0r1": A, "f0r2": D, "f0r3": E, "f0r4-1": B, "f0r4-2": G}
        for pc in pcs.values():
            self.assertIn(f"worktree {pw}/deploy/producer-{pc} {pc}", self.calls())
        t = json.loads((REPO / TABLE).read_text())
        pkof = {m["name"]: m["pkey"] for m in t["members"]}
        rows = [l.split("\t") for l in (pw / "job/jobs.tsv").read_text().splitlines()]
        self.assertEqual([k for k, _, _, _ in rows], [f"{i:03d}" for i in range(111)])
        self.assertEqual(sorted({pk for _, _, _, pk in rows}), sorted(pcs))
        members = []
        for (k, name, cls, pk), sb in zip(rows, sbs):
            self.assertEqual(name, f"eav139_f0p_gpu_{k}")
            self.assertTrue(pk == cls or pk.startswith(cls + "-"), (cls, pk))
            a = sb.split()
            self.assertEqual(a[a.index("-J") + 1], name)
            self.assertEqual(a[a.index("-q") + 1], "regular")
            self.assertEqual(a[a.index("-t") + 1], "01:30:00")
            self.assertEqual((a[a.index("-A") + 1], a[a.index("-C") + 1]), ("m3246_g", "gpu"))
            self.assertIn("--gpus-per-node=4", a)
            i = a.index(f"{pw}/job/sbatch_f0_pack.sh")
            self.assertEqual(a[i + 1:i + 5], [str(pw), M, pcs[pk], "gpu"])
            self.assertTrue(1 <= len(a[i + 5:]) <= 2)
            self.assertEqual({pkof[n] for n in a[i + 5:]}, {pk})          # a pack never mixes groups
            members += a[i + 5:]
        self.assertEqual(len(members), 222)
        self.assertEqual(len(set(members)), 222)
        ids = (pw / "jobids.txt").read_text().splitlines()
        self.assertEqual(ids, [f"{301 + i} eav139_f0p_gpu_{i:03d}" for i in range(111)])
        self.assertIn("SUBMITTED mode=submit pool=gpu jobs=111 first=301 last=411 ", r.stdout)
        self.assertIn("m3246_g balance_node_h=1000 - 100 this=599400/3600", r.stdout)    # 111 x 5400 s, exactly
        self.assertIn("scontrol release " + ",".join(str(301 + i) for i in range(111)) + "\n", self.calls())
        c = self.calls().splitlines()
        self.assertGreater(c.index("scontrol release " + ",".join(str(301 + i) for i in range(111))),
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
        r = self.go(M, "submit", self.bankv(), "-", pv, T_GUSED="900")   # balance 100: 166.5 node-h is above half
        self.assert_stop(r, "iris: this submit's 599400/3600 node-h is above half the m3246_g balance")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_QUOTA=str(1000 + 1048575))   # headroom 1 KiB short
        self.assert_stop(r, "pscratch headroom 1048575 KiB is under 1048576")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        v = self.verdict()
        self.make_src({"f0r1": A, "f0r2": D, "f0r3": None, "f0r4": B}, verdict=v, fetch=self.fetch(),   # f0r3: none
                      params={**self.PARAMS, "smoke_verdict_sha256": sha(json.dumps(v).encode())})
        pv = f"{PARAMS_PATH}:{sha((self.d / 'src' / PARAMS_PATH).read_bytes())}"
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "f0_gates.py production")
        self.assertIn("no producer commit", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_submit_refuses_a_line_whose_producer_is_not_its_classs(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED=f"s/{D}/{E}/g")
        self.assert_stop(r, "line 060's producer commit is not group f0r2's")   # f0r1: 60 packs of 2, then f0r2

    def test_submit_refuses_a_line_bound_to_the_other_f0r4_groups_producer(self):
        pv = self.submit_src()                     # f0r4-1's lines are 071..078; give them f0r4-2's commit
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED=f"s/{B}/{G}/g")
        self.assert_stop(r, "line 071's producer commit is not group f0r4-1's")
        self.assertEqual(self.sbatches(), [])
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
        self.assert_stop(r, "sbatch eav139_f0p_gpu_001")
        c = self.calls()
        self.assertIn("squeue -u josephrb -h -o %i|%j|%T| -n eav139_f0p_gpu_000,eav139_f0p_gpu_001\n", c)
        self.assertEqual([l for l in c.splitlines() if l.startswith("scancel")], ["scancel 301"])   # ONE scancel
        self.assertNotIn("scontrol release", c)
        # a failed sbatch is ambiguous (read 4 finding 4): the cancel ran, and the lock stays UNRESOLVED
        self.assertIn("CANCEL FAILED ids=[301] names=[eav139_f0p_gpu_000 eav139_f0p_gpu_001] still queued=[] ambiguous=[1]",
                      (self.pw("submit") / "logs/cancel.txt").read_text())
        self.assertTrue(self.unresolved().is_file())

    def test_a_job_whose_sbatch_reply_was_lost_is_found_by_name_and_cancelled(self):
        pv = self.submit_src()                                   # read 3 finding 4: 302 is queued, its id never printed
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBLOST="302")
        self.assert_stop(r, "sbatch eav139_f0p_gpu_001")
        c = self.calls()
        self.assertEqual([l for l in c.splitlines() if l.startswith("scancel")], ["scancel 301 302"])
        self.assertEqual(len([l for l in c.splitlines() if l.startswith(("squeue -u", "scancel"))]), 3)   # bounded
        self.assertIn("ids=[301 302]", (self.pw("submit") / "logs/cancel.txt").read_text())
        self.assertIn("ambiguous=[1]", self.unresolved().read_text())    # read 4 finding 4: a late arrival is possible
        self.assertIn("intent eav139_f0p_gpu_001", (self.pw("submit") / "logs/submit-journal.txt").read_text())
        self.assertEqual((self.pw("submit") / "jobids.txt").read_text(), "301 eav139_f0p_gpu_000\n")

    def test_a_read_back_on_the_wrong_account_stops_and_cancels_every_job(self):
        pv = self.submit_src()
        (self.d / "edit.302").write_text("s/Account=m3246_g/Account=m3246/\n")      # the CPU account
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "job 302 is not eav139_f0p_gpu_001 on m3246_g")
        self.assertIn("scancel " + " ".join(str(301 + i) for i in range(111)) + "\n", self.calls())
        self.assertNotIn("scontrol release", self.calls())      # held until every read-back passes (read 3 finding 2)

    def test_a_read_back_not_held_or_of_another_id_or_a_gpu_qos_on_cpu_stops_before_the_release(self):
        pv = self.submit_src()
        for edit, why in (("s/Reason=JobHeldUser/Reason=Priority/", "job 303 is not pending and held"),
                          ("s/JobState=PENDING/JobState=RUNNING/", "job 303 is not pending and held"),
                          ("s/^JobId=303 /JobId=3031 /", "job 303's record is not JobId=303"),
                          ("s/QOS=gpu_regular/QOS=regular_1/", "job 303's QOS is not regular for the gpu pool")):
            self.reset()
            (self.d / "edit.303").write_text(edit + "\n")
            r = self.go(M, "submit", self.bankv(), "-", pv)
            self.assert_stop(r, why)
            self.assertNotIn("scontrol release", self.calls())
            self.assertIn("scancel " + " ".join(str(301 + i) for i in range(111)) + "\n", self.calls())
        self.reset()
        (self.d / "edit.301").write_text("s/QOS=debug/QOS=gpu_debug/\n")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")        # the gpu pool's own QOS form passes
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_failed_release_stops_and_cancels(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_RELRC="1")
        self.assert_stop(r, "scontrol release of the 1 held jobs")
        self.assertIn("scancel 301\n", self.calls())

    def unresolved(self):
        return self.d / "ps/eav139-f0-submit.lock/UNRESOLVED"

    def test_a_failed_name_lookup_cancels_nothing_and_leaves_the_unresolved_lock(self):
        # read 4 finding 3 (the director, 2026-12-16: an id not under this run's names is never cancelled): with no
        # lookup, no id is shown under this run's names, so none is sent to scancel; the lock stays UNRESOLVED
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302", T_SQN_RC="1")
        self.assert_stop(r, "sbatch eav139_f0p_gpu_001")
        self.assertEqual([l for l in self.calls().splitlines() if l.startswith("scancel")], [])
        self.assertIn("CANCEL FAILED ids=[]", r.stdout)
        self.assertIn("queue after=[(squeue failed)]", r.stdout)
        self.assertIn("CANCEL FAILED", self.unresolved().read_text())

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
        self.assert_stop(r, "sacct shows an eav139_f0p_ job in 14 days: 8|eav139_f0p_gpu_000|COMPLETED")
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
                          ("s/QOS=gpu_debug/QOS=gpu_regular/", "QOS is not debug")):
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
        pv = self.submit_src()                       # a STOP after the sbatches whose cancel is clean
        (self.d / "edit.302").write_text("s/Account=m3246_g/Account=m9999/\n")
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "job 302 is not eav139_f0p_gpu_001 on m3246_g")
        self.assertIn("cancelled ids=[", r.stdout)
        self.assertFalse((self.d / "ps/eav139-f0-submit.lock").exists())

    def test_a_job_still_queued_after_the_cancel_is_reported_as_cancel_failed(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SBFAIL="302", T_STILLQ="1")
        self.assert_stop(r, "sbatch eav139_f0p_gpu_001")
        self.assertIn("CANCEL FAILED ids=[301]", r.stdout)
        self.assertIn("still queued=[301|eav139_f0p_gpu_000|PENDING|]", (self.pw("submit") / "logs/cancel.txt").read_text())

    def test_a_fill_failure_stops_before_any_sbatch(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SMOKE_SED='s/"--exclusive"/"--exclusive{X}"/')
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
                    "888_[,%-]|PENDING|arr_lane", "888_[1-]|PENDING|arr_lane", "888_[1,,2]|PENDING|arr_lane",   # read 4 f. 9
                    "777|running|other_lane", "777|other_lane"):
            r = self.go(M, "smoke", self.bankv(), "888:arr_lane,777:other_lane", "gpu", T_QROWS=row)
            self.assert_stop(r, "squeue printed a row that is not <id>|<state>|<name>| (start)")
            self.assertEqual(self.sbatches(), [])
            self.reset()

    def test_a_queue_row_without_its_end_mark_stops(self):
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_QRAW="777|RUNNING|other_lane")
        self.assert_stop(r, "squeue printed a row without its end mark (start): 777")
        self.assertEqual(self.sbatches(), [])

    # ---------------------------------------------------------------- read 4
    def test_a_plan_job_named_for_another_pool_stops_before_any_sbatch(self):
        # the name rule per mode: a plan whose name and -J agree, but name the other pool, STOPs (S9)
        r = self.go(M, "packsmoke", self.bankv(), "-", "gpu", T_SMOKE_SED="s/eav139_f0k_gpu/eav139_f0k_cpu/g")
        self.assert_stop(r, "job 000's name [eav139_f0k_cpu] is not this mode's")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED="s/eav139_f0p_gpu_/eav139_f0p_cpu_/g")
        self.assert_stop(r, "job 000's name [eav139_f0p_cpu_000] is not this mode's")
        self.assertEqual(self.sbatches(), [])

    def test_a_well_formed_array_suffix_inherits_its_base_exemption(self):
        for row in ("888_[1-3,5%2]|PENDING|arr_lane", "888_[0]|PENDING|arr_lane", "888_7|RUNNING|arr_lane"):
            r = self.go(M, "smoke", self.bankv(), "888:arr_lane", "gpu", T_QROWS=row)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.reset()

    def test_production_refuses_a_packed_smoke_fetch_that_did_not_complete_or_pass(self):
        # read 4 finding 1 (B1): the walls come from the committed fetch the verdict names, and only from a pass
        ms = self.members()
        for kw, why in (({"state": "FAILED"}, "sacct"), ({"state": "TIMEOUT"}, "sacct"),
                        ({"rcs": {ms[1]: 3}}, f"member {ms[1]}'s status"), ({"pack_rc": 1}, "pack"),
                        ({"fetch_rc": 3}, "rc=0"), ({"error": True}, "FETCH-ERROR")):
            self.reset()
            pv = self.submit_src(fetch=self.fetch(**kw))
            r = self.go(M, "submit", self.bankv(), "-", pv)
            self.assert_stop(r, "f0_gates.py production")
            self.assertIn("REFUSED", r.stdout)
            self.assertIn(why, r.stdout)
            self.assertEqual(self.sbatches(), [])
        self.reset()                                   # the verdict declares walls its fetch does not measure
        pv = self.submit_src(fetch=self.fetch(wall=599))
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assert_stop(r, "f0_gates.py production")
        self.assertIn("are not the ones its fetch measures", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_production_reads_the_fetch_as_a_blob_of_an_ancestor_of_m(self):
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_UNCOMMITTED=FETCH_PATH)
        self.assert_stop(r, f"the smoke verdict's fetch {FETCH_PATH} is not a regular file committed at {FETCHC}")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_NOTANC="1")
        self.assert_stop(r, f"the smoke verdict's fetch commit {FETCHC} is not an ancestor of M")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"git -C {self.pw('submit')}/deploy/wrapper cat-file blob {FETCHC}:{FETCH_PATH}", self.calls())
        self.assertEqual((self.pw("submit") / "job/smoke-fetch.out").read_bytes(), self.fetch())

    def test_a_plan_line_without_its_hold_refuses_before_any_sbatch(self):
        # read 4 finding 2 (B2): f0_gates.py sbatch allows --hold, it does not require it; the plan check does
        for mode, arg in (("smoke", "gpu"), ("packsmoke", "gpu")):
            r = self.go(M, mode, self.bankv(), "-", arg, T_SMOKE_SED='s/"--hold",//')
            self.assert_stop(r, f"normalise the {mode} lines")
            self.assertIn("not a held sbatch", r.stdout)
            self.assertEqual(self.sbatches(), [])
            self.reset()
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED='s/"--hold",//')
        self.assert_stop(r, "normalise the submit lines")
        self.assertIn("eav139_f0p_gpu_000: not a held sbatch", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_a_member_not_in_the_plan_refuses_before_any_sbatch(self):
        # read 4 finding 2 (B2): a same-class swap (job 000's first member replaced by job 001's first), before the
        # plan's hash (the coverage check) and after it (the in-memory sha256)
        t = json.loads((REPO / TABLE).read_text())
        f1 = sorted(m["name"] for m in t["members"] if m["class"] == "f0r1")
        swap = f's/"{f1[0]}"/"{f1[2]}"/'
        pv = self.submit_src()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_SMOKE_SED=swap)
        self.assert_stop(r, "normalise the submit lines")
        self.assertIn("the plan does not run every table member exactly once", r.stdout)
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_PLANSED=swap)
        self.assert_stop(r, "fill line 000")
        self.assertIn("the plan is not the bytes f0_gates.py printed", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_an_id_not_under_this_runs_names_is_never_cancelled(self):
        # read 4 finding 3 (B3): sbatch replies another lane's id 777 (its job queued under its own name); 301, ours,
        # is cancelled by name; 777 never reaches scancel, and the lock stays UNRESOLVED
        (self.d / "q.777").write_text("777|cov2d_other|PENDING|\n")
        (self.d / "job.777").write_text("JobId=777 JobName=cov2d_other Account=m3246 QOS=regular_1 JobState=PENDING "
                                        "Reason=Priority NumNodes=1 TimeLimit=02:00:00 Features=cpu\n")
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SBWRONG="301:777")
        self.assert_stop(r, "job 777")
        sc = [l for l in self.calls().splitlines() if l.startswith("scancel")]
        self.assertEqual(sc, ["scancel 301"])
        self.assertIn("recorded id 777 is not queued under this run's names: never cancelled", r.stdout)
        self.assertTrue((self.d / "q.777").exists())
        self.assertTrue(self.unresolved().is_file())

    def test_a_hung_sbatch_is_killed_and_leaves_the_unresolved_lock(self):
        # read 4 finding 4 (B4): the reply never comes and the call ignores TERM; -k kills it, the cancel runs, and
        # the lock stays with UNRESOLVED in it, so the next run STOPs on it
        import time
        self.TO = "TO_K=1; TO_Q=2; TO_SB=2"
        self.make_src({"f0r1": None, "f0r2": None, "f0r3": None, "f0r4": B})
        t0 = time.monotonic()
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SBHANG="301")
        self.assertLess(time.monotonic() - t0, 30)
        self.assert_stop(r, "sbatch eav139_f0s_gpu failed or timed out (its job may exist)")
        pid = int((self.d / "hung.pid").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)
        self.assertEqual([l for l in self.calls().splitlines() if l.startswith("scancel")], ["scancel 301"])
        self.assertIn("ambiguous=[1]", self.unresolved().read_text())
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assert_stop(r, f"the submit lock {self.d}/ps/eav139-f0-submit.lock exists")
        self.assertIn("if it holds UNRESOLVED", r.stdout)

    def test_a_read_back_with_a_field_twice_stops(self):
        # read 4 finding 5: one value per gated field (a contradictory record, or the field's text inside another)
        for edit, f in (("s/TimeLimit=00:15:00/TimeLimit=09:00:00/; s/$/ TimeLimit=00:15:00/", "TimeLimit"),
                        ("s/$/ Comment=x QOS=gpu_debug/", "QOS"), ("s/$/ Reason=JobHeldUser/", "Reason"),
                        ("s/$/ Account=m3246_g/", "Account")):
            self.reset()
            (self.d / "edit.301").write_text(edit + "\n")
            r = self.go(M, "smoke", self.bankv(), "-", "gpu")
            self.assert_stop(r, f"job 301's record has 2 {f}= fields, not one")
            self.assertNotIn("scontrol release", self.calls())

    def test_the_cpu_leg_reads_back_on_the_gpu_account_and_qos(self):
        # DIR-RULING-F0-CPU-LEG-POOL-1217: the CPU-code leg runs on a GPU node under m3246_g, so its read-back is the
        # gpu account and the gpu QOS form; the CPU account or a CPU QOS form is refused before the release
        r = self.go(M, "smoke", self.bankv(), "-", "cpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Account=m3246_g QOS=gpu_debug", r.stdout)
        for edit, why in (("s/Account=m3246_g/Account=m3246/", "job 301 is not eav139_f0s_cpu on m3246_g"),
                          ("s/QOS=gpu_debug/QOS=debug_1/", "job 301's QOS is not debug for the cpu pool")):
            self.reset()
            (self.d / "edit.301").write_text(edit + "\n")
            r = self.go(M, "smoke", self.bankv(), "-", "cpu")
            self.assert_stop(r, why)
            self.assertNotIn("scontrol release", self.calls())

    def test_a_repeated_or_skipped_jobs_tsv_row_stops_before_any_sbatch(self):
        # read 1 of 7aef9bc9, finding 2: a row's key must be its position, so no pack is submitted twice
        pv = self.submit_src()
        for sed, why in (("1p", "jobs.tsv row 000 is not row 1"), ("2s/^001\t/000\t/", "jobs.tsv row 000 is not row 1"),
                         ("2d", "jobs.tsv row 002 is not row 1")):
            with self.subTest(sed=sed):
                self.reset()
                r = self.go(M, "submit", self.bankv(), "-", pv, T_TSVSED=sed)
                self.assert_stop(r, why)
                self.assertEqual(self.sbatches(), [])

    def test_the_node_features_are_read_back_and_gated(self):
        # read 1 of 7aef9bc9, finding 8: Features is one field, a GPU-node form a committed receipt shows
        for edit in ("", "s/Features=gpu/Features=gpu\\&a100/"):
            with self.subTest(edit=edit):
                self.reset()
                (self.d / "edit.301").write_text(edit + "\n")
                r = self.go(M, "smoke", self.bankv(), "-", "cpu")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for edit in ("s/Features=gpu/Features=cpu/", "s/Features=gpu/Features=/", "s/Features=gpu/Features=gpu\\&cpu/",
                     "s/Features=gpu/Features=a100\\&gpu/", "s/Features=gpu/Features=(null)/", "s/ Features=gpu//",
                     "s/$/ Features=gpu/"):
            with self.subTest(edit=edit):
                self.reset()
                (self.d / "edit.301").write_text(edit + "\n")
                r = self.go(M, "smoke", self.bankv(), "-", "gpu")
                self.assert_stop(r, "job 301's Features is not one gpu node feature")
                self.assertNotIn("scontrol release", self.calls())

    def test_a_qos_without_the_gpu_prefix_stops(self):
        # read 1 of 7aef9bc9, finding 8: every F0 job is on a GPU node, so its QOS reads back as gpu_<qos>
        for pool in ("cpu", "gpu"):
            with self.subTest(pool=pool):
                self.reset()
                (self.d / "edit.301").write_text("s/QOS=gpu_debug/QOS=debug/\n")
                r = self.go(M, "smoke", self.bankv(), "-", pool)
                self.assert_stop(r, f"job 301's QOS is not debug for the {pool} pool")
        self.reset()
        (self.d / "edit.303").write_text("s/QOS=gpu_regular/QOS=regular/\n")
        r = self.go(M, "submit", self.bankv(), "-", self.submit_src())
        self.assert_stop(r, "job 303's QOS is not regular for the gpu pool")

    def test_a_gpu_qos_with_a_numbered_suffix_stops(self):
        # the gpu QOS form is exactly gpu_<qos>: a suffixed form (the CPU partition's regular_1 style on the gpu prefix)
        # is not one F0 asked for and stops before the release (mutant R7)
        for pool in ("cpu", "gpu"):
            with self.subTest(pool=pool):
                self.reset()
                (self.d / "edit.301").write_text("s/QOS=gpu_debug/QOS=gpu_debug_1/\n")
                r = self.go(M, "smoke", self.bankv(), "-", pool)
                self.assert_stop(r, f"job 301's QOS is not debug for the {pool} pool")
                self.assertNotIn("scontrol release", self.calls())
        self.reset()
        (self.d / "edit.303").write_text("s/QOS=gpu_regular/QOS=gpu_regular_1/\n")
        r = self.go(M, "submit", self.bankv(), "-", self.submit_src())
        self.assert_stop(r, "job 303's QOS is not regular for the gpu pool")
        self.assertNotIn("scontrol release", self.calls())

    def test_every_submitted_job_is_reported_for_the_submission_log(self):
        # DIR-RULING-EAV139-LOG-POT-1218: one EAV139-LOG line per job, the moment sbatch returns its id
        r = self.go(M, "smoke", self.bankv(), "-", "gpu")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("EAV139-LOG")],
                         ["EAV139-LOG 301 900 eav139_f0s_gpu"])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", self.submit_src())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("EAV139-LOG")],
                         [f"EAV139-LOG {301 + i} 5400 eav139_f0p_gpu_{i:03d}" for i in range(111)])

    def test_a_job_whose_sbatch_reply_was_lost_is_still_reported(self):
        # sbatch exits 1 after Slurm queued the job: cancel_all finds it by name, cancels it and reports it for the log
        r = self.go(M, "smoke", self.bankv(), "-", "gpu", T_SBLOST="301")
        self.assert_stop(r, "sbatch eav139_f0s_gpu failed")
        self.assertIn("EAV139-LOG 301 900 eav139_f0s_gpu", r.stdout.splitlines())

    def test_postfetch_needs_every_reference(self):
        # read 1 of 7aef9bc9, finding 7: a PASS over fewer than the 222 references stops
        for n in (221, 223, 1):
            with self.subTest(n=n):
                self.reset()
                r = self.go(M, "postfetch", T_PF_OUT=f'{{"postfetch": "PASS", "n": {n}, "failed": 0}}')
                self.assert_stop(r, "postfetch did not PASS")

    def test_the_login_python_refuses_to_run_without_asserts(self):
        # read 1 of 7aef9bc9, finding 9: PLANPY and pmap hold their checks as asserts; under -O they must refuse
        src = (LAUNCH / "login_f0.sh").read_text()
        for start in ("PLANPY='", "pmap=$(\"$PYL\" -I -B -c '"):
            with self.subTest(block=start[:6]):
                body = src[src.index(start) + len(start):]
                body = body[:body.index("'")]
                r = subprocess.run([sys.executable, "-I", "-O", "-c", body, "x"], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("STOP python is running with assertions disabled", r.stderr)

    def test_the_production_balance_boundary_is_exact(self):
        # read 4 finding 12: 111 jobs x 0:16 = 106560/3600 = 29.6 node-h; balance 59.1999 halves to under it, 59.2 to it
        pv = self.submit_src(time_limit="00:16:00")
        r = self.go(M, "submit", self.bankv(), "-", pv, T_GUSED="0", T_GALLOC="59.1999")
        self.assert_stop(r, "iris: this submit's 106560/3600 node-h is above half the m3246_g balance [59.1999 - 0]")
        self.assertEqual(self.sbatches(), [])
        self.reset()
        r = self.go(M, "submit", self.bankv(), "-", pv, T_GUSED="0", T_GALLOC="59.2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.sbatches()), 111)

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
