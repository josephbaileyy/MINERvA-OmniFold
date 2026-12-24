"""The setA fix validation's step gates (ibu-chi, 2026-12-22): one command per step, so a GO signed in advance goes
live on an exit code and printed values, never on a judgement. Read-only, standard library only, no network.

    python3 -I -B setA_gate.py submitted  debug|prod  CONNECT_OUT_DIR
        the debug or production connect ended rc 0 with its one SUBMITTED line: prints PW=, IDS= and FETCH=.
    python3 -I -B setA_gate.py terminal   ID[,ID...]  STATUS_TXT
        cov2d's status read shows every row of every id in a terminal state (any: a failed chain is fetched too).
    python3 -I -B setA_gate.py debug-pass FETCH_OUT_DIR
        the committed debug fetch is the smoke's PASS: prints RECEIPT=<PW>/debug/debug-run.json:<sha256>.
    python3 -I -B setA_gate.py prod-ran   FETCH_OUT_DIR
        the committed production fetch is whole and the chain ran and passed its own records. This is NOT the
        acceptance of the validation: that is make_arrays_a_tables.setA_validation (with the #2521 review's fixes).

Exit 0 and a last line ``GATE <mode> PASS``; exit 1 and ``GATE <mode> REFUSED: <why>`` otherwise (2 on usage). The class's
values are the constants below: M is #2521's merge commit; the table, plan and producer are the files' at M. An OUT dir
is a connect_arrays_a.sh OUT, its s.out/s.err possibly renamed .txt. The fetch is read by the package's own top-level
reader (check_packing_arrays_a.fetch_sections: every block re-hashed to its header), and packing by its check."""
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

CLS, TAG, MEMBER = "setA", "set", "data_b1_j101"
M = "b01d197d9b6fb9be3eaedec4fcf3843acd704602"
TABLE = "4405971ebe869f9eab4019abaca5ea6ddfe34c840029e8b4843212d7f802cb7b"
PLAN = "4ba7af75acb0e68b55c8895d36e60f2482e7fc9a6d0b687a6bbc1e4520c438bc"
PRODUCER = "1a08792570e688c0ff428a5d0c57848559b49531"
CHECKS = {"column", "digests", "done", "exact_product", "listing", "pass", "run_json", "sums", "union"}
BUDGET_S = 999                              # run_arrays_a.MEMBER_BUDGET_S (the test binds the two)
PS = "/pscratch/sd/j/josephrb"
UTC = r"[0-9]{8}T[0-9]{6}Z"
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "BOOT_FAIL", "DEADLINE"}
STATUS_HEAD = "JobID|JobName|Partition|QOS|State|ExitCode|Submit|Start|End|Elapsed|Timelimit|Reason"
CP = Path(__file__).resolve().parents[1] / "arrays-a-20261210" / "check_packing_arrays_a.py"


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def packing():
    spec = importlib.util.spec_from_file_location("check_packing_arrays_a", CP)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def out_file(d: Path, name: str) -> bytes:
    got = [p for p in (d / name, d / f"{name}.txt") if p.is_file()]
    need(len(got) == 1, f"{d} holds {len(got)} of {name} / {name}.txt, not one")
    return got[0].read_bytes()


def connect_ok(d: Path) -> bytes:
    need((d / "s-rc.txt").is_file(), f"{d} holds no s-rc.txt")
    rc = (d / "s-rc.txt").read_bytes()
    need(rc.strip() == b"0", f"s-rc.txt is {rc.strip()!r}, not 0")
    return out_file(d, "s.out")


