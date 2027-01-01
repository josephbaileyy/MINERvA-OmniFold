"""For the finished small test: each GiBUU log searched whole, every event classified by its muon, and the sums of weights.

Runs on the login node from stdin, with the run's folder as working folder. It opens the ten files of SUMS and no other, one at
a time and without moving an access time, and counts nothing in a file whose sum differs. It writes only to stdout.
No event stops it. Exit 0 if all ten sums are right and hydrogen gives the job's own numbers again, else 3; what could be
read is printed either way. hc_combine.py and hc_flux.py, as the job ran them, are carried in CARRIED by build.py.
"""
import hashlib
import io
import json
import math
import os
import re
import sys
import types

CARRIED = {}    # build.py puts the two sources here
TASKS = ((3001, 1), (3101, 1), (3002, 5), (3102, 5))        # run, energy step in tenths of a GeV
WINDOWS = ((10, 15), (15, 20), (20, 30), (30, 50))          # GeV; the lower edge belongs to the window
OLD = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_gibuu_arr/task1/FinalEvents.dat"
OLD_SIZE = 26152151
SUMS = {     # the run's products.sha256, as fetched on 1 January 2027; the older file: gencmp139-20261222/INPUTS-139.sha256
    "pilot.json": "bb5386aa693126cb9bf18c447577f443acfb61450b7f44b53c385274bc303565",
    "gen/3001/gibuu.log": "e74e1b8eee2063b162a49b0bdad539dee8027d924f559572ca5ae08b533011d0",
    "gen/3001/FinalEvents.dat": "eb25e352a1bfbf42219ae636a9375e13b510d873526d6e59d7850f82d56a5eac",
    "gen/3101/gibuu.log": "cc34a51a4ff1d634f823aafd2d3df98d9f0a55b631b20063f14b8c137c93faba",
    "gen/3101/FinalEvents.dat": "7355cc01c684da4ed17e9088cf3b56695eae201fd00bbcb0c8ed480ccbd8da60",
    "gen/3002/gibuu.log": "18f7c6917d953b92905a7778acf91c0b397db783447a88a0d7978bdce7bf119e",
    "gen/3002/FinalEvents.dat": "8841e1d6a23ea7ec669597d0da2c91b468409aeae7585dd8f1b535ae6d03bdf2",
    "gen/3102/gibuu.log": "56d3171ea364c6edb33063195061b6498133c34e8a3a648446f291641409d67c",
    "gen/3102/FinalEvents.dat": "af072a171c864e86f1f5123ddd819af5af4509454382ffa83110397e178e5562",
    OLD: "cf71eeb1ca407bff43437a2640b7097ce30a02a6ecec5de3784dad2d0a733c63",
}
LEPTONS = (901, 902, 903)
KINDS = ("no_muon", "several_muons", "weight_zero", "weight_negative", "other")
CHECKS = ("T2", "T3", "T4", "T5", "T6", "T7")
FINISHED = "BUU simulation: finished"
SHOW, ROWS = 5, 60


def carried():
    """The job's own hc_combine module, made from the carried sources."""
    for name in ("hc_flux", "hc_combine"):
        module = sys.modules[name] = types.ModuleType(name)
        exec(compile(CARRIED[name], name + ".py", "exec"), module.__dict__)
    return sys.modules["hc_combine"]


def read(path):
    """All bytes of a plain file, only if its sum is the known one. A link is refused; without O_NOATIME nothing is read."""
    with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME), "rb") as f:
        if path == OLD and os.fstat(f.fileno()).st_size != OLD_SIZE:
            raise OSError("another size than recorded")
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != SUMS[path]:
        raise OSError("another sum than recorded")
    return raw


def text(raw):
    return io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace")


def search(raw, job):
    """Each pattern of hc_combine.py over every line: null, or the number of lines, the texts and the first 20 lines."""
    found = dict(FATAL=None, NOTICE=None)
    lines, last, finished = 0, None, []
    for line in text(raw):
        lines += 1
        if line.strip():
            last = dict(line_number=lines, line=line.rstrip("\n")[:300])
        if FINISHED in line:
            finished.append(lines)
        for name in found:
            match = getattr(job, name).search(line)
            if match:
                if found[name] is None:
                    found[name] = dict(lines=0, texts={}, first=[])
                hit = found[name]
                hit["lines"] += 1
                hit["texts"][match.group()[:80]] = hit["texts"].get(match.group()[:80], 0) + 1
                if len(hit["first"]) < 20:
                    hit["first"].append(dict(line_number=lines, line=line.rstrip("\n")[:300]))
    return dict(found, all_lines=lines, last_line=last, finished_lines=finished[:5])


def grouped(raw):
    """Rows by (run, event) in the file's order, and the rows that can't be read: not 15 numbers, or none below 1e100."""
    groups, unreadable = {}, []
    for i, line in enumerate(text(raw), 1):
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        try:
            r = tuple(float(x) for x in fields)
            good = len(r) == 15 and all(abs(x) < 1e100 for x in r) and all(r[j].is_integer() for j in (0, 1, 2, 3, 12, 13))
        except ValueError:
            good = False
        if good:
            groups.setdefault(r[:2], []).append(r)
        else:
            unreadable.append([i, line.rstrip("\n")[:300]])
    return groups, unreadable


