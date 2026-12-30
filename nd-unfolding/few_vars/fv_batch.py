#!/usr/bin/env python3
"""Works through one node's share of runs.tsv: many runs of fv_member.py, several side by side.

    fv_batch.py --runs runs.tsv --select SELECTION --part K/N --out FOLDER --store FOLDER --lanes 8 --last-start SECONDS
                [--map miss_map.npz --map-sha256 H]

SELECTION: ``first`` (the runs marked so), ``rest`` (all others except the replicas), ``periods`` (the replicas of the run periods), or
``replicas:A-B`` (bootstrap A to B, both included; number 1 belongs to ``first``). The replicas' pattern, if the list has one, is its last row.
``streams:A-B``: replicas A to B of every pattern of a list whose patterns have the extra column ``vary``, {"streams": names, "shift": "none" or "{J}", "to": the
pattern's last replica}: fv_member.py's --vary (an empty list is "none") and --shift. They keep no weights.
The selected runs are ordered by input file and cut into N equal parts, so that a node needs few input files; this call does part K (from 0).

A run with ``swap`` 1 is a weight-only variation. In its own copy of the truth weights, every missed event takes the value at its row of the list of true
events, by the map that miss_map.py made (NAME_wt[missed] = NAME_tdw[truth_row[missed]]). That happens in the node's memory, after both files' sums are
checked. The original files stay as they are, and the sum of the new file goes into ``part-K.tsv`` (own_wt_sha256) and must be the one the run read.

``released`` is a 5D weight file with the run's events, or {"rows": N} for an event file made again with pT and p-parallel only (fv_member.py --rows).
A run's ``known`` answers are passed on to fv_member.py: its released weights and its cross section, bit for bit. ``limit`` is the largest |c - 1| allowed.

Every input is copied into the node's memory without moving its access time, its sha256 is compared on the way, and the runs see only the copies. A run's
weights go straight into ``--store`` (fv_member.py writes, reads back and compares them). Its record, side file, product and log are added to one archive,
``part-K.tar`` in ``--out``, as soon as it ends, and one line to ``part-K.tsv``. If a run fails, no further run of its class starts here; the
replicas, which are many and alike, stop only after a second failure. Nothing is started twice, and nothing after ``--last-start`` seconds. Exit 0: all of this part's runs passed. 1: not all did; part-K.tsv says which and why."""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
COLUMNS = ["run", "class", "first", "writer", "variables", "swap", "limit", "known", "shared", "own", "released", "argv"]
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]
HEAD = "run\tclass\tstate\tseconds\tw_sha256\txsec_sha256\tweights_path\tweights_bytes\tweights_sha256\town_wt_sha256\n"


class Bad(Exception):
    pass


