"""Mutation run for the tape-stage package: every mutant must be killed by test_tapestage.py.

    python3 -I -B mutants_tapestage.py [--only NAME_SUBSTRING] [--jobs N (3)]

Each mutant is applied to a COPY of the package, inside a temporary tree that mirrors the repo paths the tests and
the generator read (the package and its committed records). After the edit, make_tapestage.py regenerates the pins
in the copy, so the pin tests cannot kill a mutant: only a behavioural test can. A BASELINE (no edit) must pass first.
Each mutation's old text must occur exactly once. Prints one line per mutant; exit 0 only if the baseline passes and
every mutant is killed.
"""
import argparse
import concurrent.futures
import hashlib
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
    ("S06 the end of the stream is not hashed", S, "        reader.drain()", "        pass"),
    ("S07 a missing member passes", S, "    if missing:\n", "    if False:\n"),
    ("S08 a member twice passes", S, "if info.name in seen:", "if False:"),
    ("S09 the member size is not checked", S, '(m["bytes"] is not None and info.size != m["bytes"])', "False"),
    ("S10 the member pin is not checked", S, 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"]:',
     "if False:"),
    ("S11 only the write-time hash is checked", S,
     'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"]:', 'if s["sha256"] != m["sha256"]:'),
    ("S12 staged files stay writable", S, "        os.chmod(final, 0o444)", "        os.chmod(final, 0o644)"),
    ("S13 group dirs stay writable", S, "            os.chmod(os.path.join(top, g), 0o555)",
     "            os.chmod(os.path.join(top, g), 0o755)"),
    ("S14 a pscratch copy of any size is read", S,
     ' and os.stat(copy).st_size == src["bytes"]:', ":"),
    ("S15 a linked pscratch copy is read", S, " and not os.path.islink(copy)", ""),
    ("S16 the run lock is not exclusive", S, "        os.mkdir(logdir, 0o755)", "        os.makedirs(logdir, 0o755, exist_ok=True)"),
    ("S17 cstat and cresp are not required", S, '\n                or not {"cstat", "cresp"} <= set(groups)', ""),
    ("S18 the dest top is not the table's", S, 'if top != table["dest_top"]:', "if False:"),
    ("S19 the table is not pinned", S, "hashlib.sha256(raw).hexdigest() != digest", "False"),
    ("S20 an absolute member path passes", S, 'if name.startswith("/") or not all(', "if not all("),
    ("S21 refused partials keep their name", S,
     '                os.rename(part, part[: -len(".partial")] + ".REFUSED")', "                pass"),
    ("S22 groups are promoted one by one", S,
     '            receipt["groups"][g] = {"source": stream, "members": staged}\n',
     '            receipt["groups"][g] = {"source": stream, "members": staged}\n'
     '            promote(top, staged, partials)\n            receipt["groups"][g]["done"] = 1\n'),
    ("S23 a dest outside its group passes", S, "if dest.split(\"/\")[0] != g or ", "if "),
    ("L01 the quota need is not checked", L, '[ "$head" -ge "$NEED_KIB" ]', '[ "$head" -ge 0 ]'),
    ("L02 the file headroom is not checked", L, '[ "$fhead" -ge 1000 ]', "true"),
    ("L03 an existing TOP is not refused first", L, '[ -e "$TOP" ] || [ -L "$TOP" ] && { echo "STOP $TOP exists"; exit 2; }',
     "true"),
    ("L04 a queued enstape job is not refused", L, 'index($2, "enstape_") == 1', 'index($2, "enstape_") == 99'),
    ("L05 the record's JobState is not read", L, ' "JobState=PENDING"; do', "; do"),
    ("L06 the record's QOS is not read", L, ' "QOS=xfer" ', " "),
    ("L07 the job is not xfer", L, "-A m3246 -q xfer ", "-A m3246 -q regular "),
    ("L08 the job is not held", L, "sbatch --parsable --hold ", "sbatch --parsable "),
    ("L09 a STOP cancels nothing", L, 'scancel "${JOBS[@]}"', "true"),
    ("L10 the bound blobs are not checked", L, '(cd "$W" && sha256sum -c "$WK/bound.sha256") || stop "bound blobs differ"',
     "true"),
    ("L11 a dirty wrapper passes", L, '[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"',
     '[ "$h" = "$M" ] || stop "the wrapper is not clean at M"'),
    ("L12 the central need is the submit need", L, "  submit-central) NEED_KIB=$NEED_KIB_CENTRAL ;;",
     "  submit-central) NEED_KIB=$NEED_KIB_SUBMIT ;;"),
    ("J01 a dirty wrapper passes", J, '[ "$h" = "$M" ] && [ -z "$st" ] || stop', '[ "$h" = "$M" ] || stop'),
    ("J02 the bound blobs are not checked", J, '(cd "$W" && sha256sum -c --quiet "$WK/bound.sha256") || stop "bound blobs differ"',
     "true"),
    ("J03 any TOP passes", J, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-tapestage-20261212 ] || stop', "true || stop"),
    ("J04 submit stages central", J, "  submit) GROUPS_ARG=cstat,cresp ;;", "  submit) GROUPS_ARG=cstat,cresp,central ;;"),
    ("J05 links are not refused", J, '  [ ! -L "$f" ] || stop "$f is a link"', "  true"),
    ("J06 PYTHONPATH reaches the stager", J, "\nunset PYTHONPATH\n", "\n"),
    ("J07 the stager rc is dropped", J, "exit $rc", "exit 0"),
    ("C01 the pins gate is off", C, '[ "${b%% *}" = "$want" ] || { echo "REFUSED: pins:', 'true || { echo "REFUSED: pins:'),
    ("C02 the tape scan is off", C, '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names'),
    ("C03 the GO sha is not checked", C, '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("C04 the window is not checked", C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("C05 the cert margin is not checked", C, '[ "$left" -ge $(( WALL + 900 )) ] ||', "true ||"),
    ("C06 submit-central sends submit", C, 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE"',
     'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M submit"'),
    ("F01 the deploy is listed", F, '-path "$WK/deploy" -prune -o ! -type d', "! -type d"),
    ("F02 the receipt is not printed", F, ' "$TOP"/RECEIPT.json ', " "),
    ("G01 W2b is staged", G, "for n, (sha, path) in enumerate(inv[:33], 1):", "for n, (sha, path) in enumerate(inv, 1):"),
    ("G02 the pin line is not cross-checked", G, "        if pinned != [r[col[\"sha256\"]], \"/\" + member]:",
     "        if False:"),
    ("G03 the quota factor is 1", G, "QUOTA_FACTOR = 1.5", "QUOTA_FACTOR = 1.0"),
    ("G04 the eavail sha is not compared", G, 'if e["sha256"] != sha or e["stat"]["type"] != "file":', "if False:"),
    ("G06 the vf sha is not compared", G, 'if (r[col["pinned_sha256"]], r[col["found_sha256"]], r[col["status"]]) != (sha, sha, "EXISTS"):',
     "if False:"),
    ("G05 central members land in cstat", G, '"dest": f"{tar}/{r[col[\'file_name\']]}"', '"dest": f"cstat/{r[col[\'file_name\']]}"'),
]


