#!/usr/bin/env python3
"""Works through one node's share of runs.tsv: many runs of fv_member.py, several side by side.

    fv_batch.py --runs runs.tsv --select SELECTION --part K/N --out FOLDER --store FOLDER --lanes 8 --last-start SECONDS

SELECTION: ``first`` (the first run of every class), ``rest`` (all others except the replicas), or ``replicas:A-B`` (bootstrap A to B, both
included; number 1 belongs to ``first``).
The selected runs are ordered by input file and cut into N equal parts, so that a node needs few input files; this call does part K (from 0).

Every input is copied into the node's memory without moving its access time, its sha256 is compared on the way, and the runs see only the copies. A run's
weights go straight into ``--store`` (fv_member.py writes, reads back and compares them). Its record, side file, product and log are added to one archive,
``part-K.tar`` in ``--out``, as soon as it ends, and one line to ``part-K.tsv``. If a run fails, no further run of its class starts here. Nothing is
started twice, and nothing after ``--last-start`` seconds. Exit 0: all of this part's runs passed. 1: not all did; part-K.tsv says which and why."""
import argparse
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

HERE = Path(__file__).resolve().parent
COLUMNS = ["run", "class", "first", "writer", "shared", "own", "released", "argv"]
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]
HEAD = "run\tclass\tstate\tseconds\tw_sha256\txsec_sha256\tweights_path\tweights_bytes\tweights_sha256\n"


class Bad(Exception):
    pass


def select(path, what):
    """The selected rows, ordered by their event file."""
    lines = path.read_text().splitlines()
    if lines[0].split("\t") != COLUMNS:
        raise SystemExit(f"{path} has other columns")
    rows = [dict(zip(COLUMNS, x.split("\t"), strict=True)) for x in lines[1:]]
    for r in rows:
        r.update({k: json.loads(r[k]) for k in ("shared", "own", "released", "argv")})
    pattern = rows.pop()
    if pattern["run"] != "data_b{B}_j{J}" or any("{B}" in r["run"] for r in rows):
        raise SystemExit(f"{path}: the last row isn't the replicas' pattern")

    def replica(b):
        put = lambda x: x.replace("{B}", str(b)).replace("{J}", str(b + 100))
        return pattern | {"run": put(pattern["run"]), "argv": [put(x) for x in pattern["argv"]]}
    if what == "first":
        got = [r for r in rows if r["first"] == "1"] + [replica(1)]
    elif what == "rest":
        got = [r for r in rows if r["first"] == "0"]
    else:
        m = re.fullmatch(r"replicas:(\d+)-(\d+)", what)
        if not m or not 2 <= int(m[1]) <= int(m[2]) <= 2000:
            raise SystemExit(f"not a selection: {what}")
        got = [replica(b) for b in range(int(m[1]), int(m[2]) + 1)]
    if not got:
        raise SystemExit(f"{what} selects nothing")
    return sorted(got, key=lambda r: r["shared"][0][1])           # stable: the list's order within one event file


def copy_checked(src, dst, want):
    """Copies without moving the source's access time (O_NOATIME fails instead of reading normally) and compares the sha256."""
    h, fd = hashlib.sha256(), os.open(src, os.O_RDONLY | os.O_NOATIME)
    with os.fdopen(fd, "rb") as s, open(dst, "xb") as d:
        while block := s.read(1 << 24):
            h.update(block)
            d.write(block)
    if h.hexdigest() != want:
        dst.unlink()
        raise Bad(f"{src} has sha256 {h.hexdigest()}")


class Memory:
    """The inputs in the node's memory. A shared file stays as long as a run of this part still needs it."""
    def __init__(self, base, rows):
        self.base, self.left = base, {}
        for r in rows:
            for _, _, sha in self.shared(r):
                self.left[sha] = self.left.get(sha, 0) + 1

    @staticmethod
    def shared(r):
        return [*r["shared"], ["--released", *r["released"]]]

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
    return [*a.launcher, sys.executable, "-I", "-B", str(a.member), "run", "--variables", "pt,pz", "--writer", r["writer"], "--record", str(work / "record.json"),
            "--released", str(given["--released"][0]), "--expect-released-sha256", given["--released"][1], "--weights-dir", str(a.store / r["class"]),
            "--", *argv, "--out", str(out)]


def finish(a, r, k, work, state, seconds):
    """One line in part-K.tsv and the run's small files in part-K.tar, both flushed to the disk."""
    f = work / "record.json"
    rec = json.loads(f.read_text()) if f.is_file() else {}
    w = rec.get("weights") or {}
    if state == "PASS" and (rec.get("verdict") != "PASS" or not w):
        state = "no record of a passed run with weights"
    if work.is_dir():
        with tarfile.open(a.out / f"part-{k}.tar", "a") as t:
            t.add(work, arcname=r["run"])
        with open(a.out / f"part-{k}.tar", "rb") as t:
            os.fsync(t.fileno())
        shutil.rmtree(work)
    with open(a.out / f"part-{k}.tsv", "a") as t:
        t.write("\t".join([r["run"], r["class"], state, f"{seconds:.0f}", rec.get("w_sha256", "-"), rec.get("xsec_sha256", "-"), w.get("path", "-"), str(w.get("bytes", "-")), w.get("sha256", "-")]) + "\n")
        t.flush()
        os.fsync(t.fileno())
    print(f"{time.strftime('%FT%TZ', time.gmtime())} {r['run']} {state} {seconds:.0f} s", flush=True)
    return state == "PASS"


def work_through(a, rows, k, base):
    t0, mem, waiting, active, stopped, good = time.monotonic(), Memory(base, rows), list(rows), [], set(), 0
    (base / "work").mkdir()
    while waiting or active:
        while waiting and len(active) < a.lanes:
            r, work, t = waiting.pop(0), base / "work", time.monotonic()
            work = work / r["run"]
            why = f"not started: a run of class {r['class']} failed" if r["class"] in stopped else "not started: no time left" if t - t0 > a.last_start else None
            if why is None:
                work.mkdir()
                try:
                    d, opts = mem.prepare(r)
                    with open(work / "log.txt", "xb") as log:
                        active.append((r, work, t, subprocess.Popen(command(a, r, d, opts, work), stdout=log, stderr=subprocess.STDOUT)))
                    continue
                except (Bad, OSError) as exc:
                    why = f"input: {exc}"
                    stopped.add(r["class"])
            finish(a, r, k, work, why, 0)
            mem.release(r)
        for x in [x for x in active if x[3].poll() is not None]:
            active.remove(x)
            r, work, t, p = x
            ok = finish(a, r, k, work, "PASS" if p.returncode == 0 else f"exit {p.returncode}", time.monotonic() - t)
            good += ok
            if not ok:
                stopped.add(r["class"])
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
    with open(a.out / f"part-{k}.tsv", "x") as t:                  # fails if this part has been started before
        t.write(HEAD)
    for c in {r["class"] for r in mine}:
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
