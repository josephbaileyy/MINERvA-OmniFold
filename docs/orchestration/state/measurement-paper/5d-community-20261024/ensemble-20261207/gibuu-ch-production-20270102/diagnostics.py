"""Whole-log readings and signed diagnostics for the production sample."""
import bisect
from collections import Counter
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

import hc_combine
import hc_flux
from hc_flux import require
import production

HERE = Path(__file__).resolve().parent
WINDOWS = ((10, 15), (15, 20), (20, 30), (30, 50))
STAMP = re.compile(r"STOP: (\d\d\.\d\d\.\d{4})[ \t]+(\d\d:\d\d:\d\d)[ \t]*")
FINISHED = "BUU simulation: finished"
INNER_ALERT = .02  # printed for the director; never a fault
INNER_EDGES = (.93827,.94827,.95827,.96827,.97827,.98827,.99827,1.00827,1.01827,1.02827,1.03827)  # GeV, mass + 0 to 100 MeV
INNER_BINS = ("below_0",*(f"{i}-{i+10}" for i in range(0,100,10)),"from_100")


def search(stream):
    found = {name: None for name in ("FATAL", "NOTICE")}
    last, stops, finished, lines = None, 0, 0, 0
    for i, line in enumerate(stream, 1):
        lines = i
        if line.strip():
            last = (i, line.rstrip("\r\n"))
        stops += "STOP:" in line
        finished += FINISHED in line
        for name in found:
            match = getattr(hc_combine, name).search(line)
            if match:
                hit = found[name]
                if hit is None:
                    hit = found[name] = dict(lines=0, texts=Counter(), first=[])
                hit["lines"] += 1
                hit["texts"][match.group()[:80]] += 1
                if len(hit["first"]) < 20:
                    hit["first"].append(dict(line_number=i, line=line.rstrip("\r\n")[:300]))
    return dict(**found, all_lines=lines,
                last_line=dict(line_number=last[0], line=last[1][:300]) if last else None,
                stop_lines=stops, finished_lines=finished,
                end_stamp_ok=bool(last and valid_stamp(last[1])))


def valid_stamp(line):
    stamp = STAMP.fullmatch(line)
    if not stamp:
        return False
    try:
        datetime.strptime(" ".join(stamp.groups()), "%d.%m.%Y %H:%M:%S")
    except ValueError:
        return False
    return True


def runtime(folder):
    rc = int((folder/"rc").read_text())
    event_file = folder/"FinalEvents.dat"
    present = event_file.is_file() and not event_file.is_symlink() and event_file.stat().st_size > 0
    with (folder/"gibuu.log").open(encoding="utf-8", errors="replace") as stream:
        log = search(stream)
    return dict(ok=rc == 0 and present and normal_log(log),rc=rc,events_present=present,log=log)


def normal_log(log):
    fatal = log["FATAL"] or {"lines":0,"texts":{}}
    # Exactly one normal, full STOP line. Any other fatal hit fails.
    return (log["end_stamp_ok"] and log["stop_lines"] == log["finished_lines"] == 1
            and fatal["lines"] == 1 and fatal["texts"] == {"STOP:":1})


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1 << 20),b""):
            sha.update(block)
    return sha.hexdigest()


def event(rows, hydrogen, limits, key):
    mu = [r for r in rows if r[2] in hc_combine.LEPTONS]
    require(len(mu) == 1 and mu[0][2:4] == (902, -1) and mu[0][4] != 0,
            f"{key}: missing, multiple or invalid muon")
    m, = mu
    w, channel, energy = m[4], int(m[13]), m[14]
    require(all(r[13:] == m[13:] for r in rows), f"{key}: inconsistent channel or energy")
    spec = [r[2:4] for r in rows if r[4] == 0]
    rule = limits["struck_row"]
    if hydrogen:
        require(spec == [(rule["nucleon_id"],rule["proton_charge"])]*rule["H_protons"],
                f"{key}: hydrogen struck proton")
    else:
        cap = rule["C_two_nucleon_max"] if channel in rule["C_two_nucleon_channels"] else rule["C_default_max"]
        require(len(spec) <= cap and all(pid == rule["nucleon_id"] and q in rule["nucleon_charges"]
                                         for pid,q in spec), f"{key}: invalid struck nucleon rows")
    require(all(r[4] in (0,w) for r in rows), f"{key}: particle weight differs from muon")
    require(w > 0 or (not hydrogen and channel in limits["negative_channels"]),
            f"{key}: negative weight in forbidden target/channel {channel}")
    return m, channel, energy


