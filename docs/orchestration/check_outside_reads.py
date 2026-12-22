#!/usr/bin/env python3
"""P01 outside-read records: a committed read by an outside model provider must carry its filter PASS record.

    check_outside_reads.py --base REF [--repo DIR]   # judge the files HEAD ADDS since merge-base(REF, HEAD) (CI mode)
    check_outside_reads.py --base REF --head REV       # trial: judge REV instead of HEAD
    check_outside_reads.py --self-test               # planted records: every bad one fails, the good one passes

Rule P01 (Joseph 2026-12-11; director 2026-12-15 16:5xZ, approved item (a)): every read by an outside provider
(codex, agy/gemini, grok, copilot) goes through ~/director-tools/hub/outside_read.sh, which writes two files into the
read's record dir: p01-filter.txt (ending in one "P01-FILTER: PASS filter_sha256=<64 hex> packet_manifest_sha256=<64
hex> utc=<ISO>" line) and packet-manifest.txt (the sorted per-file sha256sum listing of the packet sent). Both are
committed beside the report.

What this check judges (only files the PR ADDS, so earlier reads are not re-judged):
  * an added READ REPORT under docs/orchestration/ (rules R1-R3 in is_report): a report-form name with the reader in
    the file name (codex-report.txt); a bare report.txt/.md, last.md or out.txt whose parent dir names a reader or
    starts with "read" (read-8/report.txt); or a read*.txt/.md naming a reader (read1-codex-school.txt);
  * every added p01-filter.txt.
For each report, its directory must hold p01-filter.txt and packet-manifest.txt (at HEAD), unless it holds a
p01-waiver.txt naming a director ruling (a line "DIR-<ID>": the director rules every waiver). Two ids in force
(director 2026-12-15 21:4xZ): DIR-RULING-P01-CLAUDE-READER-20261215 (a Claude reader is internal; the waiver must
name the account) and DIR-WAIVER-P01-PREGATE-20261215 (sent before the gate; the waiver must carry the after-the-fact
"P01-FILTER: PASS|REFUSED" verdict line). Each p01-filter.txt
must have exactly one PASS line and no REFUSED line; its filter sha must be one the gate ran with (FILTER_SHAS); the
sha256 of packet-manifest.txt must equal the PASS line's packet_manifest_sha256.
Exit 0 OK, 1 a failure (each printed), 2 cannot check.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys

# Filter shas installed while the gate existed (ops-grant-receipts.md): e4c0d3db 16:48Z, 935b50e9 17:00Z (12-15).
# A new filter install adds its sha here in the same change (ops-director owns this list).
FILTER_SHAS = {
    "e4c0d3db70022e56ed099d9833743b7754e22b456ca78dfbca91a2b3402e583d",
    "935b50e9412efedc22e626348e06cd0c3b31ad0629a8a61e8ee4a7493a524e2f",
    # 8690e4d5 (12-17, DIR-OK-P01-PROTLIST-20261217): + cov2d's prot.txt entries in every form, sha-pinned (KI 144)
    "8690e4d5fdb44b6accaa8ef50e428d2adb199a9fda5830d2b7cc86b4dc604866",
    # e315c08a (12-18, DIR-OK-P01R-BUILD / DIR-RULING-P01-RECEIVER-1218): --receiver-allowed mode for listed lanes
    "e315c08add08b39901a6e52ac1a952c1a1b1056cf5a81f544019e0375bfe29b6",
    # ad63ce08 (12-19, director P01-FP order a-d): token:<one prose word> skip (key token only); test-fixture allows
    # ACK-COV2D-ZZTEST-<FAM>-NOT-A-WINDOW (test_*.sh/.py) and $T/.../window.lock (test_*.sh); cov2d OK in writing
    "ad63ce08d9bfd73f16d7f3d4302b7be9bb05aa18720ddba579eba802d28b6cc1",
    # bd669801 (12-20, DIR-RULING-P01-PROT-GAP-1219 a; director step-6 OK 2026-12-20): masked protected-list matcher
    # client (matcher runs as the p01match user; HMAC digests; ASCII fold) + list sha pinned to cov2d's 36-entry list
    "bd669801305b4408310d72d500f3f9698df684ec2d886b02f39f295ecdc22b86",
    # 06f8dad1 (12-22, director's OK 2026-12-22, by way of ops): refuses a link to a folder and a folder it can't read
    "06f8dad121401b57336fe7af695e4da10c072fedce13473e29b330672d8ce893",
}
READERS = r"(codex|agy|gemini|grok|copilot)"
PASS = re.compile(r"^P01-FILTER: PASS filter_sha256=([0-9a-f]{64}) packet_manifest_sha256=([0-9a-f]{64}) "
                  r"utc=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
WAIVER = re.compile(r"^DIR-[A-Z0-9][A-Z0-9-]+$")
# Waiver ids the director put in force 2026-12-15 21:4xZ, each with what its waiver must also carry:
CLAUDE_READER = "DIR-RULING-P01-CLAUDE-READER-20261215"   # a Claude reader is internal: the waiver names the account
PREGATE = "DIR-WAIVER-P01-PREGATE-20261215"               # sent before the gate: carries the after-the-fact verdict line
CLAUDE_ACCOUNT = re.compile(r"(?i)\bclaude[-_ ]?(school2?|bailey|personal)\b")   # the prefix is required (director 12-16)
OUTSIDE_NAMED = re.compile(r"(?i)" + READERS)   # a CLAUDE-READER waiver naming an outside reader fails (director 12-16)
VERDICT = re.compile(r"^P01-FILTER: (PASS|REFUSED)\b")


REPORT_NAME = r"(report\.(txt|md)|last\.md|out\.txt)"   # used with re.I


def is_report(path):
    """A read report under docs/orchestration/, judged by name (rules R1-R3; any one suffices):
    R1 the reader named in the file name and the name ends in a report form (codex-report.txt, ...-agy-out.txt);
    R2 a bare report form (report.txt/.md, last.md, out.txt) whose parent dir names a reader OR starts with "read"
       (read-8/report.txt, read-setA139-2/report.txt: director 21:4xZ, 131 such reports on main had no reader in the path);
    R3 a .txt/.md whose name starts with "read" and names a reader (read1-codex-school.txt, read5-x-codex-school-report.txt).
    A Claude read in a "read*" dir is a report too; it takes the CLAUDE-READER waiver."""
    if not path.startswith("docs/orchestration/"):
        return False
    d, base = os.path.split(path)
    if re.search(r"(?i)" + READERS + r".*?" + REPORT_NAME + r"$", base):
        return True
    parent = os.path.basename(d)
    if re.fullmatch(REPORT_NAME, base, re.I) and (re.search(r"(?i)" + READERS, parent) or re.match(r"(?i)read", parent)):
        return True
    return bool(re.match(r"(?i)read[^/]*" + READERS + r"[^/]*\.(txt|md)$", base))


def judge_filter(text, listing):
    """Failures for one p01-filter.txt (text) given its packet-manifest.txt bytes (None if absent)."""
    lines = text.splitlines()
    passes = [m for m in (PASS.match(l) for l in lines) if m]
    fails = []
    if any(l.startswith("P01-FILTER: REFUSED") for l in lines):
        fails.append("has a REFUSED line")
    if len(passes) != 1:
        fails.append(f"needs exactly one well-formed PASS line, has {len(passes)}")
        return fails
    fsha, msha = passes[0].group(1), passes[0].group(2)
    if fsha not in FILTER_SHAS:
        fails.append(f"filter sha {fsha[:12]} is not one the gate ran with (stale or unknown filter)")
    if listing is None:
        fails.append("packet-manifest.txt missing beside it")
    elif hashlib.sha256(listing).hexdigest() != msha:
        fails.append("packet-manifest.txt does not hash to the PASS line's packet_manifest_sha256 (other manifest)")
    return fails


def judge(added, read):
    """added: paths HEAD adds; read(path) -> bytes or None at HEAD. Returns failure strings."""
    fails = []
    filters = {p for p in added if os.path.basename(p) == "p01-filter.txt"}
    for p in sorted(p for p in added if is_report(p)):
        d = os.path.dirname(p)
        w = read(os.path.join(d, "p01-waiver.txt"))
        if w is not None:
            wl = [l.strip() for l in w.decode("utf-8", "replace").splitlines()]
            ids = [l for l in wl if WAIVER.match(l)]
            if not ids:
                fails.append(f"{p}: p01-waiver.txt names no director ruling (a line DIR-<ID>)")
            elif CLAUDE_READER in ids and not any(CLAUDE_ACCOUNT.search(l) for l in wl if l != CLAUDE_READER):
                fails.append(f"{p}: p01-waiver.txt cites {CLAUDE_READER} but names no Claude account")
            elif CLAUDE_READER in ids and any(OUTSIDE_NAMED.search(l) for l in wl if not WAIVER.match(l)):
                fails.append(f"{p}: p01-waiver.txt cites {CLAUDE_READER} but names an outside reader")
            elif PREGATE in ids and not any(VERDICT.match(l) for l in wl):
                fails.append(f"{p}: p01-waiver.txt cites {PREGATE} but carries no after-the-fact verdict line")
            continue
        f = os.path.join(d, "p01-filter.txt")
        if read(f) is None:
            fails.append(f"{p}: outside-read report with no p01-filter.txt beside it (P01: send via outside_read.sh)")
            continue
        filters.add(f)
    for f in sorted(filters):
        raw = read(f)
        if raw is None:
            continue
        for why in judge_filter(raw.decode("utf-8", "replace"), read(os.path.join(os.path.dirname(f), "packet-manifest.txt"))):
            fails.append(f"{f}: {why}")
    return fails


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, check=True).stdout


def check_base(repo, base, head="HEAD"):
    try:
        mb = git(repo, "merge-base", base, head).decode().strip()
        added = [p for p in git(repo, "diff", "--no-renames", "--diff-filter=A", "--name-only", "-z", mb, head)
                 .decode().split("\0") if p]
    except (subprocess.CalledProcessError, OSError) as e:
        print(f"OUTSIDE-READS :: CANNOT CHECK against --base {base}: {e}")
        return 2

    def read(path):
        r = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{head}:{path}"], capture_output=True)
        return r.stdout if r.returncode == 0 else None

    fails = judge(added, read)
    nrep = sum(is_report(p) for p in added)
    for f in fails:
        print("OUTSIDE-READS FAIL:", f)
    print(f"OUTSIDE-READS :: {len(added)} added files since merge-base {mb[:12]}; {nrep} outside-read reports; "
          + ("OK" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


def self_test():
    good_listing = b"0" * 64 + b"  ./a.py\n"
    msha = hashlib.sha256(good_listing).hexdigest()
    f_ok = sorted(FILTER_SHAS)[0]
    stale = "c11b6edcced15bed739a8cd89006da3edfa172cb3ec3d3e231af8f2f8010654e"   # the pre-gate filter
    passline = lambda fs, ms: f"OUTSIDE-PACKET PASS\nP01-FILTER: PASS filter_sha256={fs} packet_manifest_sha256={ms} utc=2026-12-15T21:30:00Z\n"
    R = "docs/orchestration/state/x/reads/r1-codex-school2/"
    cases = {   # name: (files at HEAD, added, want_fail)
        "good record passes": ({R + "report.md": b"r", R + "p01-filter.txt": passline(f_ok, msha).encode(),
                                R + "packet-manifest.txt": good_listing}, None, False),
        "report with no PASS record": ({R + "report.md": b"r"}, None, True),
        "stale filter sha": ({R + "report.md": b"r", R + "p01-filter.txt": passline(stale, msha).encode(),
                              R + "packet-manifest.txt": good_listing}, None, True),
        "PASS line for a different manifest": ({R + "report.md": b"r", R + "p01-filter.txt": passline(f_ok, "1" * 64).encode(),
                                                R + "packet-manifest.txt": good_listing}, None, True),
        "manifest listing missing": ({R + "report.md": b"r", R + "p01-filter.txt": passline(f_ok, msha).encode()}, None, True),
        "REFUSED record": ({R + "report.md": b"r", R + "p01-filter.txt": (passline(f_ok, msha) + "P01-FILTER: REFUSED rc=1 first_line=x\n").encode(),
                            R + "packet-manifest.txt": good_listing}, None, True),
        "two PASS lines": ({R + "report.md": b"r", R + "p01-filter.txt": (passline(f_ok, msha) * 2).encode(),
                            R + "packet-manifest.txt": good_listing}, None, True),
        "named report file (read5-...-codex-school-report.txt)": ({"docs/orchestration/s/reads/read5-a-codex-school-report.txt": b"r"}, None, True),
        "waiver without a ruling": ({R + "report.md": b"r", R + "p01-waiver.txt": b"ops said ok\n"}, None, True),
        "waiver with a ruling passes": ({R + "report.md": b"r", R + "p01-waiver.txt": b"DIR-RULING-P01-X-20261215\n"}, None, False),
        "STOP: read-8/report.txt with no record (no reader in path)": ({"docs/orchestration/s/fs4/read-8/report.txt": b"r"}, None, True),
        "read-setA139-2/last.md with no record": ({"docs/orchestration/s/a/reads/read-setA139-2/last.md": b"r"}, None, True),
        "read1-codex-school.txt with no record": ({"docs/orchestration/s/t/reads/read1-codex-school.txt": b"r"}, None, True),
        "CLAUDE-READER waiver naming the account passes": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\naccount: claude-school2\n"}, None, False),
        "CLAUDE-READER waiver naming codex-school": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\naccount: codex-school\n"}, None, True),
        "CLAUDE-READER waiver naming codex-school2": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\naccount: codex-school2\n"}, None, True),
        "CLAUDE-READER waiver with a bare school2 (no claude prefix)": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\naccount: school2\n"}, None, True),
        "CLAUDE-READER waiver with a Claude account AND an outside reader": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\naccount: claude-school\nreader: copilot\n"}, None, True),
        "CLAUDE-READER waiver with no account": ({"docs/orchestration/s/x/read-3/report.md": b"r",
            "docs/orchestration/s/x/read-3/p01-waiver.txt": b"DIR-RULING-P01-CLAUDE-READER-20261215\nnote: internal read\n"}, None, True),
        "PREGATE waiver with its verdict line passes": ({"docs/orchestration/s/t/read1/report.md": b"r",
            "docs/orchestration/s/t/read1/p01-waiver.txt": b"DIR-WAIVER-P01-PREGATE-20261215\nP01-FILTER: REFUSED rc=1 first_line=OUTSIDE-PACKET REFUSED\n"}, None, False),
        "PREGATE waiver with no verdict line": ({"docs/orchestration/s/t/read1/report.md": b"r",
            "docs/orchestration/s/t/read1/p01-waiver.txt": b"DIR-WAIVER-P01-PREGATE-20261215\n"}, None, True),
        "a non-read dir report.txt stays out of scope": ({"docs/orchestration/s/notes/thread/report.txt": b"r"}, None, False),
        "a non-reader report is out of scope": ({"docs/orchestration/s/notes/report.md": b"r"}, None, False),
        "outside docs/orchestration is out of scope": ({"tools/x/codex-report.txt": b"r"}, None, False),
        "a pre-existing report (not added) is not judged": ({R + "report.md": b"r"}, [], False),
    }
    bad = 0
    for name, (files, added, want) in cases.items():
        got = judge(list(files) if added is None else added, lambda p, fs=files: fs.get(p))
        ok = bool(got) == want
        bad += not ok
        print(("OK   " if ok else "WRONG"), name, "|", (got[0] if got else "no failure")[:110])
    # mutants: weaken one judgement at a time; the cases above must catch each
    real_shas, real_jf = globals()["FILTER_SHAS"], globals()["judge_filter"]
    real_verdict, real_acct, real_out = globals()["VERDICT"], globals()["CLAUDE_ACCOUNT"], globals()["OUTSIDE_NAMED"]
    real_isr = globals()["is_report"]
    mutants = {
        "drop the read-dir rule (R2 read*)": lambda: globals().update(is_report=lambda p: real_isr(p) and not (
            re.fullmatch(REPORT_NAME, os.path.basename(p), re.I) and re.match(r"(?i)read", os.path.basename(os.path.dirname(p)))
            and not re.search(r"(?i)" + READERS, os.path.basename(os.path.dirname(p))))),
        "drop the read*-reader name rule (R3)": lambda: globals().update(is_report=lambda p: real_isr(p) and not (
            re.match(r"(?i)read[^/]*" + READERS + r"[^/]*\.(txt|md)$", os.path.basename(p))
            and not re.search(r"(?i)" + READERS + r".*?" + REPORT_NAME + r"$", os.path.basename(p)))),
        "accept a PREGATE waiver without its verdict": lambda: globals().update(VERDICT=re.compile(r"")),
        "accept a CLAUDE-READER waiver without an account": lambda: globals().update(CLAUDE_ACCOUNT=re.compile(r"")),
        "make the claude prefix optional": lambda: globals().update(
            CLAUDE_ACCOUNT=re.compile(r"(?i)\b(claude[-_ ]?)?(school2?|bailey|personal)\b")),
        "allow an outside reader in a CLAUDE-READER waiver": lambda: globals().update(OUTSIDE_NAMED=re.compile(r"(?!x)x")),
        "accept any filter sha": lambda: globals().update(FILTER_SHAS=real_shas | {stale}),
        "skip the manifest hash": lambda: globals().update(judge_filter=lambda t, l: [x for x in real_jf(t, l) if "hash to" not in x and "missing" not in x]),
        "ignore REFUSED lines": lambda: globals().update(judge_filter=lambda t, l: real_jf("\n".join(x for x in t.splitlines() if "REFUSED" not in x), l)),
    }
    survived = 0
    for mname, apply in mutants.items():
        apply()
        try:
            caught = sum(bool(judge(list(fs) if a is None else a, lambda p, fs=fs: fs.get(p))) != w
                         for fs, a, w in cases.values())
        finally:
            globals().update(FILTER_SHAS=real_shas, judge_filter=real_jf, is_report=real_isr,
                             VERDICT=real_verdict, CLAUDE_ACCOUNT=real_acct, OUTSIDE_NAMED=real_out)
        survived += caught == 0
        print(("KILLED  " if caught else "SURVIVED"), mname, f"({caught} case(s))")
    print("OUTSIDE-READS SELF-TEST:", "ALL OK, mutants ALL KILLED" if not bad and not survived
          else f"FAIL (cases {bad}, survived {survived})")
    return 1 if bad or survived else 0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--head", default="HEAD", help="trial only: judge this revision instead of HEAD")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv[1:])
    if a.self_test:
        return self_test()
    if not a.base:
        ap.print_usage()
        return 2
    return check_base(a.repo, a.base, a.head)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
