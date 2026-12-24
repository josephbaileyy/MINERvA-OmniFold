#!/usr/bin/env python3
"""F0 rows 5-6 gates (eav139, 2026-12-22). Standard library only; login and compute nodes run it with `python3 -I -B`.
It AUTHORIZES NOTHING: every run needs its own director GO inside a cov2d window.

    rows56_gates.py <command> --tables DIR --expect-sums-sha256 H ...
      postrefs   --receipt D                       after the stage: every reference credited, its paths and its code record read
      packsmoke                                    the one packed debug node, printed as a plan
      production --params P --expect-params-sha256 H --smoke-fetch F     the one array line, printed as a plan
      earlier    --params P --expect-params-sha256 H --pscratch DIR --this PWNAME     a rerun's earlier runs are the ones PARAMS names
      members    --task smoke|NNN --producer-commit C                    one task's waves, one line each
      preflight  --read-set R --expect-read-set-sha256 H --bank-verdict B --expect-bank-verdict-sha256 H --out F     the census
      job        --census F --expect-census-sha256 H --name N --pw PW --wrapper-root W --producer D       one member, in its own step
    rows56_gates.py sbatch -- <sbatch argv>

The rules are rows 1-4's, run by rows 1-4's code (../../f0-20261213/gates/f0_gates.py): the credit of a staged file, the census,
the fence on the 36 protected paths, the sbatch parser, the postfetch row, and one member's job. This file adds what differs:

- the TABLE is tables/ of this package (11 commands, 8,323 members), read through its SHA256SUMS;
- the REFERENCES have a stage root and a receipt of their own (REFROOT); every other staged input is under rows 1-4's ROOT;
- a TASK is 16 members of one row, in the table's order, in 4 waves of 4: tasks 000-448 are row 5, 449-520 row 6. The packed
  smoke is two waves of 4, each with two members of each row, and eight different commands;
- PRODUCER: both rows must run at the commit the table gives them, and the table can give no other commit than PRODUCER
  (make_rows56_tables.py --producers, after resolve_rows56.py has read all 8,323 records);
- PARAMS (f0-rows56-params/1): the time limit is at least 1.5 x (the smoke's time outside its waves + 4 x its slowest member),
  read from the smoke's own fetch. A smoke member over 751 s or over 56 GiB stops here and goes back to the director. The space and
  the inodes it asks for are at least what the run itself writes (space_floor).
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import make_rows56_tables as M  # noqa: E402

_spec = importlib.util.spec_from_file_location("f0_gates_rows56", os.path.join(HERE, "..", "..", "f0-20261213", "gates", "f0_gates.py"))
F = importlib.util.module_from_spec(_spec)                       # an instance of its own: what is set below stays in this module
_spec.loader.exec_module(F)
F.Refused = M.Refused                                            # one refusal class for both modules

need, Refused = F.need, F.Refused
REFROOT = M.REFROOT
PRODUCER = M.PRODUCER
PER_TASK, WAVE = 16, 4
N_TASKS = 521
WAVES = PER_TASK // WAVE
WALL_MAX_S = 751                                                 # the director's limits for one smoke member
RSS_MAX_KIB = 56 * 1024 * 1024
TL_MARGIN = 1.5
MEMBER_BYTES, MEMBER_INODES = 1488943, 11                        # what one member of row 4 left: 9 files and 2 folders
TASK_INODES = 4                                                  # a task's tar, list, log and setup log
SMOKE_TL = "00:30:00"
SMOKE_WAVES = (("cal_GENIE_2_12_10_CV", "cal_GENIE_2_12_10_MEC", "pow_P1_a1.0", "pow_P1g_a1.0"),
               ("cal_MnvTune_v1", "cal_NuWro_21_09", "pow_P2_a1.0", "pow_P3g_a1.0"))
NAME = {"packsmoke": "eav139_f0k56", "submit": "eav139_f0p56"}
JOB = "{PW}/job/sbatch_rows56.sh"
LIST_MAX = 56                                    # Slurm shows 64 characters of an array list with its throttle, then "..."
PARAMS = {"schema", "time_limit", "throttle", "need_kib", "need_inodes", "tasks", "earlier", "smoke_fetch", "smoke_fetch_sha256"}
SUBMIT_PW = re.compile(r"eav139-f0r56-submit-[0-9]{8}T[0-9]{6}Z")
F.SB_EQ = dict(F.SB_EQ, **{"--array": re.compile(r"[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*%[1-9][0-9]?")})


# ---------------------------------------------------------------- the table
def load(tables, want):
    """The pinned tables as an f0-members/2-like dict: every member expanded, in the table's (SHA256SUMS.f0b) order."""
    sums = F.load_pinned(os.path.join(tables, "SHA256SUMS"), want).decode().splitlines()
    pins = {n: s for s, n in (ln.split("  ", 1) for ln in sums)}
    need(sorted(pins) == ["rows56-groups.json", "rows56-members.tsv"] and len(sums) == 2, "SHA256SUMS does not name the two tables")
    groups, rows = (F.load_pinned(os.path.join(tables, n), pins[n]) for n in ("rows56-groups.json", "rows56-members.tsv"))
    groups = json.loads(groups)
    need(groups.get("schema") == "f0-rows56-groups/1" and groups.get("root") == F.ROOT and groups.get("reference_root") == REFROOT,
         "the groups are not f0-rows56-groups/1 at the two stage roots")
    members = [M.expand(groups, r) for r in M.read_members(rows.decode())]
    for c, spec in M.CLASSES.items():
        need(sum(m["class"] == c for m in members) == spec["n"], f"{c} does not have {spec['n']} members")
    need(len({m["name"] for m in members}) == len(members) == 8323, "the table is not 8,323 distinct members")
    return {"members": members, "by_name": {m["name"]: m for m in members}, "producer_commit": groups["producer_commit"]}


