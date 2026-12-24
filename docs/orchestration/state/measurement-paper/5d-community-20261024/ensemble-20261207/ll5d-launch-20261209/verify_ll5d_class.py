"""The class verdict of an ll5d production PW (``ensemble-ll5d-class/1``), read on the laptop from the committed fetch.

    python3 -I -B verify_ll5d_class.py --set validation|rerun|new --fetch S.OUT:SHA --table T.json:SHA \
        --plan plan.json:SHA --out V.json

``--fetch``: ``ll5d_fetch.sh``'s output for an ``ensemble-ll5d-<set>-<UTC>`` PW (a production PW, never a debug
one), committed unread. ``--table``: the launch table the run used (``tables/ll5d-launch.json``). ``--plan``: the
plan the run used (its sha256 must be the preflight record's plan). All three re-hash to their SHA. Writes ``--out`` once (``x``) and exits 0 on PASS, 1 on FAIL (the verdict lists every failed check);
2 when the inputs themselves refuse (nothing written).

``--supplement S2.OUT:SHA --supplement-tasks K[,K...]`` (sets rerun and new only; the director's ruling (A),
2026-12-16): a second committed fetch, of a FRESH production PW of the same set that the login's ``tasks=`` submit
ran for exactly the tasks that FAIL in ``--fetch``. The listed tasks must EQUAL the main fetch's failed tasks (a
listed task that passes refuses; a failed task left out refuses), the supplement's PW must not be the main fetch's,
and it must hold no ``main/`` or ``repeat/`` file of an unlisted task. Its own end rc, sacct, preflight (the same
plan, n_tasks, members_per_task and n_members) and first record are checked, then each listed task is checked from
the supplement with the same per-task checks (failures prefixed ``supplement:``) and replaces the main fetch's task
whole; the set-wide checks (every member once, ONE code digest map across both fetches) run over the result. The
verdict names the supplement (``supplement``: its PW, fetch, tasks and the main fetch's replaced failures).

PASS needs every one of these, each read from a ``== FILE`` block of the fetch:
- the fetch ended ``rc=0``; ``preflight/preflight.json`` and ``first/launch-run.json`` are PASS records of this set;
- every main and repeat record (``main/task-K``, ``repeat/task-K``) is ``ensemble-ll5d-run/1`` of this set and
  pass, PASS overall (``pass_all``), on the table's sha, the preflight's plan, the table's producer commit and ONE
  code digest map (C-SAMECODE: production's gate compares it with its own deploy's), with its task's members;
- every member of the set in the table is in exactly one main record, rc 0, verdict PASS, and its checks PASS,
  including the reference check (``checks.rerun``: rerun-check or fixval-check, n_checked 1); set ``new`` has no saved
  product, so its members need ``checks.pins_sha256`` instead (the reference-free wrapper's own C-SAMECODE, roster and
  input checks are in its PASS);
- every cbind member's attempt row (main and repeat) records the ens_ll5d_cbind.py digest it ran (``cbind_sha256``),
  one of the plan's ``cbind_allow`` digests, and its ``checks.cbind_sha256`` passed (ruling (B): the module is not a
  CODE_FILES digest, so its provenance is checked per member);
- set ``new`` only (DIR-RULING-LL5D-ARGV-1219): every attempt row's ``argv``, main and repeat, in the main fetch
  and in a supplement, is EXACTLY the argv the driver built for that member: ``run_pilot.launch``'s form
  (``SRUN``, ``--job-name <member>``, ``sbatch_ll5d.sh``'s ``PY``, ``-B``) around ``run_ll5d_launch.step_cmd`` of the
  member's TABLE row, re-derived here by the driver's own function, with each fetch's own PW as the deploy
  (``<PW>/deploy/wrapper``, ``<PW>/deploy/producer-<the table's producer_commit>``, ``<PW>/<role>/task-K``), the
  fetch's first record's directory census and the plan's ``validation_pass.fix_validation``. So a member run under
  another definition, class, seed, item, route, input, PW or interpreter fails by name;
- every main task has its repeat (C-REPEAT witness of the task's first member, another node and job), and that
  record's ``c_repeat`` passes; for set ``validation`` (one member per task, the director's RS5) that is every
  member, main AND repeat.
For set ``validation`` the verdict also names each member's adopted product (``main/task-K/<member>/<product>``)
with the sha256 the fetch's MANIFEST printed for it, and each role's record with its FILE sha256: the paths the
launcher's purge gate re-hashes at submit (``run_ll5d_launch.validation_gate``); and set new's C-SAMECODE references
(``fix_validation``): the table's ``new_set.validation_product`` member's done marker (``main/task-K/<member>/RUN-*.done``,
exactly one) and its fixval-check record (``main/task-K/rerun/<member>.json``), each with its MANIFEST sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_packing  # noqa: E402  (the fetch's sacct block, read as the packing check reads it)
import run_ll5d_launch as rll  # noqa: E402  (set new's argv check: the driver's own step_cmd and SRUN)

HEX64 = re.compile(r"[0-9a-f]{64}")
SCHEMA = "ensemble-ll5d-class/1"
FILE = re.compile(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", re.M)
HEAD = re.compile(r"host=\S+ start=\S+ PW=(/\S+)")
END = re.compile(rb"\nend=\S+ rc=(\d+)\n?\Z")
MANIFEST = b"\n== MANIFEST "
# --supplement's task scan (subset-rerun read r1, blocker 2): every path a fetch header names, a task's directory,
# and a main or repeat array log (logs/<job name>_<array id>_<task>.out|.err, sbatch -o %x_%A_%a.out)
ENV_LOG = re.compile(r"(?:^|/)logs/env-[^/]*\.log$")
HEADER_PATH = re.compile(r"^== (?:FILE|SKIPPED|TAIL|HEAD) ([^\s:]+)", re.M)
TASK_PATH = re.compile(r"(?:^|/)(?:main|repeat)/task-(\d+)(?:/|$)")
ARRAY_LOG = re.compile(r"(?:^|/)ensll5d_[a-z]+_(?:main|repeat)_\d+_(\d+)\.(?:out|err)$")


class Refused(Exception):
    pass


def step_python(script: Path | None = None) -> str:
    """The interpreter every member step ran under: ``sbatch_ll5d.sh``'s ``PY`` (it refuses a job whose python3 is
    not it, and runs the driver as ``python3``, so ``run_pilot.launch``'s python is this path). Read from the
    package's own job script, never typed here; anything but exactly one ``PY=/...`` line refuses."""
    script = script or Path(__file__).resolve().parent / "sbatch_ll5d.sh"
    hits = re.findall(r"^PY=(/\S+)(?:\s|$)", script.read_text(), re.M)
    if len(hits) != 1:
        raise Refused(f"sbatch_ll5d.sh names {len(hits)} PY= lines, not one")
    return hits[0]


