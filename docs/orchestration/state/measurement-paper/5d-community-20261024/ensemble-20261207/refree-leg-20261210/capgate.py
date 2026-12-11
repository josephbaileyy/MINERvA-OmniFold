"""The reference-free pilot leg's cap gate: each job's time limit against a projection from pilot-c's MEASURED submit.

Every measured number is parsed from the committed verdict (``../pilot-c-run-20261209/submit-verdict-20261210.txt``,
jobs 62947820/62947821, read from their sacct); nothing is typed. The projection, per pass:

    wall = overhead + tables + hash + slowest member              (each pass adds its extra table hashes)

* overhead: pilot-c's main ElapsedRaw minus its table step and its two waves' slowest steps (the job script, the
  deploy checks, the environment, the preflight's lstat reads, the records); the repeat's from the repeat pass's
  own elapsed time (it re-hashes the table and runs C-REPEAT's comparisons);
* tables: the measured 135 table step, twice (this leg builds 135 and 139 on the main pass, none on the repeat);
* hash: ASSUMPTION (not measured; the smoke measures it): the preflight at each pass's start hashes the 1.55 GB 139
  input once, the two U-A dumps and the small records, at >= 20 MB/s, so at most HASH_S;
* table hashes: ASSUMPTION (reads 5, 6): the repeat hashes the main pass's two tables at its start and again at its
  end (resolved_after). pilot-c's measured repeat overhead holds ONE startup table hash, so the repeat adds one
  startup hash and two end hashes: 3 x TABLE_GB at >= 20 MB/s, TABLE_GB being the declaration's bound on a table
  (ENSEMBLE-DECLARATION.md:406, "at most the central's 1.2154 GB"), so at most TABLE_HASH_S. The main pass hashes
  its second table twice more than pilot-c's (the runner after the table step, the job script's receipt at its end),
  so at most MAIN_TABLE_HASH_S (read 7);
* slowest member: ASSUMPTION: each member takes at most MEMBER_FACTOR x the slowest measured m1 step (m1 is the same
  writer, code set and threads at the same packing; r1 is a central with no bootstrap, r2-r4 a replica as m1).

The gate passes only if each pass's projection fits inside its time limit (TL 0:45 submit, 0:30 debug smoke, the
same debug limit as pilot-c's smoke), the central projection (MEMBER_FACTOR 1) leaves the margin printed per mode, and
the 2-job reservation (2 x TL) is the login's THIS. The smoke's sacct then measures the hash and member steps; the
submit GO re-checks this projection against the smoke's numbers. ``--check`` exits 1 if capgate.json would change.

    python3 -I -B capgate.py [--check]
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICT = HERE.parent / "pilot-c-run-20261209/submit-verdict-20261210.txt"
#: the measured record, pinned (read 4, A6: the parse below cannot tell a consistent edit from the record)
VERDICT_SHA256 = "59a2479f2ee5c1c94666f5c831b1432a6c26f9e7eb298ee6f03a914bc9c03265"
OUT = HERE / "capgate.json"
sys.path.insert(0, str(HERE))
import make_refree_leg as mrl  # noqa: E402

HASH_S = 1600 * 1.0e6 / 20.0e6 + 30          # 1.6 GB at 20 MB/s, plus 30 s for the rest: 110 s
TABLE_GB = 1.2154                              # ENSEMBLE-DECLARATION.md:406: a table is at most the central's
TABLE_HASH_S = 3 * TABLE_GB * 1.0e9 / 20.0e6    # the repeat's 2nd startup hash + 2 end hashes at 20 MB/s: 182.3 s
MAIN_TABLE_HASH_S = 2 * TABLE_GB * 1.0e9 / 20.0e6   # the main pass's 2nd table: runner + job-script receipt: 121.5 s
MEMBER_FACTOR = 1.5


def hms(tl):
    """HH:MM:SS (hours 00-23, minutes and seconds 00-59) in seconds; anything else refuses (read 4, A6)."""
    m = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])", tl)
    if not m:
        raise SystemExit(f"REFUSED: {tl!r} is not a clock time HH:MM:SS")
    return 3600 * int(m[1]) + 60 * int(m[2]) + int(m[3])


def measured(text):
    """The verdict's timings. Fails closed (second read 2 and closure read 3, 2026-12-11): one line per pass and wave
    (waves 1 and 2 only), every token of a wave line a `<member> <seconds>` pair, no member twice in a pass, the same
    members in each wave of both passes and as many as the preflight's attempts, each pass's clock times equal to its
    elapsed seconds, and each pass's waves within them."""
    one = lambda pat: re.findall(pat, text)  # noqa: E731
    main, rep, table = (one(r"main ([0-9:]+)-([0-9:]+) \(ElapsedRaw ([0-9]+) s\)"),
                        one(r"repeat ([0-9:]+)-([0-9:]+) \(([0-9]+) s\)"), one(r"make-table COMPLETED 0:0 in ([0-9]+) s"))
    if not (len(main) == len(rep) == len(table) == 1):
        raise SystemExit(f"REFUSED: the verdict names {len(main)} main, {len(rep)} repeat and {len(table)} table timings")
    elapsed, table = {}, [int(table[0])]
    for p, (start, end, secs) in (("main", main[0]), ("repeat", rep[0])):
        if (hms(end) - hms(start)) % 86400 != int(secs):
            raise SystemExit(f"REFUSED: the {p} pass ran {start}-{end}, not {secs} s")
        elapsed[p] = int(secs)
    counts = set(re.findall(r"preflight: ([0-9]+) attempts, ([0-9]+) deferred", text))
    if len(counts) != 1 or next(iter(counts))[1] != "0":
        raise SystemExit(f"REFUSED: the verdict's preflight lines name {sorted(counts)} (attempts, deferred), not one")
    attempts = {int(next(iter(counts))[0])}
    for line in text.splitlines():                # every wave-like timing line parses, or the gate refuses (A6)
        if re.match(r"^\s*(main|repeat)?\s*wave\b", line) and not re.fullmatch(
                r"  (main|repeat)? *wave [0-9]+: \S+ [0-9]+(, \S+ [0-9]+)*", line):
            raise SystemExit(f"REFUSED: the verdict's timing line {line!r} does not parse")
    waves, pass_ = {}, None
    for word, w, body in re.findall(r"^  (main|repeat)? *wave ([0-9]+): (.*)$", text, re.M):
        pass_ = word or pass_                     # an unlabelled wave line belongs to the pass above it
        if pass_ is None or (pass_, int(w)) in waves:
            raise SystemExit(f"REFUSED: the verdict's wave {w} line for pass {pass_} is unlabelled or repeated")
        if not re.fullmatch(r"\S+ [0-9]+(, \S+ [0-9]+)*", body.strip()):
            raise SystemExit(f"REFUSED: the verdict's {pass_} wave {w} line is not <member> <s>, ...: {body!r}")
        waves[(pass_, int(w))] = re.findall(r"(\S+) ([0-9]+)", body)
    if sorted(waves) != [("main", 1), ("main", 2), ("repeat", 1), ("repeat", 2)]:
        raise SystemExit(f"REFUSED: the verdict's wave lines parse to {sorted(waves)}")
    for p in ("main", "repeat"):
        names = [k for w in (1, 2) for k, _ in waves[(p, w)]]
        if len(names) != len(set(names)):
            raise SystemExit(f"REFUSED: a member appears twice in the {p} pass")
        if len(names) != min(attempts):
            raise SystemExit(f"REFUSED: the {p} pass's waves time {len(names)} members, not the {min(attempts)} attempts")
    for w in (1, 2):
        if {k for k, _ in waves[("main", w)]} != {k for k, _ in waves[("repeat", w)]}:
            raise SystemExit(f"REFUSED: wave {w} times other members in the main and the repeat pass")
    waves = {k: {n: int(v) for n, v in w} for k, w in waves.items()}
    slowest = {p: sum(max(waves[(p, w)].values()) for w in (1, 2)) for p in ("main", "repeat")}
    overhead = {"main": elapsed["main"] - table[0] - slowest["main"], "repeat": elapsed["repeat"] - slowest["repeat"]}
    if min(overhead.values()) < 0:
        raise SystemExit(f"REFUSED: the waves exceed their pass's elapsed time: {overhead}")
    m1 = max(v for w in waves.values() for k, v in w.items() if k == "m1-float32")
    return {"main_elapsed_s": elapsed["main"], "repeat_elapsed_s": elapsed["repeat"], "table_s": table[0],
            "m1_float32_max_s": m1, "overhead_s": overhead["main"], "repeat_overhead_s": overhead["repeat"],
            "waves_s": {f"{p} {w}": v for (p, w), v in sorted(waves.items())}}