def submitted(kind: str, d: Path) -> list:
    text = connect_ok(d).decode("utf-8")
    lines = [ln for ln in text.splitlines() if ln.startswith("SUBMITTED")]
    need(len(lines) == 1 and text.rstrip("\n").splitlines()[-1] == lines[0], "not exactly one SUBMITTED line, the last")
    need(not re.search(r"(?m)^(STOP|AFTER SUBMITTED)", text), "the login printed a STOP")
    if kind == "debug":
        m = re.fullmatch(rf"SUBMITTED debug=([0-9]+) PW=({PS}/ensemble-debug-arraysa-{CLS}-{UTC}) "
                         r"receipt=(\S+)", lines[0])
        need(m and m[3] == f"{m[2]}/debug/debug-run.json", f"not a {CLS} debug SUBMITTED line: {lines[0][:200]}")
        ids, pw = [m[1]], m[2]
    else:
        m = re.fullmatch(rf"SUBMITTED first=([0-9]+) main=([0-9]+) repeat=([0-9]+) array=0-0%1 "
                         rf"PW=({PS}/ensemble-arraysa-{CLS}-{UTC})", lines[0])
        need(m, f"not a one-task {CLS} production SUBMITTED line: {lines[0][:200]}")
        ids, pw = [m[1], m[2], m[3]], m[4]
        need(len(set(ids)) == 3, "the three job ids are not distinct")
    return [f"PW={pw}", f"IDS={','.join(ids)}", f"FETCH={pw.rsplit('/', 1)[1]}"]


def terminal(ids: str, status: Path) -> list:
    need(re.fullmatch(r"[0-9]+(,[0-9]+)*", ids), "the ids are not numbers")
    want = ids.split(",")
    lines = status.read_text().splitlines()
    need(lines.count("== sacct") == 1 and lines.count("== end") == 1, "not one whole status read")
    i = lines.index("== sacct")
    need(lines[i + 1:i + 2] == [STATUS_HEAD], "the sacct header is not the status script's")
    rows = []
    for ln in lines[i + 2:]:
        if ln.startswith("== "):
            need(ln == "== rc 0", f"sacct ended {ln!r}")
            break
        rows.append(ln.split("|"))
    out = []
    for j in want:
        mine = [r for r in rows if re.fullmatch(rf"{j}(_.+)?", r[0])]
        need(mine, f"job {j} has no row")
        for r in mine:
            need(len(r) == 12 and r[4].split(" ")[0] in TERMINAL, f"job {r[0]} is {r[4] if len(r) > 4 else r}")
            out.append(f"{r[0]} {r[1]} {r[4]} {r[5]}")
    return out


def read_fetch(d: Path, pw_re: str):
    cp = packing()
    raw = connect_ok(d)
    try:
        pre, blocks, end = cp.fetch_sections(raw)
    except cp.Unreadable as exc:
        raise Refused(f"the fetch is unreadable: {exc}") from None
    m = re.fullmatch(rf"host=\S+ start=\S+ PW=({PS}/{pw_re})", pre[0].decode()) if pre else None
    need(m, "the first line is not this class's PW line")
    need(not re.search(rb"(?m)^FETCH-ERROR ", raw[:end]) and all(not ln.startswith(b"FETCH-ERROR") for ln in pre),
         "the fetch reported an error")
    tail = raw[end:].split(b"\n")
    heads = [k for k, ln in enumerate(tail) if ln.startswith(b"== MANIFEST (every file under PW except the deploy;")]
    need(len(heads) == 1 and tail[-1] == b"" and re.fullmatch(rb"end=\S+ rc=0", tail[-2]),
         "not a whole fetch: one MANIFEST section, then a last line end=... rc=0")
    listed = {}
    for ln in tail[heads[0] + 1:-2]:
        f = ln.split(b"\t", 2)
        need(len(f) == 3 and f[1].isdigit() and f[2] not in listed, f"a manifest line is malformed: {ln[:80]!r}")
        listed[f[2]] = f[0].decode()
    need(listed, "the manifest is empty")
    for p, body in blocks.items():
        need(listed.get(p.encode()) == hashlib.sha256(body).hexdigest(), f"{p} is not in the manifest at its sha256")
    try:
        ok, lines, checked = cp.check(raw.decode("utf-8"))
    except (cp.Unreadable, ValueError, KeyError) as exc:
        raise Refused(f"the packing check cannot read the fetch: {exc}") from None
    need(ok and checked, "the packing check does not pass: " + "; ".join(lines[-3:]))
    return cp, m[1], [ln.decode() for ln in pre], blocks


