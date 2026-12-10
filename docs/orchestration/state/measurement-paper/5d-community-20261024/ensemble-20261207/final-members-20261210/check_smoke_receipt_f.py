"""The FINAL-MEMBERS submit's smoke gate, per smoke kind (the director's ruling on codex-school read 1, finding 2; delta
read 2, finding 1). The laptop launcher runs it under ``python3 -I`` and pins its sha256.

Usage: check_smoke_receipt_f.py TOP SMOKE_PASS_REL KIND M JOB_PREFIX PW ROSTER       (exit 0 PASS, 1 REFUSED, 2 usage)

Everything is read from ONE commit, HEAD resolved once in TOP; the working tree is not read. In that commit:

* ``SMOKE_PASS_REL`` holds exactly one line ``KIND PASS M=<M> RECEIPT=<repo path> SHA256=<sha256>`` for this kind and M,
  and no other line that begins ``KIND PASS M=<M>``;
* the cited receipt (the smoke's fetch ``s.out``, as fetch_f.sh prints it) is a blob with that sha256, and in it:
  - the header names a main job and a repeat job, two distinct ids;
  - each id's ``sacct`` row is ``<id>|<JOB_PREFIX>_<pass>|COMPLETED|0:0|``;
  - each id has its own log section ``== FILE <PW>/logs/<JOB_PREFIX>_<pass>_<id>.out sha256=<h> bytes=<n>``. The
    section's content must hash to ``<h>`` and be ``<n>`` bytes long. It must open with that job's
    ``host=… job=<id> pass=<pass>`` line and carry ``wrapper head=<M> porcelain=[]``. Its ``wave`` lines must name
    exactly ROSTER, each ``rc0``. It must carry ``pilot <pass>: PASS`` and ``run_pilot rc=0``, and no FAIL verdict;
    the repeat's log also carries ``C-REPEAT PASS``;
  - the fetch's LAST line is ``end=… rc=0`` (the logs print end= lines of their own), and it printed no
    ``FETCH-ERROR``.

This binds each verdict to the job that produced it, in that kind's work dir, at M. It cannot tell a genuine fetch
from a consistent fabrication: a human commits the receipt, as the ruling provides.
"""
import hashlib
import re
import subprocess
import sys

HEX64 = re.compile(r"[0-9a-f]{64}")


def git(top, *args):
    return subprocess.run(["/usr/bin/git", "-C", top, *args], capture_output=True, check=True).stdout


def sections(text):
    """{header line: content} for every '== ' section; content is what the fetch's cat printed (its echo's newline
    removed)."""
    out, starts = {}, [m.start() for m in re.finditer(r"^== ", text, flags=re.M)]
    for i, s in enumerate(starts):
        nl = text.index("\n", s)
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        out.setdefault(text[s:nl], []).append(text[nl + 1:end])
    return out


def check(top, sp_rel, kind, m, prefix, pw, roster):
    head = git(top, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    sp = git(top, "cat-file", "blob", f"{head}:{sp_rel}").decode()
    mine = [x for x in sp.splitlines() if x.startswith(f"{kind} PASS M={m}")]
    lines = [x for x in mine if re.fullmatch(rf"{re.escape(kind)} PASS M={m} RECEIPT=(\S+) SHA256=([0-9a-f]{{64}})", x)]
    if len(mine) != 1 or len(lines) != 1:
        return f"{sp_rel} at HEAD has {len(mine)} line(s) beginning [{kind} PASS M={m}], {len(lines)} well formed; need exactly one"
    rp, want = re.fullmatch(r".* RECEIPT=(\S+) SHA256=(\S+)", lines[0]).groups()
    try:
        blob = git(top, "cat-file", "blob", f"{head}:{rp}")
    except subprocess.CalledProcessError:
        return f"{rp} is not a blob of HEAD {head}"
    if hashlib.sha256(blob).hexdigest() != want:
        return f"{rp} at HEAD is {hashlib.sha256(blob).hexdigest()}, not {want}"
    text = blob.decode()
    if "FETCH-ERROR" in text:
        return "the fetch printed FETCH-ERROR"
    if not re.fullmatch(r"end=\S+ rc=0", text.rstrip("\n").rsplit("\n", 1)[-1]):
        return "the fetch's last line is not [end=… rc=0]"
    ids = {p: re.findall(rf"^{p} job (\d+)$", text, flags=re.M) for p in ("main", "repeat")}
    if any(len(v) != 1 for v in ids.values()) or ids["main"] == ids["repeat"]:
        return f"the header's job ids are {ids}, not one main and one distinct repeat"
    secs = sections(text)
    for p in ("main", "repeat"):
        jid = ids[p][0]
        if not re.search(rf"^{jid}\|{re.escape(prefix)}_{p}\|COMPLETED\|0:0\|", text, flags=re.M):
            return f"no sacct row [{jid}|{prefix}_{p}|COMPLETED|0:0|]"
        log = f"{pw}/logs/{prefix}_{p}_{jid}.out"
        hdr = [h for h in secs if re.fullmatch(rf"== FILE {re.escape(log)} sha256=[0-9a-f]{{64}} bytes=\d+", h)]
        if len(hdr) != 1 or len(secs[hdr[0]]) != 1:
            return f"{p}: not exactly one log section for {log}"
        h, n = re.fullmatch(r".* sha256=(\S+) bytes=(\d+)", hdr[0]).groups()
        body = secs[hdr[0]][0]
        if not body.endswith("\n"):
            return f"{p}: the log section is not newline-terminated as the fetch prints it"
        content = body[:-1].encode()
        if hashlib.sha256(content).hexdigest() != h or len(content) != int(n):
            return f"{p}: the log section's content is not its recorded sha256 and size"
        log_lines = content.decode().splitlines()
        if not log_lines or not re.match(rf"host=\S+ node=\S+ job={jid} pass={p} ", log_lines[0]):
            return f"{p}: the log does not open with job {jid}'s pass={p} line"
        for want_line in (f"wrapper head={m} porcelain=[]", f"pilot {p}: PASS", "run_pilot rc=0",
                          *(["C-REPEAT PASS"] if p == "repeat" else [])):
            if want_line not in log_lines:
                return f"{p}: the log has no [{want_line}]"
        if any(re.match(r"(pilot (main|repeat)|C-REPEAT): FAIL|C-REPEAT FAIL|run_pilot rc=(?!0$)", x) for x in log_lines):
            return f"{p}: the log has a FAIL verdict or a nonzero run_pilot rc"
        waves = [t for x in log_lines if re.match(r"wave \d+: ", x) for t in x.split(": ", 1)[1].split()]
        got = sorted(t.split("=")[0] for t in waves)
        if got != sorted(roster.split(",")) or any(not t.endswith("=rc0") for t in waves):
            return f"{p}: the waves ran {sorted(waves)}, not each of {roster} once at rc0"
    return None


def main(argv):
    if len(argv) != 7:
        print(__doc__.split("\n\n")[1])
        return 2
    top, sp_rel, kind, m, prefix, pw, roster = argv
    if not re.fullmatch(r"[0-9a-f]{40}", m):
        print("REFUSED: M is not 40 hex")
        return 2
    try:
        why = check(top, sp_rel, kind, m, prefix, pw, roster)
    except (subprocess.CalledProcessError, UnicodeDecodeError, ValueError) as exc:
        why = f"cannot read the commit: {exc}"
    print(f"REFUSED: {kind}: {why}" if why else f"smoke {kind}: PASS at M={m} (receipt bound to its jobs at HEAD)")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
