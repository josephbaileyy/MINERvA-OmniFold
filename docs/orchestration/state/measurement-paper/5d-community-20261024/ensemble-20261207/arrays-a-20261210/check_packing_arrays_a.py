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
               "a39b2": {"data_b51_j151"}, "a39b3": {"data_b691_j791"}, "a39b4": {"data_b1331_j1431"},
               "l39": {"lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"},
               "p39": {"5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-"},
               "pfx": {"5b_PC_b3001_j-"}, "p39r": {"5b_PA_b1001_j-", "5b_PB_b2001_j-", "5b_PC_b3001_j-"},
               "s39": {"S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"}}
#: a job's leading make-table steps (run_arrays_a.table_step: one per table, before any member step) where not one.
#: cresp139's debug job builds its one debug member's table (one step); its first job builds all 11, but a class
#: without anchors has its first job skipped below (it runs no member), as laterals139's is. The rebind classes (read 2
#: of the rebind classes, MAJOR): laterals139's smoke builds its 2 debug members' tables; periods139's smoke builds its
#: 3 (one per period, run_arrays_a.debug_table_steps) and its first job all 4 per-dump tables (PA, PB, PC, ALL) before
#: the 5b_ALL anchor; periods139r is periods139's without the anchor, so its first job is skipped below
TABLE_STEPS: dict = {"l39": {"debug": 2}, "p39": {"debug": 3, "first": 4}, "p39r": {"debug": 3}}
LIVE = ("RUNNING", "COMPLETING", "CONFIGURING", "SUSPENDED", "REQUEUED", "RESIZING")
#: run_arrays_a.job_names' class tag, cls[:3] (the test binds the two)
CLASS_TAGS = {"universes": "uni", "seeds": "see", "universes139": "u39", "cresp135": "cre", "setA": "set", "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}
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


# --------------------------------------------------------------------- the seeds135 class gate (seeds139's validation)
#: read 1 of the seeds139 package (BLOCKER 1, 2): the generator (make_arrays_a_tables.seeds_validation) AND the driver
#: (run_arrays_a.check_seeds139) run this ONE gate over the committed fetch of the seeds135 production PW, so a table
#: whose fetch would fail the class gate cannot launch. Pure: it reads only the fetch's bytes and the values given.
PKG_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"
SEEDS_PW_RE = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-[0-9]{8}T[0-9]{6}Z")
MANIFEST_HEAD = b"== MANIFEST (every file under PW except the deploy"
MANIFEST_ROW = re.compile(rb"([0-9a-f]{64}|[a-z][a-z0-9-]*)\t([0-9]+)\t(.+)")
FOOTER = re.compile(rb"end=\S+ rc=0")
#: the seeds production's shape (DIR-RULING-SEEDS135-RUN-1218; plan.json's seeds, frozen here, read 2 of the seeds139
#: package, MAJOR 3): 80 members, 16 a task, so 5 main and 5 repeat elements, whatever a plan says
SEEDS_N, SEEDS_PER = 80, 16
#: controls a reproduction run that reached its end records (ensemble_data.py: C-BIND, then C-PINS and C-REHASH last)
SEEDS_CONTROLS = ("C-BIND", "C-PINS", "C-REHASH")


class GateRefused(Exception):
    pass


def strict_json(raw: bytes, what: str):
    """JSON with no repeated key and no NaN/Infinity (the generator's strict_json, for the gate's own reads)."""
    def pairs(kv):
        keys = [k for k, _ in kv]
        if len(keys) != len(set(keys)):
            raise GateRefused(f"{what}: a repeated JSON key")
        return dict(kv)

    def const(c):
        raise GateRefused(f"{what}: the JSON constant {c}")
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=const)
    except (ValueError, UnicodeDecodeError) as exc:
        raise GateRefused(f"{what}: not JSON ({exc})") from None