def member(table, name):
    need(name in table["by_name"], f"no member named {name!r}")
    return table["by_name"][name]


def producer_of(table, m):
    pc = table["producer_commit"].get(m["class"])
    need(pc == PRODUCER, f"{m['class']}: the table's producer commit is {pc}, not {PRODUCER} (resolve_rows56.py, then new tables)")
    return pc


def check_member(table, name, cls, prot):
    """f0_gates.check_member's rules for one member of this table, its reference under REFROOT."""
    m = member(table, name)
    need(m["class"] == cls and cls in M.CLASSES, f"{name} is class {m['class']}, not {cls}")
    a, ref = m["argv"], m["reference"]["staged"]
    need(F.normal(ref) and F.below(ref, REFROOT + "/f0b"), f"{name}: the reference {ref} is not a normal path under {REFROOT}/f0b")
    k = a.index("--") if "--" in a else -1
    need(a[:k] == ["run", "--definition", "135", "--producer-repo", "{PRODUCER}", "--class", F.F0_CLASS, "--code-reference", ref],
         f"{name}: the wrapper head is not the reproduction head")
    allowed = {r["path"] for r in m["reads"] if r["kind"] != "indirect"} | {ref}
    for r in m["reads"]:
        need(F.normal(r["path"]) or not r["path"].startswith("/"), f"{name}: the read {r['path']} is not a normal path")
        need(r["kind"] not in ("staged", "staged-dir") or F.below(r["path"], F.ROOT), f"{name}: staged read {r['path']} is not under ROOT")
    xs = [x for t in a for x in F.pieces(t)]
    for x in xs:
        need("{OUT}" not in x or F.out_inside(x), f"{name}: {x} is not inside OUT")
        need(not x.startswith("/") or (F.normal(x) and x in allowed), f"{name}: {x} is not a normal path that the table records as a read")
    hit = sorted({x for x in [*xs, *(r["path"] for r in m["reads"])] if any(F.under(x, q) for q in prot)})
    need(not hit, f"{name}: reaches protected paths {hit[:3]} (read-back fence)")
    return m


F.producer_of, F.check_member = producer_of, check_member        # f0_gates.job then runs a member of this table


# ---------------------------------------------------------------- tasks
def tasks(table):
    out = []
    for c in M.CLASSES:
        names = [m["name"] for m in table["members"] if m["class"] == c]
        out += [names[i:i + PER_TASK] for i in range(0, len(names), PER_TASK)]
    need(len(out) == N_TASKS and sorted(n for t in out for n in t) == sorted(table["by_name"]), f"the tasks are not {N_TASKS} that cover every member once")
    return out


