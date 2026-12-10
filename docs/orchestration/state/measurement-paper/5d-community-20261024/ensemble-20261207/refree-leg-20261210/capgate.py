"""The reference-free pilot leg's cap gate: each job's time limit against a projection from pilot-c's MEASURED submit.

Every measured number is parsed from the committed verdict (``../pilot-c-run-20261209/submit-verdict-20261210.txt``,
jobs 62947820/62947821, read from their sacct); nothing is typed. The projection, per pass:

    wall = overhead + tables + hash + slowest member

* overhead: pilot-c's main ElapsedRaw minus its table step and its two waves' slowest steps (the job script, the
  deploy checks, the environment, the preflight's lstat reads, the records);
* tables: the measured 135 table step, twice (this leg builds 135 and 139 on the main pass, none on the repeat);
* hash: ASSUMPTION (not measured; the smoke measures it): the preflight at each pass's start hashes the 1.55 GB 139
  input once, the two U-A dumps and the small records, at >= 20 MB/s, so at most HASH_S;
* slowest member: ASSUMPTION: each member takes at most MEMBER_FACTOR x the slowest measured m1 step (m1 is the same
  writer, code set and threads at the same packing; r1 is a central with no bootstrap, r2-r4 a replica as m1).

The gate passes only if each pass's projection fits inside its time limit (TL 0:45 submit, 0:30 debug smoke, the
same debug limit as pilot-c's smoke), the central projection (MEMBER_FACTOR 1) leaves the margin printed per mode, and
the 2-job reservation (2 x TL) is the login's THIS. The smoke's sacct then measures the hash and member steps; the
submit GO re-checks this projection against the smoke's numbers. ``--check`` exits 1 if capgate.json would change.

    python3 -I -B capgate.py [--check]
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICT = HERE.parent / "pilot-c-run-20261209/submit-verdict-20261210.txt"
OUT = HERE / "capgate.json"
sys.path.insert(0, str(HERE))
import make_refree_leg as mrl  # noqa: E402

HASH_S = 1600 * 1.0e6 / 20.0e6 + 30          # 1.6 GB at 20 MB/s, plus 30 s for the rest: 110 s
MEMBER_FACTOR = 1.5


def hms(tl):
    h, m, s = (int(x) for x in tl.split(":"))
    return 3600 * h + 60 * m + s


def measured(text):
    main = int(re.search(r"main [0-9:]+-[0-9:]+ \(ElapsedRaw ([0-9]+) s\)", text)[1])
    table = int(re.search(r"make-table COMPLETED 0:0 in ([0-9]+) s", text)[1])
    waves, pass_ = {}, None
    for word, w, body in re.findall(r"^  (main|repeat)? *wave ([12]): (.*)$", text, re.M):
        pass_ = word or pass_                     # an unlabelled wave line belongs to the pass above it
        waves[(pass_, int(w))] = {k: int(v) for k, v in re.findall(r"(\S+) ([0-9]+)", body)}
    if sorted(waves) != [("main", 1), ("main", 2), ("repeat", 1), ("repeat", 2)]:
        raise SystemExit(f"REFUSED: the verdict's wave lines parse to {sorted(waves)}")
    main_waves = [waves[("main", 1)], waves[("main", 2)]]
    m1 = max(v for w in waves.values() for k, v in w.items() if k == "m1-float32")
    overhead = main - table - sum(max(w.values()) for w in main_waves)
    return {"main_elapsed_s": main, "table_s": table, "m1_float32_max_s": m1, "overhead_s": overhead,
            "waves_s": {f"{p} {w}": v for (p, w), v in sorted(waves.items())}}


def gate():
    m = measured(VERDICT.read_text())
    def project(factor):
        member = factor * m["m1_float32_max_s"]
        return {"main": m["overhead_s"] + 2 * m["table_s"] + HASH_S + member,
                "repeat": m["overhead_s"] + HASH_S + member}
    passes, central = project(MEMBER_FACTOR), project(1.0)
    out = {"schema": "ensemble-refree-capgate/1", "verdict_file": VERDICT.relative_to(mrl.REPO).as_posix(),
           "measured": m, "assumptions": {"hash_s": HASH_S, "member_factor": MEMBER_FACTOR},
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
