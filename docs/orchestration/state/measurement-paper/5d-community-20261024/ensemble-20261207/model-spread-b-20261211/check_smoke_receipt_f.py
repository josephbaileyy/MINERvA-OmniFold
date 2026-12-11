"""The FINAL-MEMBERS submit's smoke gate, per smoke kind (the director's ruling on codex-school read 1, finding 2; delta
reads 2 to 4). The laptop launcher runs it under ``python3 -I`` and pins its sha256.

Usage: check_smoke_receipt_f.py TOP COMMIT SMOKE_PASS_REL KIND M JOB_PREFIX PW ROSTER TABLES
       (exit 0 PASS, 1 REFUSED, 2 usage). TABLES is the kind's committed tables, "rel:sha256 rel:sha256".

Everything is read from COMMIT, which the gate resolves ONCE for all kinds; the working tree is not read. In COMMIT,
``SMOKE_PASS_REL`` holds exactly one line ``KIND PASS M=<M> RECEIPT=<repo path> SHA256=<sha256>`` for this kind and M,
and the cited receipt is a blob with that sha256. The receipt is fetch_f.sh's output, parsed in fetch_f.sh's order.
A ``== FILE <path> sha256=<h> bytes=<n>`` section is read as exactly ``<n>`` bytes plus the fetch's newline:

1. ``host=… start=…``; ``main job <id>``; ``repeat job <id>`` (two distinct ids; a partial submit refuses);
2. ``== sacct <main>,<repeat>``, sacct's column header, then only sacct rows, each of ten fields, each of one of the
   two jobs or their steps, every one but ``.extern`` (which can lag) ``COMPLETED|0:0``. Each job has exactly one
   top-level row,
   ``<id>|<JOB_PREFIX>_<pass>|COMPLETED|0:0|…``;
3. the leading FILE sections, which must hold each job's log ``<PW>/logs/<JOB_PREFIX>_<pass>_<id>.out``, both
   ``pilot-run.json`` and ``repeat/c-repeat.json``; then the per-attempt FILE and TAIL sections (TAIL text is free);
4. ``== MANIFEST …`` (the last line ending so: a TAIL without a final newline runs into it) followed only by
   manifest rows ``<sha256>\\t<size>\\t<path under PW>``, one per path; then the last line,
   ``end=… rc=0``. fetch_f.sh's fail() sets rc 3, so rc 0 means no FETCH-ERROR was printed.

Every FILE section is under PW, appears once, re-hashes to its sha256, and has the same sha256 and size in the
MANIFEST. Each job's log opens with that job's ``job=<id> pass=<pass>`` line. Its second line, and its only head
line, is ``wrapper head=<M> porcelain=[]``. Its wave tokens are exactly ROSTER, each ``<attempt>=rc0``. It carries
``pilot <pass>: PASS``, one ``run_pilot rc=`` line that reads ``rc=0``, and no FAIL verdict; the repeat's log also
carries ``C-REPEAT PASS``. Each pass's ``pilot-run.json`` records that pass and job, ``pass_all`` true, TABLES as
deployed under ``<PW>/deploy/wrapper``, and exactly ROSTER, each attempt at rc 0 with verdict PASS.
``c-repeat.json`` records ``pass`` true, and each attempt of ROSTER ``pass`` true for the two jobs, both steps at rc 0
with verdict PASS. On PASS it prints the two job ids, so the gate can refuse one job serving two kinds.

This binds each verdict to the job that produced it, in that kind's work dir, at M. It cannot tell a genuine fetch
from a consistent fabrication; a human commits the receipt unread, as the ruling provides.
"""
import hashlib
import json
import re
import subprocess
import sys

FILE_HDR = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)")
SACCT_HDR = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"
MANIFEST_HDR = "== MANIFEST (every file under PW except the deploy)"


class Refuse(Exception):
    pass


def git(top, *args):
    return subprocess.run(["/usr/bin/git", "-C", top, *args], capture_output=True, check=True).stdout


def frame(blob):
    """The receipt as an ordered list: str for a line, (path, sha256, body) for a FILE section."""
    items, i = [], 0
    while i < len(blob):
        nl = blob.find(b"\n", i)
        if nl < 0:
            raise Refuse("the receipt does not end with a newline")
        m = FILE_HDR.fullmatch(blob[i:nl])
        if m:
            n = int(m.group(3))
            body = blob[nl + 1:nl + 1 + n]
            if len(body) != n or blob[nl + 1 + n:nl + 2 + n] != b"\n":
                raise Refuse(f"FILE section {m.group(1).decode()} is not {n} bytes and the fetch's newline")
            items.append((m.group(1).decode(), m.group(2).decode(), body))
            i = nl + 2 + n
        else:
            items.append(blob[i:nl].decode("utf-8", "replace"))
            i = nl + 1
    return items


