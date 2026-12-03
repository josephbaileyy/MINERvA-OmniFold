"""FDBIAS V3E package (a) v2, local validator (DESIGN-v2-20261202.md section 3). Run by connect-tid.sh as
`/usr/bin/python3 -I -B -S validate-tid.py <OUT>`. It reads OUT/listing.out, OUT/listing.err, OUT/ssh-rc.txt and
OUT/remote-command.txt (the bound remote, from which it takes the pins and the fixed lists) and prints exactly one line:
  transcript=VALID verdict=<PASS|HEADER-ONLY|FAIL> remote-python=<M.m>   or   transcript=INVALID verdict=NONE remote-python=NONE
VALID needs:
- a header `TID HDR v2 <M.m>` naming the remote's Python, 3.6 or later (recorded);
- ssh rc 0 and empty stderr;
- stdout that is ASCII with no NUL, every line newline-terminated, the last line exactly `TID END`;
- a line sequence that follows the remote's schema exactly;
- for a complete sequence, the MATCH lines and the verdict recomputed here from the FILE/ABSENT lines and the pins, and
  equal to the remote's.
A FAIL may cut the sequence short only with a reason that can arise at that point (PHASE_REASONS):
- before the first FLAVOUR line: MISSING-RELEASE, FLAVOURS, LINK, NOT-DIR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- before the second FLAVOUR line: FLAVOURS, LINK, NOT-DIR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- among the candidate lines: LINK, NOT-DIR, NOT-REGULAR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- among the MATCH lines (none of which can be wrong), or in place of the verdict after all four: INTERNAL (the remote's
  exception handler covers the verdict write).
It reads the raw stdout only after the ssh rc is 0 and stderr is empty (by size): an INVALID run's bytes are not read."""
import ast
import os
import re
import sys

INVALID = "transcript=INVALID verdict=NONE remote-python=NONE"
PHASE_REASONS = {
    "release": ("MISSING-RELEASE", "FLAVOURS", "LINK", "NOT-DIR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),
    "flavour": ("FLAVOURS", "LINK", "NOT-DIR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),
    "candidates": ("LINK", "NOT-DIR", "NOT-REGULAR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),
    "match": ("INTERNAL",),
}


def remote_constants(src):
    """H_PIN, C_PIN, FLAVOURS and CANDIDATES: each a single top-level literal assignment in the bound remote."""
    want = {"H_PIN", "C_PIN", "FLAVOURS", "CANDIDATES"}
    got = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in want:
            if node.targets[0].id in got:
                raise ValueError("assigned twice")
            got[node.targets[0].id] = ast.literal_eval(node.value)
    if set(got) != want or not all(re.fullmatch(r"[0-9a-f]{64}", got[k]) for k in ("H_PIN", "C_PIN")):
        raise ValueError("remote constants")
    return got


def recompute(found, k):
    lines, hm, cm = [], {}, {}
    for f in k["FLAVOURS"]:
        hs = [found[f][r] for r in k["CANDIDATES"] if r.endswith(".h") and found[f][r] is not None]
        c = found[f][k["CANDIDATES"][2]]
        hm[f] = "absent" if not hs else ("yes" if all(h == k["H_PIN"] for h in hs) else "no")
        cm[f] = "absent" if c is None else ("yes" if c == k["C_PIN"] else "no")
        lines += [f"TID MATCH {f} h {hm[f]}", f"TID MATCH {f} cxx {cm[f]}"]
    if "absent" in hm.values():
        v = "FAIL NO-CANDIDATE"
    elif "no" in hm.values() or "no" in cm.values():
        v = "FAIL MISMATCH"
    elif all(x == "yes" for x in cm.values()):
        v = "PASS -"
    elif all(x == "absent" for x in cm.values()):
        v = "HEADER-ONLY -"
    else:
        v = "FAIL CXX-PARTIAL"
    return lines, f"TID VERDICT {v}"


def judge(out_bytes, err_bytes, rc_text, remote_src):
    if rc_text.strip() != "0" or err_bytes:
        return INVALID
    if b"\0" in out_bytes or any(b > 0x7E or (b < 0x20 and b != 0x0A) for b in out_bytes):
        return INVALID
    if not out_bytes.endswith(b"\n"):
        return INVALID
    lines = out_bytes.decode("ascii")[:-1].split("\n")
    if lines[-1] != "TID END":
        return INVALID
    k = remote_constants(remote_src)
    body, i = lines[:-1], 0

    def take():
        nonlocal i
        line = body[i] if i < len(body) else None
        i += 1
        return line

    def fail_here(allowed):
        """The rest of the body is exactly one `TID VERDICT FAIL <reason>` with an allowed reason."""
        rest = body[i:]
        m = re.fullmatch(r"TID VERDICT FAIL ([A-Z-]+)", rest[0]) if len(rest) == 1 else None
        return f"transcript=VALID verdict=FAIL remote-python={py}" if m and m.group(1) in allowed else INVALID

    hdr = re.fullmatch(r"TID HDR v2 ([1-9][0-9]*)\.(0|[1-9][0-9]*)", take() or "")
    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):
        return INVALID
    py = f"{int(hdr.group(1))}.{int(hdr.group(2))}"
    for n, f in enumerate(k["FLAVOURS"]):
        if i < len(body) and body[i].startswith("TID VERDICT FAIL "):
            return fail_here(PHASE_REASONS["release" if n == 0 else "flavour"])
        if take() != f"TID FLAVOUR {f}":
            return INVALID
    found = {}
    for f in k["FLAVOURS"]:
        found[f] = {}
        for rel in k["CANDIDATES"]:
            if i < len(body) and body[i].startswith("TID VERDICT FAIL "):
                return fail_here(PHASE_REASONS["candidates"])
            line = take()
            m = re.fullmatch(rf"TID FILE {re.escape(f)} {re.escape(rel)} ([0-9a-f]{{64}})", line or "")
            if m:
                found[f][rel] = m.group(1)
            elif line == f"TID ABSENT {f} {rel}":
                found[f][rel] = None
            else:
                return INVALID
    want_match, want_verdict = recompute(found, k)
    for m in want_match:
        if i < len(body) and body[i].startswith("TID VERDICT FAIL "):
            return fail_here(PHASE_REASONS["match"])
        if take() != m:
            return INVALID
    if body[i:] == ["TID VERDICT FAIL INTERNAL"] and want_verdict != "TID VERDICT FAIL INTERNAL":
        return f"transcript=VALID verdict=FAIL remote-python={py}"
    if body[i:] != [want_verdict]:
        return INVALID
    return f"transcript=VALID verdict={want_verdict.split()[2]} remote-python={py}"


def main(argv):
    try:
        out = argv[1]
        with open(f"{out}/ssh-rc.txt") as fh:
            rc = fh.read()
        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:
            print(INVALID)                    # judged without reading either raw capture
            return 0
        with open(f"{out}/listing.out", "rb") as fh:
            o = fh.read()
        with open(f"{out}/remote-command.txt") as fh:
            src = fh.read()
        print(judge(o, b"", rc, src))
    except Exception:  # noqa: BLE001  (any failure to judge is INVALID)
        print(INVALID)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