def gate():
    raw = VERDICT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != VERDICT_SHA256:
        raise SystemExit(f"REFUSED: {VERDICT.name} is not the pinned verdict {VERDICT_SHA256[:8]}")
    m = measured(raw.decode())
    def project(factor):
        member = factor * m["m1_float32_max_s"]
        return {"main": m["overhead_s"] + 2 * m["table_s"] + HASH_S + MAIN_TABLE_HASH_S + member,
                "repeat": m["repeat_overhead_s"] + HASH_S + TABLE_HASH_S + member}   # its own measured overhead
    passes, central = project(MEMBER_FACTOR), project(1.0)
    out = {"schema": "ensemble-refree-capgate/1", "verdict_file": VERDICT.relative_to(mrl.REPO).as_posix(),
           "measured": m, "assumptions": {"hash_s": HASH_S, "member_factor": MEMBER_FACTOR, "table_hash_s": TABLE_HASH_S, "main_table_hash_s": MAIN_TABLE_HASH_S},
           "projection_s": {k: round(v, 1) for k, v in passes.items()},
           "central_projection_s": {k: round(v, 1) for k, v in central.items()}, "modes": {}}
    ok = True
    for mode, tl, this, roster in (("submit", mrl.TL_SUBMIT, mrl.THIS_SUBMIT, mrl.ROSTER_SUBMIT),
                                   ("smoke", mrl.TL_SMOKE, mrl.THIS_SMOKE, mrl.ROSTER_SMOKE)):
        limit = hms(tl)
        fits = all(v <= limit for v in passes.values()) and len(roster.split(",")) <= 4   # one wave of <= 4 lanes
        reserve = round(2 * limit / 3600, 3)
        ok &= fits and float(this) == reserve
        out["modes"][mode] = {"time_limit": tl, "limit_s": limit, "fits_limit": fits,
                              "margin_bounded": round(limit / max(passes.values()), 2),
                              "margin_central": round(limit / max(central.values()), 2),
                              "reserve_gpu_node_h": reserve, "login_THIS": this,
                              "projected_use_gpu_node_h": round(sum(passes.values()) / 3600, 3)}
    out["pass"] = ok
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    raw = (json.dumps(gate(), indent=1, sort_keys=True) + "\n").encode()
    if argv == ["--check"]:
        same = OUT.exists() and OUT.read_bytes() == raw
        print("capgate: " + ("OK" if same else "DRIFT"))
        return 0 if same and json.loads(raw)["pass"] else 1
    OUT.write_bytes(raw)
    print(raw.decode())
    return 0 if json.loads(raw)["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
