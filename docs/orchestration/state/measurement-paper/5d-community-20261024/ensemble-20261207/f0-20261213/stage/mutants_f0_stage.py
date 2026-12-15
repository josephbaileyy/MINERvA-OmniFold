#!/usr/bin/env python3
"""Mutants of the F0 stage package's new and changed logic (eav139, 2026-12-13).

    python3 -I mutants_f0_stage.py [--only NAME[,NAME...]] [--suites SUITE[,SUITE...]]   (from a checkout; F0_REPO is set to it)

--suites narrows the behaviour suites (default all five). The Launcher suite needs macOS (pmset, BSD date -j and
stat, DARWIN_USER_TEMP_DIR), so the hub VM runs `--suites Tape,PutTable,Lstat,Generator --only <the T, P, L, G
mutants>` and the laptop runs `--suites Launcher --only <the C mutants>` (each C mutant edits only the launcher, so
only Launcher tests can kill it). The baseline runs the same suites.

Each mutant is applied to a COPY of this directory (never the live tree). The copy's launcher pins are refilled
(fill_embeds.py) so that a pin mismatch cannot be what kills it. Then the behaviour suites run: Tape, PutTable, Lstat,
Launcher and Generator. The static carryover and pin tests are left out on purpose, since they would kill every
edit trivially. A BASELINE run of the unmutated copy must pass first. A mutant is KILLED when the suites fail.
One line per mutant; the last line is `MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline
passes and every mutant is killed."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip()
SUITES = ["Tape", "PutTable", "Lstat", "Launcher", "Generator"]
suites = list(SUITES)
MUTANTS = [
    ("T1-both-absent-accepted", "stage_tape_f0.py",
     'if src.get("md5") is None and src.get("sha256") is None:', "if False:"),
    ("T2-byte-count-unchecked", "stage_tape_f0.py",
     'if reader.n != src["bytes"] or (src["md5"]', 'if (src["md5"]'),
    ("T3-md5-unchecked", "stage_tape_f0.py",
     '(src["md5"] is not None and stream["md5"] != src["md5"])', "False"),
    ("T4-sha-required-empty", "stage_tape_f0.py",
     'SHA_REQUIRED = {"bank_detector"}', "SHA_REQUIRED = set()"),
    ("T5-groups-any-subset", "stage_tape_f0.py",
     "                or set(groups) != set(GROUPS):", "                or False:"),
    ("T6-md5-malformed-accepted", "stage_tape_f0.py",
     '(src.get("md5") is None or HEX32.fullmatch(str(src.get("md5"))))', "True"),
    ("P1-embed-sha-unchecked", "put_table_login.py",
     "hashlib.sha256(data).hexdigest() != TABLE_SHA", "False"),
    ("P2-existing-file-accepted", "put_table_login.py",
     "and digest(path) == TABLE_SHA:", "and True:"),
    ("P3-mode-0644", "put_table_login.py", "os.fchmod(fd, 0o444)", "os.fchmod(fd, 0o644)"),
    ("P4-no-root-check", "put_table_login.py",
     "    if r is None or not st.S_ISDIR(r.st_mode)", "    if r is not None and not st.S_ISDIR(r.st_mode)"),
    ("L1-absent-uncounted", "lstat_inplace_login.py", "            absent += 1\n", ""),
    ("C1-b2-snapshot-unchecked", "connect_f0_stage.sh",
     'snapcheck "$SB2" "$SNAP_B2" "$SB2_SHA" || exit 3', 'cat -- "$SB2" > "$SNAP_B2"'),
    ("C2-b2-before-c", "connect_f0_stage.sh",
     'step c "$HOST_L" "$RCMD_C" "$SNAP_C" 600 || exit $?\nstep b2 "$HOST_L" "$RCMD_B2" "$SNAP_B2" 5700 || exit $?',
     'step b2 "$HOST_L" "$RCMD_B2" "$SNAP_B2" 5700 || exit $?\nstep c "$HOST_L" "$RCMD_C" "$SNAP_C" 600 || exit $?'),
    ("C6-no-token-recheck", "connect_f0_stage.sh",
     '  if ! { [ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"; }; then', '  if false; then'),
    ("P5-rerun-mode-unchecked", "put_table_login.py",
     "and st.S_IMODE(s.st_mode) == 0o444 \\\n", "\\\n"),
    ("G4-counts-unchecked", "make_f0_stage_table.py",
     "need(len(abs_paths) == 760 and len(inplace) == 33,", "need(True,"),
    ("C3-cert-floor-1h", "connect_f0_stage.sh", '[ "$left" -ge 13200 ]', '[ "$left" -ge 3600 ]'),
    ("C4-b2-failure-ignored", "connect_f0_stage.sh",
     'step b2 "$HOST_L" "$RCMD_B2" "$SNAP_B2" 5700 || exit $?', 'step b2 "$HOST_L" "$RCMD_B2" "$SNAP_B2" 5700'),
    ("C5-b1-not-env-i", "connect_f0_stage.sh",
     'RCMD_B1="exec timeout -k 10 300 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"',
     'RCMD_B1="exec timeout -k 10 300 nice -n 19 $PY_L -I -B -S -"'),
    ("P6-root-mode-unchecked", "put_table_login.py", "    if st.S_IMODE(r.st_mode) & 0o027:", "    if False:"),
    ("L2-ancestor-unchecked", "lstat_inplace_login.py",
     "            if not st.S_ISDIR(a.st_mode):\n                bad = cur\n", "            if False:\n                bad = cur\n"),
    ("L3-link-age-counted", "lstat_inplace_login.py",
     "        else:\n            oldest = max(oldest, age)\n", "        oldest = max(oldest, age)\n"),
    ("L4-links-exit-0", "lstat_inplace_login.py", "    return 3 if links else 0", "    return 0"),
    ("C7-cert-rc-ignored", "connect_f0_stage.sh",
     '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }',
     '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null)'),
    ("T7-f0b-group-optional", "stage_tape_f0.py",
     'GROUPS = ("inputs", "f0b", "bank_detector")', 'GROUPS = ("inputs", "bank_detector")'),
    ("G5-f0b-clear-skipped", "make_f0_stage_table.py", '    need(not hit, f"f0b:', '    need(True, f"f0b:'),
    ("G6-f0b-overlap-skipped", "make_f0_stage_table.py", '    need(not both, f"f0b:', '    need(True, f"f0b:'),
    ("G7-listing-dir-unbound", "make_f0_stage_table.py", 'if cur == d and f[0].startswith("-")',
     'if f[0].startswith("-")'),
    ("G8-archive-listing-unchecked", "make_f0_stage_table.py",
     'need(hsi_ls_sizes(raw["f0b_archive"].decode(), fb["hpss"]) == [fb["size"]],',
     'need(True,'),
    ("C8-step-cert-not-integer-unchecked", "connect_f0_stage.sh",
     '  if ! [[ "$lft" =~ ^-?[0-9]+$ ]] || [ "$lft" -lt $(( wall + 300 )) ]; then',
     '  if [ "$lft" -lt $(( wall + 300 )) ]; then'),
    ("C9-cert-valid-count-unchecked", "connect_f0_stage.sh",
     '  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }\n', ""),
    ("C10-cert-valid-unanchored", "connect_f0_stage.sh",
     "  re=$'\\n''[ ]*Valid: from", "  re='Valid: from"),
    ("L5-no-ancestor-rewalk", "lstat_inplace_login.py",
     "        for cur, dev, ino in seen:", "        for cur, dev, ino in []:"),
    ("L6-rewalk-type-only", "lstat_inplace_login.py",
     "                same = st.S_ISDIR(a.st_mode) and (a.st_dev, a.st_ino) == (dev, ino)",
     "                same = st.S_ISDIR(a.st_mode)"),
    ("G9-listing-section-not-reset", "make_f0_stage_table.py",
     "            cur = None                                  # any other line (blank, another header) ends the section\n",
     ""),
    ("G10-f0b-manifest-unbound", "make_f0_stage_table.py",
     "== (hashlib.sha256(raw[\"f0b_sums\"]).hexdigest(), \"8545\"),", "!= None,"),
    ("G11-declaration-any-cell", "make_f0_stage_table.py",
     "rows_[0][3].strip().startswith(f\"`SHA256SUMS.f0b:{a_}`\")",
     "f\"`SHA256SUMS.f0b:{a_}`\" in \"|\".join(rows_[0])"),
    ("L7-lstat-error-uncaught", "lstat_inplace_login.py",
     "            except OSError as e:                       # cov2d: a permission error is a clean exit 3, not a traceback",
     "            except ZeroDivisionError as e:"),
    ("C11-cert-from-date-loose", "connect_f0_stage.sh",
     "  re=$'\\n''[ ]*Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to",
     "  re=$'\\n''[ ]*Valid: from [^[:space:]]+ to"),
    ("G12-readback-loose", "make_f0_stage_table.py",
     'rf"^read-back: (\\d+) of \\1 members equal to the manifest; stream sha256', 'rf"^read-back: .* stream sha256'),
    ("G13-htar-line-loose", "make_f0_stage_table.py",
     'bytes, \\d+ media blocks$"', 'bytes, "'),
    ("G1-cout-unchecked", "make_f0_stage_table.py",
     'need(rec.get(OLD + "/bank/" + name) == (size, sha), f"bank {name}: the 12-08 c.out RECEIPT differs")', "pass"),
    ("G2-inputs-unchecked", "make_f0_stage_table.py",
     'need(HEX64.fullmatch(sha) and inv[orig]["sha256"] == sha, f"bank {name}: INPUTS sha256 differs")', "pass"),
    ("G3-bprime-unchecked", "make_f0_stage_table.py",
     "need(target == final == bp[\"hpss\"] and int(nbytes) == bp[\"size\"], \"B' record vs the 12-08 table\")",
     "pass"),
]


def run_suites(d):
    env = dict(os.environ, F0_REPO=REPO)
    tmp = tempfile.mkdtemp(prefix="f0m-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        subprocess.run([sys.executable, "-I", os.path.join(d, "fill_embeds.py")], check=True, cwd=d,
                       stdout=subprocess.DEVNULL, env=env)
        r = subprocess.run([sys.executable, "-I", os.path.join(d, "test_f0_stage.py")] + list(suites), cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        return r.returncode, r.stdout.strip().splitlines()[-1:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def copy_dir():
    """A mirror at the checkout's depth: this directory at its repo-relative path, and docs/orchestration/fleet-power/
    copied WHOLE (fill_embeds.py and test_f0_stage.py load render_power.py eight levels above themselves; the
    director's baseline gate DIR-RULING-MIRROR-FLEETPOWER-20261214)."""
    base = tempfile.mkdtemp(prefix="f0mc-", dir=os.environ.get("TMPDIR"))
    d = os.path.join(base, os.path.relpath(HERE, REPO))
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns("__pycache__"))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    return base, d


