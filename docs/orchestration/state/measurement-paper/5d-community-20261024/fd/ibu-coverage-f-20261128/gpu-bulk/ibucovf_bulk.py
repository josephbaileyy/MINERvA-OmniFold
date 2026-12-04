"""IBUCOV-F bulk (BINDING-3 amendment 5): the 1132 declared units packed into bulk jobs from the CPU pilot's measured
walls, on m3246_g (route gpu, LANES_GPU lanes a node) or m3246 (route cpu, the bound 4 lanes); each job's script; the
staged copies checked in place; and the fetched per-job products merged into one directory for the bound readout.

The plan is built only from committed inputs: the CPU pilot's verdict (receipts/connects-20261202/
fetch-pilot-20261203T041251Z/pilot-verdict.txt, sha256 VERDICT_SHA: its wall_s and maxrss_kb), the declared units
(ibucov_f_jobs.tune_units at both tunes) and the bound packer (ibucov_f_jobs.pack, limit_s). It is committed beside
this file as bulk-plan-<route>.json, and the driver pins its sha.

usage: python3 -I -B ibucovf_bulk.py plan ROUTE VERDICT                       the plan JSON on stdout
       python3 -I -B ibucovf_bulk.py jobs PLAN                                 "<name> <limit_s>" per job
       python3 -I -B ibucovf_bulk.py sbatch PLAN NAME CONFIG DEPLOY [QOS]      one job's script on stdout
       python3 -I -B ibucovf_bulk.py charged PLAN QOS                          the plan's limits x the QOS factor
       python3 -I -B ibucovf_bulk.py qos-path FILE                             "<qos> <sacct pin>", or refuses
       python3 -I -B ibucovf_bulk.py names PLAN NAME                           the job's product names, one line
       python3 -I -B ibucovf_bulk.py smoke-sbatch CONFIG DEPLOY                 the smoke job's script
       python3 -I -B ibucovf_bulk.py steps STEPS_SACCT JID                      exit 0 only if the smoke's lanes overlapped
       python3 -I -B ibucovf_bulk.py staged-paths STAGED REMAP                 the staged copies' paths, one line
       python3 -I -B ibucovf_bulk.py staged-check STAGED REMAP STAT_TSV        exit 0 only if every copy is in place
       python3 -I -B ibucovf_bulk.py merge PLAN JOBMAP DEST                    the per-job extracts merged for readout
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibucovf_gpu as gpu  # noqa: E402
from ibucovf_gpu import jobs, decide  # noqa: E402

VERDICT_SHA = "677dea1bf23ff4c914be59a946acccb0c6aea084f1c2749d41aad61501262c76"
N_UNITS = 1132                       # 2 tunes x 566 declared units (ibucov_f_jobs.tune_units)
ROUTES = {"gpu": {"family": gpu.GPU_FAMILY + "_bulk_", "account": gpu.ACCOUNT_GPU},
          "cpu": {"family": jobs.FAMILY + "bulk_", "account": "m3246"}}
OUT_DIR = "out-bulk"
# Amendment 5, the director's ruling of 2026-12-04: the GPU bulk may submit on premium. docs.nersc.gov/jobs/policy,
# fetched 2026-12-04: "The charge factor for premium jobs is 2 until a project has used 20 percent of its allocation
# on premium jobs"; m3246_g has no premium use. The gate charges each limit at its QOS's factor.
CHARGE_FACTOR = {"premium": 2, "regular": 1}
QOS_PIN = {"premium": "gpu_premium", "regular": "gpu_regular"}   # the exact sacct QOS of a GPU job on that path
SMOKE_NAME = gpu.GPU_FAMILY + "_smoke"     # amendment 5: two short lanes at once, before the bulk (director 2026-12-04)
SMOKE_LANES = [["rep_G18_s48_1"], ["rep_G18_s51_1"]]
SMOKE_LIMIT = "00:15:00"
SMOKE_OUT = "out-smoke"
EXTS = ("done", "npz", "root")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_verdict(raw: bytes) -> dict:
    """The pilot verdict's JSON (everything before its final GO line), at VERDICT_SHA, with a GO and a passing pilot."""
    if sha(raw) != VERDICT_SHA:
        raise ValueError("the pilot verdict is not %s" % VERDICT_SHA)
    text = raw.decode()
    body, last = text.rstrip("\n").rsplit("\n", 1)
    v = json.loads(body)
    if not last.startswith("GO: ") or v["pilot_check"]["pass"] is not True or v["reprice"]["stop"] is not False:
        raise ValueError("the pilot verdict is not a GO with a passing pilot")
    return v