def derivation_code() -> dict:
    """{CODE_FILES path: sha256} of the three files this process re-derives argv with: run_ll5d_launch.py
    (step_cmd, SRUN), make_launch_tables.py (writer_argv) and run_pilot.py (launch's argv form), as imported here.
    set new's argv check requires each to be the run's code digest map entry (the director, 12-19 (a)): the
    re-derivation then uses the code that ran, not merely this checkout's."""
    out = {}
    for mod, suffix in ((rll, "/run_ll5d_launch.py"), (rll.mlt, "/make_launch_tables.py"), (rll.rp, "/run_pilot.py")):
        keys = [f for f in rll.CODE_FILES if f.endswith(suffix)]
        if len(keys) != 1:
            raise Refused(f"run_ll5d_launch.CODE_FILES names {len(keys)} {suffix[1:]} entries, not one")
        out[keys[0]] = hashlib.sha256(Path(mod.__file__).resolve().read_bytes()).hexdigest()
    return out


def code_mismatch(code, local: dict) -> list[str]:
    """The derivation files whose digest in ``code`` (a record's code digest map) is not this process's."""
    code = code if isinstance(code, dict) else {}
    return sorted(f for f, d in local.items() if code.get(f) != d)


def argv_builder(which: str, table: dict, pre: dict, pw: str, first: dict, python: str):
    """(build, problem): ``build(role, k, member)`` is the argv the driver launched ``member`` with in task ``k`` of
    ``role`` in the PW ``pw`` (None when it cannot be built), for set new (DIR-RULING-LL5D-ARGV-1219); ``problem`` is
    a set-level reason no argv can be built (None when they can). Every value comes from the table, the plan, the
    PW's own path and its first record, and goes through the driver's own ``step_cmd`` (run_ll5d_launch.py) as
    ``run_pilot.launch`` wraps it: ``[*SRUN, --job-name, name, python, -B, *cmd]``."""
    if which != "new":
        return (lambda role, k, m: None), None
    base = Path(pw)
    wrapper = base / "deploy" / "wrapper"
    producer = base / "deploy" / f"producer-{table.get('producer_commit')}"
    c = (first.get("first") if isinstance(first.get("first"), dict) else {}).get("dir_census")
    census = {"path": str(base / "first" / rll.CENSUS), "sha256": c.get("sha256") if isinstance(c, dict) else None}
    # the EFFECTIVE fix validation: validation_gate's return, from the plan-bound RS5 verdict, as the driver passes it
    # (run_ll5d_launch.py:1292 g["plan"]["gates"]) and the preflight records it (:1268), not the plan's embedded copy
    # (argv read 1, BLOCKER 1)
    fixv = (((pre or {}).get("gates") or {}).get("validation_pass") or {}).get("fix_validation")
    problem = None
    local = derivation_code()
    stale = sorted({*code_mismatch(first.get("code"), local), *code_mismatch((pre or {}).get("code"), local)})
    if stale:
        problem = (f"{pw}'s first or preflight record's code digest map does not name this verifier's {stale}: the "
                   "argv would be re-derived by code that did not run")
    elif not (isinstance(c, dict) and c.get("pass") is True and c.get("path") == census["path"]
            and HEX64.fullmatch(str(census["sha256"]))):
        problem = f"{pw}/first/launch-run.json holds no passing directory census at {census['path']}"
    elif not (isinstance(fixv, dict) and isinstance(fixv.get("done"), dict) and isinstance(fixv.get("fixval"), dict)):
        problem = f"{pw}/preflight/preflight.json's gates name no validation_pass.fix_validation (done, fixval)"
    every = {m.get("name"): m for m in table.get("members") or [] if isinstance(m, dict)}

    def build(role, k, m):
        if problem is not None or not isinstance(m, dict):
            return None
        root = base / role / f"task-{k}"
        try:
            ref = every[m["stat_reference"]]["name"]
            cmd = rll.step_cmd(table, wrapper, producer, base / "refs", m, root / m["name"],
                               root / "stat-reference" / f"{ref}.json", free={"census": census, "validation": fixv})
        except (rll.Refused, rll.mlt.Refused, KeyError, TypeError, ValueError, AttributeError):
            return None
        return [*rll.SRUN, "--job-name", m["name"], python, "-B", *cmd]
    return build, problem