def fetch_complete(raw: bytes, end: int, blocks: dict) -> None:
    """read 1 MINOR 7, read 2 finding 7: the fetch ENDED, and nothing after the evidence region is a log tail. A seeds
    production PW that passes the gate prints no tail (fetch_arrays_a.sh prints one only for a member whose row is not
    PASS or an element with no record), so the evidence region is followed AT ONCE by the ONE manifest header, then
    only manifest rows (no path twice), then the last line ``end=... rc=0``. The manifest lists every dumped block at its
    sha256 and byte count, and no ENS-DEBUG-PW.json (listed, skipped or hard-linked: a debug PW)."""
    if not raw.endswith(b"\n"):
        raise GateRefused("the fetch did not end (a last line end=... rc=0)")
    lines = raw[end:].split(b"\n")[:-1]
    if len(lines) < 2 or not FOOTER.fullmatch(lines[-1]):
        raise GateRefused("the fetch did not end (a last line end=... rc=0)")
    if not lines[0].startswith(MANIFEST_HEAD):
        raise GateRefused("the evidence region is not followed at once by the manifest (a log tail, or none)")
    rows = {}
    for l in lines[1:-1]:
        m = MANIFEST_ROW.fullmatch(l)
        if not m:
            raise GateRefused(f"a manifest line is not a row: {l[:80]!r}")
        path = m[3].decode("utf-8", "replace")
        if path in rows:
            raise GateRefused(f"the manifest lists {path} twice")
        rows[path] = (m[1].decode(), int(m[2]))
    if "ENS-DEBUG-PW.json" in rows:
        raise GateRefused("the PW holds ENS-DEBUG-PW.json (its manifest): a debug PW is no production evidence")
    bad = sorted(p for p, b in blocks.items() if rows.get(p) != (hashlib.sha256(b).hexdigest(), len(b)))
    if bad:
        raise GateRefused(f"the manifest does not list {bad[0]} at its block's sha256 and size ({len(bad)} such)")


def seeds_deploy_check(show, deploy: str, plan: dict, table_sha: str) -> None:
    """read 1 MAJOR 3, read 2 findings 1 and 3: the seeds135 deploy the records name, read from git by the generator
    AND the driver (``show(commit, path) -> bytes``, raising GateRefused when unreadable): its plan.json is the one the
    records name (sha256) with the seeds' frozen width SEEDS_PER, and its tables/arrays-a-seeds.json the committed
    seeds table (sha256)."""
    praw = show(deploy, f"{PKG_REL}/plan.json")
    if hashlib.sha256(praw).hexdigest() != plan.get("sha256"):
        raise GateRefused(f"the deploy {deploy}'s plan.json is not the one the records name")
    classes = strict_json(praw, "the deploy's plan.json").get("classes")
    seeds = classes.get("seeds") if isinstance(classes, dict) else None
    if not isinstance(seeds, dict) or seeds.get("members_per_task") != SEEDS_PER:
        raise GateRefused(f"the deploy {deploy}'s plan does not run the seeds {SEEDS_PER} a task")
    if hashlib.sha256(show(deploy, f"{PKG_REL}/tables/arrays-a-seeds.json")).hexdigest() != table_sha:
        raise GateRefused(f"the deploy {deploy} does not hold the committed seeds table")


