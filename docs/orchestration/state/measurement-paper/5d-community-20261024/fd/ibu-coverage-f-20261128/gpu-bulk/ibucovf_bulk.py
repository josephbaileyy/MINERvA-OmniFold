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
import stat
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
SMOKE_LIMIT = "01:05:00"   # the director's ruling: squeue %l then has the H:MM:SS form
SMOKE_OUT = "out-smoke"
EXTS = ("done", "npz", "root")
MAX_LIMIT_S = 43200                  # amendment 5 rev 2: no planned job, and no row log_append writes, asks for more than 12 h
LOG_MAX_LIMIT_S = 172800             # rev 4.3: the cap on rows already logged. The logged CPU jobs 62306686 and 62342870
                                     # asked 86400, so 12 h refused the real log; this is a sanity bound above every recorded row
LOG_LINE = re.compile(r"([1-9][0-9]*) ([0-9]+) (ibucovf_[a-z0-9_]+)")   # no leading-zero id
INTENT_LINE = re.compile(r"pending (ibucovf_[a-z0-9_]+) ([0-9]+)")
ACCOUNT = {"gpu": gpu.ACCOUNT_GPU, "cpu": "m3246"}
# the QOS squeue/sacct record for a job, by route and path: routed (cf. sacct-qos memory: -q regular -> regular_1 on
# CPU, gpu_regular on GPU, the recorded 62555107 row). gpu_premium is not recorded anywhere yet: it fails closed.
SCHED_QOS = {("gpu", "regular"): ("gpu_regular",), ("gpu", "premium"): ("gpu_premium",),
             ("cpu", "regular"): ("regular", "regular_1")}
STAGE_PREFIX = "/pscratch/sd/j/josephrb/ibucov-f-run2/stage/"
SAFE_PATH = re.compile(r"[A-Za-z0-9_./-]+")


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
    if sorted(flat) != sorted(declared_units()):
        raise ValueError("the plan's units are not the declared units")
    for j in p["jobs"]:
        if not (isinstance(j["limit_s"], int) and 0 < j["limit_s"] <= MAX_LIMIT_S and j["limit_s"] % 60 == 0
                and j["limit"] == jobs.hms(j["limit_s"])):
            raise ValueError("job %s: limit %r is not hms(limit_s %r) within %d s" % (j["name"], j["limit"], j["limit_s"], MAX_LIMIT_S))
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


def receipt_check(stage: Path, sums_sha: str) -> str:
    """The stage receipt read ONCE: SHA256SUMS at SUMS_SHA, every listed file at its digest, and the two GO lines
    checked on those very bytes. Returns the sha256 of staged.txt + remap.txt (what staged_plan must see again)."""
    sums_raw = read_regular(stage / "SHA256SUMS")
    if sha(sums_raw) != sums_sha:
        raise ValueError("the stage receipt's SHA256SUMS is not %s" % sums_sha)
    raw = {}
    for ln in sums_raw.decode().splitlines():
        d, n = ln.split("  ", 1)
        if n in raw or not re.fullmatch(r"[0-9a-f]{64}", d) or not re.fullmatch(r"\./[A-Za-z0-9_.-]+", n):
            raise ValueError("SHA256SUMS line %r" % ln)
        b = read_regular(stage / n[2:])
        if sha(b) != d:
            raise ValueError("%s is not at its SHA256SUMS digest" % n)
        raw[n] = b
    if raw.get("./staged-check.txt") != b"GO: 18 copies staged at their digests\n":
        raise ValueError("the stage receipt's staged-check is not GO")
    if not raw.get("./remap-check.txt", b"").startswith(b"GO: "):
        raise ValueError("the stage receipt's remap-check is not GO")
    return sha(raw["./staged.txt"] + raw["./remap.txt"])


def staged_real_rows(paths: list, raw: bytes) -> list:
    """Rev 4.1: `realpath -e -- PATHS` printed one resolved path per argument, in order; each must be the path itself,
    so no staged copy is reached through a symlinked ancestor. Returns the problems (empty = GO)."""
    got = raw.decode().splitlines()
    if len(got) != len(paths):
        return ["realpath printed %d lines for %d staged paths" % (len(got), len(paths))]
    return ["%s resolves to %s" % (p, r) for p, r in zip(paths, got) if r != p]


