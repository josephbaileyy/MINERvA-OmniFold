#!/usr/bin/env python3
"""Mutants of the E witness DRIVER (connect_e_witness.sh, login_e_witness.sh, fetch_e_witness.sh, make_ew_fleet.py), on
a COPY: one shared clone (``git clone --shared --no-checkout``) of a committed head in a private temporary directory,
sparse-checked-out to this package, the two compare modules, fleet-power/, login-pins.txt and the two .gitignore files
the receipt-name tests read, never the live tree (the form of fs4-t0-fleet's mutants_t0_fleet.py and this package's
mutants_e_witness.py).

    python3 -B mutants_ew_fleet.py --head SHA [--only ID,...] [--baseline-only]
    python3 -B mutants_ew_fleet.py --validate      (each mutant's texts occur exactly once in the live files; no tests)

Run it with the fleet interpreter (/home/agent/miniconda3/bin/python3), never the bare python3.

Each mutant edits one of the four files in the clone, regenerates the package there (``make_ew_fleet.py``, so a changed
login or fetch reaches the launcher's SL_SHA/SF_SHA and only behaviour can kill it) and runs test_ew_fleet.py. The
baseline (no mutant) must pass first. A mutant is KILLED when the tests fail, INVALID when one of its texts does not
occur exactly once or the generator refuses, UNDONE when the regenerated target is its bytes at the head again (the
generator rewrote the mutation away, so the tests saw nothing), TIMEOUT when the tests outrun TEST_TIMEOUT (re-run it
alone; not counted), and SURVIVED when the tests pass. Exit 0 only if every mutant is killed; 2 on a failed or BAD
baseline; 3 otherwise.

The baseline is BAD (DIR-RULING-POWER-SKIP-20261214) when the direct run of test_ew_fleet.py runs a different number of
tests than unittest's loader finds, when the clone's skips (test id and reason) differ from the live tree's, when any
test skips on the fleet power predicate, or, on Linux, when any test skips at all (the Login and Fetch classes are
Linux-only). --baseline-only stops after the baseline (exit 0 on PASS).

The clone's temporary directory is removed in a finally, whatever the outcome.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[8]
REL = HERE.relative_to(REPO).as_posix()
SPARSE = (f"/{REL}/", "/nd-unfolding/fs4_manifest.py", "/nd-unfolding/fs4t1_manifest.py", "/docs/orchestration/fleet-power/",
          "/docs/orchestration/login-pins.txt", "/.gitignore", "/docs/orchestration/.gitignore")
C, L, F, G = "connect_e_witness.sh", "login_e_witness.sh", "fetch_e_witness.sh", "make_ew_fleet.py"
TESTS = "test_ew_fleet"
TEST_TIMEOUT = 900


def m(mid, target, what, old, new):
    return (mid, target, what, ((old, new),))


#: Left out as EQUIVALENT (the T0 driver's run-1 list, mutants_t0_fleet.py, holds for this code too):
#: - the power predicate's battery and allowlist rows: the generator re-renders the power block, so a mutant there is
#:   UNDONE (its own mutants run in fleet-power's runners)
#: - "a login that binds no file accepted" ([ "$NB" -gt 0 ]): an empty SUMS block is refused as a malformed bound row first
#: - "fewer bound files OK than bound" ([ "$n" = "$NB" ]): sha256sum --strict -c exits non-zero unless every row is OK
#: - the generator's SL_SHA from the filled login, not the old one: at the head they are the same bytes
#: Not carried over from T0: its queue, smoke/full and full-go mutants (E has no such modes).

# (id, file, what it breaks, ((old, new), ...)): each old occurs exactly once in its file
MUTANTS = [
    # the launcher: refusals before any contact (the T0 driver's mutants on its code, less its full-go gate)
    m("tokfam", C, "a token of another mode's family accepted",
      '[[ "$TOKEN" =~ ^ACK-COV2D-EW${FAM}-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ "$TOKEN" =~ ^ACK-COV2D-EW[A-Z]+-[0-9]{8}T[0-9]{6}Z$ ]]'),
    m("subjob", C, "submit's window checked for no job name", "submit) FAM=SUBMIT; JOBN=ew_witness ;;",
      "submit) FAM=SUBMIT; JOBN=- ;;"),
    m("gosha", C, "a GO sha other than the launcher's accepted", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    m("snap", C, "a login or fetch off its pin sent", '[ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is',
      'true || { echo "REFUSED: $1 is'),
    m("linklock", C, "a symlinked window.lock read", '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] ||', '[ -f "$LOCK" ] ||'),
    m("oneblock", C, "two blocks with the token accepted", "END { if (n != 1) exit 1; print b }",
      "END { if (n < 1) exit 1; print b }"),
    m("firstline", C, "the token found on a line other than the block's first", "$1 == t { n++; b = $0 }",
      "index($0, t) { n++; b = $0 }"),
    m("famanchor", C, "a families= line with trailing junk accepted",
      "families=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'", "families=(-|[a-z0-9_]+(,[a-z0-9_]+)*)'"),
    m("launchby", C, "a window past its launch_by_utc accepted", '[ "${lb//[!0-9]/}" -gt "${now//[!0-9]/}" ]',
      '[ "${lb//[!0-9]/}" -gt 0 ]'),
    m("famdash", C, "a mode that submits nothing accepts a window with families", '[ "$fams" = - ] ||', "true ||"),
    m("famname", C, "a window whose families do not name the job accepted", 'case ",$fams," in *",$JOBN,"*) ;;',
      'case ",$fams," in *) ;;'),
    m("certpipe", C, "ssh-keygen piped, so its rc no longer gates",
      '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }',
      '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | cat) || { echo -1; return; }'),
    m("certtwice", C, "two Valid: lines accepted",
      '  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }',
      '  [[ "${out#*Valid:}" != "$out" ]] || { echo -1; return; }'),
    m("certshape", C, "a Valid: line of another shape accepted",
      "Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to (", "Valid: from [^[:space:]]+ to ("),
    m("certmargin", C, "a cert with less than WALL+900 s left accepted", '[ "$left" -ge $(( WALL + 900 )) ] ||',
      '[ "$left" -ge 0 ] ||'),
    m("tape", C, "a .tape path in the snapshot accepted", '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding',
      'true || { echo "REFUSED: blinding'),
    m("pinsblob", C, "a bound file off its blob at M accepted", '[ "${b%% *}" = "$want" ] ||', "true ||"),
    m("pinscommit", C, "an M that is not a commit accepted", '[ "$ty" = commit ] ||', "true ||"),
    m("checkonly", C, "--check-only connects", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }',
      ':'),
    m("stepcert", C, "the step does not recheck the cert", '[ "$lft" -ge $(( wall + 300 )) ]; }; then',
      '[ "$lft" -ge 0 ]; }; then'),
    m("steprc", C, "a failed step exits 0", '[ "$MODE" = fetch ] || exit "$rc"', '[ "$MODE" = fetch ] || exit 0'),
    # the launcher: the fetch's pass check and E's fixed list
    m("fsshrc", C, "a fetch whose ssh failed passes", '{ [ "$rc" = 0 ] && [ "$trc" = 0 ]', '{ [ "$trc" = 0 ]'),
    m("ftarrc", C, "a fetch with two tar_rc= lines passes", '[ "$nl" = 1 ] && [ "$t0" = 1 ]', '[ "$t0" -ge 1 ]'),
    m("fcount", C, "a fetch whose count disagrees with the tar passes", '[ "$said" = "$nm" ] && [ "$nm" -gt 0 ]',
      '[ "$nm" -gt 0 ]'),
    m("fmember", C, "a tar member off the fixed list unpacked", '[[ "$mb" =~ $MRE ]] && case', "case"),
    m("fmrejob", C, "another job's slurm out/err unpacked", "-stage/slurm-$JOB[.](out|err))$", "-stage/slurm-[0-9]+[.](out|err))$"),
    m("fmrewit", C, "a witness file off the fixed list unpacked", "(status[.]json|pre[.]json|compare[.]json|node[.]txt|SHA256SUMS|",
      "([A-Za-z0-9_.-]+|"),
    m("fdotdot", C, "a tar member with .. unpacked", 'case "/$mb/" in */../*|*/./*) false ;;',
      'case "/$mb/" in */nonesuch/*) false ;;'),
    m("fregular", C, "a tar member that is not a regular file unpacked", '[ "$ty" = - ] ||', "true ||"),
    m("preflight", C, "the gates line not written to preflight.txt", "printf '%s\\n' \"$GATES\" > \"$OUT/preflight.txt\"", ":"),
    m("tarname", C, "the fetch's tar written under a name git carries", '[ "$x" = fetch ] && so=fetch.out', ":"),
    m("renames", C, "root/ members named *.out|*.err|*.log left as names git drops", "    *.out|*.err|*.log)\n",
      "    *.nonesuch)\n"),
    m("clash", C, "a renamed member overwrites a member of that name", '[ ! -e "$OUT/root/$mb.txt" ] && [ ! -L "$OUT/root/$mb.txt" ] ||',
      "true ||"),
    # the login: deploy
    m("dexists", L, "deploy over an existing deploy or stage", 'for p in "$D" "$STAGE"; do [ ! -e "$p" ] && [ ! -L "$p" ] ||',
      'for p in "$D" "$STAGE"; do true ||'),
    m("ancestor", L, "an M not on origin/main deployed", 'git -C "$D" merge-base --is-ancestor "$M" origin/main ||',
      "true ||"),
    m("dbound", L, "deploy does not check the bound files", "  bound_ok\n  mkdir -m 0755", "  mkdir -m 0755"),
    m("dstage", L, "deploy leaves no stage", 'mkdir -m 0755 "$STAGE" || stop 3 "mkdir $STAGE"', ':'),
    # the login: the bound files
    m("bhead", L, "a deploy not at M accepted", '[ "$h" = "$M" ] ||', "true ||"),
    m("bclean", L, "a dirty deploy accepted", '[ -z "$st" ] || stop 9', "true || stop 9"),
    m("bsums", L, "the bound files' sums not checked", 'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) ||',
      'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1; true) ||'),
    # the login: submit
    m("sbound", L, "submit does not check the bound files", "  bound_ok\n  [ -d \"$STAGE\" ]", "  [ -d \"$STAGE\" ]"),
    m("sstage", L, "submit without a stage", '[ -d "$STAGE" ] && [ ! -L "$STAGE" ] || stop 3', "true || stop 3"),
    m("swexists", L, "submit over an existing witness root", '[ ! -e "$W" ] && [ ! -L "$W" ] || stop 3', "true || stop 3"),
    m("srefs", L, "submit does not check the reference deploys", "  refs_ok\n  none_queued\n", "  none_queued\n"),
    m("refpin", L, "a reference deploy off its pin accepted", '[ "$h" = "$pin" ] || stop 4', "true || stop 4"),
    m("refclean", L, "a dirty reference deploy accepted", '[ -z "$st" ] || stop 4', "true || stop 4"),
    m("refcount", L, "pins.json naming other than two deploys accepted", '[ "$n" = 2 ] || stop 4', "true || stop 4"),
    m("refabs", L, "a relative reference deploy path accepted", "[[ $pin =~ ^[0-9a-f]{40}$ ]] && [[ $d == /* ]] ||",
      "[[ $pin =~ ^[0-9a-f]{40}$ ]] ||"),
    m("squeued", L, "submit does not check the queue", "  refs_ok\n  none_queued\n", "  refs_ok\n"),
    m("queued", L, "a second ew_witness job submitted while one is queued", '[ -z "$q" ] || stop 3 "an ew_witness',
      'true || stop 3 "an ew_witness'),
    m("sqos", L, "the submit's QOS readback widened to regular", "'gpu_debug|gpu_debug_[a-z0-9]+' 1 00:30:00",
      "'gpu_debug|gpu_debug_[a-z0-9]+|regular' 1 00:30:00"),
    m("sargs", L, "the sbatch not given the deploy and M", '"$D/$PKG/sbatch_e_witness.sh" "$D" "$M"',
      '"$D/$PKG/sbatch_e_witness.sh" "$D"'),
    m("qos-dropped", L, "no -q debug override: the header's gpu_debug request goes to sbatch",
      '00:30:00 -q debug "$D/$PKG/sbatch_e_witness.sh"', '00:30:00 "$D/$PKG/sbatch_e_witness.sh"'),
    m("qos-gpu-debug", L, "the override requests gpu_debug by name",
      '00:30:00 -q debug "$D/$PKG', '00:30:00 -q gpu_debug "$D/$PKG'),
    m("qos-after-script", L, "-q debug after the script: a script argument, not an sbatch option",
      '-q debug "$D/$PKG/sbatch_e_witness.sh" "$D" "$M"', '"$D/$PKG/sbatch_e_witness.sh" -q debug "$D" "$M"'),
    m("injob", L, "the login runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    m("rbname", L, "a readback with another job name kept", '[ "$j" = "$jn" ]', "true"),
    m("rbqos", L, "a readback with another QOS kept", "[[ $q =~ ^($qre)$ ]]", "true"),
    m("rbnodes", L, "a readback with another node count kept", "[[ $n =~ ^$nn(-$nn)?$ ]]", "[[ $n =~ ^[0-9]+(-[0-9]+)?$ ]]"),
    m("rbtime", L, "a readback with another time limit kept", '[ "$t" = "$tl" ]; then', "true; then"),
    m("scancel", L, "a mismatched job not cancelled", 'scancel "$id"; echo "scancel_rc=$?"', 'echo "scancel_rc=0"'),
    m("sbenv", L, "sbatch run in the login's environment", '/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" sbatch', "sbatch"),
    ("nobrace", L, "the body not one { ...; exit; } group: a child that reads stdin eats the script",
     (("{\nset -u\n", "set -u\n"), ("exec < /dev/null\n", ""), ("exit\n}\n", "exit\n"))),
    # the fetch
    m("frecords", F, "sacct with other than one record accepted",
      "[ \"$(printf '%s\\n' \"$s\" | awk 'END { print NR }')\" = 1 ] || stop 3 \"sacct shows",
      'true || stop 3 "sacct shows'),
    m("fjobname", F, "a job of another name fetched", '[ "$jid" = "$JOB" ] && [ "$jn" = ew_witness ] ||',
      '[ "$jid" = "$JOB" ] ||'),
    m("fjobid", F, "a record of another job id fetched", '[ "$jid" = "$JOB" ] && [ "$jn" = ew_witness ] ||',
      '[ "$jn" = ew_witness ] ||'),
    m("fended", F, "a running job fetched", "PENDING|RUNNING|REQUEUED|", "REQUEUED|"),
    m("flink", F, "a linked file tarred", '[ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")', '[ -f "$p" ] && f+=("$p")'),
    m("ftarrcline", F, "tar_rc=0 printed whatever tar returned", 'echo "tar_rc=$?" >&2', 'echo "tar_rc=0" >&2'),
    m("fsaid", F, "the fetch count off by one", 'echo "== fetch ${#f[@]} files" >&2',
      'echo "== fetch $(( ${#f[@]} + 1 )) files" >&2'),
    m("fnames", F, "the file names written to stdout, into the tar stream", "printf '%s\\n' \"${f[@]}\" >&2",
      "printf '%s\\n' \"${f[@]}\""),
    m("finjob", F, "the fetch runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    m("fslurm", F, "the job's slurm out/err left out of the fixed list",
      '         "$STG/slurm-$JOB.out" "$STG/slurm-$JOB.err"; do', '         ; do'),
    # the generator
    m("gbound", G, "a compare module left unbound", '"nd-unfolding/fs4_manifest.py",\n         "nd-unfolding/fs4t1_manifest.py"]',
      '"nd-unfolding/fs4_manifest.py"]'),
    m("grender", G, "the launcher left unrendered", "    return render_power.apply(out)", "    return out"),
    m("gcheck", G, "--check passes on drift", "        return 1 if drift else 0", "        return 0"),
    m("gcrlf", G, "a carriage return in a pinned file accepted", "    if crlf:\n", "    if False:\n"),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, out=None):
    t = time.monotonic()
    try:
        r = sh(["nice", "-n", "19", sys.executable, "-B", f"{TESTS}.py"], pkg, env=env, timeout=TEST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, ["TIMEOUT"], round(time.monotonic() - t, 1)
    if out is not None:
        out.append(r.stdout + r.stderr)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


POWER_SKIP = "power predicate refuses"
CENSUS_CODE = f"""
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import {TESTS} as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({{"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}}))
"""


def census(pkg, env):
    """{"loader": N, "skipped": {(test id, reason)}} for the tests in pkg, or None if they failed."""
    r = sh(["nice", "-n", "19", sys.executable, "-B", "-c", CENSUS_CODE, str(pkg)], pkg, env=env, timeout=TEST_TIMEOUT)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None
    if r.returncode or not d["ok"]:
        return None
    return {"loader": d["loader"], "skipped": {tuple(x) for x in d["skipped"]}}


def baseline_gate(direct_out, copy, live, linux):
    """None when the baseline is a real one; else why it is BAD."""
    if copy is None or live is None:
        return f"the census failed (clone {copy is not None}, live {live is not None})"
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", direct_out)
    if len(ran) != 1 or int(ran[0]) != copy["loader"]:
        return f"the direct run ran {ran} tests, the loader finds {copy['loader']}"
    if copy["loader"] != live["loader"]:
        return f"the clone loads {copy['loader']} tests, the live tree {live['loader']}"
    power = sorted(t for t, msg in copy["skipped"] | live["skipped"] if POWER_SKIP in msg)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    if copy["skipped"] != live["skipped"]:
        return (f"the clone's skips differ from the live tree's: extra {sorted(copy['skipped'] - live['skipped'])[:3]}, "
                f"missing {sorted(live['skipped'] - copy['skipped'])[:3]}")
    if linux and copy["skipped"]:
        return f"{len(copy['skipped'])} test(s) skip on Linux: {sorted(copy['skipped'])[:3]}"
    return None


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [x[0] for x in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})


def validate(root: Path) -> list:
    bad = []
    for mid, target, _what, edits in MUTANTS:
        src = (root / target).read_text()
        counts = [src.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            bad.append((mid, target, counts))
    return bad


def run(head, only, baseline_only, base, linux):
    clone = base / "clone"
    for cmd, cwd in ((["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], base),
                     (["git", "sparse-checkout", "set", "--no-cone", *SPARSE], None)):
        r = sh(cmd, cwd or clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd[:3])}: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    reset(clone, head)
    tracked = sorted(sh(["git", "ls-tree", "-r", "--name-only", head, "--", REL], clone).stdout.split())
    on_disk = sorted(p.relative_to(clone).as_posix() for p in pkg.rglob("*") if p.is_file())
    if tracked != on_disk or not tracked:
        raise SystemExit(f"REFUSED: COPY-CHECK: the clone's package files are not git ls-tree's at {head}")
    print(f"copy-check: {len(on_disk)} package files = git ls-tree {head}", flush=True)
    out = []
    rc, failed, secs = run_tests(pkg, env, out)
    print(f"baseline head={head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    live, copy = census(HERE, env), census(pkg, env)
    print(f"baseline census: clone {None if copy is None else (copy['loader'], sorted(copy['skipped']))}, "
          f"live {None if live is None else (live['loader'], sorted(live['skipped']))}", flush=True)
    bad = baseline_gate(out[0], copy, live, linux)
    if bad:
        print(f"BASELINE BAD: {bad}: no mutant is run")
        return 2
    print("BASELINE PASS", flush=True)
    if baseline_only:
        return 0
    killed = survived = invalid = timeout = undone = 0
    for mid, target, what, edits in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, head)
        f = pkg / target
        src = f.read_text()
        at_head = src
        counts = [src.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            print(f"{mid}\tINVALID\tits texts occur {counts} times in {target}\t{what}", flush=True)
            invalid += 1
            continue
        for old, new in edits:
            src = src.replace(old, new)
        f.write_text(src)
        w = sh([sys.executable, "-B", G], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {(w.stdout + w.stderr).strip()[-200:]}"
                  f"\t{what}", flush=True)
            invalid += 1
            continue
        if f.read_text() == at_head:
            print(f"{mid}\tUNDONE\tthe generator rewrote {target} back to its bytes at the head\t{what}", flush=True)
            undone += 1
            continue
        rc, failed, secs = run_tests(pkg, env)
        if rc is None:
            print(f"{mid}\tTIMEOUT\tafter {secs} s (re-run it alone; not counted)\t{target}: {what}", flush=True)
            timeout += 1
            continue
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{target}: {what}", flush=True)
    reset(clone, head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, {undone} undone, {timeout} timeout, "
          f"of {killed + survived + invalid + undone + timeout}")
    return 0 if survived == 0 and invalid == 0 and undone == 0 and timeout == 0 else 3


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--head")
    ap.add_argument("--only", default="")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("--validate", action="store_true")
    a = ap.parse_args(argv)
    if a.validate:
        bad = validate(HERE)
        for mid, target, counts in bad:
            print(f"INVALID {mid}: its texts occur {counts} times in {target}")
        print(f"validate: {len(MUTANTS) - len(bad)} of {len(MUTANTS)} mutants apply exactly once")
        return 1 if bad else 0
    if not a.head or not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    base = Path(tempfile.mkdtemp(prefix="mut-ewf-")).resolve()
    try:
        if base == REPO or REPO in base.parents:
            raise SystemExit("REFUSED: the clone must be outside the live tree")
        return run(a.head, only, a.baseline_only, base, sys.platform.startswith("linux"))
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
