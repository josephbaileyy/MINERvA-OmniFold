"""The corrected GiBUU carbon prediction: today's files plus what the events of negative weight add.

    python3 -B correct.py --step S.OUT --fetch S.OUT-OF-22-DECEMBER --today DIR --out DIR

S.OUT is the output of negative_weights.py. DIR of --today is gencmp139-refs/refs/rebuilt. --out must be new; it gets

* carbon/out/: the folder of December's carbon job with the nine GiBUU files corrected, the others copied, and its rebuild.json and
  out.sha256 with the new sums. fd_gencmp139.py refs and fd_g_predictions139.py read such a folder (--carbon), so every later
  program runs on it unchanged.
* gibuu_cv_139.npz, gibuu_cv_135.npz: the corrected prediction as one file with its edges, as order 3's file has them, for the ratio
  and for the joint tests; gibuu_cv_135_today.npz beside it.
* summary.json: names, sums, numbers of events, and every fine cell whose corrected value is zero or below although it has events.

It refuses an output with a fault, and files of today whose arrays aren't those of the step. Prints names and sums only.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import sys

import numpy as np

N = 65856
KEYS = ("xsec_flat", "sumw2_flat", "nevt_flat")
REBUILD = "94b3f9b905cd3e43eb0bf6bd0e40d7a9797dce567b6c8a8c09b8ffaef19d2801"
VARIANTS = ("gen", "wonly", *(f"ana_s20261101{i}" for i in range(1, 6)), "axisonly", "ana_mn")
EDGES = {"pt": [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5],
         "pz": [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
         "eavail": [0, .1, .2, .4, .8, 1.5, 3, 100], "q3": [0, .2, .4, .6, .8, 1.2, 2, 100], "W": [0, 1.1, 1.4, 1.8, 2.2, 3, 100]}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stop(text):
    raise SystemExit(f"REFUSED: {text}")


def step(text):
    m = re.findall(r"^BEGIN NEGATIVE-WEIGHTS\n(.*)\nEND NEGATIVE-WEIGHTS$", text, re.M)
    if len(m) != 1 or not text.endswith("\nread rc=0\n"):
        stop("the step didn't end well")
    d = json.loads(m[0])
    if d["schema"] != "gibuu-negative-weights/1" or d["faults"] or set(d["negative"]) != set(VARIANTS) or set(d["as_now"]) != set(VARIANTS):
        stop(f"the step has faults or lacks a part: {d['faults']}")
    return d


def december(text):
    m = re.search(rf"^== FILE out/rebuild\.json sha256={REBUILD} bytes=(\d+)\n", text, re.M)
    raw = text[m.end():].encode()[:int(m[1])] if m else b""
    if sha(raw) != REBUILD:
        stop("December's rebuild.json isn't in the fetch")
    return json.loads(raw)


def full(part):
    cell = np.asarray(part["cell"], int)
    if len(cell) != len(set(cell.tolist())) or (len(cell) and not 0 <= cell.min() <= cell.max() < N):
        stop("cells")
    out = []
    for k in ("xsec", "sumw2", "events"):
        a = np.zeros(N)
        a[cell] = part[k]
        out.append(a)
    return out


def npz(path, arrays, meta, edges=False):
    buf = io.BytesIO()
    more = {f"edges_{k}": np.asarray(v, float) for k, v in EDGES.items()} if edges else {}
    np.savez_compressed(buf, **dict(zip(KEYS, arrays)), **more, meta_json=np.asarray(json.dumps(meta)))
    path.write_bytes(buf.getvalue())
    return sha(buf.getvalue())


def main(argv=None):
    ap = argparse.ArgumentParser()
    for x in ("step", "fetch", "today", "out"):
        ap.add_argument(f"--{x}", type=Path, required=True)
    a = ap.parse_args(argv)
    raw = a.step.read_bytes()
    d, rb = step(raw.decode()), december(a.fetch.read_text())
    if a.out.exists():
        stop(f"{a.out} exists")
    note = {"negative_weights": "events of negative weight added, with their sign", "step_sha256": sha(raw)}
    new, summary = {}, dict(schema="gibuu-corrected/1", label="PRELIMINARY, not released; simulation only", **note, files={}, not_above_zero={})
    for v in VARIANTS:
        name = f"gibuu_C12_{v}"
        old = (a.today/f"{name}.npz").read_bytes()
        if sha(old) != rb["outputs"][name]["sha256"]:
            stop(f"{name}: not December's file")
        with np.load(io.BytesIO(old), allow_pickle=False) as z:
            today, meta = [z[k] for k in KEYS], json.loads(str(z["meta_json"]))
        if [sha(x.tobytes()) for x in today] != d["as_now"][v]:
            stop(f"{name}: not the arrays of the step")
        new[v] = ([t+n for t, n in zip(today, full(d["negative"][v]))], meta)
    work = a.out/"carbon/out"
    work.mkdir(parents=True)

    def record(key, arrays):
        summary["not_above_zero"][key] = np.flatnonzero((arrays[2] > 0) & (arrays[0] <= 0)).tolist()
    for name, rec in rb["outputs"].items():
        src = a.today/f"{name}.npz"
        if name.startswith("gibuu_C12_"):
            arrays, meta = new[name[10:]]
            rec["sha256"] = npz(work/f"{name}.npz", arrays, {**meta, **note})
            record(name, arrays)
        else:
            if sha(src.read_bytes()) != rec["sha256"]:
                stop(f"{name}: not December's file")
            shutil.copyfile(src, work/f"{name}.npz")
    rb["corrected_gibuu"] = {**note, "what": "the nine gibuu_C12 files; B0 and every other record here are December's, before the correction"}
    (work/"rebuild.json").write_text(json.dumps(rb, indent=1)+"\n")
    (work.parent/"out.sha256").write_text("".join(f"{sha(p.read_bytes())}  {p.name}\n" for p in sorted(work.iterdir())))
    at = {k: full(d["at_135"][k]) for k in ("as_now", "negative")}
    for name, arrays in (("gibuu_cv_139", new["gen"][0]), ("gibuu_cv_135", [x+y for x, y in zip(at["as_now"], at["negative"])]),
                         ("gibuu_cv_135_today", at["as_now"])):
        mass = "0.135" if "135" in name else "0.13957"
        meta = dict(definitions={"eavail": f"charged-pion mass {mass} GeV"}, **({} if "today" in name else note))
        summary["files"][f"{name}.npz"] = npz(a.out/f"{name}.npz", arrays, meta, edges=True)
        record(name, arrays)
    summary["files"]["carbon/out.sha256"] = sha((work.parent/"out.sha256").read_bytes())
    summary["events"] = d["events"]
    (a.out/"summary.json").write_text(json.dumps(summary, indent=1)+"\n")
    for k, v in summary["files"].items():
        print(v, k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
