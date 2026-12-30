#!/usr/bin/env python3
"""One pass over the simulation's event files, from the build to the comparison (launch package movedpass-20261226).

  python3 -B run_moved.py CONFIG.json WORK PERIOD [PERIOD ...]        in the environment of setup_salloc_env.sh; WORK exists and holds none of the output yet

1. A private stand-in for the library's parameter folder: links, except one flux file. That file is protected, so its access time mustn't move: it is copied
   with O_NOATIME and must have the pinned sum. The library finds the folder through MPARAMFILES and MPARAMFILESROOT.
2. moved_dump is compiled. Of the headers outside the library only this repository's and the three named ones may be used; every header's sum is written down.
3. moved_dump runs once per period, all periods side by side, one core each.
4. The original flux file must have the same times as at the start. If they moved, the run failed.
5. check_moved.py compares the files with the saved ones.

WORK/records.json has seconds, memory and size of each period. It never deletes anything. Exit 0 only if every step passed."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OURS = REPO / "MINERvA101/MINERvA-101-Cross-Section"
FLUX = "data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(2)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def times(path):
    s = os.stat(path)
    return {"atime_ns": s.st_atime_ns, "mtime_ns": s.st_mtime_ns, "size": s.st_size}


def private_parameters(original, to, want):
    """``to`` stands in for ``original``: folders on the way to the flux file are real, everything beside them is a link."""
    way = Path(FLUX).parts
    for depth in range(len(way)):
        here = Path(*way[:depth])
        (to / here).mkdir()
        with os.scandir(original / here) as it:
            for e in it:
                if e.name != way[depth]:
                    (to / here / e.name).symlink_to(original / here / e.name)
    fd = os.open(original / FLUX, os.O_RDONLY | os.O_NOATIME)      # without a fallback: if this is refused, the run ends
    with open(fd, "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != want:
        stop("the flux file isn't the pinned one")
    with open(to / FLUX, "xb") as fh:
        fh.write(raw)


def build(cfg, work, prefix, env):
    """Compile, and check which headers were used."""
    out = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True, env=env).stdout.split()
    src = Path(cfg["headers"]["folder"])
    cmd = [env["CXX"], "-O2", "-std=c++17", "-MMD", "-MF", str(work / "headers.d"), *out("root-config", "--cflags"), f"-I{OURS}", f"-I{src}", f"-I{prefix}/include",
           str(HERE / "moved_dump.cpp"), "-o", str(work / "moved_dump"), f"-L{prefix}/lib", "-lMAT-MINERvA", "-lMAT", *out("root-config", "--libs"), "-lGeom", "-lGenVector"]
    with open(work / "logs/build.log", "x") as fh:
        if subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env).returncode:
            stop("moved_dump doesn't compile; see logs/build.log")
    used = sorted({str(Path(os.path.normpath(p))) for p in re.split(r"[\s\\]+", (work / "headers.d").read_text().split(":", 1)[1]) if p})
    sums = {p: sha(p) for p in used}
    (work / "headers.sha256").write_text("".join(f"{s}  {p}\n" for p, s in sums.items()))
    theirs = {os.path.relpath(p, src): s for p, s in sums.items() if p.startswith(f"{src}/")}
    if theirs != cfg["headers"]["sha256"]:
        stop(f"other headers were used from {src} than the named ones: {theirs}")
    if missing := [n for n in ("event/CVUniverse.h", "cuts/MaxPtMu.h") if str(OURS / n) not in used]:
        stop(f"this repository's {missing} weren't used")
    print(f"built: {len(used)} headers, {len(theirs)} of them from {src}; moved_dump sha256={sha(work / 'moved_dump')}", flush=True)


def run(work, periods, env):
    todo, done = {}, {}
    t0 = time.time()
    for p in periods:
        manifest = REPO / f"2d-unfolding/playlist_manifests/{p}_MC.txt"
        with open(work / f"logs/{p}.log", "x") as fh:
            c = subprocess.Popen([str(work / "moved_dump"), p, str(manifest), str(work / f"{p}.root")], stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=work)
        todo[c.pid] = p, c                                       # c is kept: Python itself waits for a child whose object is gone, and then wait4 finds none
    while todo:
        pid, status, use = os.wait4(-1, 0)
        if pid not in todo:
            continue
        p, c = todo.pop(pid)
        c.returncode = os.waitstatus_to_exitcode(status)
        f = work / f"{p}.root"
        done[p] = {"rc": c.returncode, "seconds": round(time.time() - t0, 1), "cpu_seconds": round(use.ru_utime + use.ru_stime, 1),
                   "max_rss_kib": use.ru_maxrss, "bytes": f.stat().st_size if f.exists() else None}
        print(f"{p}: {json.dumps(done[p])}", flush=True)
    return done


def main(argv):
    if len(argv) < 3 or len(set(argv[2:])) != len(argv[2:]):
        stop("usage: run_moved.py CONFIG WORK PERIOD [PERIOD ...]")
    cfg, work, periods = json.loads(Path(argv[0]).read_text()), Path(argv[1]).resolve(), argv[2:]
    if not set(periods) <= set(cfg["periods"]):
        stop(f"the periods are {cfg['periods']}")
    env = dict(os.environ)
    prefix = env.get("MINERVA_PREFIX")
    if prefix != cfg["prefix"] or not env.get("CXX"):
        stop(f"the environment is of {prefix}, not of {cfg['prefix']}, or names no compiler")
    original = Path(prefix) / "etc/MParamFiles"
    if not os.path.samefile(env.get("MPARAMFILESROOT", original), original):      # the folder is a link itself
        stop("the environment has another parameter folder")
    before = times(original / FLUX)
    print(f"protected flux file before: {before} {time.strftime('%FT%TZ', time.gmtime())}", flush=True)
    private_parameters(original, work / "MParamFiles", cfg["flux_sha256"])
    env |= {"MPARAMFILESROOT": str(work / "MParamFiles"), "MPARAMFILES": str(work / "MParamFiles/data"), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    try:
        build(cfg, work, prefix, env)
        records = {"periods": run(work, periods, env)}
    finally:                                                     # also after a step that failed
        after = times(original / FLUX)
        print(f"protected flux file after: {after} {time.strftime('%FT%TZ', time.gmtime())}", flush=True)
    records |= {"flux_times": {"before": before, "after": after}}
    with open(work / "records.json", "x") as fh:
        json.dump(records, fh, indent=1)
        fh.write("\n")
    if after != before:
        stop("the protected flux file's times moved: tell cov2d")
    if bad := [p for p, r in records["periods"].items() if r["rc"]]:
        stop(f"moved_dump failed for {bad}")
    if sha(work / "MParamFiles" / FLUX) != cfg["flux_sha256"]:
        stop("the private copy changed")
    t0 = time.time()
    rc = subprocess.run([sys.executable, "-B", str(HERE / "check_moved.py"), argv[0], str(work / "check.json"), *(f"{p}={work}/{p}.root" for p in periods)]).returncode
    print(f"comparison: rc {rc}, {time.time() - t0:.0f} s", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
