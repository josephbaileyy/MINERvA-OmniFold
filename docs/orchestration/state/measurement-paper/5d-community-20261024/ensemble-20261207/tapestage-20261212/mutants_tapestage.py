"""Mutation run for the tape-stage package: every mutant must be killed by test_tapestage.py.

    python3 -I -B mutants_tapestage.py [--only NAME_SUBSTRING ...] [--jobs N (1)]

Each mutant is applied to a COPY of the package, inside a temporary tree that mirrors the repo paths the tests and
the generator read (the package and its committed records). After the edit, make_tapestage.py regenerates the pins
in the copy, so the pin tests cannot kill a mutant: only a behavioural test can. A BASELINE (no edit) must pass first.
Only a failing suite KILLS: a mutant the generator refuses, or one whose suite does not end in 900 s, is BAD
(KNOWN_ISSUES 125, the director 2026-12-16). So is a suite that fails without unittest's own FAIL/ERROR report and
FAILED (failures=/errors=) summary, a harness crash (KNOWN_ISSUES 174, the director 2026-12-20).
Each mutation's old text must occur exactly once. Prints one line per mutant; exit 0 only if the baseline passes and
every mutant is killed. --only may repeat: a mutant runs when its name contains ANY of the given substrings (before
2026-12-14 a second --only silently replaced the first). The BASELINE also refuses when the direct run of
test_tapestage.py runs fewer tests than unittest's loader finds in it (a TestCase after the __main__ block).
It also refuses when the copy tree skips a test on the power predicate, or skips differently from the live tree
(DIR-RULING-POWER-SKIP-20261214: a copy tree with no git checkout skipped every launcher test on Linux). --jobs
defaults to 1.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
import make_tapestage as mk  # noqa: E402

SNAP = None          # main() freezes the package here first: an edit during the run cannot reach a mutant

S, L, J, C, F, G = ("stage_tape.py", "login_tapestage.sh", "sbatch_tapestage.sh", "connect_tapestage.sh",
                    "fetch_tapestage.sh", "make_tapestage.py")
MUTANTS = [
    ("S01 link members are allowed", S, "if not (info.isfile() or info.isdir()):", "if False:"),
    ("S02 the stream md5 is not checked", S, '(reader.n, stream["md5"]) != (src["bytes"], src["md5"])',
     'reader.n != src["bytes"]'),
    ("S03 the stream size is not checked", S, '(reader.n, stream["md5"]) != (src["bytes"], src["md5"])',
     'stream["md5"] != src["md5"]'),
    ("S04 the stream sha256 is not checked", S, ' or (src["sha256"] and stream["sha256"] != src["sha256"])', ""),
    ("S05 the hsi rc is not checked", S, "    if rc != 0:\n", "    if False:\n"),
    ("S06 the end of the stream is not hashed", S, "trailer_zero = reader.drain() and trailer_zero",
     "trailer_zero = trailer_zero"),
    ("S07 a missing member passes", S, "    if missing:\n", "    if False:\n"),
    ("S08 a member twice passes", S, "if info.name in seen:", "if False:"),
    ("S09 the member size is not checked", S, 'if not info.isfile() or info.size != m["bytes"]:', "if not info.isfile():"),
    ("S10 the member pin is not checked", S,
     'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] or s["bytes"] != m["bytes"]:', "if False:"),
    ("S11 only the write-time hash is checked", S,
     'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] or s["bytes"] != m["bytes"]:',
     'if s["sha256"] != m["sha256"] or s["bytes"] != m["bytes"]:'),
    ("S12 staged files stay writable", S, "        os.chmod(final, 0o444)", "        os.chmod(final, 0o644)"),
    ("S13 group dirs stay writable", S, "            os.chmod(os.path.join(top, g), 0o555)",
     "            os.chmod(os.path.join(top, g), 0o755)"),
    ("S14 a pscratch copy of any size is read", S,
     ' and os.stat(copy).st_size == src["bytes"]:', ":"),
    ("S15 a linked pscratch copy is read", S, " and not os.path.islink(copy)", ""),
    ("S16 the run lock is not exclusive", S, "        os.mkdir(logdir, 0o755)", "        os.makedirs(logdir, 0o755, exist_ok=True)"),
    ("S17 cstat and cresp are not required", S, 'or not {"cstat", "cresp"} <= set(groups):', "or False:"),
    ("S18 the dest top is not the table's", S, 'if top != table["dest_top"]:', "if False:"),
    ("S19 the table is not pinned", S, "hashlib.sha256(raw).hexdigest() != digest", "False"),
    ("S20 any path component passes", S, 'all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts)', "True"),
    ("S21 refused partials keep their name", S,
     '            set_aside(part, part[: -len(".partial")] + ".REFUSED", errors)', "            pass"),
    ("S22 groups are promoted one by one", S,
     '            receipt["groups"][g] = {"source": stream, "members": staged}\n',
     '            receipt["groups"][g] = {"source": stream, "members": staged}\n'
     '            promote(top, staged, partials, created)\n            receipt["groups"][g]["done"] = 1\n'),
    ("S23 a dest outside its group passes", S, "if dest.split(\"/\")[0] != g or ", "if "),
    ("S24 the re-read is not bound to the written inode", S, 'if os.fstat(f.fileno())[1:3] != s["ident"]:', "if False:"),
    ("S25 promotion is not bound to the verified inode", S, 'if linked != tuple(rec["ident"]):', "if False:"),
    ("S26 promoted names survive a STOP", S, "                    os.unlink(final)\n", "                    pass\n"),
    ("S33 the receipt is not published last", S,
     '        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)\n',
     '        write_ro(os.path.join(top, "RECEIPT.json"), \'{"verdict": "PASS"}\', created)\n'
     '        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)\n'),
    ("S34 a published name is not recorded for the rollback", S,
     "        created.append((path, ident))\n", "        pass\n"),
    ("S27 a linked directory passes", S, "if not stat.S_ISDIR(st_.st_mode):", "if False:"),
    ("S28 .tape components pass", S, 'if ".tape" in str(path).split("/"):', "if False:"),
    ("S29 any hpss path text passes", S, 'TAR_PATH = re.compile(r"(/[A-Za-z0-9_.+-]+)+\\.tar")',
     'TAR_PATH = re.compile(r"/.+\\.tar")'),
    ("S30 the stage0 sha256 may be absent", S, " or g in SHA_REQUIRED)", ")"),
    ("S31 a refused name may be replaced", S, "        os.link(path, new, follow_symlinks=False)\n    except",
     "        os.replace(path, new)\n        return\n    except"),
    ("S32 the copy is read through a link", S, "        no_tape(os.path.realpath(copy), \"the pscratch copy, resolved,\")\n", ""),
    ("L13 inherited Slurm variables survive", L, 'cleared="$cleared $v"; unset "$v"', 'cleared="$cleared $v"'),
    ("L14 any one quota row is read", L, "row=$(echo \"$q\" | awk '$1 == \"/pscratch\"')", "row=$(echo \"$q\" | head -n 1)"),
    ("L15 the hold is not read back", L, ' "Reason=JobHeldUser"; do', "; do"),
    ("L16 an array job passes", L, 'grep -qE "(^|[[:space:]])Array(JobId|TaskId)=" && stop', "false && stop"),
    ("L17 a routed job is not cancelled", L, 'scancel -M "${BASH_REMATCH[2]}" "${BASH_REMATCH[1]}";', "true;"),
    ("L18 the stager copy is not checked", L, '[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${got%% *}" = "$want" ] && echo "$want"',
     'echo "$want"'),
    ("L19 stderr is not set", L, ' -e "$WK/logs/%x_%j.err"', ""),
    ("L20 the record's JobId is not read", L, 'for kv in "JobId=$id" "JobName=$J"', 'for kv in "JobName=$J"'),
    ("J08 any bound rows pass", J, '[ "$(cat "$WK/bound.sha256")" = "$want" ] || stop', "true || stop"),
    ("J09 the stager copy is not checked", J, '[ "${s%% *}" = "$SSHA" ] || stop', "true || stop"),
    ("L01 the quota need is not checked", L, '[ "$head" -ge "$NEED_KIB" ]', '[ "$head" -ge 0 ]'),
    ("L02 the file headroom is not checked", L, '[ "$fhead" -ge 1000 ]', "true"),
    ("L03 an existing TOP is not refused first", L, '[ -e "$TOP" ] || [ -L "$TOP" ] && { echo "STOP $TOP exists"; exit 2; }',
     "true"),
    ("L04 a queued enstape job is not refused", L, 'index(n, "enstape_") == 1', 'index(n, "enstape_") == 99'),
    ("L05 the record's JobState is not read", L, ' "JobState=PENDING" "Reason', ' "Reason'),
    ("L06 the record's QOS is not read", L, ' "QOS=xfer" ', " "),
    ("L07 the job is not xfer", L, "-A m3246 -q xfer ", "-A m3246 -q regular "),
    ("L37 the xfer job names no constraint", L, "-q xfer -C cron ", "-q xfer "),
    ("L08 the job is not held", L, "sbatch --parsable --hold ", "sbatch --parsable "),
    ("L09 a STOP cancels nothing", L, 'scancel "${JOBS[@]}"', "true"),
    ("L10 the bound blobs are not checked", L, '(cd "$W" && sha256sum -c "$WK/bound.sha256") || stop "bound blobs differ"',
     "true"),
    ("L11 a dirty wrapper passes", L, '[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"',
     '[ "$h" = "$M" ] || stop "the wrapper is not clean at M"'),
    ("L12 the central need is the submit need", L, "  submit-central) NEED_KIB=$NEED_KIB_CENTRAL ;;",
     "  submit-central) NEED_KIB=$NEED_KIB_SUBMIT ;;"),
    ("J01 a dirty wrapper passes", J, '[ "$h" = "$M" ] && [ -z "$st" ] || stop', '[ "$h" = "$M" ] || stop'),
    ("J02 the bound blobs are not checked", J, '(cd "$W" && sha256sum --strict -c --quiet "$WK/bound.sha256") || stop "bound blobs differ"',
     "true"),
    ("J03 any TOP passes", J, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-tapestage-20261212 ] || stop', "true || stop"),
    ("J04 submit stages central", J, "  submit) GROUPS_ARG=cstat,cresp ;;", "  submit) GROUPS_ARG=cstat,cresp,central ;;"),
    ("J05 links are not refused", J, '  [ ! -L "$f" ] || stop "$f is a link"', "  true"),
    ("J06 PYTHONPATH reaches the stager", J, "\nunset PYTHONPATH\n", "\n"),
    ("J07 the stager rc is dropped", J, "exit $rc", "exit 0"),
    ("J10 the script's own bytes are not checked", J, '[ "${s%% *}" = "$JSHA" ] || stop', "true || stop"),
    ("J11 the job row is read from the bound file", J, '"$JSHA" "$HC/sbatch_tapestage.sh"',
     '"$(awk -v f="$HC/sbatch_tapestage.sh" \'$2 == f {print $1}\' "$WK/bound.sha256")" "$HC/sbatch_tapestage.sh"'),
    ("L21 SCANCEL_* survives", L, " $(compgen -e SCANCEL_); do", "; do"),
    ("L22 the login umask is inherited", L, "\numask 077\n", "\n"),
    ("L23 squeue lists only pending and running", L, "squeue --me -h -t all ", "squeue --me -h "),
    ("L24 an ended-or-not test is skipped", L,  ' && s !~ /^(COMPLETED|', ' && 0 && s !~ /^(COMPLETED|'),
    ("L25 the used field may be anything", L, "NF>=7 && $2 ~ /^[0-9]+[*]?$/ && ", "NF>=7 && "),
    ("L26 the raw id is not kept", L, 'printf \'%s\\n\' "$id" > "$WK/job.jobid"', "true"),
    ("L27 a failed scancel -M reads as success", L, '[ "$crc" = 0 ] || stop', "true || stop"),
    ("L28 two records pass", L, "wc -l | tr -d ' ')\" = 1 ] || stop \"scontrol show job", "wc -l | tr -d ' ')\" -ge 1 ] || stop \"scontrol show job"),
    ("L29 the job digest is not passed", L, '"$TABLE" "$SSHA" "$JSHA"); src=$?', '"$TABLE" "$SSHA"); src=$?'),
    ("S35 the stager umask is inherited", S, "    os.umask(0o077)\n", ""),
    ("S36 a failed .tmp cleanup after publication raises", S, '        return f"kept {tmp}: {exc}"', "        raise"),
    ("S37 a final name whose lstat fails is not recorded", S, "            created.append((final, None))", "            pass"),
    ("S38 an unidentified final name is not removed", S, "if ident is None or os.lstat(final)[1:3] == ident:",
     "if os.lstat(final)[1:3] == ident:"),
    ("S39 a failing PASS print changes the exit", S, "    except (OSError, ValueError):\n        pass\n    return 0",
     "    except ValueError:\n        pass\n    return 0"),
    ("S40 tarfile's buffered trailer is not checked", S, "trailer_zero = reader.zero_from(end)", "trailer_zero = True"),
    ("S42 an empty trailer reads as a zero marker", S, "trailer_zero = trailer_zero and trailer_bytes >= 1024",
     "trailer_zero = trailer_zero"),
    ("S43 the STOP receipt's cleanup note is dropped", S, '([f"note: {stop_note}"] if stop_note else [])', "[]"),
    ("S45 the STOP reason is not printed", S, '+ [f"STOP: {exc}"]', "+ []"),
    ("S44 a failing STOP note print escapes", S, "            except (OSError, ValueError):\n                pass\n        return 2",
     "            except ValueError:\n                pass\n        return 2"),
    ("L36 no raw line names the job for the register", L, 'scontrol show job -o "$id" ||', "true ||"),
    ("L34 a stray word after the stdio path passes", L, "if (i == N || t[i + 1] ~ /^[A-Za-z][A-Za-z0-9_]*=/) ok++",
     "if (1) ok++"),
    ("J12 the stager runs buffered", J, '"$PY" -I -B -u ', '"$PY" -I -B '),
    ("S41 a SHA256SUMS leftover is not listed", S, 'receipt["leftovers"] = [note] if note else []',
     'receipt["leftovers"] = []'),
    ("L30 the state is read from the name's field", L, '{s = $2; n = $0; sub(/^[^ ]+ +[^ ]+ +/, "", n)}',
     "{s = $NF; n = $3}"),
    ("L31 a failed job.jobid write passes", L, '[ "$jrc" = 0 ] || stop', "true || stop"),
    ("L32 StdOut/StdErr may be anywhere", L, 'exit !(ok == 1 && bad == 0) }', "exit 0 }"),
    ("L33 a repeated key passes", L, '  one "${kv%%=*}" && printf', "  printf"),
    ("C01 the pins gate is off", C, '[ "${b%% *}" = "$want" ] || { echo "REFUSED: pins:', 'true || { echo "REFUSED: pins:'),
    ("C02 the tape scan is off", C, '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names'),
    ("C03 the GO sha is not checked", C, '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("C04 the window is not checked", C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("C05 the cert margin is not checked", C, '[ "$left" -ge $(( WALL + 900 )) ] ||', "true ||"),
    ("C06 submit-central sends submit", C, 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE"',
     'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M submit"'),
    ("F01 the deploy is listed", F, '-path "$WK/deploy" -prune -o ! -type d', "! -type d"),
    ("F02 the receipt is not printed", F, ' "$TOP"/RECEIPT.json ', " "),
    # G01 RETIRED (named generator guard, KI-125, director 2026-12-16): see RETIRED_NAMED_GUARD below the list
    ("G02 the pin line is not cross-checked", G, "        if pinned != [r[col[\"sha256\"]], \"/\" + member]:",
     "        if False:"),
    ("G03 the quota factor is 1", G, "QUOTA_FACTOR = 1.5", "QUOTA_FACTOR = 1.0"),
    ("G04 the eavail sha is not compared", G, 'if e["sha256"] != sha or e["stat"]["type"] != "file":', "if False:"),
    ("G06 the vf sha is not compared", G, 'if (r[col["pinned_sha256"]], r[col["found_sha256"]], r[col["status"]]) != (sha, sha, "EXISTS"):',
     "if False:"),
    ("G05 central members land in cstat", G, '"dest": f"{tar}/{r[col[\'file_name\']]}"', '"dest": f"cstat/{r[col[\'file_name\']]}"'),
    # D01 (the director, 2026-12-13): a STOP before sbatch printed anything sets the TOP this login made aside
    ("D01 no STOP sets TOP aside", L, 'setaside; echo "end=', 'echo "end='),
    ("D02 the aside is not bound to TOP's inode", L, ' && [ "$(ls -di -- "$TOP" | awk \'NR == 1 {print $1}\')" = "$TOPINO" ] \\', ' \\'),
    ("D03 sbatch output does not keep TOP", L, '[ -z "$id" ] || TOPINO=', 'true'),
    ("D04 a STOP before TOP was made still sets one aside", L, '  [ -n "$TOPINO" ] || return 0\n', ''),
    ("D05 the aside deletes instead of renaming", L, 'mv -n -- "$TOP" "$aside"', 'rm -rf -- "$TOP" && mkdir "$aside"'),
    ("D06 sbatch having run is not recorded (a silent failure skips the squeue look)", L, 'SBRAN=1\nid=$(sbatch', 'id=$(sbatch'),
    ("D07 a held job seen after a silent sbatch failure does not keep TOP", L, '    [ -z "$live" ] || {', '    [ -z "$live" ] || true || {'),
    ("D08 a failed squeue after a silent sbatch failure is read as an empty queue", L,
     '    sq=$(sqtape) || { echo "TOP NOT set aside', '    sq=$(sqtape) || true || { echo "TOP NOT set aside'),
]

# KI-125 (the director, 2026-12-16). A mutant the generator refuses is BAD, never KILLED. It may be RETIRED as a named
# generator guard only when BOTH hold: the generator's refusal message names the mutated condition, AND a unit test
# plants exactly this mutation and asserts exactly this refusal (test_tapestage.py, RetiredNamedGuard). Every other
# RETIRED needs the director's ruling, case by case. G01 is the only case: (name, file, old, new, the exact refusal).
RETIRED_NAMED_GUARD = [
    ("G01 W2b is staged", G, "for n, (sha, path) in enumerate(inv[:33], 1):", "for n, (sha, path) in enumerate(inv, 1):",
     "make_tapestage: INVENTORY line 34 is not an MP-1 S1 row; W2b (lines 34-42) is never staged"),
]


def build_tree(root):
    """The package and every committed record the tests and the generator read, at their repo paths."""
    shutil.copytree(SNAP or HERE, root / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    fp = Path("docs/orchestration/fleet-power")   # the generator renders from it (#2167): the whole dir (fs4, 2026-12-14)
    shutil.copytree(REPO / fp, root / fp, ignore=shutil.ignore_patterns("__pycache__"))
    recs = [mk.MANIFEST, f"{mk.PRES}/INVENTORY.sha256", f"{mk.PRES}/preserve.log", mk.EAVAIL, mk.VFCHECK,
            f"{mk.RET}/hsi-ls-after.txt", f"{mk.RET}/hashcreate-cstat.log.txt", f"{mk.RET}/hashcreate-central.log.txt"]
    recs += sorted(set(re.findall(r"\t(docs/\S+/manifests/SHA256SUMS\.\w+):\d+\t", (REPO / mk.MANIFEST).read_text())))
    for rel in recs:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)


# DIR-RULING-POWER-SKIP-20261214 (fs4): a skipped test passes, so a baseline whose launcher tests skip is no
# baseline. On Linux, fleet_test_support.fleet_checkout() raises SkipTest when the copy tree has no git checkout of
# fleet-hosts.txt: every connect mutant then "survived" (stage0fetch #2163 run at cb1573f8, C31-C35; this runner is its clone). The baseline reads the copy
# tree's skips by test id AND reason. It is BAD unless (a) no skip is the power predicate's, and (b) the skips equal
# the live tree's (COPY_ONLY_SKIPS is empty here).
POWER_SKIP = "power predicate refuses"
COPY_ONLY_SKIPS = {}   # (test id, reason) -> its covering test; the tapestage suite has no copy-only skip
SKIPS_CODE = """
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import test_tapestage as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
ids = sorted(c.id() for c in flat(suite))
r = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(suite)
print(json.dumps({"skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ids": ids,
                  "bad": sorted(c.id() for c, _ in r.failures + r.errors), "ran": r.testsRun}))