def staged_plan(stage: Path, sums_sha: str) -> list:
    """The receipt read ONCE: SHA256SUMS at SUMS_SHA, staged.txt and remap.txt at their listed digests, every path a
    shell-safe path under STAGE_PREFIX. Returns staged_rows of those very bytes."""
    sums_raw = (stage / "SHA256SUMS").read_bytes()
    if sha(sums_raw) != sums_sha:
        raise ValueError("the stage receipt's SHA256SUMS is not %s" % sums_sha)
    want = {}
    for ln in sums_raw.decode().splitlines():
        d, n = ln.split("  ", 1)
        if n in want or not re.fullmatch(r"[0-9a-f]{64}", d):
            raise ValueError("SHA256SUMS line %r" % ln)
        want[n] = d
    raw = {}
    for n in ("staged.txt", "remap.txt"):
        b = (stage / n).read_bytes()
        if want.get("./" + n) != sha(b):
            raise ValueError("%s is not at its SHA256SUMS digest" % n)
        raw[n] = b
    rows = staged_rows(raw["staged.txt"], raw["remap.txt"])
    for path, _s in rows:
        if not (SAFE_PATH.fullmatch(path) and path.startswith(STAGE_PREFIX) and "/../" not in path):
            raise ValueError("staged path %r is not a plain path under %s" % (path, STAGE_PREFIX))
    return rows


def staged_check(staged_raw: bytes, remap_raw: bytes, stat_raw: bytes) -> list:
    """The remote stat of the staged copies against the receipt: each a regular file at its staged size."""
    return staged_check_rows(dict(staged_rows(staged_raw, remap_raw)), stat_raw)


def staged_check_rows(want: dict, stat_raw: bytes) -> list:
    """The remote stat against {path: size or None}: each a regular file at its size (None: non-empty)."""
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


def parse_log(raw: bytes) -> list:
    """The submission log, strictly: empty, or newline-terminated lines "<jid> <limit_s> <name>" with single spaces,
    unique numeric ids, limits 1..LOG_MAX_LIMIT_S and names ^ibucovf_[a-z0-9_]+$. Returns [(jid, limit_s, name)]."""
    if raw and not raw.endswith(b"\n"):
        raise ValueError("the submission log does not end with a newline")
    rows, seen = [], set()
    for ln in raw.decode().split("\n")[:-1] if raw else []:
        m = LOG_LINE.fullmatch(ln)
        if not m:
            raise ValueError("log line %r is not '<jid> <limit_s> <ibucovf_name>'" % ln[:80])
        jid, lim = m.group(1), int(m.group(2))
        if jid in seen:
            raise ValueError("job %s is logged twice" % jid)
        if not 0 < lim <= LOG_MAX_LIMIT_S:
            raise ValueError("job %s: limit %d is outside 1..%d" % (jid, lim, LOG_MAX_LIMIT_S))
        seen.add(jid)
        rows.append((jid, lim, m.group(3)))
    return rows