def declared_units() -> list:
    units = [u for T in jobs.TUNES_ORDER for u in jobs.tune_units(T, *decide.bands_and_laterals())]
    if len(units) != N_UNITS or len(set(units)) != N_UNITS:
        raise ValueError("the declared units are %d (%d distinct), not %d" % (len(units), len(set(units)), N_UNITS))
    return units


def plan(route: str, verdict_raw: bytes) -> dict:
    if route not in ROUTES:
        raise ValueError("route %r is not gpu or cpu" % route)
    v = read_verdict(verdict_raw)
    wall = {k: float(s) for k, s in v["wall_s"].items()}
    if set(wall) != set(jobs.UPPER) or not all(s > 0 for s in wall.values()):
        raise ValueError("the verdict's wall_s %s does not measure every kind" % wall)
    rss = {k: float(x) for k, x in v["maxrss_kb"].items()}
    lanes = gpu.lanes_allowed_gpu(rss) if route == "gpu" else jobs.lanes_allowed(rss)
    units = declared_units()
    packed = jobs.pack(units, wall, lanes)
    out = []
    for i, j in enumerate(packed, 1):
        lanes_i = [list(ln) for ln in j["lanes"] if ln]
        out.append({"name": "%s%d" % (ROUTES[route]["family"], i), "lanes": lanes_i, "limit_s": j["limit_s"],
                    "limit": jobs.hms(j["limit_s"])})
    flat = [u for j in out for ln in j["lanes"] for u in ln]
    if sorted(flat) != sorted(units):
        raise ValueError("the packed jobs do not hold every declared unit exactly once")
    return {"schema": "ibucovf-bulk-plan/1", "route": route, "account": ROUTES[route]["account"],
            "lanes_per_node": lanes, "verdict_sha256": VERDICT_SHA, "wall_s": wall, "n_units": N_UNITS,
            "held_node_h": sum(j["limit_s"] for j in out) / 3600, "jobs": out}


def load_plan(raw: bytes) -> dict:
    p = json.loads(raw.decode())
    if p.get("schema") != "ibucovf-bulk-plan/1" or p.get("route") not in ROUTES or p.get("n_units") != N_UNITS:
        raise ValueError("not a bulk plan")
    flat = [u for j in p["jobs"] for ln in j["lanes"] for u in ln]
    if len(flat) != N_UNITS or len(set(flat)) != N_UNITS:
        raise ValueError("the plan does not hold %d distinct units" % N_UNITS)
    names = [j["name"] for j in p["jobs"]]
    fam = ROUTES[p["route"]]["family"]
    if names != ["%s%d" % (fam, i) for i in range(1, len(names) + 1)]:
        raise ValueError("the plan's job names %s are not %s1..N" % (names, fam))
    return p


def job_of(p: dict, name: str) -> dict:
    hits = [j for j in p["jobs"] if j["name"] == name]
    if len(hits) != 1:
        raise ValueError("no single plan job %r" % name)
    return hits[0]


def job_sbatch(p: dict, name: str, config: str, deploy: str, qos: str = "regular") -> str:
    """One bulk job's script: the bound layout, on the route's account, writing to <namespace>/out-bulk; on the gpu
    route with qos "premium", the one "#SBATCH -q regular" line becomes "-q premium"."""
    if not re.fullmatch(r"[0-9a-f]{40}", deploy):
        raise ValueError("DEPLOY must be a full 40-hex commit")
    if qos not in CHARGE_FACTOR or (qos == "premium" and p["route"] != "gpu"):
        raise ValueError("qos %r on the %s route" % (qos, p["route"]))
    ns, cfg_path = gpu._paths(config)
    j = job_of(p, name)
    out = "%s/%s" % (ns, OUT_DIR)
    if p["route"] == "gpu":
        text = gpu.sbatch_gpu(name, j["lanes"], j["limit"], cfg_path, deploy, out)
    else:
        text = jobs.sbatch(name, j["lanes"], j["limit"], cfg_path, deploy, out)
    if qos == "premium":
        text = gpu._swap(text, "#SBATCH -q regular\n", "#SBATCH -q premium\n")
    return gpu._with_python(text)


def charged_limit_s(p: dict, qos: str) -> int:
    """The plan's limits summed and charged at the QOS's factor: what the gate counts for the bulk's submission."""
    if qos not in CHARGE_FACTOR:
        raise ValueError("qos %r" % qos)
    return sum(j["limit_s"] for j in p["jobs"]) * CHARGE_FACTOR[qos]


def read_qos_path(raw: bytes) -> str:
    """qos-path.txt, written by the smoke connect: exactly "premium\n" or "regular\n"."""
    for q in CHARGE_FACTOR:
        if raw == (q + "\n").encode():
            return q
    raise ValueError("qos-path.txt is %r, not premium or regular" % raw[:40])


