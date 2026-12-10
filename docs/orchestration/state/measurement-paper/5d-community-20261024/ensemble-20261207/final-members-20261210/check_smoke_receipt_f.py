"""The FINAL-MEMBERS submit's smoke gate, per smoke kind (the director's ruling on codex-school read 1, finding 2; delta
reads 2 and 3, finding 1 each). The laptop launcher runs it under ``python3 -I`` and pins its sha256.

Usage: check_smoke_receipt_f.py TOP COMMIT SMOKE_PASS_REL KIND M JOB_PREFIX PW ROSTER   (exit 0 PASS, 1 REFUSED, 2 usage)

Everything is read from COMMIT, which the gate resolves ONCE for all kinds; the working tree is not read. In COMMIT:

* ``SMOKE_PASS_REL`` holds exactly one line ``KIND PASS M=<M> RECEIPT=<repo path> SHA256=<sha256>`` for this kind and M,
  and no other line that begins ``KIND PASS M=<M>``;
* the cited receipt (the smoke's fetch ``s.out``, as fetch_f.sh prints it) is a blob with that sha256. It is parsed by
  its own framing: each ``== FILE <path> sha256=<h> bytes=<n>`` section is exactly ``<n>`` bytes plus the fetch's
  newline, so payload text cannot become framing. Then:
  - the PREAMBLE (before ``== sacct``) names exactly one ``main job <id>`` and one ``repeat job <id>``, two distinct ids;
  - the SACCT section has exactly one top-level row per id, ``<id>|<JOB_PREFIX>_<pass>|COMPLETED|0:0|…``;
  - each id has exactly one log section ``<PW>/logs/<JOB_PREFIX>_<pass>_<id>.out``, whose content hashes to ``<h>``.
    The log's first line is that job's ``host=… job=<id> pass=<pass>``. Its second line is ``wrapper head=<M>
    porcelain=[]``, and that is its only head line. Its ``wave`` lines name exactly ROSTER, each ``<attempt>=rc0``. It
    carries ``pilot <pass>: PASS``, one ``run_pilot rc=`` line which is ``rc=0``, and no FAIL verdict. The repeat's
    log also carries ``C-REPEAT PASS``;
  - each pass's ``<PW>/<pass>/pilot-run.json`` section (hash-checked) records that pass, that job id, ``pass_all``
    true, and exactly ROSTER's attempts. ``<PW>/repeat/c-repeat.json`` records ``pass`` true for exactly ROSTER;
  - outside the FILE sections, no line begins ``FETCH-ERROR `` (fail()'s form), and the last line is ``end=… rc=0``.

This binds each verdict to the job that produced it, in that kind's work dir, at M. It cannot tell a genuine fetch
from a consistent fabrication; a human commits the receipt, as the ruling provides.
"""
import hashlib
import json
import re
import subprocess
import sys

FILE_HDR = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)")


class Refuse(Exception):
    pass


def git(top, *args):
    return subprocess.run(["/usr/bin/git", "-C", top, *args], capture_output=True, check=True).stdout


def frame(blob):
    """(outer lines, {path: [(sha256, content bytes)]}). FILE sections are read by their declared byte counts; every
    other line (preamble, sacct, TAIL and MANIFEST text, the end line) is outer."""
    outer, files, i = [], {}, 0
    while i < len(blob):
        nl = blob.find(b"\n", i)
        if nl < 0:
            raise Refuse("the receipt does not end with a newline")
        line = blob[i:nl]
        m = FILE_HDR.fullmatch(line)
        if m:
            n = int(m.group(3))
            body = blob[nl + 1:nl + 1 + n]
            if len(body) != n or blob[nl + 1 + n:nl + 2 + n] != b"\n":
                raise Refuse(f"FILE section {m.group(1).decode()} is not {n} bytes and the fetch's newline")
            files.setdefault(m.group(1).decode(), []).append((m.group(2).decode(), body))
            i = nl + 2 + n
        else:
            outer.append(line.decode())
            i = nl + 1
    return outer, files


def one_file(files, path):
    got = files.get(path, [])
    if len(got) != 1:
        raise Refuse(f"{len(got)} FILE sections for {path}, not one")
    h, body = got[0]
    if hashlib.sha256(body).hexdigest() != h:
        raise Refuse(f"{path}: its content is not its recorded sha256")
    return body