def smoke_members(table):
    """The first member of each command that SMOKE_WAVES names."""
    first = {}
    for m in table["members"]:
        first.setdefault(m["name"].rsplit("_s", 1)[0], m["name"])
    waves = [[first[g] for g in w] for w in SMOKE_WAVES]
    need(all(sorted(member(table, n)["class"] for n in w) == ["f0r5", "f0r5", "f0r6", "f0r6"] for w in waves), "a smoke wave is not two members of each row")
    return waves


def waves(table, task, pc):
    """One task's waves; every member's producer is pc."""
    if task == "smoke":
        ws = smoke_members(table)
    else:
        need(re.fullmatch(r"[0-9]{3}", task) is not None and int(task) < N_TASKS, f"no task {task!r}")
        t = tasks(table)[int(task)]
        ws = [t[i:i + WAVE] for i in range(0, len(t), WAVE)]
        need(len({member(table, n)["class"] for n in t}) == 1, f"task {task} mixes the two rows")
    need({producer_of(table, member(table, n)) for w in ws for n in w} == {pc}, f"{pc} is not the producer of task {task}")
    return ws


# ---------------------------------------------------------------- after the stage
def postrefs(table, gone, root=REFROOT):
    """(ok, lines): the distinct code records in full, one line per member, a line for each member that failed, the verdict."""
    ok, rows = F.postfetch(table, root, gone)
    records, lines = {}, []
    for r in rows:
        raw = json.dumps(r.get("code_sha256"), sort_keys=True)
        if r["pass"] and raw not in records:
            records[raw] = f"r{len(records) + 1}"
            lines.append(json.dumps({"record": records[raw], "code_sha256": r["code_sha256"]}, sort_keys=True))
    for r in rows:
        if r["pass"]:
            lines.append(f"{r['name']}\t{r['class']}\t{records[json.dumps(r['code_sha256'], sort_keys=True)]}")
        else:
            lines.append(json.dumps({"failed": r["name"], "why": r.get("why"), "paths": [p for p in r.get("paths", []) if p["verdict"] != "clear"]}, sort_keys=True))
    noted = sorted({p["path"] + " " + p["verdict"] for r in rows for p in r.get("noted", [])})
    lines.append(json.dumps({"postrefs": "PASS" if ok else "FAIL", "n": len(rows), "failed": sum(not r["pass"] for r in rows), "records": len(records),
                             "noted": noted}, sort_keys=True))
    return ok, lines


def preflight(table, rows, bank_verdict, root=F.ROOT, refroot=REFROOT):
    """f0_gates.preflight for the staged inputs, then the in-place files the 11 commands open and all 8,323 references."""
    doc = F.preflight({"members": []}, rows, root, bank_verdict)
    files = doc["files"]
    for r in {json.dumps(r, sort_keys=True): r for m in table["members"] for r in m["reads"]}.values():
        if not F.counted(r):
            continue
        if r["kind"] != "staged" and r["path"] not in files:
            rec = F.lstat_rec(r["path"])
            need(rec["regular"], f"{r['path']} is not a regular file (or is a link)")
            files[r["path"]] = dict(rec, sha256=F.sha256_file(r["path"]))
            need(F.lstat_rec(r["path"]) == rec, f"{r['path']} changed while it was hashed")
        need(files.get(r["path"], {}).get("sha256") == r["sha256"], f"{r['path']}: the file and the table disagree")
    listed = F.tape_receipt(refroot)
    for m in table["members"]:
        ref = m["reference"]
        rec = F.lstat_rec(ref["staged"])
        F.credit(ref["staged"], ref["sha256"], refroot, receipt=listed)
        need(F.lstat_rec(ref["staged"]) == rec and rec["size"] == ref["bytes"], f"{ref['staged']} changed, or is not {ref['bytes']} bytes")
        files[ref["staged"]] = dict(rec, sha256=ref["sha256"])
    return doc


