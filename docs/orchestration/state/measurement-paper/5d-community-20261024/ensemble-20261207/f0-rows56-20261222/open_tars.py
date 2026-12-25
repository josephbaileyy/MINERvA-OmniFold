#!/usr/bin/env python3
"""F0 rows 5-6: write the 521 task tars back out as loose files, so that the class verifier reads them unchanged (eav139, 2026-12-22).

    python3 -I -B open_tars.py --tables DIR --expect-sums-sha256 H --out DIR --run PW FETCH FETCH_SHA256 [--run ...]

One --run per submit folder PW, with its COMMITTED fetch (fetch_rows56.sh's output) at the sha256 given. DIR must not exist; put it on the
node's own disk (about 12.4 GB, 75,000 files), never on pscratch. PW is only read.

 1. The fetch is one of that PW and ended with rc 0. Its MANIFEST gives the sha256 of each tar and list as they were when the run was fetched.
 2. PW/tars holds exactly the tars and lists of the MANIFEST. Over all runs, each of the 521 tasks has exactly one.
 3. Each tar and list has its MANIFEST sha256; task_tar.check then compares every file with the list.
 4. The tar holds the nine files of each of its task's members, by the pinned table, and no other; each member passed, and its
    rerun-check compared the npz in this tar with the reference that the table names.

It prints one JSON line. Its files_sha256 is the sha256 of the sorted "<sha256>\\t<bytes>\\t<path>\\n" lines of all files written.
Exit 0: all written. 2: refused; DIR may be part-written and must not be used. It judges no physics and authorizes nothing.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "gates")]
import rows56_gates as G  # noqa: E402
import task_tar as T  # noqa: E402

need = T.need
TAR = re.compile(r"tars/task-([0-9]{3})\.(tar|list)")
LEFT = re.compile(r"tars/\.task-[0-9]{3}\.(tar|list)\.tmp")          # what a task that failed in its tar step leaves


def sha(b):
    return hashlib.sha256(b).hexdigest()


def manifest(raw, pw):
    """{task: {"tar": sha256, "list": sha256}} from the MANIFEST of a fetch of pw."""
    lines = raw.decode("utf-8").splitlines()
    need(lines and re.fullmatch(rf"host=\S+ start=\S+ PW={re.escape(pw)}", lines[0]), f"the fetch is not one of {pw}")
    need(re.fullmatch(r"end=\S+ rc=0", lines[-1]), "the fetch did not end with rc 0")
    at = [i for i, x in enumerate(lines) if x.startswith("== MANIFEST ")]
    need(at, "the fetch has no MANIFEST")
    out = {}
    for x in lines[at[-1] + 1:-1]:
        r = re.fullmatch(r"([0-9a-f]{64}|hard-linked-not-read|size-only)\t([0-9]+)\t([^\t]+)", x)
        need(r, f"the MANIFEST has a line of another form: {x[:80]!r}")
        if not r[3].startswith("tars/") or LEFT.fullmatch(r[3]):
            continue
        m = TAR.fullmatch(r[3])
        need(m and len(r[1]) == 64, f"the MANIFEST row of {r[3]} is not a tar or list with its sha256")
        need(m[2] not in out.setdefault(m[1], {}), f"the MANIFEST has {r[3]} twice")
        out[m[1]][m[2]] = r[1]
    need(out and all(len(v) == 2 for v in out.values()), "the MANIFEST has a tar without its list, or no tar")
    return out


def open_all(table, runs, out):
    need(not (os.path.realpath(out) + "/").startswith("/pscratch/"), f"{out} is on pscratch")
    tasks = G.tasks(table)
    where = {}
    for pw, fetch, want in runs:
        need(os.path.realpath(pw) == pw and G.SUBMIT_PW.fullmatch(os.path.basename(pw)), f"{pw} is not a submit folder by its plain path")
        raw, _ = T.read_plain(fetch)
        need(sha(raw) == want, f"{fetch} is not the fetch at {want}")
        rows = manifest(raw, pw)
        T.plain_dir(f"{pw}/tars")
        have = sorted(n for n in os.listdir(f"{pw}/tars") if not LEFT.fullmatch("tars/" + n))
        need(have == sorted(f"task-{k}.{x}" for k in rows for x in ("tar", "list")), f"{pw}/tars does not hold what its MANIFEST names")
        for k, v in rows.items():
            need(k not in where, f"task {k} has a tar in two runs")
            where[k] = (pw, v)
    need(sorted(where) == [f"{i:03d}" for i in range(len(tasks))], f"{len(where)} tasks have a tar, not each of the {len(tasks)}")
    os.mkdir(out, 0o750)
    for d in ("logs", "status"):
        os.mkdir(f"{out}/{d}", 0o750)
    done = []
    for k, (pw, v) in sorted(where.items()):
        p = {x: f"{pw}/tars/task-{k}.{x}" for x in v}
        for x in v:
            need(sha(T.read_plain(p[x])[0]) == v[x], f"{p[x]} is not the file that was fetched")
        files = T.check(p["tar"], p["list"])
        members = tasks[int(k)]
        for m in members:
            os.makedirs(f"{out}/out-gpu-{m}/ensemble-union", 0o750)
        for rel, b in files.items():
            need(os.path.isdir(os.path.dirname(f"{out}/{rel}")), f"task {k}: {rel} is no file of its members")
            T.write_new(f"{out}/{rel}", b)
            done.append(f"{sha(b)}\t{len(b)}\t{rel}\n")
        mine = {m: T.member_paths(out, m) for m in members}
        need(sorted(x for v_ in mine.values() for x in v_) == sorted(files), f"task {k}: its files are not its members' nine each")
        for m, paths in mine.items():
            row = T.member_passed(m, {x: files[x] for x in paths})
            need(row.get("saved_sha256") == table["by_name"][m]["reference"]["sha256"], f"{m}: its rerun-check used another reference than the table's")
    return {"opened": "OK", "tasks": len(where), "members": sum(map(len, tasks)), "files": len(done), "bytes": sum(int(x.split("\t")[1]) for x in done),
            "files_sha256": sha("".join(sorted(done)).encode()), "runs": [{"pw": os.path.basename(pw), "fetch_sha256": h} for pw, _, h in runs]}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for n in ("tables", "expect-sums-sha256", "out"):
        ap.add_argument("--" + n, required=True)
    ap.add_argument("--run", nargs=3, action="append", required=True)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(open_all(G.load(a.tables, a.expect_sums_sha256), a.run, a.out), sort_keys=True))
        return 0
    except (T.Refused, G.Refused, OSError, UnicodeError, ValueError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