def read_regular(path: Path, missing_ok: bool = False) -> bytes:
    """A regular file's bytes (never a FIFO, device or link); a missing file is b"" only when MISSING_OK."""
    try:
        st_ = os.lstat(path)
    except FileNotFoundError:
        if missing_ok:
            return b""
        raise ValueError("%s is missing" % path)
    if not stat.S_ISREG(st_.st_mode):
        raise ValueError("%s is not a regular file" % path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as fh:
        return fh.read()


def log_snapshot(path: Path, want_sha: str = None) -> list:
    """The log's bytes read once, parsed strictly; with WANT_SHA, those bytes must be that snapshot."""
    raw = read_regular(path, missing_ok=True)
    if want_sha is not None and sha(raw) != want_sha:
        raise ValueError("the submission log changed since its snapshot")
    return parse_log(raw)


def log_find(rows: list, name: str) -> str:
    hits = [j for j, _l, n in rows if n == name]
    if len(hits) != 1:
        raise ValueError("%s is logged %d times, not once" % (name, len(hits)))
    return hits[0]


def names_present(rows: list, sacct_raw: bytes, squeue_raw: bytes, names) -> list:
    """Which of NAMES appear EXACTLY as a logged name, a sacct JobName (field 2) or a squeue name (field 2)."""
    got = {n for _j, _l, n in rows}
    for raw in (sacct_raw, squeue_raw):
        for ln in raw.decode().splitlines():
            f = ln.split("|")
            if len(f) >= 2:
                got.add(f[1])
    return sorted(set(names) & got)


def intent_unreconciled(intent_raw: bytes, rows: list) -> list:
    """Intent lines ("pending <name> <limit_s>", written before each sbatch) without exactly one logged row of that
    name and limit. A remote precheck refusal (an inventory hit, a bad upload digest) also leaves its intent behind:
    by design every later mode then refuses until the operator reconciles it, since only the log proves no job."""
    if intent_raw and not intent_raw.endswith(b"\n"):
        raise ValueError("the intent file does not end with a newline")
    bad, want = [], {}
    for ln in intent_raw.decode().split("\n")[:-1] if intent_raw else []:
        m = INTENT_LINE.fullmatch(ln)
        if not m:
            raise ValueError("intent line %r" % ln[:80])
        key = (m.group(1), int(m.group(2)))
        want[key] = want.get(key, 0) + 1
    for (n, lim), k in sorted(want.items()):
        if sum(1 for _j, l, nn in rows if nn == n and l == lim) < k:     # one logged row per identical pending line
            bad.append(n)
    return bad


def append_line(path: Path, line: str) -> None:
    """Append LINE + newline durably, only to an empty or newline-terminated regular file (never a joined row)."""
    if path.is_symlink():
        raise ValueError("%s is a symlink" % path)
    created = not path.exists()
    raw = read_regular(path, missing_ok=True)
    if raw and not raw.endswith(b"\n"):
        raise ValueError("%s does not end with a newline" % path)
    if "\n" in line:
        raise ValueError("a line with a newline")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        b = (line + "\n").encode()
        if os.write(fd, b) != len(b):
            raise ValueError("short append to %s" % path)
        os.fsync(fd)
    finally:
        os.close(fd)
    if created:                         # the new directory entry must survive a crash too
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)


def log_append(path: Path, jid: str, lim: int, name: str) -> None:
    """Append a submitted job to the log: a well-formed row whose id the log does not already hold."""
    rows = parse_log(read_regular(path))
    if not re.fullmatch(r"[1-9][0-9]*", jid) or any(j == jid for j, _l, _n in rows):
        raise ValueError("job id %r is malformed or already logged" % jid)
    if not LOG_LINE.fullmatch("%s %d %s" % (jid, lim, name)) or not 0 < lim <= MAX_LIMIT_S:
        raise ValueError("log row %s %s %s" % (jid, lim, name))
    append_line(path, "%s %d %s" % (jid, lim, name))


def squeue_limit(limit_s: int) -> str:
    """A time limit as squeue's %l prints it (Slurm's secs2time_str: [D-]H:MM:SS, or M:SS under an hour)."""
    d, r = divmod(limit_s, 86400)
    h, r = divmod(r, 3600)
    m, sec = divmod(r, 60)
    if d:
        return "%d-%02d:%02d:%02d" % (d, h, m, sec)
    if h:
        return "%d:%02d:%02d" % (h, m, sec)
    return "%d:%02d" % (m, sec)


SQUEUE_FMT = "%i|%j|%a|%q|%l|%D|%b"
# squeue's %b (the GPU request) for the planned job. NOT recorded: no squeue %b row is in the receipts; these are the
# spellings Slurm uses for a 4-GPU per-node request (gres/gpu:4 on current releases, gpu:4 on older ones), and N/A
# for a CPU job. A real row in another spelling refuses (and is cancelled), so the first real row is to be pinned.
SCHED_GRES = {"gpu": ("gres/gpu:4", "gpu:4"), "cpu": ("N/A",)}