def sacct(pre: list, want: dict) -> dict:
    """The accounting rows of the preamble: exactly the wanted allocations, and every row (steps too) COMPLETED 0:0."""
    head = [k for k, ln in enumerate(pre) if ln.startswith("JobID|JobName|State|ExitCode|")]
    need(len(head) == 1, "not one sacct table")
    rows = [ln.split("|") for ln in pre[head[0] + 1:] if ln]
    need(rows and all(len(r) == 10 for r in rows), "a malformed sacct row")
    bad = [r[:4] for r in rows if r[2] != "COMPLETED" or r[3] != "0:0"]
    need(not bad, f"sacct rows not COMPLETED 0:0: {bad[:3]}")
    alloc = {r[0]: r for r in rows if "." not in r[0]}
    need(sorted(r[1] for r in alloc.values()) == sorted(want) and len(alloc) == len(want),
         f"the allocations are {sorted(r[1] for r in alloc.values())}, not {sorted(want)}")
    return {r[1]: (k, r[7]) for k, r in alloc.items()}


def jobids(pre: list) -> dict:
    return dict(m.groups() for m in (re.fullmatch(r"(debug|first|main|repeat) job ([0-9]+)", ln) for ln in pre) if m)


def member_row(rec: dict, node: str, what: str) -> dict:
    att = rec.get("attempts")
    need(isinstance(att, dict) and list(att) == [MEMBER] and isinstance(att[MEMBER], dict), f"{what}: not {MEMBER} alone")
    r = att[MEMBER]
    chk = r.get("checks")
    need(r.get("rc") == 0 and not isinstance(r.get("rc"), bool) and r.get("verdict") == "PASS" and r.get("error") is None
         and isinstance(chk, dict) and set(chk) == CHECKS and all(v is True for v in chk.values()),
         f"{what}: {MEMBER} is not rc 0, PASS, every check true")
    need(isinstance(r.get("node"), str) and r["node"] == node, f"{what}: its node {r.get('node')!r} is not sacct's {node}")
    s = r.get("seconds")
    need(isinstance(s, (int, float)) and not isinstance(s, bool) and 0 < s, f"{what}: no seconds")
    return r


def bound(rec: dict, pw: str, schema: str, what: str) -> None:
    need(rec.get("schema") == schema and rec.get("class") == CLS and rec.get("pass_all") is True, f"{what}: not a {CLS} PASS")
    need(rec.get("table") == {"path": f"{pw}/tables/arrays-a-setA.json", "sha256": TABLE}, f"{what}: not the table")
    need(rec.get("producer_commit") == PRODUCER, f"{what}: not the producer")
    need(rec.get("deploy_commit") == M, f"{what}: the deploy is not M")


def debug_pass(d: Path) -> list:
    cp, pw, pre, blocks = read_fetch(d, rf"ensemble-debug-arraysa-{CLS}-{UTC}")
    jobs = sacct(pre, {f"ensarradbg_{TAG}"})
    jid, node = jobs[f"ensarradbg_{TAG}"]
    need(jobids(pre) == {"debug": jid}, "the PW's debug.jobid is not sacct's job")
    need("debug/debug-run.json" in blocks and "ENS-DEBUG-PW.json" in blocks, "no debug-run.json or debug marker")
    raw = blocks["debug/debug-run.json"]
    rec = cp.strict_json(raw, "debug/debug-run.json")
    bound(rec, pw, "ensemble-arrays-a-debug/1", "debug-run.json")
    need(rec.get("pass") == "debug" and rec.get("slurm_job") == jid, "debug-run.json is not this job's debug pass")
    need((rec.get("committed_plan") or {}).get("sha256") == PLAN, "debug-run.json: not the committed plan")
    need((rec.get("table_step") or {}).get("rc") == 0, "debug-run.json: the table step is not rc 0")
    r = member_row(rec, node, "debug-run.json")
    need(r["seconds"] < BUDGET_S, f"the member took {r['seconds']} s, not under {BUDGET_S}")
    return [f"JOB={jid} NODE={node} SECONDS={r['seconds']}",
            f"RECEIPT={pw}/debug/debug-run.json:{hashlib.sha256(raw).hexdigest()}"]