def main(argv):
    global suites
    if "--suites" in argv:
        suites = argv[argv.index("--suites") + 1].split(",")
        if not suites or len(set(suites)) != len(suites) or not set(suites) <= set(SUITES):
            print(f"--suites must be distinct names from {SUITES}")
            return 2
    only = None
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    base, d = copy_dir()
    try:
        rc, tail = run_suites(d)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"BASELINE rc={rc} {tail}", flush=True)
    if rc != 0:
        print("MUTANTS baseline failed; nothing run")
        return 2
    killed, surv, n = 0, [], 0
    for name, f, old, new in MUTANTS:
        if only and name not in only:
            continue
        n += 1
        base, d = copy_dir()
        try:
            p = os.path.join(d, f)
            src = open(p).read()
            if src.count(old) != 1:
                print(f"{name} ANCHOR-MISSING (count {src.count(old)})", flush=True)
                surv.append(name)
                continue
            with open(p, "w") as fh:
                fh.write(src.replace(old, new))
            rc, tail = run_suites(d)
        finally:
            shutil.rmtree(base, ignore_errors=True)
        state = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        if rc == 0:
            surv.append(name)
        print(f"{name} {state} rc={rc} {tail}", flush=True)
    print(f"MUTANTS killed={killed}/{n} survivors={','.join(surv) or '-'}")
    return 0 if killed == n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