def select(path, what):
    """The selected rows, ordered by their event file."""
    lines = path.read_text().splitlines()
    cols = lines[0].split("\t")
    if cols not in (COLUMNS, [*COLUMNS, "vary"]):
        raise SystemExit(f"{path} has other columns")
    rows = [{"vary": "null"} | dict(zip(cols, x.split("\t"), strict=True)) for x in lines[1:]]
    for r in rows:
        r.update({k: json.loads(r[k]) for k in ("swap", "limit", "known", "shared", "own", "released", "argv", "vary")})
    pattern = rows.pop() if rows[-1]["run"] == "data_b{B}_j{J}" and rows[-1]["vary"] is None else None
    streams = [r for r in rows if r["vary"] is not None]
    rows = [r for r in rows if r["vary"] is None]
    if any(not re.search(r"\{[BJ]\}", r["run"]) or not re.search(r"--pairs=\S*\{[BJ]\}", " ".join(r["argv"])) or set(r["vary"]) != {"streams", "shift", "to"} for r in streams) or len({r["run"] for r in streams}) != len(streams) or (streams and pattern):
        raise SystemExit(f"{path}: the rows with varied streams aren't patterns of their own")
    if any("{B}" in r["run"] for r in rows) or len({r["run"] for r in rows}) != len(rows):
        raise SystemExit(f"{path}: a run is there twice, or the replicas' pattern isn't the last row")

    def replica(b, pattern=pattern):
        put = lambda x: x.replace("{B}", str(b)).replace("{J}", str(b + 100))
        vary = pattern["vary"] and pattern["vary"] | {"shift": put(pattern["vary"]["shift"])}
        return pattern | {"run": put(pattern["run"]), "argv": [put(x) for x in pattern["argv"]], "vary": vary}
    if what == "first":
        got = [r for r in rows if r["first"] == "1"] + ([replica(1)] if pattern else [])
    elif what in ("rest", "periods"):                             # the replicas of the run periods have a step of their own
        got = [r for r in rows if r["first"] == "0" and (r["class"] == "period-replica") == (what == "periods")]
    elif m := re.fullmatch(r"streams:(\d+)-(\d+)", what):
        if not streams or not 1 <= int(m[1]) <= int(m[2]) <= 2000:
            raise SystemExit(f"not a selection: {what}")
        got = [replica(b, p) for b in range(int(m[1]), int(m[2]) + 1) for p in streams if b <= p["vary"]["to"]]
    else:
        m = re.fullmatch(r"replicas:(\d+)-(\d+)", what)
        if not m or not pattern or not 2 <= int(m[1]) <= int(m[2]) <= 2000:
            raise SystemExit(f"not a selection: {what}")
        got = [replica(b) for b in range(int(m[1]), int(m[2]) + 1)]
    if not got:
        raise SystemExit(f"{what} selects nothing")
    return sorted(got, key=lambda r: r["shared"][0][1])           # stable: the list's order within one event file


def copy_checked(src, dst, want):
    """Copies without moving the source's access time (O_NOATIME fails instead of reading normally) and compares the sha256."""
    h, fd = hashlib.sha256(), os.open(src, os.O_RDONLY | os.O_NOATIME)
    try:
        with os.fdopen(fd, "rb") as s, open(dst, "xb") as d:
            while block := s.read(1 << 24):
                h.update(block)
                d.write(block)
    except OSError:                                                # a cut-off copy must not be there for the next run
        Path(dst).unlink(missing_ok=True)
        raise
    if h.hexdigest() != want:
        dst.unlink()
        raise Bad(f"{src} has sha256 {h.hexdigest()}")


def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_map(path, want, base):
    """The map of the missed events: their rows in the file of simulated events, and their rows in the list of true events."""
    copy_checked(path, base / "miss_map.npz", want)
    with np.load(base / "miss_map.npz", allow_pickle=False) as z:
        if set(z.files) != {"truth_row", "missed"}:
            raise Bad(f"{path} isn't a map of the missed events")
        missed, row = z["missed"], z["truth_row"]
    (base / "miss_map.npz").unlink()
    if missed.dtype != bool or missed.shape != row.shape or missed.ndim != 1 or not missed.any():
        raise Bad(f"{path} has other arrays")
    at = np.flatnonzero(missed)
    return missed.size, at, row[at]


def swap(folder, name, the_map):
    """Puts the missed events' own weights into the run's copy of its truth weights, and returns the new file's sha256."""
    n, at, row = the_map
    wt, tdw = np.load(folder / f"{name}_wt.npy", allow_pickle=False), np.load(folder / f"{name}_tdw.npy", allow_pickle=False)
    if wt.shape != (n,) or tdw.shape != (n,) or wt.dtype != tdw.dtype:
        raise Bad(f"{name}: {wt.dtype}{wt.shape} and {tdw.dtype}{tdw.shape} don't fit the map's {n} events")
    if not np.array_equal(wt[at], tdw[row]):                       # if every missed event's own weight is the central one, the file stays as it is
        wt[at] = tdw[row]
        (folder / f"{name}_wt.npy").unlink()
        np.save(folder / f"{name}_wt.npy", wt)
    return file_sha(folder / f"{name}_wt.npy")