# ---------------------------------------------------------------- the smoke's times, from its committed fetch
def sections(raw):
    """(files, other lines) of a fetch's output: a file is its header, exactly `bytes` bytes, a newline."""
    files, lines, pos = {}, [], 0
    while pos < len(raw):
        nl = raw.find(b"\n", pos)
        nl = len(raw) if nl < 0 else nl
        m = F.FETCH_HEAD.fullmatch(raw[pos:nl])
        if m is None:
            lines.append(raw[pos:nl].decode("utf-8", "replace"))
            pos = nl + 1
            continue
        end = nl + 1 + int(m[2])
        need(raw[end:end + 1] == b"\n" and m[1] not in files, f"the fetch's section {m[1]!r} is cut or printed twice")
        files[m[1]] = raw[nl + 1:end].decode("utf-8", "replace")
        pos = end + 1
    return files, [x for x in lines if x.strip()]


def when(text):
    return datetime.datetime.strptime(text, F.TS)


def kib(text):
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)([KMG]?)", text)
    need(m is not None, f"MaxRSS {text!r} is not a size")
    return math.ceil(float(m[1]) * {"": 1 / 1024, "K": 1, "M": 1024, "G": 1024 ** 2}[m[2]])


def smoke_times(raw, plan):
    """What the packed smoke measured. Refused unless the fetch is whole and the one job ran exactly plan's waves, all rc 0, tar made."""
    files, text = sections(raw)
    need(text and re.fullmatch(r"host=\S+ start=\S+ PW=\S*/eav139-f0r56-packsmoke-[0-9]{8}T[0-9]{6}Z", text[0]), "the fetch is not of a packed smoke")
    need(re.fullmatch(r"end=\S+ rc=0", text[-1]) and not any(x.startswith("FETCH-ERROR") for x in text), "the fetch did not end clean")
    name = NAME["packsmoke"]
    jobs = [m[1] for m in (re.fullmatch(rf"job ([0-9]+) {name} bound to this PW", x) for x in text) if m]
    need(len(jobs) == 1, f"the fetch binds {len(jobs)} packed-smoke jobs, not one")
    j = jobs[0]
    rows = [x.split("|") for x in text if re.match(rf"{j}(\.[A-Za-z0-9_+-]+)?\|", x)]
    need([r[2:4] for r in rows if r[0] == j] == [["COMPLETED", "0:0"]], "the packed smoke's sacct row is not COMPLETED 0:0")
    steps = [r for r in rows if re.fullmatch(rf"{j}\.[0-9]+", r[0])]
    n = sum(map(len, plan))
    need(len(steps) == n and all(r[2:4] == ["COMPLETED", "0:0"] for r in steps), f"sacct does not show {n} completed member steps")
    used = [kib(r[8]) for r in steps]
    need(min(used) > 0, "sacct shows a member step without a measured MaxRSS")
    rss = max(used)
    out = files.get(f"logs/{name}_{j}.out".encode())
    need(out is not None, "the fetch holds no stdout of the packed-smoke job")

    def one(pattern):
        hits = re.findall(rf"^{pattern}$", out, re.M)
        need(len(hits) == 1, f"the job's stdout has {len(hits)} lines {pattern!r}, not one")
        return when(hits[0])
    t0, t1 = one(rf"host=\S+ node=\S+ job={j} task=smoke start=(\S+)"), one(r"task rc=0 end=(\S+)")
    one(r"tar rc=0 end=(\S+)")
    need(len(re.findall(r"^wave=", out, re.M)) == 2 * len(plan) and len(re.findall(r"^member=", out, re.M)) == n, "the job ran other waves or members")
    walls, inside = {}, 0
    for k, w in enumerate(plan, 1):
        a = one(rf"wave={k} members={re.escape(' '.join(w))} start=(\S+)")
        inside += (one(rf"wave={k} rc=0 end=(\S+)") - a).total_seconds()
        for m in w:
            walls[m] = int((one(rf"member={re.escape(m)} rc=0 end=(\S+)") - a).total_seconds())
            need(walls[m] > 0, f"{m} ended before its wave started")
    slow = max(walls, key=walls.get)
    need(walls[slow] <= WALL_MAX_S, f"{slow} took {walls[slow]} s, over {WALL_MAX_S}: back to the director")
    need(rss <= RSS_MAX_KIB, f"a member used {rss} KiB, over {RSS_MAX_KIB}: back to the director")
    outside = int((t1 - t0).total_seconds() - inside)
    need(outside >= 0, "the waves took longer than the job")
    return {"job": j, "walls_s": walls, "outside_s": outside, "rss_kib_max": rss}


