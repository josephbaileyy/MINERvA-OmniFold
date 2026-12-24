#!/usr/bin/env python3
"""Refuse to install the fleet EAV139_LOG seed unless every line is backed by committed records.

The director's conditions (2026-12-14):
- The LITERAL lines are byte-identical to the committed log lines.
- Each GAP line has the form `jid limit_s name SEED-GAP src=<path>:<line>@<commit>`. The named committed line holds
  that time limit.
- Every seeded JID is TERMINAL in a committed sacct record, with its name.
- Every eav139_ job in those records is seeded.

Usage: check_eav139_seed.py REPO MAIN_COMMIT SEED
Exit 0 and a final `SEED CHECK PASS` line only if every check holds. Anything else exits 1.
"""
import re
import subprocess
import sys

B = "docs/orchestration/state/v2-20261130/eavail139/"
CENSUSES = [  # committed sacct -X records: JobID|JobName|...|State in column 3 (r7) or 5 (cov2d)
    (B + "binding-order3/receipts/job-r7-20261213T193931Z/sacct.txt", 2),
    ("docs/orchestration/state/cov2d-fleet-20261214/census-20261214T003603Z/census.txt", 4),
]
LITERAL_SRC = re.compile(r"(^|/)(EAV139_LOG\.txt|eav139-log-line\.txt)$")
TERMINAL = {"COMPLETED", "FAILED", "TIMEOUT", "CANCELLED", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL",
            "DEADLINE"}
LINE = re.compile(r"([0-9]+) ([0-9]+) (eav139_[A-Za-z0-9_]+)")
GAP = re.compile(r"([0-9]+) ([0-9]+) (eav139_[A-Za-z0-9_]+) SEED-GAP src=([^ :]+):([0-9]+)@([0-9a-f]{40})")
HMS = re.compile(r"^([0-9]{2}):([0-9]{2}):([0-9]{2})$")

fails = []


def fail(msg):
    fails.append(msg)
    print("FAIL", msg, flush=True)


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"FAIL git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def secs(hms):
    m = HMS.match(hms)
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


def limits_on(line):
    """The time limits a source line states: an sbatch -t, a LIMIT entry, or a sacct row's Timelimit column."""
    out = set()
    m = re.fullmatch(r"#SBATCH -t ([0-9:]+)", line)
    if m:
        out.add(secs(m[1]))
    out |= {secs(x) for x in re.findall(r'"LIMIT": "([0-9:]+)"', line)}
    f = line.split("|")
    if len(f) >= 11 and f[1].startswith("eav139_"):
        out.add(secs(f[10]))
    return out - {None}


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: check_eav139_seed.py REPO MAIN_COMMIT SEED")
    repo, main_c, seed = sys.argv[1:]
    main_c = git(repo, "rev-parse", "--verify", main_c + "^{commit}").strip()
    print("main commit", main_c)

    literal = set()
    for p in git(repo, "ls-tree", "-r", "--name-only", main_c, "--", B).splitlines():
        if LITERAL_SRC.search(p):
            for l in git(repo, "show", f"{main_c}:{p}").splitlines():
                m = re.fullmatch(r"(?:command: grep -x -F -- ')?(" + LINE.pattern + r")'?(?: .*)?", l)
                if m and (l == m[1] or l.startswith("command: grep -x -F -- '")):
                    literal.add(m[1])
    print("committed literal lines:", len(literal))

    state = {}   # jid -> list of (name, state, record)
    census = {}  # jid -> name, every eav139_ row in the records
    for path, col in CENSUSES:
        rows = 0
        for l in git(repo, "show", f"{main_c}:{path}").splitlines():
            f = l.split("|")
            if len(f) > col and f[1].startswith("eav139_"):
                if not re.fullmatch(r"[0-9]+", f[0]):
                    fail(f"{path}: eav139_ row with a non-plain JobID {f[0]!r}")
                    continue
                rows += 1
                state.setdefault(f[0], []).append((f[1], f[col].split()[0], path))
                census[f[0]] = f[1]
        print(f"record {path}: {rows} eav139_ rows")
        if rows == 0:
            fail(f"{path}: no eav139_ rows")

    text = open(seed, "rb").read().decode("utf-8")
    if not text.endswith("\n"):
        fail("the seed does not end in a newline")
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# FLEET LOG, seeded ") or \
            not lines[0].endswith(" from committed receipts; laptop log pending reconciliation"):
        fail("the header line is not the director's")
    seen = {}
    for l in lines[1:]:
        g = GAP.fullmatch(l)
        m = LINE.fullmatch(l)
        if m:
            jid, lim, name = m[1], int(m[2]), m[3]
            if l not in literal:
                fail(f"LITERAL line is not a committed log line: {l!r}")
                continue
            kind = "LITERAL"
        elif g:
            jid, lim, name, src, ln, c = g[1], int(g[2]), g[3], g[4], int(g[5]), g[6]
            try:
                srcl = git(repo, "show", f"{c}:{src}").splitlines()[ln - 1]
            except (IndexError, SystemExit) as e:
                fail(f"GAP {jid}: source {src}:{ln}@{c} unreadable ({e})")
                continue
            if lim not in limits_on(srcl):
                fail(f"GAP {jid}: {src}:{ln}@{c} states {sorted(limits_on(srcl))}, not {lim}")
                continue
            if jid not in srcl and name not in srcl and "#SBATCH" not in srcl and '"LIMIT"' not in srcl:
                fail(f"GAP {jid}: source line names neither the job nor a limit")
                continue
            kind = f"GAP src {src}:{ln}@{c[:12]} ({srcl.strip()[:60]})"
        else:
            fail(f"unparseable seed line: {l!r}")
            continue
        if jid in seen:
            fail(f"{jid} seeded twice")
        seen[jid] = name
        recs = state.get(jid, [])
        if not recs:
            fail(f"{jid} {name}: in no committed sacct record")
            continue
        bad = [r for r in recs if r[0] != name or r[1] not in TERMINAL]
        if bad:
            fail(f"{jid} {name}: not terminal/name mismatch in {bad}")
            continue
        print(f"ok {jid} {lim} {name} {kind}; terminal: " + "; ".join(f"{r[1]} in {r[2]}" for r in recs))

    for jid, name in sorted(census.items()):
        if seen.get(jid) != name:
            fail(f"record job {jid} {name} is not seeded")
    if fails:
        print(f"SEED CHECK REFUSED: {len(fails)} failure(s)")
        sys.exit(1)
    print(f"SEED CHECK PASS: {len(seen)} jobs, all terminal in a committed record; every record eav139_ job seeded")


if __name__ == "__main__":
    main()