def event_flags(rows, hydrogen):
    flags, available = Counter(), []
    for r in rows:
        pid, charge, w, x, y, z, en = r[2:9]
        if pid in hc_combine.LEPTONS or w == 0:
            continue
        if pid == 1:
            flags["inner_C"] += not hydrogen and math.hypot(x, y, z) < 6
            flags["low_N"] += en < .938
            if charge == 1:
                available.append(en-.93827)
        if pid == 101:
            flags["low_pi"] += en < .138
            if abs(charge) == 1:
                available.append(en-.13957)
        if pid == 999 or (pid == 101 and charge == 0):
            available.append(en)
    eavail = math.fsum(available)
    flags["negative_Eavail"] = int(eavail < 0)
    return flags, eavail


def muon_bins():
    edges = json.loads((HERE/"muon_bins.json").read_text())
    pt, pz = (edges["edges"][k] for k in ("pt", "pz"))
    return pt, pz, set(edges["keep"]), math.radians(edges["theta_degrees"])


def muon_bin(m, bins):
    pt_edges, pz_edges, keep, angle = bins
    pt, pz = math.hypot(*m[9:11]), m[11]
    if not (pt_edges[0] <= pt <= pt_edges[-1] and pz_edges[0] <= pz <= pz_edges[-1]
            and math.atan2(pt, pz) < angle):
        return None
    a, b = (min(len(edges)-2, bisect.bisect_right(edges, x)-1)
            for edges, x in ((pt_edges, pt), (pz_edges, pz)))
    i = a*(len(pz_edges)-1)+b
    return i if i in keep else None


def highest_limit(n, source, probability):
    total = math.fsum(v for _, _, v in source)
    need = -math.log(probability)
    above = 0.0
    for a, b, content in reversed(source):
        add = n*content/total
        if above+add >= need:
            return (b-(b-a)*(need-above)/add)/10
        above += add
    return None


def signed_weight(w, energy, k, tables):
    return w*hc_flux.production_weight(energy, tables) if k == 5 else w


def moment(weights, scale=1):
    return dict(muons=len(weights), sum_w=math.fsum(weights)/scale,
                sum_w2=math.fsum(w*w for w in weights)/(scale*scale))


def sums(energies, weights):
    out = {"all": moment(weights)}
    for lo, hi in WINDOWS:
        out[f"{lo}-{hi}"] = moment([w for e, w in zip(energies, weights) if lo <= e < hi])
    return out


def validate_events(grouped, hydrogen, limits):
    """Check all rows and events before constructing reportable sums."""
    runs = sorted({int(run) for run, _ in grouped})
    errors = []
    n_bad = 0
    outside = []
    n_outside = 0
    channels, positive, negative = Counter(), [], []
    struck = {}
    for key, rows in grouped.items():
        energies = [r[14] for r in rows if not 0 <= r[14] <= limits["upper_cut_GeV"]]
        if energies:
            n_outside += 1
            if len(outside) < 5:
                outside.append(dict(event=key, energies=energies[:5]))
        candidates = [r for r in rows if r[2] in hc_combine.LEPTONS]
        if len(candidates) == 1:
            channel = int(candidates[0][13])
            count = sum(r[4] == 0 for r in rows)
            struck.setdefault(channel,dict.fromkeys(("0","1","2","more"),0))[str(count) if count <= 2 else "more"] += 1
        try:
            mu, channel, _ = event(rows, hydrogen, limits, key)
        except ValueError as exc:
            n_bad += 1
            if len(errors) < 10:
                errors.append(str(exc))
            continue
        channels[channel] += 1
        (negative if mu[4] < 0 else positive).append(mu[4])
    qe, two, dis = channels[1], channels[35]+channels[36], channels[34]
    target_ok = qe == two == 0 if hydrogen else min(qe, two, dis) > 0
    return dict(T3=dict(ok=n_outside == 0, outside=n_outside, first=outside),
                T4=dict(ok=not n_bad and len(runs) == 1 and target_ok, runs=runs, channels=channels,
                        QE=qe, two_p_two_h=two, DIS=dis, invalid_events=n_bad, first=errors,
                        zero_weight_rows_by_channel=struck,
                        negative_events=len(negative), negative_sum_w=math.fsum(negative),
                        positive_sum_w=math.fsum(positive)))


def t6_rows(events, hydrogen):
    shares = {name: [] for name in ("inner_C","low_N","low_pi","negative_Eavail")}
    counts, all_weights = Counter(), []
    minimum = math.inf
    for rows, w in events:
        all_weights.append(w)
        flags, available = event_flags(rows, hydrogen)
        minimum = min(minimum, available)
        counts.update(flags)
        for name, count in flags.items():
            if count:
                shares[name].append(w)
    sigma = math.fsum(all_weights)
    require(all_weights and sigma > 0, "nonpositive usable signed cross section")
    t6 = {name: dict(events=len(ws), rows=counts[name], sum_w=math.fsum(ws),
                     sigma_share=math.fsum(ws)/sigma, fraction=len(ws)/len(all_weights))
          for name, ws in shares.items()}
    t6["negative_Eavail"]["minimum_GeV"] = minimum
    return t6