def line(items, k, pattern, what):
    if not 0 <= k < len(items) or not isinstance(items[k], str) or not re.fullmatch(pattern, items[k]):
        raise Refuse(f"the receipt's {what} is not where fetch_f.sh prints it")
    return re.fullmatch(pattern, items[k])


def check_receipt(blob, m, prefix, pw, roster, tables):
    items = frame(blob)
    names = sorted(roster.split(","))
    line(items, len(items) - 1, r"end=\S+ rc=0", "last line [end=… rc=0]")
    line(items, 0, r"host=\S+ start=\S+", "host line")
    ids = {"main": line(items, 1, r"main job (\d+)", "main job line").group(1),
           "repeat": line(items, 2, r"repeat job (\d+)", "repeat job line").group(1)}
    if ids["main"] == ids["repeat"]:
        raise Refuse("the main and repeat jobs have one id")
    line(items, 3, re.escape(f"== sacct {ids['main']},{ids['repeat']}"), "sacct section")
    line(items, 4, re.escape(SACCT_HDR), "sacct header")
    k, rows = 5, []
    while k < len(items) and isinstance(items[k], str):
        r = items[k].split("|")
        if len(r) != 10 or not re.fullmatch(rf"({ids['main']}|{ids['repeat']})(\.[\w-]+)?", r[0]):
            raise Refuse(f"sacct section: [{items[k]}] is not a row of the two jobs")
        if r[2:4] != ["COMPLETED", "0:0"] and not r[0].endswith(".extern"):    # extern can lag (delta read 6)
            raise Refuse(f"sacct section: [{items[k]}] is not COMPLETED|0:0")
        rows.append(r)
        k += 1
    lead = []
    while k < len(items) and not isinstance(items[k], str):
        lead.append(items[k][0])
        k += 1
    files = {}
    for it in items:
        if not isinstance(it, str):
            if it[0] in files:
                raise Refuse(f"two FILE sections for {it[0]}")
            files[it[0]] = it
    heads = [j for j, it in enumerate(items) if isinstance(it, str) and it.endswith(MANIFEST_HDR)]
    if len(heads) != 1:
        raise Refuse(f"{len(heads)} MANIFEST headers, not one")
    manifest = {}
    for it in items[heads[-1] + 1:-1]:
        mm = re.fullmatch(r"([0-9a-f]{64})\t(\d+)\t(\S+)", it) if isinstance(it, str) else None
        if not mm:
            raise Refuse("the MANIFEST section holds a line that is not a manifest row")
        if mm.group(3) in manifest:
            raise Refuse(f"the MANIFEST lists {mm.group(3)} twice")
        manifest[mm.group(3)] = (mm.group(1), int(mm.group(2)))
    for path, h, body in files.values():
        if not path.startswith(pw + "/"):
            raise Refuse(f"FILE section {path} is not under {pw}")
        if hashlib.sha256(body).hexdigest() != h:
            raise Refuse(f"{path}: its content is not its recorded sha256")
        if manifest.get(path[len(pw) + 1:]) != (h, len(body)):
            raise Refuse(f"{path}: the MANIFEST does not list it with its sha256 and size")

    def need(path):
        if path not in lead:
            raise Refuse(f"{path} is not among the leading FILE sections")
        return files[path][2]

    want_tables = sorted((f"{pw}/deploy/wrapper/{t.rsplit(':', 1)[0]}", t.rsplit(":", 1)[1]) for t in tables.split())
    for p in ("main", "repeat"):
        jid = ids[p]
        top = [r for r in rows if r[0] == jid]
        if len(top) != 1 or top[0][1:4] != [f"{prefix}_{p}", "COMPLETED", "0:0"]:
            raise Refuse(f"sacct: job {jid} has rows {top}, not one [{jid}|{prefix}_{p}|COMPLETED|0:0|…]")
        log = need(f"{pw}/logs/{prefix}_{p}_{jid}.out").decode("utf-8", "replace").splitlines()
        if len(log) < 2 or not re.match(rf"host=\S+ node=\S+ job={jid} pass={p} ", log[0]):
            raise Refuse(f"{p}: the log does not open with job {jid}'s pass={p} line")
        if log[1] != f"wrapper head={m} porcelain=[]" or sum(x.startswith("wrapper head=") for x in log) != 1:
            raise Refuse(f"{p}: the log's one head line is not [wrapper head={m} porcelain=[]] as its second line")
        for want in (f"pilot {p}: PASS", *(["C-REPEAT PASS"] if p == "repeat" else [])):
            if want not in log:
                raise Refuse(f"{p}: the log has no [{want}]")
        rcs = [x for x in log if x.startswith("run_pilot rc=")]
        if rcs != ["run_pilot rc=0"]:
            raise Refuse(f"{p}: the log's run_pilot rc lines are {rcs}, not one [run_pilot rc=0]")
        if any(re.search(r"\bFAIL\b", x) for x in log if re.match(r"(pilot |C-REPEAT)", x)):
            raise Refuse(f"{p}: the log has a FAIL verdict")
        toks = [t for x in log if re.match(r"wave \d+: ", x) for t in x.split(": ", 1)[1].split()]
        if any(not re.fullmatch(r"[A-Za-z0-9_.+-]+=rc0", t) for t in toks) or sorted(t[:-4] for t in toks) != names:
            raise Refuse(f"{p}: the waves ran {sorted(toks)}, not each of {roster} once at rc0")
        run = json.loads(need(f"{pw}/{p}/pilot-run.json"))
        att = run.get("attempts") if isinstance(run.get("attempts"), dict) else {}
        got_tables = sorted((t.get("path"), t.get("sha256")) for t in run.get("tables") or [] if isinstance(t, dict))
        if run.get("pass") != p or str(run.get("slurm_job")) != jid or run.get("pass_all") is not True \
                or sorted(att) != names or got_tables != want_tables:
            raise Refuse(f"{p}/pilot-run.json does not record pass {p}, job {jid}, pass_all true, {roster} and the "
                         f"kind's tables")
        bad = [a for a, r in att.items() if not (isinstance(r, dict) and type(r.get("rc")) is int and r["rc"] == 0
                                                 and r.get("verdict") == "PASS")]
        if bad:
            raise Refuse(f"{p}/pilot-run.json: {bad} not at rc 0 with verdict PASS")
    rep = json.loads(need(f"{pw}/repeat/c-repeat.json"))
    att = rep.get("attempts") if isinstance(rep.get("attempts"), dict) else {}
    if rep.get("pass") is not True or sorted(att) != names:
        raise Refuse(f"repeat/c-repeat.json does not record pass true for {roster}")
    bad = [a for a, r in att.items() if not (isinstance(r, dict) and r.get("pass") is True
                                             and r.get("jobs") == [ids["main"], ids["repeat"]]
                                             and json.dumps(r.get("steps")) == '[[0, "PASS"], [0, "PASS"]]')]
    if bad:
        raise Refuse(f"repeat/c-repeat.json: {bad} not pass true, both steps PASS, for jobs {ids['main']}, {ids['repeat']}")
    return ids["main"], ids["repeat"]