def check_receipt(blob, m, prefix, pw, roster):
    outer, files = frame(blob)
    names = sorted(roster.split(","))
    if any(x.startswith("FETCH-ERROR ") for x in outer):           # fetch_f.sh: fail() { echo "FETCH-ERROR $*"; }
        raise Refuse("the fetch printed FETCH-ERROR")
    if not outer or not re.fullmatch(r"end=\S+ rc=0", outer[-1]):
        raise Refuse("the receipt's last line is not [end=… rc=0]")
    if not any(x.startswith("== sacct ") for x in outer):
        raise Refuse("no sacct section")
    s = next(i for i, x in enumerate(outer) if x.startswith("== sacct "))
    pre = outer[:s]
    ids = {p: [re.fullmatch(rf"{p} job (\d+)", x).group(1) for x in pre if re.fullmatch(rf"{p} job (\d+)", x)]
           for p in ("main", "repeat")}
    if any(len(v) != 1 for v in ids.values()) or ids["main"] == ids["repeat"]:
        raise Refuse(f"the preamble's job ids are {ids}, not one main and one distinct repeat")
    if outer[s] != f"== sacct {ids['main'][0]},{ids['repeat'][0]}":
        raise Refuse(f"the sacct section is [{outer[s]}], not for the two jobs")
    e = next((i for i in range(s + 1, len(outer)) if outer[i].startswith("== ")), len(outer))
    rows = [x.split("|") for x in outer[s + 1:e]]
    for p in ("main", "repeat"):
        jid = ids[p][0]
        top = [r for r in rows if r and r[0] == jid]
        if len(top) != 1 or top[0][1:4] != [f"{prefix}_{p}", "COMPLETED", "0:0"]:
            raise Refuse(f"sacct: job {jid} has rows {top}, not one [{jid}|{prefix}_{p}|COMPLETED|0:0|…]")
        log = one_file(files, f"{pw}/logs/{prefix}_{p}_{jid}.out").decode().splitlines()
        if len(log) < 2 or not re.match(rf"host=\S+ node=\S+ job={jid} pass={p} ", log[0]):
            raise Refuse(f"{p}: the log does not open with job {jid}'s pass={p} line")
        if log[1] != f"wrapper head={m} porcelain=[]" or sum(x.startswith("wrapper head=") for x in log) != 1:
            raise Refuse(f"{p}: the log's one head line is not [wrapper head={m} porcelain=[]] as its second line")
        rcs = [x for x in log if x.startswith("run_pilot rc=")]
        for want in (f"pilot {p}: PASS", *(["C-REPEAT PASS"] if p == "repeat" else [])):
            if want not in log:
                raise Refuse(f"{p}: the log has no [{want}]")
        if rcs != ["run_pilot rc=0"]:
            raise Refuse(f"{p}: the log's run_pilot rc lines are {rcs}, not one [run_pilot rc=0]")
        if any(re.search(r"\bFAIL\b", x) for x in log if re.match(r"(pilot |C-REPEAT)", x)):
            raise Refuse(f"{p}: the log has a FAIL verdict")
        toks = [t for x in log if re.match(r"wave \d+: ", x) for t in x.split(": ", 1)[1].split()]
        if any(not re.fullmatch(r"[A-Za-z0-9_.+-]+=rc0", t) for t in toks) or sorted(t[:-4] for t in toks) != names:
            raise Refuse(f"{p}: the waves ran {sorted(toks)}, not each of {roster} once at rc0")
        run = json.loads(one_file(files, f"{pw}/{p}/pilot-run.json"))
        if (run.get("pass"), str(run.get("slurm_job")), run.get("pass_all"), sorted(run.get("attempts", {}))) != \
                (p, jid, True, names):
            raise Refuse(f"{p}/pilot-run.json does not record pass {p}, job {jid}, pass_all true, and {roster}")
    rep = json.loads(one_file(files, f"{pw}/repeat/c-repeat.json"))
    if rep.get("pass") is not True or sorted(rep.get("attempts", {})) != names:
        raise Refuse(f"repeat/c-repeat.json does not record pass true for {roster}")


def check(top, commit, sp_rel, kind, m, prefix, pw, roster):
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
    check_receipt(blob, m, prefix, pw, roster)


def main(argv):
    if len(argv) != 8:
        print("usage: check_smoke_receipt_f.py TOP COMMIT SMOKE_PASS_REL KIND M JOB_PREFIX PW ROSTER")
        return 2
    top, commit, sp_rel, kind, m, prefix, pw, roster = argv
    if not re.fullmatch(r"[0-9a-f]{40}", m) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        print("REFUSED: M and COMMIT must be 40 hex")
        return 2
    try:
        check(top, commit, sp_rel, kind, m, prefix, pw, roster)
    except Refuse as exc:
        print(f"REFUSED: {kind}: {exc}")
        return 1
    except (subprocess.CalledProcessError, UnicodeDecodeError, ValueError, KeyError, StopIteration) as exc:
        print(f"REFUSED: {kind}: unreadable: {exc!r}")
        return 1
    print(f"smoke {kind}: PASS at M={m} (receipt at {commit} bound to its jobs)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