def squeue_ok(raw: bytes, jid: str, name: str, route: str, qos: str, limit_s: int) -> bool:
    """squeue -h -j JID -o SQUEUE_FMT is exactly one row: that id and name, the route's account, a QOS the route and
    path record, the planned limit, one node, and the route's GPU request."""
    rows = [ln.split("|") for ln in raw.decode().splitlines() if ln.strip()]
    return (len(rows) == 1 and len(rows[0]) == 7 and rows[0][0] == jid and rows[0][1] == name
            and rows[0][2] == ACCOUNT[route] and rows[0][3] in SCHED_QOS[(route, qos)]
            and rows[0][4] == squeue_limit(limit_s) and rows[0][5] == "1" and rows[0][6] in SCHED_GRES[route])


def first_seen(raw: bytes):
    """The polled squeue output ("@@poll K rc=R" headers): [(k, rc, text)] and the first poll with rc 0 and a row."""
    polls, cur = [], None
    for ln in raw.decode().splitlines():
        m = re.fullmatch(r"@@poll ([1-3]) rc=([0-9]+)", ln)
        if m:
            if int(m.group(1)) != len(polls) + 1:
                raise ValueError("poll header %r out of order" % ln)
            cur = [int(m.group(1)), int(m.group(2)), []]
            polls.append(cur)
        elif cur is None:
            raise ValueError("poll output before any header: %r" % ln[:80])
        elif ln.strip():
            cur[2].append(ln)
    if not polls:
        raise ValueError("no poll at all")
    out = [(k, rc, "\n".join(t)) for k, rc, t in polls]
    seen = next((t for k, rc, t in out if rc == 0 and t), None)
    return out, seen


def cancelled_ok(raw: bytes, jid: str) -> bool:
    """The last sacct -X -n -P -j JID -o JobID,State row after a scancel: that id, State exactly CANCELLED or
    "CANCELLED by <uid>"."""
    rows = [ln.split("|") for ln in raw.decode().splitlines() if ln.strip() and not ln.startswith("@@")]
    return (bool(rows) and len(rows[-1]) == 2 and rows[-1][0] == jid
            and re.fullmatch(r"CANCELLED( by [0-9]+)?", rows[-1][1]) is not None)


def cpu_gate(sacct_lines: list, rows: list, p: dict) -> dict:
    """The CPU charge gate over CPU-family jobs only: GPU-family (ibucovf_gpu*) jobs bill m3246_g, not m3246."""
    keep = lambda name: not name.lower().startswith(gpu.GPU_FAMILY)
    log = {j: l for j, l, n in rows if keep(n)}
    sac = [ln for ln in sacct_lines if len(ln.split("|")) < 2 or keep(ln.split("|")[1])]
    nxt = [{"state": "PENDING", "limit_s": j["limit_s"], "elapsed_s": 0, "nodes": 1.0} for j in p["jobs"]]
    return jobs.gate(jobs.attempts_from(sac, log) + nxt)


def write_verdict(path: Path, jid: str, steps_raw: bytes, qos: str, plan_sha: str, deploy: str,
                  probe_rc: bytes, probe_out: bytes) -> dict:
    v = {"schema": "ibucovf-smoke-verdict/1", "verdict": "SMOKE PASS", "smoke_jid": jid,
         "pair": "%s %s" % (jid, SMOKE_NAME), "steps": [ln for ln in steps_raw.decode().splitlines()
                                                         if ln.split("|")[0] in (jid + ".0", jid + ".1")],
         "qos_path": qos, "plan_sha256": plan_sha, "deploy_head": deploy,
         "probe_rc_sha256": sha(probe_rc), "probe_out_sha256": sha(probe_out)}
    if qos not in CHARGE_FACTOR or len(v["steps"]) != 2 or qos_from_probe(probe_rc, probe_out) != qos:
        raise ValueError("verdict fields %s" % v)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    return v