def kind_of(rows):
    """One of KINDS, or None for an event as expected. An 'other' event has one positive weight, so it stays in the sums."""
    mu = [r for r in rows if r[2] in LEPTONS]
    if not mu:
        return "no_muon"
    if len(mu) > 1:
        return "several_muons"
    if mu[0][4] == 0:
        return "weight_zero"
    if mu[0][4] < 0:
        return "weight_negative"
    same = len(set((r[13], r[14]) for r in rows)) == 1
    return None if mu[0][2:4] == (902, -1) and same else "other"


def classify(groups):
    """Number, channels and weights of the events of each kind, and the events that can be summed."""
    kinds = dict((k, dict(events=0, by_channel={}, muon_weights=[], events_with_another_weighted_row=0,
                          other_rows_weights=[], first=[])) for k in KINDS)
    usable, channels = {}, {}
    for key, rows in groups.items():
        mu = [r for r in rows if r[2] in LEPTONS]
        channel = "+".join(str(c) for c in sorted(set(int(r[13]) for r in mu or rows)))     # "1+34" if they disagree
        kind = kind_of(rows)
        if kind in (None, "other"):
            usable[key] = rows
            channels[channel] = channels.get(channel, 0) + 1
        if kind is None:
            continue
        k = kinds[kind]
        k["events"] += 1
        k["by_channel"][channel] = k["by_channel"].get(channel, 0) + 1
        k["muon_weights"] += [r[4] for r in mu]
        others = [r[4] for r in rows if r[2] not in LEPTONS and r[4] != 0]
        k["events_with_another_weighted_row"] += bool(others)
        k["other_rows_weights"] += others
        if len(k["first"]) < SHOW:
            k["first"].append(dict(run_event=key, rows=len(rows), first_rows=rows[:ROWS]))
    total = math.fsum(r[4] for rows in groups.values() for r in rows if r[2] in LEPTONS)
    for k in kinds.values():
        mu, others = k.pop("muon_weights"), k.pop("other_rows_weights")
        k["muon_weight"] = dict(rows=len(mu), smallest=min(mu, default=None), largest=max(mu, default=None),
                                exactly_zero=sum(w == 0 for w in mu), negative=sum(w < 0 for w in mu), sum=math.fsum(mu),
                                sum_over_all_events_sum=math.fsum(mu)/total if total else None)
        k["other_rows_weight"] = dict(rows_not_zero=len(others), smallest=min(others, default=None),
                                      largest=max(others, default=None))
    return kinds, usable, channels


def sums(usable):
    """Muons, weights and squared weights of the usable events, in all and by window."""
    muons = [next((r[14], r[4]) for r in rows if r[2] in LEPTONS) for rows in usable.values()]

    def add(w):
        return dict(muons=len(w), sum_w=math.fsum(w), sum_w2=math.fsum(x*x for x in w))
    out = dict(all=add([w for e, w in muons]))
    for lo, hi in WINDOWS:
        out["%d-%d" % (lo, hi)] = add([w for e, w in muons if lo <= e < hi])
    return out


def events(raw, job, hydrogen=False, step=None):
    """Everything about one event file; with a step also T2 to T7 by the job's own function."""
    groups, unreadable = grouped(raw)
    kinds, usable, channels = classify(groups)
    left_out = len(groups)-len(usable)
    out = dict(events=len(groups), left_out=left_out, kinds=kinds, channels_of_usable=channels, sums=sums(usable),
               unreadable_rows=dict(rows=len(unreadable), first=unreadable[:SHOW]))
    if step:
        out["information"] = "T2 to T7 after leaving out %d events, no verdict" % left_out
        try:
            out["T"] = job.evaluate(usable, hydrogen, step)
        except Exception as exc:
            out["T"], out["T_error"] = None, "%s: %s" % (type(exc).__name__, exc)
    return out


def without_ok(t):
    return dict((k, dict((a, b) for a, b in v.items() if a != "ok")) for k, v in t.items())


def main():
    job = carried()
    faults, pilot, runs = [], {}, {}
    try:
        for grid in json.loads(read("pilot.json").decode())["grids"].values():
            for target in ("C", "H"):
                pilot[grid[target]["task"]] = grid[target]
    except OSError as exc:
        faults.append("pilot.json: %s" % exc)
    for n, step in TASKS:
        hydrogen = n >= 3100
        run = runs[str(n)] = dict(log=None, events=None)
        for name, key in (("gibuu.log", "log"), ("FinalEvents.dat", "events")):
            path = "gen/%d/%s" % (n, name)
            try:
                raw = read(path)
                run[key] = search(raw, job) if key == "log" else events(raw, job, hydrogen, step)
            except OSError as exc:
                faults.append("%s: %s" % (path, exc))
        # hydrogen must give all of the job's numbers again; carbon only where the job could evaluate
        got = (run["events"] or {}).get("T")
        own = dict((k, pilot.get(n, {}).get(k)) for k in CHECKS)
        complete = got is not None and None not in own.values()
        if run["events"] and (hydrogen or complete) and not (complete and json.loads(json.dumps(got)) == own):
            faults.append("run %d: T2 to T7 missing or not as in pilot.json" % n)
        if got:
            run["events"]["T"] = without_ok(got)
    old = dict(file=OLD)
    try:
        old.update(events(read(OLD), job))
    except OSError as exc:
        old["error"] = str(exc)
        faults.append("older carbon file: %s" % exc)
    print("BEGIN WINDOW-SUMS")
    print(json.dumps(dict(runs=runs, older_carbon_sample=old, faults=faults), indent=1, sort_keys=True))
    print("END WINDOW-SUMS")
    return 3 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