# ---------------------------------------------------------------- the two plans
def task_list(text):
    """The task numbers of an --array list, increasing and distinct."""
    need(isinstance(text, str) and re.fullmatch(r"[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*", text) is not None, f"tasks {text!r} is not an array list")
    need(len(text) <= LIST_MAX, f"tasks: a list of {len(text)} characters, over {LIST_MAX}: Slurm would shorten it in its read-back; run it in parts")
    got = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        got += range(int(a), int(b or a) + 1)
    need(got and got == sorted(set(got)) and got[-1] < N_TASKS, f"tasks {text!r} are not increasing and distinct, below {N_TASKS}")
    return got


def line(mode, tl, array=None):
    a = ["sbatch", "--parsable", "--hold", "-A", "m3246_g", "-C", "gpu", "-q", "regular" if array else "debug", "-t", tl, "-N", "1", "--exclusive",
         "--no-requeue", "--gpus-per-node=4", *([f"--array={array}"] if array else []), "-J", NAME[mode],
         "-o", "{PW}/logs/%x_%A_%a.out" if array else "{PW}/logs/%x_%j.out", JOB, "{PW}", "{M}", "{PRODUCER_COMMIT}", "array" if array else "smoke"]
    need(F.sbatch_parse(a)[0] == "gpu", "the line is not a gpu line")
    return a


def plan(table, mode, tl, n, argv, **more):
    pcs = {producer_of(table, m) for m in table["members"]}
    return {"schema": "f0-rows56-plan/1", "mode": mode, "name": NAME[mode], "line": argv, "time_limit": tl, "n_tasks": n, "producer_commit": pcs.pop(),
            "node_h_exact": f"{n * F.tl_s(tl)}/3600", **more}


def packsmoke(table):
    ws = smoke_members(table)
    return plan(table, "packsmoke", SMOKE_TL, 1, line("packsmoke", SMOKE_TL), waves=ws, tasks=None, throttle=None, earlier=[], need_kib=20 * 1024 ** 2,
                need_inodes=13000)


def load_params(path, want):
    p = json.loads(F.load_pinned(path, want))
    need(isinstance(p, dict) and set(p) == PARAMS and p["schema"] == "f0-rows56-params/1", f"{path}: not exactly an f0-rows56-params/1")
    need(all(type(p[k]) is int and p[k] > 0 for k in ("throttle", "need_kib", "need_inodes")) and p["throttle"] < 100,
         "throttle, need_kib and need_inodes must be positive whole numbers, the throttle under 100")
    n = len(task_list(p["tasks"]))
    e = p["earlier"]
    need(isinstance(e, list) and all(isinstance(x, str) and SUBMIT_PW.fullmatch(x) for x in e) and len(set(e)) == len(e), "earlier is not a list of submit folders")
    need(e or n == N_TASKS, "a partial run must name the earlier ones")       # a full one may: a submit that stopped early leaves its folder
    need(isinstance(p["smoke_fetch"], str) and F.FETCH_REF.fullmatch(p["smoke_fetch"]) and ".." not in p["smoke_fetch"], "smoke_fetch is not <commit>:<path>")
    return p


def space_floor(table, nums, throttle):
    """(KiB, inodes) that a run of these tasks writes at least: every member once in a tar, the running tasks' members also loose."""
    ts, loose = tasks(table), min(throttle, len(nums)) * PER_TASK
    return math.ceil((sum(len(ts[k]) for k in nums) + loose) * MEMBER_BYTES / 1024), TASK_INODES * len(nums) + MEMBER_INODES * loose


