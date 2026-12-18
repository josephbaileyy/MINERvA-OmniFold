"""The packing check of a §7 (A) array fetch (ll5d-launch's check_packing.py, adapted 2026-12-10): no member step holds a
GPU, and the steps of one wave start together. The whole difference from ll5d's is in scripts-vs-ll5d.diff.

A step with no GRES option takes all four of the job's GPUs (sacct AllocTRES gres/gpu=4), so srun holds each step of
a wave until the one before it ends: pilot-c's smoke 62927881 and §8's run 2 (62951480) ran that way. run_arrays_a's
steps carry --gres=none. This check reads a fetch's sacct block and the run records the fetch prints, and in every
arrays-a job that launches members (JobName ensarradbg_<tag>, ensarra_first_<tag>, ensarra_main_<tag> or
ensarra_rep_<tag>; an array task is the sacct row A_K). The debug and first jobs' FIRST step is their table step (step
name ``make-table``, run_arrays_a.table_step), launched before the members: it is checked for GPUs like every step and
then set aside, never counted in a wave. The first job's members are the committed table's anchors (universes139's 7
C-ANCHOR reproductions, two waves; none for a class without anchors), so a serialized anchor wave FAILs here:

* no numbered step's AllocTRES names a GPU (gres/gpu);
* the job's member steps, in step-id order, form its waves: run_members launches the members LANES at a time and
  start a wave only when the one before it has ended, so wave w holds steps w*LANES .. w*LANES+LANES-1;
* when the job's run record is in the fetch (debug/debug-run.json, first/arrays-run.json (its "anchors"),
  main|repeat/task-K/arrays-run.json), each
  attempt's wave must be its members LANES at a time, and each wave's steps must be named by that wave's members (in
  any order: a wave's sruns start together, so their step ids may interleave); otherwise the member count comes from the
  fetched preflight.json (members_per_task, n_members: task K of main runs min(n, N - K*n), a repeat task one) and,
  for the first job, from the committed table's anchors;
* a wave is absent or complete. A partial wave is a FAIL, except in a live job when every step it has is at most TOL_S
  seconds old (waves() starts its lanes one after another): reported as starting. A missing wave is not reached in a
  live job and a FAIL in an ended one; an ended job must have its run record;
* the Start times of one complete wave lie within TOL_S seconds of one another, and a wave starts only after the
  previous wave's last step ended;
* (read 1 of the package, F11) a record's member count is the bound plan's for that task (the fetched preflight.json),
  a smoke ran exactly DEBUG_NAMES, and every array task the plan names is in the accounting (or still pending).

A live debug job with no record yet has no member count: its last, short wave is reported as open (decided at the
end-of-job fetch, where the record is required).

    python3 -I -B check_packing.py FETCH_S_OUT

Prints a line per job and wave, then PACKING PASS or PACKING FAIL. Exit 0 on PASS, 1 on FAIL, 2 on an unreadable input
or when nothing failed but no wave could be checked. A production fetch whose planned tasks are missing (all still
pending, with no member job) FAILs first, rc 1 (eav139's NIT).
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

TOL_S = 5
LANES = 4                                   # run_pilot.LANES (the test binds the two)
JOB = re.compile(r"ensarra(?:dbg_(?P<dtag>[a-z0-9]{1,16})|_(?P<pass>main|rep|first)_(?P<tag>[a-z0-9]{1,16}))")
KIND = {"main": "main", "rep": "repeat", "first": "first"}
TABLE_STEP = "make-table"                   # run_arrays_a.table_step's step name (the debug and first jobs' first step)
#: run_arrays_a.DEBUG_MEMBERS (the test binds the two): a smoke's record must run exactly these
DEBUG_NAMES = {"uni": {"S1_Flux_0", "S1_GEANT_Neutron_1", "S1_MinosEfficiency_0", "S1_2p2h_0"},
               "see": {"S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"},
               "u39": {"S1_Flux_0", "S1_GEANT_Neutron_1", "S1_MinosEfficiency_0", "S1_2p2h_0"},
               "cre": {"mp1s1_zero_b-_j-"},
               "set": {"data_b1_j101"},
               "c39": {"mp1s1_other_p1_b-_j-"}, "a39": {"data_b1_j101"},
               "l39": {"lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"},
               "p39": {"5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-"},
               "s39": {"S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"}}
#: a job's leading make-table steps (run_arrays_a.table_step: one per table, before any member step) where not one.
#: cresp139's debug job builds its one debug member's table (one step); its first job builds all 11, but a class
#: without anchors has its first job skipped below (it runs no member), as laterals139's is. The rebind classes (read 2
#: of the rebind classes, MAJOR): laterals139's smoke builds its 2 debug members' tables; periods139's smoke builds its
#: 3 (one per period, run_arrays_a.debug_table_steps) and its first job all 4 per-dump tables (PA, PB, PC, ALL) before
#: the 5b_ALL anchor
TABLE_STEPS: dict = {"l39": {"debug": 2}, "p39": {"debug": 3, "first": 4}}
LIVE = ("RUNNING", "COMPLETING", "CONFIGURING", "SUSPENDED", "REQUEUED", "RESIZING")
#: run_arrays_a.job_names' class tag, cls[:3] (the test binds the two)
CLASS_TAGS = {"universes": "uni", "seeds": "see", "universes139": "u39", "cresp135": "cre", "setA": "set", "cresp139": "c39", "setA139": "a39", "laterals139": "l39", "periods139": "p39", "seeds139": "s39"}
ANY_JOB = re.compile(r"ensarra(?:dbg_|_(?:first|main|rep)_)(?P<tag>[a-z0-9]{1,16})")


class Unreadable(Exception):
    pass


#: a fetch's top-level lines (read 2 of setA139, M2, and the director's D01): an ``== FILE`` header is followed by
#: exactly its byte count and the dump's newline; the evidence region (the FILE blocks, with ``== SKIPPED`` and
#: ``FETCH-ERROR`` lines between them) ends at the first top-level ``== TAIL`` or ``== MANIFEST`` line, after which
#: the fetch prints UNFRAMED log tails: nothing there is ever read as a block
FILE_HEAD = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")


def fetch_sections(raw):
    """(the preamble's lines, {path: bytes} of the evidence region's blocks, the offset where the region ended) of a
    fetch_arrays_a.sh output, read at the top level only. Refuses a block that is not its header's byte count, sha256
    and newline, a path printed twice, and any other line inside the evidence region."""
    pre, blocks, i, region = [], {}, 0, False
    while i < len(raw):
        j = raw.find(b"\n", i)
        nxt = len(raw) if j < 0 else j + 1
        line = raw[i:nxt].rstrip(b"\n")
        m = FILE_HEAD.fullmatch(line)
        if m:
            region, path, n = True, m[1].decode(), int(m[3])
            body = raw[nxt:nxt + n]
            if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\n":
                raise Unreadable(f"the block {path} is not {n} bytes and the dump's newline")
            if hashlib.sha256(body).hexdigest() != m[2].decode():
                raise Unreadable(f"the block {path} does not hash to its header's sha256")
            if path in blocks:
                raise Unreadable(f"{path} is printed twice")
            blocks[path] = body
            i = nxt + n + 1
            continue
        if line.startswith((b"== TAIL ", b"== MANIFEST")):
            return pre, blocks, i
        if region and not line.startswith((b"== SKIPPED ", b"FETCH-ERROR ")):
            raise Unreadable(f"a line outside any block in the fetch's evidence region: {line[:80]!r}")
        if not region:
            pre.append(line)
        i = nxt
    return pre, blocks, i


def evidence_block(raw: bytes, path: str, pw: str) -> bytes:
    """The ONE evidence block ``== FILE <path>`` of a fetch whose FILE blocks and log tails interleave (lateral-redump's
    fetcher, which does not escape its tails, and final-members' fetch_f.sh, which does), read three ways that must
    agree (read 1 of the rebind classes, MAJOR B):
    - top level: walking the fetch from its first byte, each ``== FILE`` header's body skipped by its byte count, the
      path has exactly ONE header, its body that header's byte count, sha256 and newline;
    - line-anchored: ``== FILE <path> `` begins exactly one line anywhere in the bytes, so a header forged in an
      unescaped tail, or a forged header whose byte count swallows the real one, refuses (fetch_f's ``|== FILE``
      escape is not counted);
    - listed: the fetch's LAST ``== MANIFEST`` section (find's every file under ``pw``) lists the path, relative to
      ``pw``, at that sha256 and size, so a block for a file the PW does not hold refuses."""
    key = re.escape(f"== FILE {path} ".encode())
    if len(re.findall(rb"(?m)^" + key, raw)) != 1:
        raise Unreadable(f"{path}: not exactly one line begins its == FILE header")
    top, i = [], 0
    while i < len(raw):
        j = raw.find(b"\n", i)
        nxt = len(raw) if j < 0 else j + 1
        m = FILE_HEAD.fullmatch(raw[i:nxt].rstrip(b"\n"))
        if not m:
            i = nxt
            continue
        n = int(m[3])
        body = raw[nxt:nxt + n]
        if m[1].decode() == path:
            if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\n" or hashlib.sha256(body).hexdigest() != m[2].decode():
                raise Unreadable(f"the block {path} is not its header's bytes, sha256 and newline")
            top.append(body)
        i = nxt + n + 1
    if len(top) != 1:
        raise Unreadable(f"{path}: {len(top)} top-level blocks, not one")
    heads = [m.end() for m in re.finditer(rb"(?m)^== MANIFEST[^\n]*\n", raw)]
    if not heads or not path.startswith(pw + "/"):
        raise Unreadable(f"{path}: no == MANIFEST section, or the path is not under {pw}")
    rel, rows = path[len(pw) + 1:], []
    for line in raw[heads[-1]:].split(b"\n"):
        if line.startswith(b"end=") or not line:
            break
        f = line.split(b"\t")
        if len(f) == 3 and f[2].decode(errors="replace") == rel:
            rows.append((f[0].decode(errors="replace"), f[1].decode(errors="replace")))
    if rows != [(hashlib.sha256(top[0]).hexdigest(), str(len(top[0])))]:
        raise Unreadable(f"{path}: the MANIFEST does not list {rel} once at the block's sha256 and size")
    return top[0]


def sacct_rows(text):
    pre, _, _ = fetch_sections(text.encode())
    m = re.search(r"^== sacct [^\n]*\n(JobID\|[^\n]*)\n(.*?)(?=^== |\Z)", "\n".join(l.decode() for l in pre) + "\n",
                  re.S | re.M)
    if not m:
        raise Unreadable("no '== sacct' block with a JobID| header")
    head = m[1].split("|")
    for col in ("JobID", "JobName", "State", "Start", "End", "ElapsedRaw", "AllocTRES"):
        if col not in head:
            raise Unreadable(f"the sacct header has no {col} column")
    rows = []
    for line in m[2].splitlines():
        if not line.strip():
            continue
        cells = line.split("|")
        if len(cells) != len(head):
            raise Unreadable(f"a sacct row has {len(cells)} cells, the header {len(head)}: {line}")
        rows.append(dict(zip(head, cells)))
    if not rows:
        raise Unreadable("the sacct block has no rows")
    return rows


def fetched_files(text):
    """{relative path: parsed JSON} of every .json block in the fetch's evidence region (fetch_sections)."""
    out = {}
    for rel, body in fetch_sections(text.encode())[1].items():
        if rel.endswith(".json"):
            try:
                out[rel] = json.loads(body)
            except ValueError as exc:
                raise Unreadable(f"{rel} in the fetch is not JSON: {exc}") from None
    return out