def parse_sums(raw: bytes) -> dict:
    """ensemble_common.parse_sums (sorted ``<sha256>  <path>`` lines, LF, no repeats), for the gate's own reads."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise GateRefused("SHA256SUMS is not ASCII") from None
    if not text.endswith("\n") or "\r" in text:
        raise GateRefused("SHA256SUMS is not LF-terminated")
    out = {}
    for line in text[:-1].split("\n"):
        digest, sep, path = line.partition("  ")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", digest) or not path or path in out:
            raise GateRefused(f"SHA256SUMS line {line!r} is malformed or repeated")
        out[path] = digest
    if list(out) != sorted(out):
        raise GateRefused("SHA256SUMS is not sorted")
    return out


def seeds_class_gate(raw: bytes, names: list, per: int, table_sha: str, producer: str, fix_sha: str,
                     argv_pins: dict, table_path: str) -> dict:
    """The seeds135 class gate over ONE committed fetch of a seeds production PW. ``names``: the committed seeds
    table's 80 members in order; ``per``: the plan's seeds members_per_task; ``argv_pins``: {member: its argv.json
    digest in that table}; ``table_path``: the table's kinematics table path (``table/<file>``). Every check:

    * the PW is the first line's, a production seeds PW; the fetch ended (fetch_complete); no ENS-DEBUG-PW.json;
    * preflight/preflight.json: a PASS on the seeds table and the plan every element names; first/arrays-run.json: a
      PASS on them with that preflight, its table step's sha256 the kinematics table every element names;
    * the elements are exactly main and repeat task-0..n-1 (n = ceil(80 / per)), each a pass_all PASS of the table at
      ``producer``, at ONE deploy commit, with ONE plan, preflight and kinematics table, and ONE Slurm job each;
    * each main element's attempts exactly its members, each rc 0, PASS, checks PASS on a named node; each repeat
      element exactly its main element's first member, and its C-REPEAT row a PASS of both steps, on the two element
      jobs, on two different named nodes, comparing at least one ensemble-columns and one ensemble-union file bitwise,
      every compared digest the member's own SHA256SUMS entry;
    * EVERY member's done chain (marker PASS, SHA256SUMS at the marker's digest and equal to its products, run.json at
      its listed digest) and run.json: PASS, reproduction, DEF 135, s5p_numerics, class C_seed, its own stem, EVERY
      control PASS with C-BIND a fix validation of the fix at ``fix_sha``, its argv at its table pin (snapshot and
      record), its attempt's node, the kinematics table by path AND sha256, both its column and union products listed.

    Returns {"pw", "deploy", "plan", "kinematics", "runs": {member: run.json dict}, "sums": {member: sums},
    "witness": {member: C-REPEAT row}}."""
    try:
        pre, blocks, end = fetch_sections(raw)
    except Unreadable as exc:
        raise GateRefused(str(exc)) from None
    m = re.fullmatch(rb"host=\S+ start=\S+ PW=(\S+)", pre[0]) if pre else None
    pw = m[1].decode() if m else ""
    if not SEEDS_PW_RE.fullmatch(pw):
        raise GateRefused("the fetch's first line names no seeds production PW")
    fetch_complete(raw, end, blocks)
    if "ENS-DEBUG-PW.json" in blocks:
        raise GateRefused("the PW holds ENS-DEBUG-PW.json: a debug PW is no production evidence")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1) or len(names) != len(set(names)) \
            or not names or set(argv_pins) != set(names):
        raise GateRefused("the seeds table's members, argv pins or members_per_task are malformed")
    if per != SEEDS_PER or len(names) != SEEDS_N:
        raise GateRefused(f"the seeds are {len(names)} members {per} a task, not the production's {SEEDS_N} at "
                          f"{SEEDS_PER} (read 2, finding 3)")
    groups = [names[i:i + per] for i in range(0, len(names), per)]
    expect = sorted(f"{k}/task-{t}/arrays-run.json" for k in ("main", "repeat") for t in range(len(groups)))
    got = sorted(p for p in blocks if re.fullmatch(r"(main|repeat)/task-[0-9]+/arrays-run\.json", p))
    if got != expect:
        raise GateRefused(f"the element records are {got}, not {expect}")
    allowed = {f"main/task-{t}/{n}/{f}" for t, g in enumerate(groups) for n in g
               for f in ("ensemble_data.done", "SHA256SUMS", "run.json")}
    stray = sorted(p for p in blocks if re.fullmatch(r"(main|repeat)/task-[^/]+/[^/]+/.+", p) and p not in allowed)
    if stray:
        raise GateRefused(f"the fetch dumps {stray[0]}, no record of a member of its element ({len(stray)} such)")
    tref = {"path": f"{pw}/tables/arrays-a-seeds.json", "sha256": table_sha}
    load = lambda p: strict_json(blocks[p], p)                                  # noqa: E731
    for p in ("preflight/preflight.json", "first/arrays-run.json"):
        if p not in blocks:
            raise GateRefused(f"the fetch dumps no {p}")
    pf_raw = blocks["preflight/preflight.json"]
    pf, first = load("preflight/preflight.json"), load("first/arrays-run.json")
    head = load("main/task-0/arrays-run.json")
    plan, deploy = head.get("plan"), head.get("deploy_commit")
    if not (isinstance(deploy, str) and re.fullmatch(r"[0-9a-f]{40}", deploy) and isinstance(plan, dict)
            and plan.get("path") == f"{pw}/deploy/wrapper/{PKG_REL}/plan.json"
            and re.fullmatch(r"[0-9a-f]{64}", str(plan.get("sha256")))):
        raise GateRefused("main element 0 names no deploy commit or no plan in the PW's deploy")
    pgates = pf.get("gates") if isinstance(pf.get("gates"), dict) else {}
    dbg = pgates.get("debug_run") if isinstance(pgates.get("debug_run"), dict) else {}
    job = dbg.get("job") if isinstance(dbg.get("job"), dict) else {}
    if not (pf.get("pass") == "preflight" and pf.get("pass_all") is True and pf.get("table") == tref
            and pf.get("class") == "seeds" and pf.get("producer_commit") == producer and pf.get("deploy_commit") == deploy
            and pf.get("plan") == plan and dbg.get("pass") is True and job.get("pass") is True and job.get("job")):
        raise GateRefused("preflight/preflight.json is not a seeds PASS on the table, producer, deploy and plan with its "
                          "debug receipt")
    pref = {"pass": True, "job": job["job"], "sha256": hashlib.sha256(pf_raw).hexdigest()}
    ts = first.get("table_step") if isinstance(first.get("table_step"), dict) else {}
    kin = {"path": f"{pw}/first/{table_path}", "sha256": ts.get("sha256")}
    if not (first.get("pass_all") is True and first.get("table") == tref and first.get("plan") == plan
            and first.get("class") == "seeds" and first.get("producer_commit") == producer
            and first.get("deploy_commit") == deploy and re.fullmatch(r"[0-9]+", str(first.get("slurm_job")))
            and first.get("preflight") == pref and re.fullmatch(r"[0-9a-f]{64}", str(ts.get("sha256")))):
        raise GateRefused("first/arrays-run.json is not a seeds PASS on the table, producer, deploy, plan and preflight "
                          "in a Slurm job with a table step")
    if not (ts.get("rc") == 0 and ts.get("path") == kin["path"]):
        raise GateRefused("first's table step is not rc 0 making the kinematics table the elements name")
    runs, sums, witness, jobs, arrays = {}, {}, {}, {}, {}
    for key in expect:                                          # every main element before any repeat element
        kind, t = key.split("/")[0], int(key.split("/")[1][len("task-"):])
        rec = load(key)
        if not (rec.get("schema") == "ensemble-arrays-a-run/1" and rec.get("pass") == kind and rec.get("class") == "seeds"
                and rec.get("task") == t and rec.get("table") == tref and rec.get("producer_commit") == producer
                and rec.get("deploy_commit") == deploy and rec.get("pass_all") is True and rec.get("plan") == plan
                and rec.get("preflight") == pref and rec.get("kinematics_table") == kin
                and re.fullmatch(r"[0-9]+", str(rec.get("slurm_job"))) and re.fullmatch(r"[0-9]+", str(rec.get("array_job")))):
            raise GateRefused(f"{key} is not a seeds PASS of the table on the PW's plan, preflight and kinematics "
                              "table at one deploy, in a Slurm job")
        jobs[(kind, t)] = str(rec["slurm_job"])
        arrays.setdefault(kind, set()).add(str(rec["array_job"]))
        want = groups[t] if kind == "main" else groups[t][:1]
        att = rec.get("attempts")
        if not isinstance(att, dict) or sorted(att) != sorted(want):
            raise GateRefused(f"{key} attempted {sorted(att or {})}, not {want}")
        for name in want:
            row = att[name] if isinstance(att[name], dict) else {}
            chk = row.get("checks") if isinstance(row.get("checks"), dict) else {}
            if not (row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True
                    and isinstance(row.get("node"), str) and row["node"]):
                raise GateRefused(f"{key}'s {name} is not rc 0, PASS, checks PASS on a named node")
        if kind == "main":
            for name in want:
                runs[name], sums[name] = member_chain(blocks, f"main/task-{t}/{name}", name, att[name]["node"],
                                                      fix_sha, argv_pins[name], kin, jobs[(kind, t)])
            continue
        w = want[0]
        cr = rec.get("c_repeat") if isinstance(rec.get("c_repeat"), dict) else {}
        one = (cr.get("attempts") or {}).get(w) if isinstance(cr.get("attempts"), dict) else None
        one = one if isinstance(one, dict) else {}
        main_rec = load(f"main/task-{t}/arrays-run.json")
        n_main, n_rep = main_rec["attempts"][w]["node"], att[w]["node"]
        bw = one.get("bitwise") if isinstance(one.get("bitwise"), dict) else {}
        cols = [r for r in bw if re.fullmatch(r"product/ensemble-columns/[^/]+\.npz", r)]
        unis = [r for r in bw if re.fullmatch(r"product/ensemble-union/[^/]+\.npz", r)]
        if not (cr.get("pass") is True and one.get("pass") is True and one.get("nodes") == [n_main, n_rep]
                and n_main != n_rep and one.get("steps") == [[0, "PASS"], [0, "PASS"]]
                and one.get("jobs") == [jobs[("main", t)], jobs[("repeat", t)]] and jobs[("main", t)] != jobs[("repeat", t)]):
            raise GateRefused(f"{key} is no C-REPEAT PASS of {w} in two jobs on two named nodes")
        if not cols or not unis or len(cols) + len(unis) != len(bw) or not all(
                isinstance(v, list) and len(v) == 2 and v[0] == v[1] and sums[w].get(r) == v[0] for r, v in bw.items()):
            raise GateRefused(f"{key}: {w}'s C-REPEAT did not compare its column and union files at its SHA256SUMS digests")
        # (exactly its own two files: its SHA256SUMS is exactly its four, member_chain)
        prods = one.get("products") if isinstance(one.get("products"), dict) else {}
        if list(prods) != [f"product/{w}.npz"] or not (isinstance(prods[f"product/{w}.npz"], dict)
                                                         and prods[f"product/{w}.npz"].get("pass") is True):
            raise GateRefused(f"{key}: {w}'s C-REPEAT is no PASS comparison of exactly its product product/{w}.npz")
        witness[w] = one
    # read 2, finding 2: one main array job, one repeat array job, every element and the first step its own job
    every = [*jobs.values(), str(first["slurm_job"])]
    if len(arrays.get("main", ())) != 1 or len(arrays.get("repeat", ())) != 1 or arrays["main"] == arrays["repeat"] \
            or len(set(every)) != len(every):
        raise GateRefused("the elements are not one main and one repeat array job, every element and the first step in "
                          "its own Slurm job")
    # read 2, finding 4: every member ran the cited member's wrapper, executed code and fix record, with its controls
    ref = runs[names[0]]
    same = lambda r: (r.get("wrapper_code_sha256"), r.get("code"), sorted(r.get("controls")),   # noqa: E731
                      r["controls"]["C-BIND"].get("fix"))
    odd = [n for n in names if same(runs[n]) != same(ref)]
    if odd:
        raise GateRefused(f"{odd[0]}'s wrapper, executed code, controls or fix record is not {names[0]}'s "
                          f"({len(odd)} such)")
    return {"pw": pw, "deploy": deploy, "plan": plan, "kinematics": kin, "runs": runs, "sums": sums, "witness": witness}


def member_chain(blocks: dict, where: str, name: str, node: str, fix_sha: str, argv_sha: str, kin: dict, job: str,
                 klass: str = "C_seed"):
    """one member's done chain and run.json (see seeds_class_gate); returns (run.json dict, its SHA256SUMS).
    ``klass`` is the run's one data class: C_seed for the seeds, C_stat set A for the setA fix validation
    (make_arrays_a_tables.setA_validation; KI 155)."""
    files = [f"{where}/{n}" for n in ("ensemble_data.done", "SHA256SUMS", "run.json")]
    missing = [f for f in files if f not in blocks]
    if missing:
        raise GateRefused(f"the fetch has no {missing[0]}: a fetch that dumps a seeds PW's member records is required")
    draw, sraw, rraw = (blocks[f] for f in files)
    done, run, s = strict_json(draw, files[0]), strict_json(rraw, files[2]), parse_sums(sraw)
    if not (isinstance(done, dict) and done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"
            and done.get("sha256sums", "SHA256SUMS") == "SHA256SUMS"
            and done.get("sha256sums_sha256") == hashlib.sha256(sraw).hexdigest()
            and done.get("products") == s and s.get("run.json") == hashlib.sha256(rraw).hexdigest()):
        raise GateRefused(f"{where}: the done chain does not hold (marker PASS, SHA256SUMS, run.json)")
    # read 2, finding 4: exactly the four files a PASS writes (ensemble_data.py: the product, its column and union, run.json)
    if sorted(s) != sorted([f"product/{name}.npz", f"product/ensemble-columns/{name}.w.npz",
                            f"product/ensemble-union/{name}.union.npz", "run.json"]):
        raise GateRefused(f"{where}: SHA256SUMS is not exactly {name}'s product, column, union and run.json")
    run = run if isinstance(run, dict) else {}
    controls = run.get("controls") if isinstance(run.get("controls"), dict) else {}
    cbind = controls.get("C-BIND") if isinstance(controls.get("C-BIND"), dict) else {}
    comp = cbind.get("completeness_check") if isinstance(cbind.get("completeness_check"), dict) else {}
    fix = cbind.get("fix") if isinstance(cbind.get("fix"), dict) else {}
    checks = {"verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
              "definition": run.get("definition") == "135", "writer": run.get("writer") == "s5p_numerics",
              "class": run.get("data_classes") == [klass], "stem": run.get("stem") == name,
              "controls": all(c in controls for c in SEEDS_CONTROLS)
              and all(isinstance(c, dict) and c.get("pass") is True for c in controls.values()),
              "C-BIND": cbind.get("kind") == "fix-validation" and fix.get("sha256") == fix_sha,
              "argv": comp.get("argv_sha256") == argv_sha and run.get("task_argv_sha256") == argv_sha,
              "node": run.get("node") == node, "job": run.get("slurm_job") == job,
              "table": run.get("table") == kin["path"] and run.get("table_sha256") == kin["sha256"]}
    bad = [k for k, v in checks.items() if not v]
    if bad:
        raise GateRefused(f"{where}/run.json: {bad}")
    return run, s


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