sys.exit(0 if r.wasSuccessful() else 1)
"""
LIVE_SKIPS = None


def skips(pkg, env):
    """{"skipped": {(test id, reason)}, "passed": {test id}} for the suite in pkg, or None if the run failed."""
    c = subprocess.run([sys.executable, "-I", "-B", "-c", SKIPS_CODE, str(pkg)], capture_output=True, text=True,
                       env=env, cwd=pkg, timeout=900)
    if c.returncode != 0:
        return None
    d = json.loads(c.stdout.strip().splitlines()[-1])
    sk = {tuple(x) for x in d["skipped"]}
    return {"skipped": sk, "passed": set(d["ids"]) - {t for t, _ in sk} - set(d["bad"])}


def skip_gate(copy, live):
    """None when the copy tree's skips are acceptable; else the reason the baseline is BAD."""
    if copy is None or live is None:
        return f"the skip census failed (copy {copy is not None}, live {live is not None})"
    copy_passed, copy, live = copy["passed"], copy["skipped"], live["skipped"]
    for exempt, cover in COPY_ONLY_SKIPS.items():
        if exempt in copy and cover not in copy_passed:
            return f"{exempt[0]} is exempt only while {cover} runs and passes in the copy tree; it did not"
    power = sorted(t for t, m in copy | live if POWER_SKIP in m)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    extra, missing = sorted(copy - live - set(COPY_ONLY_SKIPS)), sorted(live - copy)
    if extra or missing:
        return f"the copy tree's skips differ from the live tree's: extra {extra[:3]}, missing {missing[:3]}"
    return None