def smoke_sbatch(config: str, deploy: str) -> str:
    """The smoke job: SMOKE_LANES (two declared C08 replica units, about 3 min each) on two concurrent lanes of one GPU
    node, writing to <namespace>/out-smoke. Its sacct steps .0 and .1 must overlap in time (fetch-smoke)."""
    if not re.fullmatch(r"[0-9a-f]{40}", deploy):
        raise ValueError("DEPLOY must be a full 40-hex commit")
    ns, cfg_path = gpu._paths(config)
    return gpu._with_python(gpu.sbatch_gpu(SMOKE_NAME, SMOKE_LANES, SMOKE_LIMIT, cfg_path, deploy,
                                           "%s/%s" % (ns, SMOKE_OUT)))


def steps_overlap(sacct_raw: bytes, jid: str) -> list:
    """The smoke's steps from `sacct -n -P -j JID -o JobID,JobName,State,ExitCode,Start,End,Elapsed` (the field order
    and timestamp form of the recorded row 62487548, docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/
    fetch-run2-20261203/fetch-run2-20261203.pre/sacct-pre.txt): JID.0 and JID.1 each exactly one row, COMPLETED 0:0,
    with ISO Start and End, and the two intervals overlapping (max start < min end). [] passes."""
    from datetime import datetime
    rows = [ln.split("|") for ln in sacct_raw.decode().splitlines() if ln.strip()]
    bad, iv = [], {}
    for step in ("0", "1"):
        hit = [r for r in rows if r[0] == "%s.%s" % (jid, step)]
        if len(hit) != 1 or len(hit[0]) != 7:
            bad.append("step %s.%s: %d rows" % (jid, step, len(hit)))
            continue
        _j, _name, state, code, start, end, _elapsed = hit[0]
        if state != "COMPLETED" or code != "0:0":
            bad.append("step %s.%s is %s %s" % (jid, step, state, code))
            continue
        try:
            a, b = (datetime.strptime(t, "%Y-%m-%dT%H:%M:%S") for t in (start, end))
        except ValueError:
            bad.append("step %s.%s has Start %r End %r" % (jid, step, start, end))
            continue
        if not a < b:
            bad.append("step %s.%s ends before it starts" % (jid, step))
            continue
        iv[step] = (a, b)
    if not bad and not max(iv["0"][0], iv["1"][0]) < min(iv["0"][1], iv["1"][1]):
        bad.append("STOP: the smoke's lanes ran serially; no bulk")
    return bad


def product_names(p: dict, name: str) -> list:
    return ["%s.%s" % (u, e) for ln in job_of(p, name)["lanes"] for u in ln for e in EXTS]


def staged_rows(staged_raw: bytes, remap_raw: bytes) -> list:
    """[(path, size)] of the 18 staged copies (the stage receipt's staged.txt) and the re-pathed map (remap.txt's OUT,
    field 4; remap.txt records no size for it, so its size is None: it must be a non-empty regular file)."""
    rows = []
    for ln in staged_raw.decode().splitlines():
        f = ln.split("\t")
        if len(f) != 5 or f[0] != "STAGED" or not f[4].isdigit():
            raise ValueError("staged.txt line %r" % ln)
        rows.append((f[2], int(f[4])))
    rm = [ln.split("\t") for ln in remap_raw.decode().splitlines() if ln.strip()]
    if len(rm) != 1 or len(rm[0]) != 7 or rm[0][0] != "REMAPPED" or not rm[0][3].startswith("/"):
        raise ValueError("remap.txt is not one REMAPPED line")
    rows.append((rm[0][3], None))
    if len(rows) != 19 or len({r[0] for r in rows}) != 19:
        raise ValueError("the staged set is %d paths, not 19 distinct" % len(rows))
    return rows


def staged_check(staged_raw: bytes, remap_raw: bytes, stat_raw: bytes) -> list:
    """The remote stat of the staged copies against the receipt: each a regular file at its staged size."""
    want = dict(staged_rows(staged_raw, remap_raw))
    got = {}
    for ln in stat_raw.decode().splitlines():
        f = ln.split("\t")
        if len(f) < 3 or f[0] in got:
            return ["stat line %r" % ln]
        got[f[0]] = (f[1], f[2])
    bad = ["%s missing from the stat" % p for p in sorted(set(want) - set(got))]
    bad += ["%s is not in the staged set" % p for p in sorted(set(got) - set(want))]
    for p, s in sorted(want.items()):
        if p not in got:
            continue
        kind, size = got[p]
        if s is None:
            if kind != "file" or not size.isdigit() or int(size) <= 0:
                bad.append("%s is %s %s, not a non-empty file" % (p, kind, size))
        elif (kind, size) != ("file", str(s)):
            bad.append("%s is %s %s, not a file of %d bytes" % (p, kind, size, s))
    return bad