def check(top, commit, sp_rel, kind, m, prefix, pw, roster, tables):
    sp = git(top, "cat-file", "blob", f"{commit}:{sp_rel}").decode()
    mine = [x for x in sp.splitlines() if x.startswith(f"{kind} PASS M={m}")]
    pat = rf"{re.escape(kind)} PASS M={m} RECEIPT=(\S+) SHA256=([0-9a-f]{{64}})"
    if len(mine) != 1 or not re.fullmatch(pat, mine[0]):
        raise Refuse(f"{sp_rel} at {commit} has {len(mine)} line(s) beginning [{kind} PASS M={m}]; need one well formed")
    rp, want = re.fullmatch(pat, mine[0]).groups()
    try:
        blob = git(top, "cat-file", "blob", f"{commit}:{rp}")
    except subprocess.CalledProcessError:
        raise Refuse(f"{rp} is not a blob of {commit}")
    if hashlib.sha256(blob).hexdigest() != want:
        raise Refuse(f"{rp} at {commit} is {hashlib.sha256(blob).hexdigest()}, not {want}")
    return check_receipt(blob, m, prefix, pw, roster, tables)


def main(argv):
    if len(argv) != 9:
        print("usage: check_smoke_receipt_f.py TOP COMMIT SMOKE_PASS_REL KIND M JOB_PREFIX PW ROSTER TABLES")
        return 2
    top, commit, sp_rel, kind, m, prefix, pw, roster, tables = argv
    if not re.fullmatch(r"[0-9a-f]{40}", m) or not re.fullmatch(r"[0-9a-f]{40}", commit) or not tables.split() \
            or not all(re.fullmatch(r"\S+:[0-9a-f]{64}", t) for t in tables.split()):
        print("REFUSED: M and COMMIT must be 40 hex, TABLES rel:sha256 pairs")
        return 2
    try:
        jobs = check(top, commit, sp_rel, kind, m, prefix, pw, roster, tables)
    except Refuse as exc:
        print(f"REFUSED: {kind}: {exc}")
        return 1
    except (subprocess.CalledProcessError, UnicodeDecodeError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"REFUSED: {kind}: unreadable: {exc!r}")
        return 1
    print(f"smoke {kind}: PASS at M={m} (receipt at {commit} bound to its jobs) jobs={jobs[0]},{jobs[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