def run_case(name, fname, old, new, tmpbase):
    root = Path(tempfile.mkdtemp(prefix="tsm-", dir=tmpbase))
    try:
        build_tree(root)
        pkg = root / REL
        if fname:
            p = pkg / fname
            src = p.read_text()
            if src.count(old) != 1:
                return "BAD", f"the old text occurs {src.count(old)} times"
            p.write_text(src.replace(old, new))
        env = dict(os.environ, TMPDIR=str(tmpbase), FLEET_HOSTS_REPO=str(REPO))   # #2187: a no-git mirror reads the hosts blob here
        env.pop("PYTHONPATH", None)
        g = subprocess.run([sys.executable, "-I", "-B", str(pkg / G)], capture_output=True, text=True, env=env,
                           timeout=300)
        if g.returncode != 0:                      # KI-125 (director, 2026-12-16): a refusal is not a kill
            last = (g.stderr.strip() or g.stdout.strip() or "(no output)").splitlines()[-1][:160]
            return "BAD", ("the generator refused: " if fname else "baseline: the generator refused: ") + last
        try:
            t = subprocess.run([sys.executable, "-I", "-B", str(pkg / "test_tapestage.py")], capture_output=True,
                               text=True, env=env, timeout=900)
        except subprocess.TimeoutExpired:          # KI-125 (director, 2026-12-16): a hung suite is not a kill
            return "BAD", "TIMEOUT: the suite did not end in 900 s" + ("" if fname else " (baseline)")
        tail = [l for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        if t.returncode == 0 and not fname:            # the baseline: the direct run must run every test the loader sees
            ran = re.findall(r"(?m)^Ran (\d+) tests? in ", t.stderr)
            code = ("import sys, unittest; sys.path.insert(0, sys.argv[1]); import test_tapestage as t; "
                    "print(unittest.defaultTestLoader.loadTestsFromModule(t).countTestCases())")
            c = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(pkg)], capture_output=True, text=True,
                               env=env, cwd=pkg, timeout=300)
            seen = c.stdout.strip()
            if c.returncode != 0 or not seen.isdigit() or len(ran) != 1 or ran[0] != seen:
                return "BAD", f"the direct run ran {ran} tests, the loader finds {seen!r} (rc {c.returncode})"
            bad = skip_gate(skips(pkg, env), LIVE_SKIPS)
            if bad:
                return "BAD", bad
        if t.returncode == 0:
            return "SURVIVED", ""
        if not tail or not re.search(r"(?m)^FAILED \((?:failures|errors)=", t.stderr):   # KI-174: a harness crash is no kill
            return "BAD", "the suite failed without unittest's FAIL/ERROR report: " + \
                (t.stderr.strip().splitlines() or ["(no output)"])[-1][:120]
        return "KILLED", tail[0][:160]
    finally:
        for r, ds, _ in os.walk(root):
            for x in ds:
                os.chmod(os.path.join(r, x), 0o755)
        shutil.rmtree(root)


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--only", action="append")
    ap.add_argument("--jobs", type=int, default=1)   # serial unless asked (fleet slots are serial; fs4 2026-12-14)
    a = ap.parse_args(argv)
    global SNAP
    tmpbase = Path(os.environ.get("TMPDIR", tempfile.gettempdir()))
    snapdir = Path(tempfile.mkdtemp(prefix="tsm-snap-", dir=tmpbase))
    SNAP = snapdir / "pkg"
    shutil.copytree(HERE, SNAP, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    print("snapshot " + " ".join(f"{p.name}={hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
                                 for p in sorted(SNAP.glob("*")) if p.is_file()), flush=True)
    global LIVE_SKIPS
    env = dict(os.environ, TMPDIR=str(tmpbase), FLEET_HOSTS_REPO=str(REPO))
    env.pop("PYTHONPATH", None)
    LIVE_SKIPS = skips(HERE, env)
    print(f"live tree skips: {sorted(LIVE_SKIPS['skipped']) if LIVE_SKIPS is not None else 'the live suite FAILED'}",
          flush=True)
    verdict, why = run_case("BASELINE", None, None, None, tmpbase)
    print(f"BASELINE {'PASS' if verdict == 'SURVIVED' else 'FAIL ' + why}", flush=True)
    if verdict != "SURVIVED":
        return 1
    todo = [m for m in MUTANTS if not a.only or any(o in m[0] for o in a.only)]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futs = [pool.submit(run_case, *m, tmpbase) for m in todo]
        for m, fut in zip(todo, futs):                   # printed in the list's order
            verdict, why = fut.result()
            print(f"{verdict:8} {m[0]}  {why}", flush=True)
            bad += verdict != "KILLED"
    print(f"mutants: {len(todo)} run of {len(MUTANTS)} defined, {bad} not killed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
