"""Is there a jump at 20 GeV in the small test? science's definition of 1 January 2027, from the output of one reading.

  python3 -IB jump_ratio.py <s.out of the reading>

R = [sum of muon weights / integral of E x flux] for 20 to 30 GeV, divided by the same for 15 to 20 GeV. Each task's sums are
first divided by its own target's average, which is the mean of the two grids' total sums; then all four tasks are added.
A jump is R below 0.85 or above 1.10. These limits hold for the small test only.
Exit 0: no jump and nothing found in the logs. 4: a jump, or an error text in a log: it goes to the director. 3: no answer.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

FLUX = Path(__file__).resolve().parent.parent/"flux_phi_t.json"
FLUX_SHA = "5d8e469d6edbee0a66f9b43af944bc7b82ea45e98d54b74bbad9802092f5bc78"   # hc_flux.py's SOURCE
LOW, HIGH = .85, 1.10
TARGETS = dict(C=("3001", "3002"), H=("3101", "3102"))
WINDOWS = ((10, 15), (15, 20), (20, 30), (30, 50))


def energy_flux():
    """Integral of E x flux over each window; the flux is flat inside each of its bins, as in GiBUU's input."""
    raw = FLUX.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FLUX_SHA:
        raise ValueError("flux file")
    d = json.loads(raw)
    edges = [round(x, 9) for x in d["edges"]]
    out = {}
    for lo, hi in WINDOWS:
        if lo not in edges or hi not in edges:
            raise ValueError("a window ends inside a flux bin")
        out[f"{lo}-{hi}"] = math.fsum(v*(a+b)/2 for a, b, v in zip(edges, edges[1:], d["content"]) if lo <= a and b <= hi)
    return out


def level(runs, window, integral, tasks):
    """Sum of weights over the integral of E x flux, and its statistical error, for these tasks together."""
    s = v = 0.0
    for names in TARGETS.values():
        mean = math.fsum(runs[n]["events"]["all"]["sum_w"] for n in names)/len(names)
        for n in names:
            if n in tasks:
                w = runs[n]["events"][window]
                s += w["sum_w"]/mean
                v += w["sum_w2"]/mean**2
    return s/integral[window], math.sqrt(v)/integral[window]


def ratio(runs, integral, tasks, top="20-30", bottom="15-20"):
    (a, da), (b, db) = (level(runs, w, integral, tasks) for w in (top, bottom))
    if not a or not b:
        raise ValueError(f"no events in {top} or {bottom} GeV")
    return a/b, a/b*math.hypot(da/a, db/b)


def main(path):
    text = Path(path).read_text()
    if text.count("BEGIN WINDOW-SUMS\n") != 1 or text.count("END WINDOW-SUMS\n") != 1:
        raise ValueError("not one result in the output")
    d = json.loads(text.split("BEGIN WINDOW-SUMS\n")[1].split("END WINDOW-SUMS\n")[0])
    if d["faults"] or not text.endswith("\nread rc=0\n"):
        raise ValueError(f"the reading has faults: {d['faults']}")
    runs, integral = d["runs"], energy_flux()
    every = [n for names in TARGETS.values() for n in names]
    hit = False
    for n in every:
        log = runs[n]["log"]
        hit = hit or log["FATAL"] is not None
        print(f"run {n}, log of {log['all_lines']} lines: FATAL {json.dumps(log['FATAL'])}, NOTICE {json.dumps(log['NOTICE'])}")
    r, err = ratio(runs, integral, every)
    for label, tasks in [(n, [n]) for n in every]:
        print("for information, run %s alone: R = %.3f +- %.3f" % ((label,) + ratio(runs, integral, tasks)))
    for top in ("10-15", "30-50"):
        print("for information, %s over 15-20 GeV, all four: %.3f +- %.3f" % ((top,) + ratio(runs, integral, every, top)))
    jump = not LOW <= r <= HIGH
    print(f"R = {r:.4f} +- {err:.4f} (20 to 30 over 15 to 20 GeV, all four runs; limits {LOW} and {HIGH}): "
          + ("A JUMP, to the director" if jump else "no jump"))
    print("error texts (FATAL) in the logs: " + ("YES, to the director" if hit else "none"))
    return 4 if jump or hit else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    try:
        sys.exit(main(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        print(f"NO ANSWER: {exc}")
        sys.exit(3)