def inner_protons(events):
    """Protons within 6 fm of the centre, by energy minus mass in MeV. Prints only.

    rows counts protons. sum_w counts an event once in each line it belongs to.
    If the events' total weight is zero, sigma_share is null and there is no alert."""
    rows_in, weights, total = Counter(), {name: [] for name in (*INNER_BINS,"above_50")}, []
    for rows, w in events:
        total.append(w)
        seen = Counter()
        for r in rows:
            pid, charge, rw, x, y, z, en = r[2:9]
            if rw == 0 or pid != 1 or charge != 1 or math.hypot(x, y, z) >= 6:
                continue
            seen[INNER_BINS[bisect.bisect_right(INNER_EDGES,en)]] += 1  # lower edge belongs to the line
            seen["above_50"] += en > .98827
        rows_in.update(seen)
        for name, count in seen.items():
            if count:
                weights[name].append(w)
    sigma = math.fsum(total)
    return {name: dict(events=len(ws), rows=rows_in[name], sum_w=math.fsum(ws),
                       sigma_share=math.fsum(ws)/sigma if sigma else None)
            for name, ws in weights.items()}


def signed_t7(energies, weights, k):
    out = hc_combine.slope(energies, k)
    for side,i0 in (("below20",1000//k-5),("above20",1000//k)):
        out[f"signed_{side}"] = [
            moment([w for e,w in zip(energies,weights) if i*k/50 <= e < (i+1)*k/50])
            for i in range(i0,i0+5)]
    return out


def evaluate(grouped, hydrogen, k, tables, data, bins, source, checks=None):
    limits = data["production"]["limits"]
    checks = validate_events(grouped,hydrogen,limits) if checks is None else checks
    if any(not v["ok"] for v in checks.values()):
        return checks
    energies, weights, weighted_rows = [], [], []
    muons = {i: [] for i in bins[2]}
    for key, rows in grouped.items():
        m, _, energy = event(rows,hydrogen,limits,key)
        w = signed_weight(m[4],energy,k,tables)
        energies.append(energy)
        weights.append(w)
        weighted_rows.append((rows,w))
        i = muon_bin(m,bins)
        if i is not None:
            muons[i].append(w)
    windows = sums(energies,weights)
    sigma = windows["all"]["sum_w"]
    require(weights and sigma > 0, "nonpositive usable signed cross section")
    tail = math.fsum(w for e,w in zip(energies,weights) if e > 20)/sigma
    threshold = highest_limit(len(weights),source,limits["false_alarm"])
    lo,hi = limits["above20_sigma_fraction"]
    xmin,xmax = limits["sigma_H" if hydrogen else "sigma_C"]
    inner = {} if hydrogen else dict(inner_protons_MeV=inner_protons(weighted_rows))
    return dict(**checks,**inner,T2=dict(ok=threshold is not None and max(energies) > threshold and lo <= tail <= hi,
                                maximum_GeV=max(energies),threshold_GeV=threshold,sigma_fraction_above20=tail),
                T5=dict(ok=xmin <= sigma <= xmax,sigma=sigma),T6=t6_rows(weighted_rows,hydrogen),
                T7=signed_t7(energies,weights,k),windows=windows,
                muon_bins={str(i):moment(ws) for i,ws in muons.items()})


def mean_moment(records, n):
    return dict(muons=sum(d["muons"] for d in records),
                sum_w=math.fsum(d["sum_w"] for d in records)/n,
                sum_w2=math.fsum(d["sum_w2"] for d in records)/(n*n))


def energy_flux(source, lo, hi):
    return math.fsum(v*(min(b/10,hi)**2-max(a/10,lo)**2)/(2*((b-a)/10))
                     for a,b,v in source if min(b/10,hi) > max(a/10,lo))


def jump(windows, source, limits):
    a, b = (windows[key] for key in ("20-30", "15-20"))
    if min(a["sum_w"], b["sum_w"]) <= 0:
        return dict(ok=False, reason="nonpositive window", ratio=None, relative_error=None)
    factor = energy_flux(source,15,20)/energy_flux(source,20,30)
    ratio = a["sum_w"]/b["sum_w"]*factor
    rel = math.hypot(math.sqrt(a["sum_w2"])/a["sum_w"], math.sqrt(b["sum_w2"])/b["sum_w"])
    low, high = limits["jump_interval"]
    return dict(ok=low <= ratio <= high and rel < limits["jump_relative_error"],
                jump=not low <= ratio <= high, ratio=ratio, relative_error=rel, error=ratio*rel)


def target_moments(runs, source, limits):
    n = len(runs)
    windows = {key: mean_moment([r["windows"][key] for r in runs], n) for key in runs[0]["windows"]}
    bins = {key: mean_moment([r["muon_bins"][key] for r in runs], n) for key in runs[0]["muon_bins"]}
    pos = math.fsum(r["T4"]["positive_sum_w"] for r in runs)
    neg = math.fsum(r["T4"]["negative_sum_w"] for r in runs)
    total = math.fsum(r["windows"]["all"]["sum_w"] for r in runs)
    n_events = windows["all"]["muons"]
    t6 = {}
    for category in runs[0]["T6"]:
        pieces = [r["T6"][category] for r in runs]
        w = math.fsum(r["sum_w"] for r in pieces)
        count = sum(r["events"] for r in pieces)
        t6[category] = dict(events=count, rows=sum(r["rows"] for r in pieces),
                            fraction=count/n_events, sum_w=w/n, sigma_share=w/total)
        if category == "negative_Eavail":
            t6[category]["minimum_GeV"] = min(r["minimum_GeV"] for r in pieces)
    inner = {}
    if "inner_protons_MeV" in runs[0]:
        for name in (*INNER_BINS,"above_50"):
            pieces = [r["inner_protons_MeV"][name] for r in runs]
            w = math.fsum(r["sum_w"] for r in pieces)
            inner[name] = dict(events=sum(r["events"] for r in pieces), rows=sum(r["rows"] for r in pieces),
                               sum_w=w/n, sigma_share=w/total)
    return dict(windows=windows,muon_bins=bins,jump=jump(windows,source,limits),T6=t6,inner_protons_MeV=inner,
                negative_over_positive=-neg/pos)



def combine(c, h, maximum):
    cw, hw = 12/13, 1/13
    c_err = cw*math.sqrt(c["sum_w2"])
    h_err = hw*math.sqrt(h["sum_w2"])
    return dict(sum_w=cw*c["sum_w"]+hw*h["sum_w"],
                sum_w2=cw*cw*c["sum_w2"]+hw*hw*h["sum_w2"],
                C_stat=c_err, H_stat=h_err, H_stat_ok=h_err <= maximum*c_err)


def inner_alert(inner, task):
    share = inner["above_50"]["sigma_share"] if inner else 0
    return [dict(task=task,reason="inner protons above 50 MeV",share=share)] if share is not None and share > INNER_ALERT else []


def report(root, grid_dir, data):
    gen = root/"gen"
    k = production.step(data)
    tables = hc_flux.checked(grid_dir)
    source,bins = hc_flux.source(),muon_bins()
    limits = data["production"]["limits"]
    ids = production.run_ids(data)
    faults,alerts,runs,events_seen = [],[],{},{}

    try:
        production.directory_ids(gen,data)
    except (OSError,ValueError) as exc:
        faults.append(str(exc))
    for n in ids:
        folder = gen/str(n)
        name,spec = production.target(data,n)
        run = runs[str(n)] = dict(task=n,target=name,seed=production.seed(data,n),
                                  ensembles=spec["ensembles"],threads=spec["threads"])
        try:
            require(folder.is_dir() and not folder.is_symlink(), "missing or invalid task directory")
            run["T1"] = runtime(folder)
            if not run["T1"]["ok"]:
                faults.append(f"{n}: T1")
            if not run["T1"]["events_present"]:
                continue
            path = folder/"FinalEvents.dat"
            sha = run["event_sha256"] = digest(path)
            if sha in events_seen:
                faults.append(f"{n}: duplicate events of task {events_seen[sha]}")
            events_seen[sha] = n
            run.update(validate_events(hc_combine.events(path),name=="H",limits))
            faults.extend(f"{n}: {key}" for key in ("T3","T4") if not run[key]["ok"])
            if name=="C" and run["T4"]["ok"] and run["T4"]["negative_events"] == 0:
                alerts.append(dict(task=n,reason="no negative carbon event"))
        except (ValueError,OSError,OverflowError) as exc:
            faults.append(f"{n}: {exc}")
    carbon = [r["T4"] for r in runs.values() if r["target"]=="C" and "T4" in r]
    if len(carbon) == 80:
        pos = math.fsum(r["positive_sum_w"] for r in carbon)
        neg = math.fsum(r["negative_sum_w"] for r in carbon)
        if not pos > 0 or -neg/pos > limits["negative_C_fraction"]:
            faults.append("T4: carbon negative/positive weight exceeds 1% or has no positive weight")
    for n in ids if not faults else ():
        run = runs[str(n)]
        path = gen/str(n)/"FinalEvents.dat"
        try:
            # Use the exact file that passed the all-file check above.
            raw = path.read_bytes()
            require(hashlib.sha256(raw).hexdigest() == run["event_sha256"], "event file changed during checks")
            with io.StringIO(raw.decode()) as stream:
                grouped = hc_combine.grouped_events(stream)
            del raw
            run.update(evaluate(grouped,run["target"]=="H",k,tables,data,bins,source,
                                checks={key:run[key] for key in ("T3","T4")}))
            faults.extend(f"{n}: T{i}" for i in (2,5) if not run[f"T{i}"]["ok"])
            for name,row in run["T6"].items():
                if row["sigma_share"] > limits["T6_share"]:
                    alerts.append(dict(task=n,reason="T6",item=name,share=row["sigma_share"]))
            alerts.extend(inner_alert(run.get("inner_protons_MeV"),n))
            if (run["T7"]["chi2_per_ndf"] or 0) > limits["T7_chi2_per_ndf"]:
                alerts.append(dict(task=n,reason="T7",chi2_per_ndf=run["T7"]["chi2_per_ndf"]))
        except (ValueError,OSError,OverflowError) as exc:
            faults.append(f"{n}: {exc}")
    lim = limits
    groups = {t: [r for r in runs.values() if r["target"] == t and "windows" in r] for t in ("C","H")}
    targets, ch, ratio = {}, {}, None
    if all(len(rows) == 80 for rows in groups.values()):
        targets = {t:target_moments(rows, source, lim) for t,rows in groups.items()}
        c, h = targets["C"], targets["H"]
        for t, summary in targets.items():
            if not summary["jump"]["ok"]:
                faults.append(f"{t}: jump or inadequate precision at 20 GeV")
        ratio = h["windows"]["all"]["sum_w"]/c["windows"]["all"]["sum_w"]
        lo, hi = lim["sigma_H_over_C"]
        if not lo <= ratio <= hi:
            faults.append("T5: target cross-section ratio")
        pairs = [(i,c["muon_bins"][i],h["muon_bins"][i]) for i in c["muon_bins"]]
        pairs.append(("inclusive",c["windows"]["all"],h["windows"]["all"]))
        ch = {i:combine(a,b,lim["H_to_C_stat"]) for i,a,b in pairs}
        faults.extend(f"H statistical contribution exceeds limit: {i}" for i,r in ch.items() if not r["H_stat_ok"])
    else:
        faults.append("incomplete target samples")
    return dict(schema="gibuu-ch-production/1", selected_step_GeV=k/10,
                coarse_weights_applied=k==5, sigma_unit="1e-38 cm^2/nucleon",
                settings_sha256=digest(HERE/"settings.json"),
                flux={str(step/10):meta for step,(meta,_) in tables.items()},
                runs=runs, targets=targets, CH=ch, T5_H_over_C=ratio, faults=faults,
                alerts_to_director=alerts,
                C_runs_without_negative_weights=[a["task"] for a in alerts
                    if a["reason"] == "no negative carbon event"],
                stop_use=bool(faults or any(a["reason"] == "no negative carbon event" for a in alerts)))


def main():
    import pilot_gate
    import wave_resources
    grid_dir = Path(sys.argv[1])
    data = production.settings()
    gate_path = Path("pilot_gate.json")
    gate = json.loads(gate_path.read_text())
    require(gate["ok"] and gate["selected_step_GeV"] == 0.1
            and gate["settings_sha256"] == digest(HERE/"settings.json"), "fine pilot gate result")
    out = report(Path.cwd(),grid_dir,data)
    out["pilot_gate"] = dict(sha256=digest(gate_path),selected_step_GeV=0.1)
    out["old_carbon_T6"] = pilot_gate.old_carbon(data)
    out["alerts_to_director"] += inner_alert(out["old_carbon_T6"].get("inner_protons_MeV"),"old carbon")
    try:
        out["recorded"] = wave_resources.recorded(data)
    except Exception as exc:  # a report: whatever fails in it, the judgment is written
        out["recorded"] = dict(error=f"{type(exc).__name__}: {exc}")
    text = json.dumps(out, indent=2, allow_nan=False)
    with Path("production.json").open("x") as stream:
        print(text,file=stream)
    return 4 if out["stop_use"] else 0


if __name__ == "__main__":
    sys.exit(main())