class Memory:
    """The inputs in the node's memory. A shared file stays as long as a run of this part still needs it."""
    def __init__(self, base, rows, the_map=None):
        self.base, self.left, self.map, self.own_wt = base, {}, the_map, {}
        for r in rows:
            for _, _, sha in self.shared(r):
                self.left[sha] = self.left.get(sha, 0) + 1

    @staticmethod
    def shared(r):
        return [*r["shared"], *([["--released", *r["released"]]] if isinstance(r["released"], list) else [])]

    def prepare(self, r):
        """Copies what isn't there yet and returns the options with the copies' paths."""
        d, opts = self.base / f"run-{r['run']}", []
        d.mkdir()
        for name, src, sha in self.shared(r):
            f = self.base / sha / Path(src).name
            if not f.exists():
                f.parent.mkdir(exist_ok=True)
                copy_checked(src, f, sha)
            if name == "--bank":                                   # the writer takes a folder with cv.npz and the run's own weights
                os.link(f, d / f.name)
            opts.append((name, d if name == "--bank" else f, sha))
        for name, src, sha in r["own"]:
            copy_checked(src, d / name, sha)
        if r["swap"]:
            name, = [n[:-len("_wt.npy")] for n, _, _ in r["own"] if n.endswith("_wt.npy")]
            self.own_wt[r["run"]] = swap(d, name, self.map)
        return d, opts

    def release(self, r):
        shutil.rmtree(self.base / f"run-{r['run']}", ignore_errors=True)
        for _, _, sha in self.shared(r):
            self.left[sha] -= 1
            if self.left[sha] == 0:
                shutil.rmtree(self.base / sha, ignore_errors=True)


def command(a, r, d, opts, work):
    given = {name: (path, sha) for name, path, sha in opts}
    argv = [*r["argv"]]
    for name in [n for n in ("--npz", "--bkg", "--ratio") if n in given]:
        argv += [name, str(given[name][0]), f"--expect-{name[2:]}-sha256", given[name][1]]
    if "--bank" in given:
        argv += ["--bank", str(d), "--weights-dir", str(d), "--flux-universe-file", str(given["--flux-universe-file"][0])]
    out = work / "product"
    if r["writer"] == "pvl_unfold":                                # it takes the product's name, the others take its folder
        out.mkdir()
        out = out / f"{r['run']}.npz"
    return [*a.launcher, sys.executable, "-I", "-B", str(a.member), "run", "--variables", r["variables"], "--writer", r["writer"], "--record", str(work / "record.json"), "--run", r["run"],
            *(["--must-equal-released"] if r["known"]["weights"] else []), *(["--expect-xsec-sha256", r["known"]["xsec"]] if r["known"]["xsec"] else []),
            *(["--completeness-limit", repr(r["limit"])] if r["limit"] is not None else []),
            *(["--released", str(given["--released"][0]), "--expect-released-sha256", given["--released"][1]] if "--released" in given else ["--rows", str(r["released"]["rows"])]),
            *(["--vary", ",".join(r["vary"]["streams"]) or "none", "--shift", r["vary"]["shift"]] if r.get("vary") else ["--weights-dir", str(a.store / r["class"])]),
            "--", *argv, "--out", str(out)]


def finish(a, r, k, work, state, seconds, own_wt=None):
    """One line in part-K.tsv and the run's small files in part-K.tar, both flushed to the disk."""
    f = work / "record.json"
    rec = json.loads(f.read_text()) if f.is_file() else {}
    w = rec.get("weights") or {}
    if state == "PASS" and (rec.get("verdict") != "PASS" or bool(w) == bool(r.get("vary"))):
        state = "no record of a passed run with weights" if not r.get("vary") else "no record of a passed run without weights"
    if state == "PASS" and r.get("vary"):
        have = rec.get("replica") or {}
        if (have.get("varied"), str(have.get("shift"))) != (r["vary"]["streams"], r["vary"]["shift"]):
            state = "the run varied other streams than the ones asked for, or had another shift"
    if state == "PASS" and own_wt is not None and (rec.get("bank_weight_sha256") or {}).get("wt") != own_wt:
        state = "the run read other truth weights than the ones made for it"
    if work.is_dir():
        with tarfile.open(a.out / f"part-{k}.tar", "a") as t:
            t.add(work, arcname=r["run"])
        with open(a.out / f"part-{k}.tar", "rb") as t:
            os.fsync(t.fileno())
        shutil.rmtree(work)
    with open(a.out / f"part-{k}.tsv", "a") as t:
        t.write("\t".join([r["run"], r["class"], state, f"{seconds:.0f}", rec.get("w_sha256", "-"), rec.get("xsec_sha256", "-"), w.get("path", "-"), str(w.get("bytes", "-")), w.get("sha256", "-"), own_wt or "-"]) + "\n")
        t.flush()
        os.fsync(t.fileno())
    print(f"{time.strftime('%FT%TZ', time.gmtime())} {r['run']} {state} {seconds:.0f} s", flush=True)
    return state == "PASS"


