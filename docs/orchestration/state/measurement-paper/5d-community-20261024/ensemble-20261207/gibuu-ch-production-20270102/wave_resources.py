"""Check the room before each wave and record what each run used.

The checks read the runs' own files (gen/<run>/rc, resources.txt, FinalEvents.dat), never
the journal. The journal is a report: no fault in it, or in writing it, stops the job.
Exit 6 has one meaning per mode. before: the wave doesn't fit or the check can't be made.
after: the copy of a successful run's events is missing. Nothing else stops here."""
import json
import math
from pathlib import Path
import sys

import production

GEN = Path("gen")
JOURNAL = Path("wave_resources.jsonl")
KEYS = ("peak_KiB","node_KiB","retained_KiB")


def observe(folder):
    """One run. Each field that can be read counts, whatever happened to the others."""
    event = folder/"FinalEvents.dat"
    out = dict(exit_code=None,
               events_copied=event.is_file() and not event.is_symlink() and event.stat().st_size > 0)
    unreadable = []
    try:
        out["exit_code"] = int((folder/"rc").read_text())
    except (OSError,ValueError):
        unreadable.append("exit_code")
    try:
        raw = (folder/"resources.txt").read_text().split()
    except (OSError,ValueError):
        raw = []
    for i,(key,kind) in enumerate(zip((*KEYS,"seconds"),(int,int,int,float))):
        try:
            value = kind(raw[i])
            if len(raw) != 4 or not math.isfinite(value) or value < 0 or (value == 0 and key != "seconds"):
                raise ValueError(key)
            out[key] = value
        except (IndexError,ValueError,OverflowError):
            unreadable.append(key)
    if unreadable:
        out["unreadable"] = unreadable
    return out


def target_runs(data, name, root=GEN):
    """All runs of this target. One that hasn't run yet has no readings."""
    t = data["production"]["targets"][name]
    return {str(n):observe(root/str(n)) for n in range(t["first"],t["last"]+1)}


def largest(tasks):
    return {k:max(m[k] for m in tasks.values() if k in m) for k in KEYS if any(k in m for m in tasks.values())}


def remaining_work(node, ids):
    return [str(n) for n in ids if (node/str(n)).exists() or (node/str(n)).is_symlink()]


def before(name, first, node, room):
    data = production.settings()
    tmp_free,memory,target,quota = room
    available = dict(node_KiB=tmp_free,memory_KiB=memory,target_KiB=min(target,quota))
    seen = largest(target_runs(data,name))
    required = production.wave_budget(data,name,seen)
    return dict(stage="before",target=name,first=first,available=available,target_fs_KiB=target,
                target_quota_KiB=quota,largest_so_far=seen,required=required,
                node_work_remaining=remaining_work(node,production.run_ids(data)),
                ok=all(available[k]>=required[k] for k in available))


def finish(name, ids, node, root=GEN):
    tasks = {str(n):observe(root/str(n)) for n in ids}
    missing = [n for n,m in tasks.items() if m["exit_code"] == 0 and not m["events_copied"]]
    out = dict(stage="after",target=name,first=ids[0],tasks=tasks,max_observed=largest(tasks),
               missing_successful_copies=missing,ok=not missing)
    try:
        out["node_work_remaining"] = remaining_work(node,ids)
    except OSError as exc:  # recorded; the decision on missing copies stays
        out["node_work_error"] = f"{type(exc).__name__}: {exc}"
    return out


def journal(out):
    """Write one line. A fault goes to the job's error output and changes no exit code."""
    try:
        line = json.dumps(out,allow_nan=False)
        with open(1,"wb",buffering=0,closefd=False) as stream:
            stream.write(b"\n"+line.encode()+b"\n")
    except (OSError,ValueError,TypeError) as exc:
        print(f"JOURNAL not written: {type(exc).__name__}: {exc}",file=sys.stderr)


def lines(path=JOURNAL):
    """Good records, and every bad line as text."""
    good,bad = [],[]
    try:
        raw = path.read_bytes().decode("utf-8","replace").splitlines()
    except OSError as exc:
        return good,[dict(line=None,text="",reason=type(exc).__name__)]
    for i,text in enumerate(raw,1):
        if not text.strip():
            continue
        try:
            record = json.loads(text)
            json.dumps(record,allow_nan=False)
            if record["stage"] not in ("before","after","final","note"):
                raise ValueError("stage")
            good.append(record)
        except (ValueError,TypeError,KeyError,RecursionError) as exc:
            bad.append(dict(line=i,text=text[:200],reason=type(exc).__name__))
    return good,bad


def recorded(data, path=JOURNAL, root=GEN):
    """Every case that was recorded without a stop, for production.json."""
    above,unread = [],[]
    for name in data["production"]["targets"]:
        tasks = target_runs(data,name,root)
        for k in KEYS:
            estimate = data["production"]["estimates"][f"{name}_{k}"]["estimate"]
            over = {n:m[k] for n,m in tasks.items() if m.get(k,0) > estimate}
            if over:
                above.append(dict(target=name,what=k,estimate=estimate,largest=max(over.values()),runs=sorted(over)))
        unread += [dict(task=n,unreadable=m["unreadable"]) for n,m in tasks.items() if "unreadable" in m]
    good,bad = lines(path)
    return dict(above_estimate=above,runs_without_reading=unread,
                node_work_remaining=[dict(stage=r["stage"],first=r.get("first"),tasks=r["node_work_remaining"])
                                     for r in good if r["stage"] in ("before","final") and r.get("node_work_remaining")],
                notes=[dict(target=r.get("target"),first=r.get("first"),reason=r.get("reason"))
                       for r in good if r["stage"] == "note"]
                      +[dict(target=r.get("target"),first=r.get("first"),reason=f"task folders not readable: {r['node_work_error']}")
                        for r in good if "node_work_error" in r],
                bad_journal_lines=bad)


def main():
    mode,name,first,scratch,*rest = sys.argv[1:]
    node = Path(scratch)
    try:
        if mode == "before":
            out = before(name,first,node,tuple(map(int,rest)))
        elif mode == "after":
            out = finish(name,[first,*rest],node)
        elif mode == "final":
            out = dict(stage=mode,node_work_remaining=remaining_work(node,production.run_ids(production.settings())),ok=True)
        else:
            out = dict(stage="note",target=name,first=first,reason=" ".join(rest),ok=True)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        # Only the check before a wave protects the node, so only its fault stops the job.
        out = dict(stage="note",target=name,first=first,ok=mode != "before",
                   reason=f"{mode} failed: {type(exc).__name__}: {exc}")
    journal(out)
    return 0 if out["ok"] else 6


if __name__ == "__main__":
    sys.exit(main())
