"""What the rows 5-6 tests share: the package's tables with the producer filled in, and a packed smoke's fetch."""
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PKG), str(PKG / "gates")]
import rows56_gates as G  # noqa: E402


def sha(b):
    return hashlib.sha256(b.encode() if isinstance(b, str) else b).hexdigest()


def tables(d, producer=G.PRODUCER):
    """Copies the tables to d with this producer commit; returns the sha256 of their SHA256SUMS."""
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    doc = json.loads((PKG / "tables/rows56-groups.json").read_text())
    doc["producer_commit"] = {c: producer for c in doc["producer_commit"]}
    text = {"rows56-groups.json": json.dumps(doc, indent=1, sort_keys=True) + "\n", "rows56-members.tsv": (PKG / "tables/rows56-members.tsv").read_text()}
    text["SHA256SUMS"] = "".join(f"{sha(t)}  {n}\n" for n, t in sorted(text.items()))
    for n, t in text.items():
        (d / n).write_text(t)
    return sha(text["SHA256SUMS"])


def fetch(plan, walls=None, setup=40, tail=20, job="7001", rss="26950000K", edit=None):
    """fetch_rows56.sh's output for a packed smoke that ran plan; edit(text of the job's stdout, sacct lines) may change them."""
    walls = walls or {}
    t = [datetime(2026, 12, 29, 10, 0, 0)]

    def now(s=0):
        t[0] += timedelta(seconds=s)
        return t[0].strftime(G.F.TS)
    out = [f"host=nid001 node=nid001 job={job} task=smoke start={now()}", "constraints env=[] scontrol=[Features=gpu&a100]"]
    now(setup)
    for k, w in enumerate(plan, 1):
        out.append(f"wave={k} members={' '.join(w)} start={now()}")
        t0, ends = t[0], [t[0] + timedelta(seconds=walls.get(m, 500)) for m in w]
        out += [f"member={m} rc=0 end={e.strftime(G.F.TS)}" for m, e in zip(w, ends)]
        now(max(e - t0 for e in ends).total_seconds())
        out.append(f"wave={k} rc=0 end={now()}")
    out += ["TAR x", f"tar rc=0 end={now(tail)}", f"task rc=0 end={now()}"]
    name = "eav139_f0k56"
    sacct = [f"{job}|{name}|COMPLETED|0:0|s|e|1|nid001||billing=1", f"{job}.batch|batch|COMPLETED|0:0|s|e|1|nid001|30000K|cpu=128"]
    sacct += [f"{job}.{i}|python3|COMPLETED|0:0|s|e|1|nid001|{rss}|cpu=32" for i in range(sum(map(len, plan)))]
    text = "\n".join(out) + "\n"
    if edit:
        text, sacct = edit(text, sacct)
    body = text.encode()
    return ("host=login01 start=x PW=/pscratch/sd/j/josephrb/eav139-f0r56-packsmoke-20261229T095900Z\n"
            f"job {job} {name} bound to this PW\n== sacct {job}\n" + "\n".join(sacct) + "\n"
            f"== FILE logs/{name}_{job}.out sha256={sha(body)} bytes={len(body)}\n").encode() + body + b"\n== MANIFEST x\nend=x rc=0\n"