def production(table, p, fetch):
    need(hashlib.sha256(fetch).hexdigest() == p["smoke_fetch_sha256"], "the smoke's fetch is not the file PARAMS pins")
    t = smoke_times(fetch, smoke_members(table))
    least = TL_MARGIN * (t["outside_s"] + WAVES * max(t["walls_s"].values()))
    nums = task_list(p["tasks"])
    tl, n = p["time_limit"], len(nums)
    need(F.tl_s(tl) % 60 == 0 and F.tl_s(tl) >= least, f"the time limit {tl} is not whole minutes, or under the {least:.0f} s that the smoke asks for")
    for k, floor in zip(("need_kib", "need_inodes"), space_floor(table, nums, p["throttle"])):
        need(p[k] >= floor, f"{k} is {p[k]}, under the {floor} that this run writes")
    return plan(table, "submit", tl, n, line("submit", tl, f"{p['tasks']}%{p['throttle']}"), tasks=p["tasks"], throttle=p["throttle"],
                earlier=p["earlier"], need_kib=p["need_kib"], need_inodes=p["need_inodes"], smoke=t)


def earlier(p, pscratch, this):
    """The submit folders under pscratch, less this run's own, are exactly the ones PARAMS names; none holds a tar of a task to be run."""
    have = sorted(x for x in os.listdir(pscratch) if SUBMIT_PW.fullmatch(x))
    need(this in have, f"{this} is not a submit folder there")
    have.remove(this)
    need(have == sorted(p["earlier"]), f"the submit folders are {have}, PARAMS names {sorted(p['earlier'])}")
    for pw in have:
        for k in task_list(p["tasks"]):
            t = os.path.join(pscratch, pw, "tars", f"task-{k:03d}.tar")
            need(not os.path.lexists(t), f"{t} exists: task {k} has finished")
    return len(have)


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    opts = {"postrefs": ["receipt"], "packsmoke": [], "production": ["params", "expect-params-sha256", "smoke-fetch"],
            "earlier": ["params", "expect-params-sha256", "pscratch", "this"], "members": ["task", "producer-commit"],
            "preflight": ["read-set", "expect-read-set-sha256", "bank-verdict", "expect-bank-verdict-sha256", "out"],
            "job": ["census", "expect-census-sha256", "name", "pw", "wrapper-root", "producer"]}
    for cmd, names in opts.items():
        s = sub.add_parser(cmd, allow_abbrev=False)
        for n in ["tables", "expect-sums-sha256", *names]:
            s.add_argument("--" + n, required=True)
    s = sub.add_parser("sbatch")
    s.add_argument("words", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "sbatch":
            print(json.dumps({"sbatch": "OK", "pool": F.sbatch_ok(a.words[1:] if a.words[:1] == ["--"] else a.words)}))
            return 0
        t = load(a.tables, a.expect_sums_sha256)
        if a.cmd == "postrefs":
            ok, lines = postrefs(t, F.load_receipt(a.receipt))
            print("\n".join(lines))
            return 0 if ok else 3
        if a.cmd == "packsmoke":
            print(json.dumps(packsmoke(t), indent=1, sort_keys=True))
        elif a.cmd == "production":
            with open(a.smoke_fetch, "rb") as fh:
                print(json.dumps(production(t, load_params(a.params, a.expect_params_sha256), fh.read()), indent=1, sort_keys=True))
        elif a.cmd == "earlier":
            print(json.dumps({"earlier": earlier(load_params(a.params, a.expect_params_sha256), a.pscratch, a.this)}))
        elif a.cmd == "members":
            print("\n".join(" ".join(w) for w in waves(t, a.task, a.producer_commit)))
        elif a.cmd == "preflight":
            bank = F.load_pinned(a.bank_verdict, a.expect_bank_verdict_sha256).decode()
            doc = preflight(t, F.read_set_rows(a.read_set, a.expect_read_set_sha256), bank)
            text = json.dumps(doc, sort_keys=True) + "\n"
            with open(a.out, "x", encoding="utf-8") as fh:
                fh.write(text)
            print(json.dumps({"preflight": "OK", "files": len(doc["files"]), "census_sha256": hashlib.sha256(text.encode()).hexdigest()}))
        elif a.cmd == "job":
            census = json.loads(F.load_pinned(a.census, a.expect_census_sha256))
            need(census.get("schema") == "f0-census/1" and census.get("root") == F.ROOT, "not an f0-census/1 at ROOT")
            res = F.job(t, census, member(t, a.name), "gpu", a.pw, a.wrapper_root, a.producer, in_step=True)
            print(json.dumps(res, sort_keys=True))
            return 0 if res["rerun"] == "PASS" else 3
        return 0
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
