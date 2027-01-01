"""Pilot diagnostics only. Each event contributes its muon weight once."""
from collections import Counter, defaultdict
import bisect
import json
import math
from pathlib import Path
import re
import sys

import hc_flux
from hc_flux import require

FATAL = re.compile(r"ERROR opening|STOP:|Fortran runtime error|forrtl: severe")
NOTICE = re.compile(r"ERROR\s+opening|STOP\s*:|bounds?\s+(?:check|error)|"
                     r"(?:above|below|greater than|less than|exceeds).*?bound|"
                     r"out of (?:array )?bounds|Fortran runtime error", re.I)
LEPTONS = (901, 902, 903)


def events(path):
    grouped = defaultdict(list)
    with path.open() as stream:
        for i, line in enumerate(stream, 1):
            fields = line.partition("#")[0].split()
            if not fields:
                continue
            r = tuple(float(x) for x in fields)
            require(len(r) == 15 and all(map(math.isfinite, r)) and
                    all(r[j].is_integer() for j in (0, 1, 2, 3, 12, 13)), f"bad row {i}")
            grouped[r[:2]].append(r)
    require(grouped, "no events")
    return grouped


def slope(energies, k):
    # Integer-indexed edges avoid cracks between adjacent cells.
    edges = [i*k/50 for i in range(5000//k+1)]
    counts = [[0]*5 for _ in range(1000//k)]
    for e in energies:
        if 1.5 <= e <= 100:
            j = min(len(edges)-2, bisect.bisect_right(edges, e)-1)
            counts[j//5][j % 5] += 1
    used = [row for row in counts if sum(row) >= 25]
    chi = math.fsum((x-sum(row)/5)**2/(sum(row)/5) for row in used for x in row)
    ndf = 4*len(used)
    j = 200//k
    return dict(points=len(used), chi2=chi if ndf else None, ndf=ndf,
                chi2_per_ndf=chi/ndf if ndf else None,
                below20=counts[j-1], above20=counts[j], step=k/10, min_energy=1.5)


def evaluate(grouped, hydrogen, k):
    runs = sorted({int(run) for run, _ in grouped})
    channels = Counter()
    weights, energies = [], []
    minimum = math.inf
    bad_spec = 0
    counts = Counter()
    shares = {name: [] for name in ("inner_C", "low_N", "low_pi", "negative_Eavail")}
    for key, rows in grouped.items():
        mu = [r for r in rows if r[2] in LEPTONS]
        require(len(mu) == 1 and mu[0][4] > 0, f"muon missing, multiple or invalid in {key}")
        w, channel, e = mu[0][4], int(mu[0][13]), mu[0][14]
        weights.append(w)
        energies.append(e)
        channels[channel] += 1
        spec = [r[2:4] for r in rows if r[4] == 0]
        bad_spec += spec != [(1, 1)]
        flags = Counter()
        available = []
        for r in rows:
            pid, charge, pw, x, y, z, E = r[2:9]
            if pid in LEPTONS or pw == 0:
                continue
            if pid == 1:
                flags["inner_C"] += not hydrogen and math.hypot(x, y, z) < 6
                flags["low_N"] += E < .938
                if charge == 1:
                    available.append(E-.93827)
            if pid == 101:
                flags["low_pi"] += E < .138
                if abs(charge) == 1:
                    available.append(E-.13957)
            if pid == 999 or (pid == 101 and charge == 0):
                available.append(E)
        eavail = math.fsum(available)
        minimum = min(minimum, eavail)
        flags["negative_Eavail"] = int(eavail < 0)
        counts.update(flags)
        for name, count in flags.items():
            if count:
                shares[name].append(w)
    sigma = math.fsum(weights)
    tail = math.fsum(w for w, e in zip(weights, energies) if e > 20)/sigma
    outside = sum(any(r[14] < 0 or r[14] > 100+1e-6 or not 0 <= r[14] <= 100 for r in rows)
                  for rows in grouped.values())
    qe, two, dis = channels[1], channels[35]+channels[36], channels[34]
    target = (qe == two == bad_spec == 0) if hydrogen else min(qe, two, dis) > 0
    t6 = {}
    for name, ws in shares.items():
        t6[name] = dict(events=len(ws), sigma_share=math.fsum(ws)/sigma)
        t6[name]["fraction"] = len(ws)/len(weights)
        if name == "negative_Eavail":
            t6[name]["minimum_GeV"] = minimum
        else:
            t6[name]["rows"] = counts[name]
    return dict(T2=dict(ok=max(energies) > 80 and .02 <= tail <= .12,
                        maximum=max(energies), sigma_fraction_above20=tail),
                T3=dict(ok=outside == 0, outside=outside),
                T4=dict(ok=target and len(runs) == 1, runs=runs, events=len(weights),
                        muons=len(weights), QE=qe, two_p_two_h=two, DIS=dis,
                        bad_H_spectators=bad_spec if hydrogen else None),
                T5=dict(ok=(1.5 <= sigma <= 3.5 if hydrogen else 2.5 <= sigma <= 5),
                        sigma=sigma), T6=t6, T7=slope(energies, k))


def runtime(folder, probe=False):
    rc = int((folder/"rc").read_text())
    log = folder/"gibuu.log"
    findings, fatal, read_error = [], None, None
    try:
        with log.open(errors="replace") as stream:
            for i, line in enumerate(stream, 1):
                match = FATAL.search(line)
                if match and fatal is None:
                    fatal = match.group()
                # Keep scanning for exact matches after the list fills.
                if len(findings) < 20 and (match or NOTICE.search(line)):
                    findings.append(dict(file=str(log), line_number=i, line=line.rstrip("\n")))
    except OSError as exc:
        read_error = str(exc)
    path = folder/"FinalEvents.dat"
    present = path.is_file() and path.stat().st_size > 0
    if probe and present:
        try:
            with path.open("rb") as stream:
                while stream.read(1 << 20):
                    pass
        except OSError:
            present = False
    return dict(ok=rc == 0 and present and (probe or fatal is None), rc=rc,
                events_present=present, log_error=fatal, log_findings=findings,
                log_read_error=read_error)


def task(n, k):
    folder = Path("gen", str(n))
    result = {f"T{i}": None for i in range(1, 8)}
    result.update(task=n, T1=dict(ok=False))
    try:
        result["T1"] = runtime(folder)
        if result["T1"]["events_present"]:
            result.update(evaluate(events(folder/"FinalEvents.dat"), n >= 3100, k))
    except (ValueError, OSError, OverflowError) as exc:
        result["error"] = str(exc)
        result["T4"] = dict(ok=False)
    return result


def report(folder):
    tables = hc_flux.checked(folder)
    chosen, alerts, grids = None, [], {}
    for k, n in ((1, 3001), (5, 3002)):
        c, h = task(n, k), task(n+100, k)
        ratio = None
        if c["T5"] and h["T5"]:
            ratio = h["T5"]["sigma"]/c["T5"]["sigma"]
        ratio_ok = ratio is not None and .50 <= ratio <= .80
        passed = ratio_ok and all((t[f"T{i}"] or {}).get("ok", False)
                                  for t in (c, h) for i in range(1, 6))
        if passed and chosen is None:
            chosen = k/10
        for t in (c, h):
            for name, row in (t["T6"] or {}).items():
                if row["sigma_share"] > .01:
                    alerts.append([t["task"], name, row["sigma_share"]])
        grids[str(k/10)] = dict(flux=tables[k][0], C=c, H=h, T5_ratio=ratio,
                                ratio_ok=ratio_ok, pass_T1_T5=passed)
    return dict(probe=runtime(Path("gen/3000"), probe=True),
                grids=grids, selected_step_GeV=chosen, T6_to_director=alerts,
                stop_neither_passed=chosen is None, source_sha256=hc_flux.SOURCE,
                sigma_unit="1e-38 cm^2/nucleon", production_weights_applied=False)


if __name__ == "__main__":
    op, path = sys.argv[1:]
    if op == "probe":
        startup = runtime(Path(path), probe=True)
        if not startup["ok"]:
            with open("pilot.json", "x") as f:
                print(json.dumps(dict(probe=startup, grids={}, selected_step_GeV=None), indent=2), file=f)
            sys.exit(4)
    elif op == "report":
        out = report(Path(path))
        text = json.dumps(out, indent=2, allow_nan=False)
        with open("pilot.json", "x") as f:
            print(text, file=f)
        print("T6 to director", out["T6_to_director"], "step", out["selected_step_GeV"])
        sys.exit(4 if out["stop_neither_passed"] else 0)
    else:
        raise ValueError(op)