def prod_ran(d: Path) -> list:
    cp, pw, pre, blocks = read_fetch(d, rf"ensemble-arraysa-{CLS}-{UTC}")
    names = {k: f"ensarra_{v}_{TAG}" for k, v in (("first", "first"), ("main", "main"), ("repeat", "rep"))}
    jobs = sacct(pre, set(names.values()))
    ids = jobids(pre)
    need(set(ids) == set(names) and jobs[names["first"]][0] == ids["first"]
         and all(jobs[names[k]][0] == f"{ids[k]}_0" for k in ("main", "repeat")), "the PW's job ids are not sacct's")
    need(jobs[names["main"]][1] != jobs[names["repeat"]][1], "main and repeat ran on one node")
    want = {f"main/task-0/{MEMBER}/{f}" for f in ("ensemble_data.done", "SHA256SUMS", "run.json")}
    want |= {"preflight/preflight.json", "first/arrays-run.json", "main/task-0/arrays-run.json",
             "repeat/task-0/arrays-run.json"}
    need(want <= set(blocks), f"the fetch dumps no {sorted(want - set(blocks))[:2]}")
    plan = {"path": f"{pw}/deploy/wrapper/{CP.relative_to(CP.parents[7]).parent}/plan.json", "sha256": PLAN}
    for k in ("main", "repeat"):
        what = f"{k}/task-0/arrays-run.json"
        rec = cp.strict_json(blocks[what], what)
        bound(rec, pw, "ensemble-arrays-a-run/1", what)
        need(rec.get("pass") == k and rec.get("task") == 0 and rec.get("plan") == plan, f"{what}: not task 0 on the plan")
        member_row(rec, jobs[names[k]][1], what)
        if k == "repeat":
            c = rec.get("c_repeat") or {}
            one = (c.get("attempts") or {}).get(MEMBER) or {}
            need(c.get("pass") is True and one.get("pass") is True
                 and one.get("nodes") == [jobs[names["main"]][1], jobs[names["repeat"]][1]], f"{what}: no C-REPEAT PASS")
    run = cp.strict_json(blocks[f"main/task-0/{MEMBER}/run.json"], "run.json")
    ctl = run.get("controls")
    need(run.get("verdict") == "PASS" and isinstance(ctl, dict) and ctl
         and all(isinstance(v, dict) and v.get("pass") is True for v in ctl.values()), "run.json: not PASS on every control")
    need("C-BIND" in ctl and ctl["C-BIND"].get("kind") == "fix-validation", "run.json: C-BIND is no fix validation")
    return [f"PW={pw}", f"IDS={ids['first']},{ids['main']},{ids['repeat']}", "ACCEPTANCE=not decided here (setA_validation)"]


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    modes = {"submitted": 2, "terminal": 2, "debug-pass": 1, "prod-ran": 1}
    if not a or a[0] not in modes or len(a) != modes[a[0]] + 1 or (a[0] == "submitted" and a[1] not in ("debug", "prod")):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        lines = {"submitted": lambda: submitted(a[1], Path(a[2])), "terminal": lambda: terminal(a[1], Path(a[2])),
                 "debug-pass": lambda: debug_pass(Path(a[1])), "prod-ran": lambda: prod_ran(Path(a[1]))}[a[0]]()
    except Refused as exc:
        print(f"GATE {a[0]} REFUSED: {exc}")
        return 1
    except Exception as exc:                # noqa: BLE001  anything unreadable is a refusal, never a pass
        print(f"GATE {a[0]} REFUSED: unreadable ({type(exc).__name__}: {exc})")
        return 1
    print("\n".join([*lines, f"GATE {a[0]} PASS"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