def build_tree(root):
    """The package and every committed record the tests and the generator read, at their repo paths."""
    shutil.copytree(SNAP or HERE, root / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    recs = [mk.MANIFEST, f"{mk.PRES}/INVENTORY.sha256", f"{mk.PRES}/preserve.log", mk.EAVAIL, mk.VFCHECK,
            f"{mk.RET}/hsi-ls-after.txt", f"{mk.RET}/hashcreate-cstat.log.txt", f"{mk.RET}/hashcreate-central.log.txt"]
    recs += sorted(set(re.findall(r"\t(docs/\S+/manifests/SHA256SUMS\.\w+):\d+\t", (REPO / mk.MANIFEST).read_text())))
    for rel in recs:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)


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
        env = dict(os.environ, TMPDIR=str(tmpbase))
        env.pop("PYTHONPATH", None)
        g = subprocess.run([sys.executable, "-I", "-B", str(pkg / G)], capture_output=True, text=True, env=env,
                           timeout=300)
        if g.returncode != 0:
            return ("KILLED", "the generator refused") if fname else ("BAD", g.stdout + g.stderr)
        t = subprocess.run([sys.executable, "-I", "-B", str(pkg / "test_tapestage.py")], capture_output=True,
                           text=True, env=env, timeout=900)
        tail = [l for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        if t.returncode == 0:
            return "SURVIVED", ""
        return "KILLED", (tail[0] if tail else t.stderr.strip().splitlines()[-1])[:160]
    finally:
        for r, ds, _ in os.walk(root):
            for x in ds:
                os.chmod(os.path.join(r, x), 0o755)
        shutil.rmtree(root)


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args(argv)
    global SNAP
    tmpbase = Path(os.environ.get("TMPDIR", tempfile.gettempdir()))
    snapdir = Path(tempfile.mkdtemp(prefix="tsm-snap-", dir=tmpbase))
    SNAP = snapdir / "pkg"
    shutil.copytree(HERE, SNAP, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    print("snapshot " + " ".join(f"{p.name}={hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
                                 for p in sorted(SNAP.glob("*")) if p.is_file()), flush=True)
    verdict, why = run_case("BASELINE", None, None, None, tmpbase)
    print(f"BASELINE {'PASS' if verdict == 'SURVIVED' else 'FAIL ' + why}", flush=True)
    if verdict != "SURVIVED":
        return 1
    todo = [m for m in MUTANTS if not a.only or a.only in m[0]]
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