def merge(p: dict, jobmap: dict, dest: Path) -> dict:
    """Per-job extracts (dest/<jid>/, each written by ibucov_f_decide.extract from that job's tar against its node
    SHA256SUMS-<jid>) merged into dest/units with one SHA256SUMS for the readout's verify_fetch. Each job's extract
    must hold exactly its plan units' products; together they hold all N_UNITS units. ``jobmap``: {name: jid}."""
    if sorted(jobmap) != sorted(j["name"] for j in p["jobs"]) or len(set(jobmap.values())) != len(jobmap):
        raise ValueError("the job map %s does not name each plan job once" % sorted(jobmap))
    units = dest / "units"
    units.mkdir()
    sums = {}
    for name, jid in sorted(jobmap.items()):
        src = dest / jid
        want = set(product_names(p, name))
        node = {}
        for ln in (src / "SHA256SUMS").read_text().splitlines():
            digest, n = ln.split("  ", 1)
            node[n] = digest
        present = {x.name for x in src.iterdir() if x.name != "SHA256SUMS"}
        if set(node) != want or present != want:
            raise ValueError("job %s (%s): products %s" % (jid, name, sorted((set(node) | present) ^ want)[:5]))
        for n in sorted(want):
            if n in sums:
                raise ValueError("%s is in two jobs' products" % n)
            fd = os.open(src / n, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as fh:
                b = fh.read()
            if sha(b) != node[n]:
                raise ValueError("%s is not at its node digest" % n)
            o = os.open(units / n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
            with os.fdopen(o, "wb") as fh:
                fh.write(b)
            sums[n] = node[n]
    done = {n[:-5] for n in sums if n.endswith(".done")}
    if len(done) != N_UNITS:
        raise ValueError("%d units merged, not %d" % (len(done), N_UNITS))
    (units / "SHA256SUMS").write_text("".join("%s  %s\n" % (sums[n], n) for n in sorted(sums)))
    return {"units": len(done), "files": len(sums)}


def main(argv) -> int:
    try:
        if len(argv) == 3 and argv[0] == "plan":
            print(json.dumps(plan(argv[1], Path(argv[2]).read_bytes()), indent=1, sort_keys=True))
            return 0
        if len(argv) == 2 and argv[0] == "jobs":
            for j in load_plan(Path(argv[1]).read_bytes())["jobs"]:
                print(j["name"], j["limit_s"])
            return 0
        if len(argv) in (5, 6) and argv[0] == "sbatch":
            print(job_sbatch(load_plan(Path(argv[1]).read_bytes()), *argv[2:]), end="")
            return 0
        if len(argv) == 3 and argv[0] == "charged":
            print(charged_limit_s(load_plan(Path(argv[1]).read_bytes()), argv[2]))
            return 0
        if len(argv) == 2 and argv[0] == "qos-path":
            q = read_qos_path(Path(argv[1]).read_bytes())
            print("%s %s" % (q, QOS_PIN[q]))
            return 0
        if len(argv) == 3 and argv[0] == "smoke-sbatch":
            print(smoke_sbatch(argv[1], argv[2]), end="")
            return 0
        if len(argv) == 3 and argv[0] == "steps":
            bad = steps_overlap(Path(argv[1]).read_bytes(), argv[2])
            print("\n".join(bad) if bad else "GO: steps .0 and .1 COMPLETED 0:0 and overlapping")
            return 1 if bad else 0
        if len(argv) == 3 and argv[0] == "names":
            print(" ".join(product_names(load_plan(Path(argv[1]).read_bytes()), argv[2])))
            return 0
        if len(argv) == 3 and argv[0] == "staged-paths":
            print(" ".join(p for p, _s in staged_rows(Path(argv[1]).read_bytes(), Path(argv[2]).read_bytes())))
            return 0
        if len(argv) == 4 and argv[0] == "staged-check":
            bad = staged_check(*(Path(x).read_bytes() for x in argv[1:]))
            print("\n".join(bad) if bad else "GO: the 19 staged copies are in place at their staged sizes")
            return 1 if bad else 0
        if len(argv) == 4 and argv[0] == "merge":
            r = merge(load_plan(Path(argv[1]).read_bytes()), json.loads(Path(argv[2]).read_text()), Path(argv[3]))
            print("merged %d units, %d files" % (r["units"], r["files"]))
            return 0
    except (ValueError, KeyError, OSError) as e:
        print("REFUSED: %s: %s" % (type(e).__name__, e))
        return 7
    print("REFUSED: usage: see the module docstring")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