def check_verdict(raw: bytes, jid: str, deploy: str, plan_sha: str, probe_rc: bytes = None, probe_out: bytes = None) -> str:
    """The committed smoke verdict: its smoke jid the logged smoke, its deploy M, its plan the pinned plan. Returns
    its QOS path."""
    v = json.loads(raw.decode(), object_pairs_hook=gpu._no_dupes)
    if not isinstance(v, dict) or v.get("schema") != "ibucovf-smoke-verdict/1" or v.get("verdict") != "SMOKE PASS":
        raise ValueError("not a smoke verdict")
    for k, want in (("smoke_jid", jid), ("pair", "%s %s" % (jid, SMOKE_NAME)), ("deploy_head", deploy),
                    ("plan_sha256", plan_sha)):
        if v.get(k) != want:
            raise ValueError("verdict %s is %r, not %r" % (k, v.get(k), want))
    if v.get("qos_path") not in CHARGE_FACTOR:
        raise ValueError("verdict qos_path %r" % v.get("qos_path"))
    steps = v.get("steps")
    if not isinstance(steps, list) or not all(isinstance(x, str) for x in steps) or \
            steps_overlap(("\n".join(steps) + "\n").encode(), jid):
        raise ValueError("the verdict's step rows are not two overlapping COMPLETED 0:0 lanes")
    if probe_rc is not None:   # the committed probe files: at the verdict's shas, and they give the verdict's path
        if v.get("probe_rc_sha256") != sha(probe_rc) or v.get("probe_out_sha256") != sha(probe_out):
            raise ValueError("the committed probe files are not the ones the verdict records")
        if qos_from_probe(probe_rc, probe_out) != v["qos_path"]:
            raise ValueError("the committed probe gives %s, not the verdict's %s"
                             % (qos_from_probe(probe_rc, probe_out), v["qos_path"]))
    return v["qos_path"]


def qos_from_probe(rc_raw: bytes, out_raw: bytes) -> str:
    """The QOS path from the smoke connect's recorded premium probe: premium only for rc 0 with a start estimate."""
    return "premium" if rc_raw == b"0\n" and b"to start at" in out_raw else "regular"


def check_pairs(pairs_raw: bytes, rows: list, p: dict) -> dict:
    """exempt-pairs.txt: one "<jid> <name>" per plan job, unique ids, each pair a logged row. Returns {name: jid}."""
    logged = {(j, n) for j, _l, n in rows}
    out, ids = {}, set()
    for ln in pairs_raw.decode().splitlines():
        f = ln.split(" ")
        if len(f) != 2 or not f[0].isdigit() or f[0] in ids or f[1] in out or (f[0], f[1]) not in logged:
            raise ValueError("exempt pair %r" % ln)
        ids.add(f[0])
        out[f[1]] = f[0]
    if sorted(out) != sorted(j["name"] for j in p["jobs"]):
        raise ValueError("the exempt pairs name %s, not the plan's jobs" % sorted(out))
    plan_lim = {j["name"]: j["limit_s"] for j in p["jobs"]}
    for name in out:
        if sum(1 for _j, _l, n in rows if n == name) != 1:
            raise ValueError("%s is not logged exactly once" % name)
        if [l for j, l, n in rows if n == name] != [plan_lim[name]]:
            raise ValueError("%s is logged with another limit than the plan's" % name)
    return out


def record_qos(raw: bytes, pairs: dict, route: str = "gpu", limits: dict = None) -> str:
    """submit-record.tsv (one row per job, written only after its squeue row matched): "<jid> <name> <account> <qos>
    <limit> <nodes> verified", one row per pair, the route's account, the planned limit, one node, one QOS for all."""
    qs, seen = set(), {}
    for ln in raw.decode().splitlines():
        f = ln.split("\t")
        if (len(f) != 7 or pairs.get(f[1]) != f[0] or f[1] in seen or f[2] != ACCOUNT[route] or f[5] != "1"
                or f[6] != "verified" or (limits is not None and f[4] != squeue_limit(limits[f[1]]))):
            raise ValueError("submit record row %r" % ln)
        seen[f[1]] = f[0]
        qs.add(f[3])
    if seen != pairs or len(qs) != 1:
        raise ValueError("the submit record covers %s with QOS %s" % (sorted(seen), sorted(qs)))
    return qs.pop()