def young(row):
    try:
        return 0 <= int(row.get("ElapsedRaw", "")) <= TOL_S
    except ValueError:
        return False


def bound_plan(files):
    """(members_per_task, n_members, n_tasks) from the COMMITTED plan and table beside this checker (read 2, #4: never
    from the driver's own summary), and the fetched preflight.json's plan_summary must agree with them."""
    n, names = bound_names(fetched_class(files))
    total = len(names)
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1 and total >= 1):
        raise Unreadable(f"the committed plan's members_per_task {n!r} / the table's {total} members")
    tasks = -(-total // n)
    pre = (files.get("preflight/preflight.json") or {}).get("plan_summary")
    if pre is not None and (pre.get("members_per_task"), pre.get("n_members"), pre.get("n_tasks")) != (n, total, tasks):
        raise Unreadable(f"the fetched preflight's plan summary {pre} is not the committed plan's ({n}, {total}, {tasks})")
    return n, total, tasks


def fetched_class(files):
    """The class the fetched preflight ran (a production fetch holds preflight/preflight.json); it must be one the
    committed plan names, so its committed table is read below (never inferred from member names)."""
    pre = files.get("preflight/preflight.json") or {}
    cls = pre.get("class")
    here = Path(__file__).resolve().parent
    if not (isinstance(cls, str) and cls in json.loads((here / "plan.json").read_bytes())["classes"]):
        raise Unreadable(f"the fetched preflight's class {cls!r} is not a class of the committed plan")
    # read 3 of universes139: the preflight ran on THIS committed table (its roster and anchors are read from it)
    tref = pre.get("table")
    if not isinstance(tref, dict) or tref.get("sha256") != hashlib.sha256(          # present (read 4)
            (here / "tables" / f"arrays-a-{cls}.json").read_bytes()).hexdigest():
        raise Unreadable(f"the fetched preflight's table {tref!r} is not the committed {cls} table")
    return cls


def bound_names(cls):
    """(members_per_task, the roster's member names in table order) from the committed plan and the class's table."""
    here = Path(__file__).resolve().parent
    s = json.loads((here / "plan.json").read_bytes())["classes"][cls]
    names = [m["name"] for m in json.loads((here / "tables" / f"arrays-a-{cls}.json").read_bytes())["members"]]
    return s["members_per_task"], names


def bound_anchors(files):
    """The anchor names the first job must run, in launch order, from the committed table of the fetched class: its
    anchors' members (universes139's 7 C-ANCHOR reproductions), none for a class without anchors."""
    here = Path(__file__).resolve().parent
    table = json.loads((here / "tables" / f"arrays-a-{fetched_class(files)}.json").read_bytes())
    return [m["name"] for m in (table.get("anchors") or {}).get("members", [])]


def roster_slice(job_id, kind, files):
    """The names a production task must run, in launch order, from the committed roster (read 3, #5): main task K
    runs names[K*n:(K+1)*n], its repeat that slice's first member."""
    n, _, tasks = bound_plan(files)
    k = int(job_id.split("_", 1)[1])
    if not 0 <= k < tasks:                                 # never an empty slice for an index past the plan (read 4)
        raise Unreadable(f"{kind} task {job_id}: task {k} is outside the plan's 0..{tasks - 1}")
    names = bound_names(fetched_class(files))[1][k * n:(k + 1) * n]
    return names[:1] if kind == "repeat" else names


def pending_ids(job_id):
    """The task indices a pending "A_[1-3,5%11]" row stands for, expanded exactly (read 2, #4)."""
    m = re.fullmatch(r"\d+_\[([0-9,\-]+)(%\d+)?\]", job_id)
    if not m:
        raise Unreadable(f"a pending array row {job_id!r} not of the form A_[i-j,k%n]")
    out = set()
    for part in m[1].split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def plan_count(job_id, kind, files):
    """The member count the bound plan gives this array task (read 1 of the package, F11; read 2, #4): main task K
    runs min(n, N - K*n), a repeat task one."""
    n, total, tasks = bound_plan(files)
    k = int(job_id.split("_", 1)[1])
    if not 0 <= k < tasks:
        raise Unreadable(f"{kind} task {job_id}: task {k} is outside the plan's 0..{tasks - 1}")
    return 1 if kind == "repeat" else min(n, total - k * n)


def expected(job_id, kind, files, tag=None):
    """(member names in launch order or None, member count or None, the record's path or None)."""
    if kind == "debug":
        recs = [(p, d) for p, d in files.items() if p == "debug/debug-run.json"]
    elif kind == "first":
        recs = [(p, d) for p, d in files.items() if p == "first/arrays-run.json"]
    else:
        task = job_id.split("_", 1)[1]
        recs = [(p, d) for p, d in files.items() if p == f"{kind}/task-{task}/arrays-run.json"]
    if recs:
        path, rec = recs[0]
        names = rec.get("anchors", []) if kind == "first" else rec.get("members")
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise Unreadable(f"{path} has no member list")
        waves = {n: (rec.get("attempts") or {}).get(n, {}).get("wave") for n in names}
        want = {n: i // LANES + 1 for i, n in enumerate(names)}
        if waves != want:
            raise Unreadable(f"{path}: its attempts' waves {waves} are not its members {LANES} at a time")
        if kind == "debug":
            if set(names) != DEBUG_NAMES.get(tag, set()) or len(names) != len(set(names)):
                raise Unreadable(f"{path}: the smoke ran {names}, not {sorted(DEBUG_NAMES.get(tag, set()))}")
        elif kind == "first":
            if names != bound_anchors(files):
                raise Unreadable(f"{path}: anchors {names} are not the committed table's {bound_anchors(files)}")
            # read 2 of universes139: the record is THIS allocation's, on the committed table the anchors came from
            here = Path(__file__).resolve().parent / "tables" / f"arrays-a-{fetched_class(files)}.json"
            if str(rec.get("slurm_job")) != job_id or \
                    (rec.get("table") or {}).get("sha256") != hashlib.sha256(here.read_bytes()).hexdigest():
                raise Unreadable(f"{path}: its slurm_job {rec.get('slurm_job')!r} / table is not first job {job_id} "
                                 "on the committed table")
        elif names != roster_slice(job_id, kind, files):
            raise Unreadable(f"{path}: members {names[:3]}... are not the roster's slice for {kind} task {job_id}")
        return names, len(names), path
    if kind == "debug":
        return None, None, None
    want = bound_anchors(files) if kind == "first" else roster_slice(job_id, kind, files)
    return want, len(want), None


def one_class(rows, files):
    """The fetch is ONE class's (read 1 of the seeds widening, MAJOR 2): every fetched record that names a class (the
    preflight, the debug receipt and marker, each run record) names the same one, of CLASS_TAGS; and every arrays-a
    job name in the accounting carries that class's tag. A fetch mixing classes, or a job of another class, is
    unreadable before any wave is checked. Returns the class, or None when no record names one yet (a live fetch);
    the job tags must then still be one."""
    named = [d["class"] for d in files.values() if isinstance(d, dict) and "class" in d]
    if not all(isinstance(c, str) for c in named):         # a list or number is refused, never hashed (a crash)
        raise Unreadable(f"a fetched record's class is not a string: {named}")
    classes = set(named)
    if len(classes) > 1 or not classes <= set(CLASS_TAGS):
        raise Unreadable(f"the fetched records name the classes {sorted(map(str, classes))}, not one of {sorted(CLASS_TAGS)}")
    tags = {m["tag"] for r in rows if (m := ANY_JOB.fullmatch(r["JobName"]))}
    want = {CLASS_TAGS[c] for c in classes}
    if len(tags) > 1 or (want and tags - want):
        raise Unreadable(f"the job names carry the class tags {sorted(tags)}, not the records' {sorted(want)}")
    return classes.pop() if classes else None


def check(text):
    rows, files = sacct_rows(text), fetched_files(text)
    one_class(rows, files)
    jobs = {}
    for r in rows:
        m = JOB.fullmatch(r["JobName"])
        if m and re.fullmatch(r"\d+(_\d+)?", r["JobID"]):
            kind = "debug" if m["dtag"] else KIND[m["pass"]]
            if kind in ("main", "repeat") and "_" not in r["JobID"]:
                continue                                    # an array's summary row; its tasks are A_K rows
            if kind == "first" and not bound_anchors(files):
                continue                                    # a class without anchors: its first job runs no member
            jobs[r["JobID"]] = (r, kind)
    lines, ok, checked = [], True, 0
    # every array task the plan names is in the accounting, or still pending as part of a "A_[..]" row (F11)
    production = any(re.fullmatch(r"ensarra_(main|rep|first)_[a-z0-9]{1,16}", r["JobName"]) for r in rows)
    n_tasks = bound_plan(files)[2] if production else None
    for kind, short in (("main", "main"), ("repeat", "rep")):
        arr = {r["JobID"].split("_", 1)[0] for r in rows
               if re.fullmatch(rf"ensarra_{short}_[a-z0-9]{{1,16}}", r["JobName"]) and re.fullmatch(r"\d+(_.*)?", r["JobID"])}
        if not arr:
            if isinstance(n_tasks, int):
                ok = False
                lines.append(f"FAIL the {kind} array is not in the sacct block of a production fetch")
            continue
        if len(arr) != 1 or not isinstance(n_tasks, int):
            ok = False
            lines.append(f"FAIL {kind}: arrays {sorted(arr)} with plan n_tasks {n_tasks!r} (one array, a preflight)")
            continue
        a_id = arr.pop()
        past = sorted({r["JobID"] for r in rows if (mm := re.fullmatch(rf"{a_id}_(\d+)(\..*)?", r["JobID"]))
                       and int(mm[1]) >= n_tasks})
        if past:                                            # whatever its state (read 5)
            ok = False
            lines.append(f"FAIL {kind}: rows {past} name tasks outside the plan's 0..{n_tasks - 1}")
        brackets = [r for r in rows if r["JobID"].startswith(f"{a_id}_[")]
        pending = set().union(*[pending_ids(r["JobID"]) for r in brackets])
        if any(r["State"] != "PENDING" for r in brackets) or not pending <= set(range(n_tasks)):
            ok = False                                      # read 3, #5: only PENDING rows of the plan's tasks excuse
            lines.append(f"FAIL {kind}: grouped rows {[(r['JobID'], r['State']) for r in brackets]} are not PENDING "
                         f"rows of tasks 0..{n_tasks - 1}")
            pending = set()
        for k in range(n_tasks):
            if f"{a_id}_{k}" not in jobs:
                if k in pending:
                    lines.append(f"--   {kind} {a_id}_{k}: not in the accounting yet (the array has pending tasks)")
                else:
                    ok = False
                    lines.append(f"FAIL {kind} {a_id}_{k}: the plan's task is not in the accounting")
    if isinstance(n_tasks, int) and bound_anchors(files):
        # a class with anchors (universes139): its production fetch holds exactly ONE first job (read 1 of
        # universes139, #6: a missing first job must not leave the anchors unchecked)
        firsts = {r["JobID"] for r in rows if re.fullmatch(r"ensarra_first_[a-z0-9]{1,16}", r["JobName"])
                  and re.fullmatch(r"\d+", r["JobID"])}
        if len(firsts) != 1:
            ok = False
            lines.append(f"FAIL the first job (the anchors) is {sorted(firsts)} in the sacct block, not exactly one")
    if not jobs:
        return False, ["FAIL: no arrays-a member job (ensarradbg_*, ensarra_main_*, ensarra_rep_*) in the sacct block"], 0
    for job, (row, kind) in sorted(jobs.items()):
        name, words = row["JobName"], row["State"].split()
        state = words[0] if words else ""
        m = JOB.fullmatch(name)
        if kind == "first":                                 # its present record is checked even while it pends (read 3)
            expected(job, kind, files)
        if state == "PENDING":
            lines.append(f"--   {name} {job}: PENDING, no step yet")
            continue
        names, count, rec = expected(job, kind, files, m["dtag"] if m else None)
        steps = sorted(((int(r["JobID"].rsplit(".", 1)[1]), r) for r in rows
                        if re.fullmatch(rf"{re.escape(job)}\.\d+", r["JobID"])), key=lambda t: t[0])
        steps = [r for _, r in steps]
        for r in steps:
            if "gres/gpu" in r["AllocTRES"]:
                ok = False
                lines.append(f"FAIL {name} {job} step {r['JobID']} ({r['JobName']}) holds GPUs: {r['AllocTRES']}")
        table_end = None
        jtag = (m["dtag"] or m["tag"]) if m else None
        n_tables = TABLE_STEPS.get(jtag, {}).get(kind, 1)
        if kind in ("debug", "first") and len(steps) >= n_tables \
                and all(r["JobName"] == TABLE_STEP for r in steps[:n_tables]):
            try:                                            # wave 1 starts only after the (last) table step ended (#6)
                table_end = max(datetime.fromisoformat(r["End"]) for r in steps[:n_tables])
            except ValueError:
                table_end = "unknown"
            steps = steps[n_tables:]                        # the table step(s) precede the members' (anchors') waves
        elif kind in ("debug", "first") and state not in LIVE:
            ok = False
            lines.append(f"FAIL {name} {job}: ended {state} and its first step is not the table step {TABLE_STEP}")
        elif kind in ("debug", "first") and steps:
            ok = False                                      # read 2 of universes139: no wave is ordered without it
            lines.append(f"FAIL {name} {job}: member steps with no {TABLE_STEP} step before them")
        if any(r["JobName"] == TABLE_STEP for r in steps):
            ok = False
            lines.append(f"FAIL {name} {job}: a {TABLE_STEP} step among the member steps")
        live = state in LIVE
        if not live and rec is None:
            ok = False
            lines.append(f"FAIL {name} {job}: ended {state} and the fetch holds no run record for it")
        if count is not None and len(steps) > count:
            ok = False
            lines.append(f"FAIL {name} {job}: {len(steps)} steps, {count} members")
        n_waves = -(-count // LANES) if count is not None else -(-len(steps) // LANES)
        prev_end = table_end                                # the previous complete wave's (or the table step's) End
        for w in range(n_waves):
            group = steps[w * LANES:(w + 1) * LANES]
            size = min(LANES, count - w * LANES) if count is not None else None
            label = f"{name} {job} wave {w + 1}"
            if names is not None:
                want = set(names[w * LANES:(w + 1) * LANES])
                got = [r["JobName"] for r in group]
                if not set(got) <= want or len(set(got)) != len(got):
                    ok = False
                    lines.append(f"FAIL {label}: steps {got} are not the record's wave {sorted(want)} ({rec})")
                    continue
            if not group:
                if live:
                    lines.append(f"--   {label}: not reached ({state})")
                    prev_end = "unknown"
                else:
                    ok = False
                    lines.append(f"FAIL {label}: no step in a job that ended {state}")
                continue
            # every observed start is checked against the previous wave BEFORE a live partial wave is allowed
            # (read 3, #5)
            parsed = []                                     # every parseable start, even beside an Unknown (read 4)
            for r in group:
                try:
                    parsed.append(datetime.fromisoformat(r["Start"]))
                except ValueError:
                    pass
            early = min(parsed) if parsed else None
            if early is not None and prev_end == "unknown":
                ok = False
                lines.append(f"FAIL {label}: started while a step of the previous wave has no End (still running?)")
                continue
            if early is not None and prev_end is not None and early < prev_end:
                ok = False
                lines.append(f"FAIL {label}: starts {early.isoformat()} before the previous wave ended "
                             f"{prev_end.isoformat()} (waves overlap)")
                continue
            if size is None and len(group) < LANES and w == n_waves - 1:
                if live:
                    lines.append(f"--   {label}: open ({len(group)} steps; the member count is in the record, not yet "
                                 "written)")
                    prev_end = "unknown"
                    continue
            elif size is not None and len(group) < size:
                if live and all(young(r) for r in group):
                    lines.append(f"--   {label}: starting ({len(group)} of {size}, each <= {TOL_S} s old)")
                    prev_end = "unknown"                    # no later wave may have started yet
                    continue
                ok = False
                lines.append(f"FAIL {label}: only {len(group)} of {size} steps started: "
                             + ", ".join(r["JobName"] for r in group))
                continue
            try:
                starts = [datetime.fromisoformat(r["Start"]) for r in group]
            except ValueError:
                ok = False
                lines.append(f"FAIL {label}: a step never started ({', '.join(r['Start'] for r in group)})")
                continue
            spread = (max(starts) - min(starts)).total_seconds()
            good = spread <= TOL_S
            try:
                prev_end = max(datetime.fromisoformat(r["End"]) for r in group)
            except ValueError:
                prev_end = "unknown"
            ok &= good
            checked += 1
            lines.append(f"{'ok  ' if good else 'FAIL'} {label}: starts spread {spread:.0f} s (tolerance {TOL_S} s): "
                         + ", ".join(f"{r['JobName']} {r['Start']}" for r in group))
    return ok, lines, checked


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: check_packing.py FETCH_S_OUT", file=sys.stderr)
        return 2
    try:
        ok, lines, checked = check(Path(argv[0]).read_text())
    except (Unreadable, OSError, ValueError, KeyError) as exc:
        print(f"UNREADABLE: {exc}")
        return 2
    print("\n".join(lines))
    if ok and not checked:
        print("PACKING NOT CHECKED: no complete wave in the fetch")
        return 2
    print(f"PACKING {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