def read_spec(spec: str, what: str) -> tuple[Path, bytes, str]:
    path, sep, digest = str(spec).rpartition(":")
    if not sep or not HEX64.fullmatch(digest):
        raise Refused(f"--{what} {spec}: expected PATH:SHA256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"--{what} {path} re-hashes to {hashlib.sha256(raw).hexdigest()}, not {digest}")
    return Path(path), raw, digest


def parse_fetch(raw: bytes) -> tuple[str, dict, dict, int | None]:
    """(PW, {rel: parsed JSON} of VERIFIED .json FILE blocks, {rel: sha256 or None} of the MANIFEST, end rc).

    The fetch prints logs too, and a log could print a line that looks like a FILE header or a MANIFEST row. So the
    MANIFEST is the LAST one (the fetch's own trailer: nothing is printed after it but ``end=... rc=N``), and a FILE
    block counts only when the bytes the fetch printed (``cat`` then ``echo``: the file, then one newline) re-hash to
    the sha256 in its header AND in that MANIFEST, at the length its header says."""
    head = HEAD.fullmatch(raw.split(b"\n", 1)[0].decode(errors="replace"))   # the fetch's first line, not a log's
    if not head:
        raise Refused("the fetch's first line is not its host/start/PW header")
    end = END.search(raw)
    k = raw.rfind(MANIFEST)
    manifest = {}
    if k >= 0:
        body = raw[raw.index(b"\n", k + 1) + 1:end.start() + 1 if end else len(raw)]
        for line in body.decode(errors="replace").splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                raise Refused(f"a MANIFEST row is not <sha256|size-only> <size> <path>: {line[:80]!r}")
            manifest[parts[2]] = parts[0] if HEX64.fullmatch(parts[0]) else None
    files = {}
    for m in FILE.finditer(raw[:k] if k >= 0 else raw):
        rel, digest, n = m[1].decode(), m[2].decode(), int(m[3])
        if not rel.endswith(".json"):
            continue
        content = raw[m.end():m.end() + n]
        if (raw[m.end() + n:m.end() + n + 1] == b"\n" and hashlib.sha256(content).hexdigest() == digest
                and manifest.get(rel) == digest):
            try:
                doc = json.loads(content)
            except ValueError:
                continue
            if rel in files and files[rel] != doc:
                raise Refused(f"the fetch prints two different verified blocks for {rel}")
            files[rel] = doc
    return head[1], files, manifest, int(end[1]) if end else None


def verdict(which: str, fetch_raw: bytes, fetch_ref: dict, table: dict, table_sha: str, plan_doc: dict | None = None,
            plan_sha: str | None = None, supplement: tuple[bytes, dict, list[int]] | None = None,
            python: str | None = None) -> dict:
    pw, files, manifest, end_rc = parse_fetch(fetch_raw)
    if which == "new":                  # sets validation and rerun neither read sbatch nor hash code (read 1, MINOR 7)
        python = python if python is not None else step_python()
    local_code = derivation_code() if which == "new" else {}
    fails: list[str] = []

    def need(cond, msg):
        if not cond:
            fails.append(msg)
        return bool(cond)

    name = pw.rsplit("/", 1)[-1]
    if not re.fullmatch(rf"ensemble-ll5d-{which}-\d{{8}}T\d{{6}}Z", name):
        raise Refused(f"PW {pw} is not a production PW of set {which} (ensemble-ll5d-{which}-<UTC>)")
    need(end_rc == 0, f"the fetch did not end rc=0 (end rc {end_rc})")
    members = [m for m in table["members"] if m["set"] == which]
    if not members:
        raise Refused(f"the table has no member of set {which}")
    by_name = {m["name"]: m for m in members}

    def doc(rel):
        return files.get(rel)

    def bound(rec, kind):
        """A PASS record of this set, pass kind and table (ll5d-repin-r1: the prerequisites were read thinly)."""
        return (isinstance(rec, dict) and rec.get("schema") == "ensemble-ll5d-run/1" and rec.get("pass") == kind
                and rec.get("set") == which and rec.get("pass_all") is True
                and (rec.get("table") or {}).get("sha256") == table_sha)

    try:
        acct = {r["JobID"]: r for r in check_packing.sacct_rows(fetch_raw.decode(errors="replace"))}
    except (check_packing.Unreadable, KeyError):
        acct = {}
    need(acct, "the fetch has no readable sacct block")

    pre = doc("preflight/preflight.json")
    pre = pre if isinstance(pre, dict) else {}         # a verified block may hold any JSON value (read r2, item 6)
    summary = pre.get("plan_summary") or {}
    need(bound(pre, "preflight"), "preflight/preflight.json is not a PASS preflight record of this set and table")
    n_tasks, per = summary.get("n_tasks"), summary.get("members_per_task")
    need(summary.get("n_members") == len(members), f"the preflight's plan has {summary.get('n_members')} members, "
                                                   f"the table's set {len(members)}")
    if not (isinstance(n_tasks, int) and n_tasks >= 1 and isinstance(per, int) and per >= 1):
        raise Refused("the preflight's plan names no n_tasks and members_per_task")
    if which == "validation":
        need(per == 1, "set validation must run one member per task (each member gets its C-REPEAT witness)")
    plan = pre.get("plan")
    need(plan_sha is not None and isinstance(plan, dict) and plan.get("sha256") == plan_sha,
         f"the preflight's plan {(plan or {}).get('sha256') if isinstance(plan, dict) else plan} is not --plan {plan_sha}")
    allow = {r.get("sha256") for r in (plan_doc or {}).get("cbind_allow") or [] if isinstance(r, dict)}
    allow.discard(None)
    first = doc("first/launch-run.json")
    first = first if isinstance(first, dict) else {}
    need(bound(first, "first") and first.get("plan") == plan,
         "first/launch-run.json is not a PASS first record of this set and table on the preflight's plan")

    def task_checks(k, S):
        """Every check of task k's main and repeat records, read from the fetch S. It returns the task's failures and
        what the task adds to the set-wide checks (code maps, members seen, cbind digests, validation's records and
        products), so that a --supplement can replace a task whole (the director, 2026-12-16, the task-subset rerun)."""
        tf, ct = [], {"codes": [], "seen": [], "records": [], "products": {}, "cbinds": set()}

        def need(cond, msg):
            if not cond:
                tf.append(msg)
            return bool(cond)

        doc, acct, manifest, pw, plan, argv_of = S["files"].get, S["acct"], S["manifest"], S["pw"], S["plan"], S["argv"]
        want = [m["name"] for m in members[k * per:(k + 1) * per]]
        jobs = {}
        for role in ("main", "repeat"):
            rel = f"{role}/task-{k}/launch-run.json"
            rec = doc(rel)
            if not need(isinstance(rec, dict), f"{rel}: no verified block in the fetch (absent, not JSON, or not its MANIFEST sha)"):
                continue
            ok = (rec.get("schema") == "ensemble-ll5d-run/1" and rec.get("pass") == role and rec.get("set") == which
                  and rec.get("task") == k and rec.get("pass_all") is True
                  and (rec.get("table") or {}).get("sha256") == table_sha and rec.get("plan") == plan
                  and rec.get("producer_commit") == table.get("producer_commit") and isinstance(rec.get("code"), dict))
            need(ok, f"{rel}: not a PASS {role} record of this set, task, table, plan and producer")
            stale = code_mismatch(rec.get("code"), local_code) if which == "new" else []
            need(not stale, f"{rel}: its code digest map does not name this verifier's {stale} (set new's argv check)")
            ct["codes"].append(rec.get("code"))
            jobs[role] = (rec.get("slurm_job"), rec.get("node"))
            sa = acct.get(f"{rec.get('array_job')}_{k}") or {}
            need(sa.get("State", "").split()[:1] == ["COMPLETED"] and sa.get("ExitCode") == "0:0",
                 f"{rel}: its Slurm task {rec.get('array_job')}_{k} is not COMPLETED 0:0 in the fetch's sacct")
            # the row is THIS role's array (subset-rerun read r1, blocker 4: a main record naming the repeat array)
            need(not sa or sa.get("JobName") == f"ensll5d_{which}_{role}",
                 f"{rel}: its Slurm task {rec.get('array_job')}_{k} is job {sa.get('JobName')!r}, not ensll5d_{which}_{role}")
            got = rec.get("members")
            need(got == (want if role == "main" else want[:1]), f"{rel}: members {got}, not {want if role == 'main' else want[:1]}")
            atts = rec.get("attempts") or {}
            if which == "new":              # every attempt is a listed member's (argv read 1, MAJOR 2)
                need(isinstance(atts, dict) and isinstance(got, list) and sorted(atts) == sorted(got),
                     f"{rel}: its attempts {sorted(atts) if isinstance(atts, dict) else atts} are not exactly its members")
            for n in (got or []) if isinstance(got, list) else []:
                row = atts.get(n) or {}
                chk = row.get("checks") or {}
                if (by_name.get(n) or {}).get("route") == "cbind":
                    need(row.get("cbind_sha256") in allow and chk.get("cbind_sha256") is True,
                         f"{rel}: {n} ran ens_ll5d_cbind.py {row.get('cbind_sha256')}, not a plan cbind_allow digest "
                         "with its check passed")
                    ct["cbinds"].add(row.get("cbind_sha256"))
                if which == "new":          # DIR-RULING-LL5D-ARGV-1219: the argv the driver built for THIS row
                    exp = argv_of(role, k, by_name.get(n)) if not stale else None
                    need(exp is not None and row.get("member") == n and row.get("argv") == exp,
                         f"{rel}: {n} did not run the argv the driver's step_cmd builds from its table row, the plan "
                         "and this PW (another definition, class, seed, item, input, PW or interpreter)")
                if which == "new":          # no saved product: the pins check instead of the reference check
                    need(row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True
                         and chk.get("pins_sha256") is True and "rerun" not in chk,
                         f"{rel}: {n} is not rc 0, PASS, with its pins check PASS")
                    if role == "main":
                        ct["seen"].append(n)
                    continue
                need(row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True
                     and (chk.get("rerun") or {}).get("pass") is True and (chk.get("rerun") or {}).get("n_checked") == 1,
                     f"{rel}: {n} is not rc 0, PASS, with its reference check PASS (n_checked 1)")
                if role == "main":
                    ct["seen"].append(n)
                # the checker's own output: a verified PASS of ONE row, this member's product, whose remade_sha256 is
                # the product the fetch's MANIFEST hashes at its path (ll5d-repin-r1: bind the adopted bytes)
                crel, prel = f"{role}/task-{k}/rerun/{n}.json", f"{role}/task-{k}/{n}/{by_name[n]['product']}"
                c = doc(crel) or {}
                rows = c.get("rows") if isinstance(c.get("rows"), list) else []
                need(c.get("pass") is True and c.get("n_checked") == 1 and c.get("member_set") == {"missing": [], "extra": []}
                     and len(rows) == 1 and isinstance(rows[0], dict) and rows[0].get("pass") is True
                     and rows[0].get("product") == by_name[n]["product"]
                     and manifest.get(prel) is not None and rows[0].get("remade_sha256") == manifest.get(prel),
                     f"{crel}: not a verified PASS check of {by_name[n]['product']} whose remade_sha256 is {prel}'s")
            if role == "repeat":
                rep = rec.get("c_repeat") or {}
                w = (rep.get("attempts") or {}).get(want[0]) if want else None
                w = w if isinstance(w, dict) else {}
                pair = [w.get("jobs"), w.get("nodes")]
                need(rep.get("pass") is True and w.get("pass") is True
                     and all(isinstance(x, list) and len(x) == 2 and None not in x and x[0] != x[1] for x in pair)
                     and jobs.get("main", (None, None))[0] != rec.get("slurm_job")
                     and jobs.get("main", (None, None))[1] != rec.get("node"),
                     f"{rel}: C-REPEAT of {want[:1]} did not pass on two distinct jobs and nodes")
            for n in (want if role == "main" else want[:1]):
                if which == "validation":
                    ct["records"].append({"member": n, "role": role, "path": f"{pw}/{rel}", "sha256": manifest[rel]})
            if which == "validation" and role == "main":
                for n in want:
                    prel = f"main/task-{k}/{n}/{by_name[n]['product']}"
                    d = manifest.get(prel)
                    if need(d is not None, f"{prel}: not in the fetch's MANIFEST with a sha256"):
                        ct["products"][n] = {"path": f"{pw}/{prel}", "sha256": d}
        return tf, ct

    build, problem = argv_builder(which, table, pre, pw, first, python)
    need(problem is None, f"set new's argv check: {problem}")
    per_task = [task_checks(k, {"pw": pw, "files": files, "manifest": manifest, "acct": acct, "plan": plan,
                                "argv": build})
                for k in range(n_tasks)]
    failed = [k for k, (tf, _) in enumerate(per_task) if tf]
    sup = None
    if supplement is not None:
        sraw, sref, listed = supplement
        if which == "validation":
            raise Refused("--supplement is not for set validation (its records and products feed the purge gate)")
        if not listed or listed != sorted(set(listed)) or len(listed) > 8 or not all(isinstance(k, int) for k in listed):
            raise Refused(f"--supplement-tasks {listed}: not 1 to 8 sorted, unique task numbers")
        out_of = [k for k in listed if not 0 <= k < n_tasks]
        if out_of:
            raise Refused(f"--supplement-tasks {out_of}: not tasks of this set (0..{n_tasks - 1})")
        passed = [k for k in listed if k not in failed]
        if passed:
            raise Refused(f"--supplement lists task(s) {passed} that PASS in the main fetch; only failed tasks may be replaced")
        unlisted = [k for k in failed if k not in listed]
        if unlisted:
            raise Refused(f"task(s) {unlisted} FAIL in the main fetch but are not in --supplement-tasks {listed}")
        spw, sfiles, smanifest, send = parse_fetch(sraw)
        if not re.fullmatch(rf"ensemble-ll5d-{which}-\d{{8}}T\d{{6}}Z", spw.rsplit("/", 1)[-1]):
            raise Refused(f"supplement PW {spw} is not a production PW of set {which} (ensemble-ll5d-{which}-<UTC>)")
        if spw == pw or spw.rsplit("/", 1)[-1] == name:
            raise Refused(f"the supplement's PW is the main fetch's own {pw}; it must be a fresh PW")
        stext = sraw.decode(errors="replace")
        region = stext.split("\n== FILE ", 1)[0]     # the fetch prints job ids and sacct before any file (read r2, 4)
        try:
            sacct = {r["JobID"]: r for r in check_packing.sacct_rows(region)}
        except (check_packing.Unreadable, KeyError):
            sacct = {}
        sfirst_id = re.findall(r"^first job ([0-9]+)$", region, re.M)
        # subset-rerun read r1, blocker 2: a task's files are not only under main|repeat/task-K/ (the array logs
        # logs/<job name>_<array>_<K>.out, a symlink the fetch prints only as SKIPPED); every path the fetch names, and
        # every Slurm array task it accounts for, must be a listed task's
        named = {*sfiles, *smanifest, *(m[1] for m in HEADER_PATH.finditer(stext))}
        tasks_seen = {int(m[1]) for rel in named if (m := TASK_PATH.search(rel))}
        tasks_seen |= {int(m[1]) for rel in named if (m := ARRAY_LOG.search(rel))}
        tasks_seen |= {int(m[1]) for j in sacct if (m := re.fullmatch(r"\d+_(\d+)(?:\..*)?", j))}
        for j in sacct:                                   # a pending range: 202_[0,2-4%8] (read r2, item 2)
            if m := re.fullmatch(r"\d+_\[([^\]]*)\](?:\..*)?", j):
                for part in m[1].split("%")[0].split(","):
                    a, _, b = part.split(":")[0].partition("-")
                    if not (a.isdigit() and (b == "" or b.isdigit())):
                        raise Refused(f"the supplement's sacct row {j}: an index list this verifier cannot read")
                    tasks_seen |= set(range(int(a), int(b or a) + 1))
        extra = sorted(tasks_seen - set(listed))
        if extra:
            raise Refused(f"the supplement holds files or Slurm tasks of unlisted task(s) {extra}")
        # each job's setup log (logs/env-<pass>-<SLURM_JOB_ID>.log) carries no task index: it must be the log of a
        # listed task's main or repeat job, or of the first job, by the job id its record holds (read r2, item 2)
        def rec_of(rel):
            d = sfiles.get(rel)
            return d if isinstance(d, dict) else {}
        own = {f"logs/env-{role}-{rec_of(f'{role}/task-{k}/launch-run.json').get('slurm_job')}.log"
               for role in ("main", "repeat") for k in listed}
        own.add(f"logs/env-first-{rec_of('first/launch-run.json').get('slurm_job')}.log")
        stray = sorted(rel for rel in named if ENV_LOG.search(rel) and rel not in own)
        if stray:
            raise Refused(f"the supplement holds setup logs of no listed task's job: {stray}")
        need(send == 0, f"supplement: the fetch did not end rc=0 (end rc {send})")
        need(sacct, "supplement: the fetch has no readable sacct block")
        spre = rec_of("preflight/preflight.json")
        ssum = spre.get("plan_summary") or {}
        # the plan reference names the PW's own deploy copy (subset-rerun read r1, blocker 1): the same sha256, its
        # own path; the supplement's records are checked against ITS preflight's reference
        splan = spre.get("plan")
        need(bound(spre, "preflight"), "supplement: preflight/preflight.json is not a PASS preflight record of this set and table")
        need(isinstance(splan, dict) and plan_sha is not None and splan.get("sha256") == plan_sha,
             f"supplement: preflight/preflight.json's plan is not --plan {plan_sha}")
        need(ssum.get("n_tasks") == n_tasks, f"supplement: the preflight's plan has n_tasks {ssum.get('n_tasks')}, not {n_tasks}")
        need(ssum.get("members_per_task") == per,
             f"supplement: the preflight's plan has members_per_task {ssum.get('members_per_task')}, not {per}")
        need(ssum.get("n_members") == len(members),
             f"supplement: the preflight's plan has n_members {ssum.get('n_members')}, not {len(members)}")
        sfirst = rec_of("first/launch-run.json")
        need(bound(sfirst, "first") and sfirst.get("plan") == splan,
             "supplement: first/launch-run.json is not a PASS first record of this set and table on its preflight's plan")
        fid = str(sfirst.get("slurm_job"))
        fa = sacct.get(fid) or {}
        need(re.fullmatch(r"[0-9]+", fid) is not None and sfirst_id == [fid]
             and fa.get("State", "").split()[:1] == ["COMPLETED"] and fa.get("ExitCode") == "0:0"
             and fa.get("JobName") == f"ensll5d_{which}_first",
             f"supplement: its first job {sfirst.get('slurm_job')} is not a COMPLETED 0:0 ensll5d_{which}_first in its sacct")
        # ONE code map across both fetches even when every main task is replaced (read r1, blocker 3): the main
        # fetch's preflight names the map; the supplement's preflight, first and records must carry it
        mcode = pre.get("code")
        need(isinstance(mcode, dict) and mcode, "supplement: the main fetch's preflight names no code digest map")
        need(first.get("code") == mcode and all(c == mcode for _, ct in per_task for c in ct["codes"]),
             "supplement: the main fetch's preflight code map is not its first record's and every main record's")
        for what, rec in (("preflight/preflight.json", spre), ("first/launch-run.json", sfirst)):
            need(rec.get("code") == mcode and rec.get("producer_commit") == table.get("producer_commit"),
                 f"supplement: {what} is not on the main fetch's code digest map and the table's producer")
        sbuild, sproblem = argv_builder(which, table, spre, spw, sfirst, python)
        need(sproblem is None, f"supplement: set new's argv check: {sproblem}")
        S2 = {"pw": spw, "files": sfiles, "manifest": smanifest, "acct": sacct, "plan": splan, "argv": sbuild}
        main_failed = [f for k in listed for f in per_task[k][0]]
        for k in listed:
            tf, ct = task_checks(k, S2)
            need(all(c == mcode for c in ct["codes"]), f"supplement: task {k}'s records are not on the main fetch's code digest map")
            per_task[k] = ([f"supplement: {f}" for f in tf], ct)
        sup = {"pw": spw, "fetch": sref, "tasks": listed, "main_failed": main_failed}
    codes, seen, records, products, cbinds = [], {}, [], {}, set()
    for tf, ct in per_task:
        fails.extend(tf)
        codes += ct["codes"]
        for n in ct["seen"]:
            seen[n] = seen.get(n, 0) + 1
        records += ct["records"]
        products.update(ct["products"])
        cbinds |= ct["cbinds"]
    need(sorted(seen) == sorted(by_name) and all(v == 1 for v in seen.values()),
         "the main records do not hold every member of the set exactly once")
    code = codes[0] if codes else None
    need(codes and all(c == code for c in codes), "the records do not share ONE code digest map")
    fixv = fix_validation(table, members, manifest, pw, need) if which == "validation" else None   # before the verdict
    out = {"schema": SCHEMA, "set": which, "verdict": "FAIL" if fails else "PASS", "failed": fails,
           "pw": pw, "fetch": fetch_ref, "table_sha256": table_sha, "producer_commit": table.get("producer_commit"),
           "plan": plan, "code": code, "cbind_sha256": sorted(c for c in cbinds if isinstance(c, str)),
           "n_members": len(members), "n_tasks": n_tasks}
    if sup is not None:
        out["supplement"] = sup
    if which == "validation":
        out.update(products=products, records=records, fix_validation=fixv)
    return out


def fix_validation(table: dict, members: list[dict], manifest: dict, pw: str, need) -> dict | None:
    """Set new's C-SAMECODE references from set validation's fetch: the stat-1 fix validation's done marker and its
    fixval-check record, in its task's main pass (one member per task: task K = its place in the set)."""
    want = (table.get("new_set") or {}).get("validation_product")
    hits = [(k, m) for k, m in enumerate(members) if m["product"] == want]
    if not need(len(hits) == 1, f"the set holds {len(hits)} members of product {want!r}, not one"):
        return None
    k, m = hits[0]
    base = f"main/task-{k}/{m['name']}/"
    dones = [r for r in manifest if r.startswith(base) and re.fullmatch(r"RUN-[A-Za-z0-9_.+-]+\.done", r[len(base):])]
    crel = f"main/task-{k}/rerun/{m['name']}.json"
    ok = need(len(dones) == 1 and manifest.get(dones[0]) is not None,
              f"{base}: {len(dones)} done markers with a MANIFEST sha256, not one")
    ok &= need(manifest.get(crel) is not None, f"{crel}: not in the fetch's MANIFEST with a sha256")
    if not ok:
        return None
    return {"member": m["name"], "done": {"path": f"{pw}/{dones[0]}", "sha256": manifest[dones[0]]},
            "fixval": {"path": f"{pw}/{crel}", "sha256": manifest[crel]}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--set", required=True, choices=("validation", "rerun", "new"))
    ap.add_argument("--fetch", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--supplement", help="S.OUT:SHA, the fetch of a fresh PW that reran exactly the failed tasks")
    ap.add_argument("--supplement-tasks", help="K[,K...]: the failed tasks the supplement replaces (sorted, unique, <= 8)")
    a = ap.parse_args(argv)
    try:
        sup = None
        if (a.supplement is None) != (a.supplement_tasks is None):
            raise Refused("--supplement and --supplement-tasks go together")
        if a.supplement is not None:
            if not re.fullmatch(r"(0|[1-9][0-9]{0,3})(,(0|[1-9][0-9]{0,3})){0,7}", a.supplement_tasks):
                raise Refused(f"--supplement-tasks {a.supplement_tasks!r}: not 1 to 8 comma-separated task numbers")
            spath, sraw, ssha = read_spec(a.supplement, "supplement")
            sup = (sraw, {"path": str(spath), "sha256": ssha}, [int(x) for x in a.supplement_tasks.split(",")])
        fpath, fraw, fsha = read_spec(a.fetch, "fetch")
        _, traw, tsha = read_spec(a.table, "table")
        table = json.loads(traw)
        if table.get("schema") != "ensemble-ll5d-launch/1":
            raise Refused(f"--table: schema {table.get('schema')!r}")
        _, praw, psha = read_spec(a.plan, "plan")
        plan_doc = json.loads(praw)
        if plan_doc.get("schema") != "ensemble-ll5d-plan/1":
            raise Refused(f"--plan: schema {plan_doc.get('schema')!r}")
        v = verdict(a.set, fraw, {"path": str(fpath), "sha256": fsha}, table, tsha, plan_doc, psha, sup)
    except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    with open(a.out, "x") as fh:
        fh.write(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"verdict": v["verdict"], "failed": len(v["failed"])}))
    for f in v["failed"]:
        print(f"FAIL {f}")
    return 0 if v["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