def manifest_unique(tar_p: Path) -> None:
    """The fetched tar's MANIFEST.tsv: well-formed rows, each name once (before decide.extract trusts it)."""
    import tarfile
    with tarfile.open(tar_p, "r:") as t:
        m = [x for x in t.getmembers() if x.name == "MANIFEST.tsv"]
        if len(m) != 1:
            raise ValueError("the tar holds %d MANIFEST.tsv members" % len(m))
        raw = t.extractfile(m[0]).read()
    names = []
    for ln in raw.decode().splitlines():
        f = ln.split("\t")
        if len(f) != 3 or not f[1].isdigit() or not re.fullmatch(r"[0-9a-f]{64}", f[2]):
            raise ValueError("MANIFEST.tsv row %r" % ln[:80])
        names.append(f[0])
    if len(names) != len(set(names)):
        raise ValueError("MANIFEST.tsv names a member twice")


def verify_markers(p: dict, jobmap: dict, units: Path, deploy: str) -> int:
    """Every merged unit's marker (parsed with no duplicate keys): its own unit, PASS, written by the job that
    produced it, at DEPLOY, at its npz and root digests; then the bound readout's read_unit on it."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import ibucov_f_readout as ro
    bound = {"jobs": sorted(jobmap.values()), "deploy_head": deploy}
    n = 0
    for j in p["jobs"]:
        jid = jobmap[j["name"]]
        for u in (u for ln in j["lanes"] for u in ln):
            d = json.loads(read_regular(units / (u + ".done")).decode(), object_pairs_hook=gpu._no_dupes)
            if (not isinstance(d, dict) or d.get("unit") != u or d.get("verdict") != "PASS" or str(d.get("job")) != jid
                    or d.get("deploy_head") != deploy
                    or d.get("sha256") != sha(read_regular(units / (u + ".npz")))
                    or d.get("root_sha256") != sha(read_regular(units / (u + ".root")))):
                raise ValueError("%s's marker is not its own PASS by job %s at %s with its digests" % (u, jid, deploy))
            ro.read_unit(units, u, bound)
            n += 1
    return n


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
        if len(argv) == 2 and argv[0] == "log-check":
            raw = read_regular(Path(argv[1]), missing_ok=True)
            parse_log(raw)
            print(sha(raw))
            return 0
        if len(argv) == 5 and argv[0] == "log-append":
            log_append(Path(argv[1]), argv[2], int(argv[3]), argv[4])
            return 0
        if len(argv) == 3 and argv[0] == "polls":
            polls, seen = first_seen(Path(argv[1]).read_bytes())
            for k, rc, t in polls:
                fd = os.open("%s-poll%d.txt" % (argv[2], k), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as f:
                    f.write("rc=%d\n%s\n" % (rc, t))
            if seen is None:
                print("UNOBSERVED", file=sys.stderr)   # nothing on stdout: the seen file stays empty
                return 1
            print(seen)
            return 0
        if len(argv) == 3 and argv[0] == "probe-qos":
            print(qos_from_probe(Path(argv[1]).read_bytes(), Path(argv[2]).read_bytes()))   # committed blobs arrive as pipes
            return 0
        if len(argv) == 5 and argv[0] == "verify-markers":
            n = verify_markers(load_plan(Path(argv[1]).read_bytes()), json.loads(Path(argv[2]).read_text()),
                               Path(argv[3]), argv[4])
            print("GO: %d markers are their own PASS by their job at M" % n)
            return 0
        if len(argv) == 3 and argv[0] == "receipt-check":
            g = receipt_check(Path(argv[1]), argv[2])
            print("GO: the stage receipt verifies (%s)" % g)
            return 0
        if len(argv) == 4 and argv[0] == "log-find":
            print(log_find(log_snapshot(Path(argv[1]), argv[2]), argv[3]))
            return 0
        if len(argv) >= 6 and argv[0] == "names-present":
            hit = names_present(log_snapshot(Path(argv[1]), argv[2]), Path(argv[3]).read_bytes(),
                                Path(argv[4]).read_bytes(), argv[5:])
            print(" ".join(hit) if hit else "none")
            return 1 if hit else 0
        if len(argv) == 4 and argv[0] == "intent-check":
            bad = intent_unreconciled(read_regular(Path(argv[1]), missing_ok=True), log_snapshot(Path(argv[2]), argv[3]))
            print("\n".join("unreconciled submit %s" % n for n in bad) if bad else "GO: every intent is logged")
            return 1 if bad else 0
        if len(argv) == 3 and argv[0] == "append":
            append_line(Path(argv[1]), argv[2])
            return 0
        if len(argv) == 7 and argv[0] == "squeue-check":
            ok = squeue_ok(Path(argv[1]).read_bytes(), argv[2], argv[3], argv[4], argv[5], int(argv[6]))
            print("GO: squeue matches the plan" if ok else "REFUSED: squeue does not match the plan")
            return 0 if ok else 1
        if len(argv) == 2 and argv[0] == "squeue-limit":
            print(squeue_limit(int(argv[1])))
            return 0
        if len(argv) == 3 and argv[0] == "cancelled":
            ok = cancelled_ok(Path(argv[1]).read_bytes(), argv[2])
            print("GO: cancelled" if ok else "REFUSED: not CANCELLED")
            return 0 if ok else 1
        if len(argv) == 5 and argv[0] == "cpu-gate":
            g = cpu_gate(Path(argv[1]).read_text().splitlines(), log_snapshot(Path(argv[2]), argv[3]),
                         load_plan(Path(argv[4]).read_bytes()))
            print(json.dumps(g, sort_keys=True))
            print("GO: within the CPU cap" if g["pass"] else "REFUSED: the CPU cap")
            return 0 if g["pass"] else 5
        if len(argv) == 9 and argv[0] == "verdict-write":
            write_verdict(Path(argv[1]), argv[2], Path(argv[3]).read_bytes(), argv[4], argv[5], argv[6],
                          Path(argv[7]).read_bytes(), Path(argv[8]).read_bytes())
            return 0
        if len(argv) == 7 and argv[0] == "verdict-check":
            print(check_verdict(Path(argv[1]).read_bytes(), argv[4], argv[5], argv[6], Path(argv[2]).read_bytes(),
                                Path(argv[3]).read_bytes()))
            return 0
        if len(argv) == 5 and argv[0] == "pairs-check":
            pairs = check_pairs(Path(argv[1]).read_bytes(), log_snapshot(Path(argv[2]), argv[3]),
                                load_plan(Path(argv[4]).read_bytes()))
            print("\n".join("%s\t%s" % (n, pairs[n]) for n in sorted(pairs)))
            return 0
        if len(argv) == 5 and argv[0] == "record-qos":
            pairs = dict(ln.split("\t") for ln in Path(argv[2]).read_text().splitlines())
            plan_ = load_plan(Path(argv[4]).read_bytes())
            print(record_qos(Path(argv[1]).read_bytes(), pairs, argv[3], {j["name"]: j["limit_s"] for j in plan_["jobs"]}))
            return 0
        if len(argv) == 2 and argv[0] == "manifest-unique":
            manifest_unique(Path(argv[1]))
            print("GO: the remote manifest names each member once")
            return 0
        if len(argv) == 4 and argv[0] == "staged-plan":
            rows = staged_plan(Path(argv[1]), argv[2])
            fd = os.open(argv[3], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write("".join("%s\t%s\n" % (pa, "-" if s is None else s) for pa, s in rows))
            print(" ".join("'%s'" % pa for pa, _s in rows))
            return 0
        if len(argv) == 3 and argv[0] == "staged-check-plan":
            want = {}
            for ln in Path(argv[1]).read_text().splitlines():
                pa, s = ln.split("\t")
                want[pa] = None if s == "-" else int(s)
            got = staged_check_rows(want, Path(argv[2]).read_bytes())
            print("\n".join(got) if got else "GO: the 19 staged copies are in place at their staged sizes")
            return 1 if got else 0
        if len(argv) == 3 and argv[0] == "staged-real-check":
            got = staged_real_rows([ln.split("\t")[0] for ln in Path(argv[1]).read_text().splitlines()],
                                   Path(argv[2]).read_bytes())
            print("\n".join(got) if got else "GO: every staged path resolves to itself (no symlinked ancestor)")
            return 1 if got else 0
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
    except Exception as e:   # read_unit's Stop, BadZipFile and anything else: a refusal, never a traceback
        print("REFUSED: %s: %s" % (type(e).__name__, e))
        return 7
    print("REFUSED: usage: see the module docstring")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