def work_through(a, rows, k, base):
    the_map = read_map(a.map, a.map_sha256, base) if any(r["swap"] for r in rows) else None
    t0, mem, waiting, active, stopped, good = time.monotonic(), Memory(base, rows, the_map), list(rows), [], collections.Counter(), 0
    (base / "work").mkdir()
    while waiting or active:
        while waiting and len(active) < a.lanes:
            r, work, t = waiting.pop(0), base / "work", time.monotonic()
            work = work / r["run"]
            why = f"not started: a run of class {r['class']} failed" if stopped[r["class"]] >= (2 if r["class"] == "replica" or r.get("vary") else 1) else "not started: no time left" if t - t0 > a.last_start else None
            if why is None:
                work.mkdir()
                try:
                    d, opts = mem.prepare(r)
                    with open(work / "log.txt", "xb") as log:
                        active.append((r, work, t, subprocess.Popen(command(a, r, d, opts, work), stdout=log, stderr=subprocess.STDOUT)))
                    continue
                except (Bad, OSError) as exc:
                    why = f"input: {exc}"
                    stopped[r["class"]] += 1
            finish(a, r, k, work, why, 0)
            mem.release(r)
        for x in [x for x in active if x[3].poll() is not None]:
            active.remove(x)
            r, work, t, p = x
            ok = finish(a, r, k, work, "PASS" if p.returncode == 0 else f"exit {p.returncode}", time.monotonic() - t, mem.own_wt.get(r["run"]))
            good += ok
            if not ok:
                stopped[r["class"]] += 1
            mem.release(r)
        time.sleep(a.poll)
    return good


def main(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--select", required=True)
    ap.add_argument("--part", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--lanes", type=int, required=True)
    ap.add_argument("--last-start", type=float, required=True)
    ap.add_argument("--map", type=Path)
    ap.add_argument("--map-sha256")
    ap.add_argument("--memory", type=Path, default=Path("/dev/shm"))
    ap.add_argument("--member", type=Path, default=HERE / "fv_member.py")
    ap.add_argument("--launcher-json", default=json.dumps(SRUN))
    ap.add_argument("--poll", type=float, default=1.0)
    a = ap.parse_args(argv)
    a.launcher = json.loads(a.launcher_json)
    rows = select(a.runs, a.select)
    k, n = (int(x) for x in a.part.split("/"))
    if not 0 <= k < n <= len(rows):
        raise SystemExit(f"part {a.part} of {len(rows)} runs")
    mine = rows[len(rows) * k // n:len(rows) * (k + 1) // n]
    if any(r["swap"] for r in mine) and not (a.map and a.map_sha256):
        raise SystemExit("these runs need the map of the missed events and its sha256")
    with open(a.out / f"part-{k}.tsv", "x") as t:                  # fails if this part has been started before
        t.write(HEAD)
    for c in {r["class"] for r in mine if not r.get("vary")}:
        (a.store / c).mkdir(exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="fv2d-batch.", dir=a.memory))
    try:
        good = work_through(a, mine, k, base)
    finally:
        shutil.rmtree(base)
    print(f"part {k}/{n} of {a.select}: {good} of {len(mine)} runs passed", flush=True)
    return int(good != len(mine))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
