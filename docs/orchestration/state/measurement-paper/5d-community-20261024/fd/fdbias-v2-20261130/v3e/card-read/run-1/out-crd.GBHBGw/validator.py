"""FDBIAS V3E package (b) v1, local validator, built from package (a)'s bound validate-tid.py. Run by connect-crd.sh as
`/usr/bin/python3 -I -B -S validate-crd.py <OUT>`. It reads OUT/listing.out, OUT/listing.err, OUT/ssh-rc.txt and
OUT/remote-command.txt (the bound remote, from which it takes the pins and the fixed lists) and prints exactly one line:
  transcript=VALID verdict=<PASS|FAIL> remote-python=<M.m>   or   transcript=INVALID verdict=NONE remote-python=NONE
VALID needs:
- a header `CRD HDR v1 <M.m>` naming the remote's Python, 3.6 or later (recorded);
- ssh rc 0 and empty stderr, checked in main() before either raw capture is read (the one gate);
- stdout that is ASCII with no NUL, every line newline-terminated, the last line exactly `CRD END`;
- a line sequence that follows the remote's schema exactly: per flavour, the three candidate lines then `CRD COUNT <f> <n>`;
- for a complete sequence, the MATCH lines and the verdict recomputed here from the FILE/ABSENT and COUNT lines and the
  pins, and equal to the remote's.
A FAIL may cut the sequence short only with a reason that can arise at that point (PHASE_REASONS):
- before the first FLAVOUR line: MISSING-RELEASE, FLAVOURS, LINK, NOT-DIR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- before the second FLAVOUR line: FLAVOURS, LINK, NOT-DIR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- among the candidate lines: LINK, NOT-DIR, NOT-REGULAR, ACCESS-ERROR, TIMEOUT, INTERNAL;
- in place of a COUNT line: LINK, NOT-DIR, NO-CANDIDATE, ACCESS-ERROR, TIMEOUT, INTERNAL;
- among the MATCH lines, or in place of the verdict after all six: INTERNAL (the remote's exception handler covers them).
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
    "count": ("LINK", "NOT-DIR", "NO-CANDIDATE", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),
    "match": ("INTERNAL",),
}


def remote_constants(src):
    """PINS, FLAVOURS, CANDIDATES and EXPECT_COUNT: each a single top-level literal assignment in the bound remote."""
    want = {"PINS", "FLAVOURS", "CANDIDATES", "EXPECT_COUNT"}
    got = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in want:
            if node.targets[0].id in got:
                raise ValueError("assigned twice")
            got[node.targets[0].id] = ast.literal_eval(node.value)
    if set(got) != want or sorted(got["PINS"]) != sorted(got["CANDIDATES"]) or len(set(got["CANDIDATES"])) != 3 \
            or not all(re.fullmatch(r"[0-9a-f]{64}", v) for v in got["PINS"].values()) \
            or type(got["EXPECT_COUNT"]) is not int or got["EXPECT_COUNT"] < 1:
        raise ValueError("remote constants")
    return got


def recompute(found, counts, k):
    lines, ms = [], []
    for f in k["FLAVOURS"]:
        for rel in k["CANDIDATES"]:
            h = found[f][rel]
            m = "absent" if h is None else ("yes" if h == k["PINS"][rel] else "no")
            lines.append(f"CRD MATCH {f} {rel} {m}")
            ms.append(m)
    if "absent" in ms:
        v = "FAIL NO-CANDIDATE"
    elif "no" in ms:
        v = "FAIL MISMATCH"
    elif any(counts[f] != k["EXPECT_COUNT"] for f in k["FLAVOURS"]):
        v = "FAIL COUNT"
    else:
        v = "PASS -"
    return lines, f"CRD VERDICT {v}"


def judge(out_bytes, remote_src):
    if b"\0" in out_bytes or any(b > 0x7E or (b < 0x20 and b != 0x0A) for b in out_bytes):
        return INVALID
    if not out_bytes.endswith(b"\n"):
        return INVALID
    lines = out_bytes.decode("ascii")[:-1].split("\n")
    if lines[-1] != "CRD END":
        return INVALID
    k = remote_constants(remote_src)
    body, i = lines[:-1], 0

    def take():
        nonlocal i
        line = body[i] if i < len(body) else None
        i += 1
        return line

    def fail_here(allowed):
        """The rest of the body is exactly one `CRD VERDICT FAIL <reason>` with an allowed reason."""
        rest = body[i:]
        m = re.fullmatch(r"CRD VERDICT FAIL ([A-Z-]+)", rest[0]) if len(rest) == 1 else None
        return f"transcript=VALID verdict=FAIL remote-python={py}" if m and m.group(1) in allowed else INVALID

    hdr = re.fullmatch(r"CRD HDR v1 ([1-9][0-9]*)\.(0|[1-9][0-9]*)", take() or "")
    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):
        return INVALID
    py = f"{int(hdr.group(1))}.{int(hdr.group(2))}"
    for n, f in enumerate(k["FLAVOURS"]):
        if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):
            return fail_here(PHASE_REASONS["release" if n == 0 else "flavour"])
        if take() != f"CRD FLAVOUR {f}":
            return INVALID
    found, counts = {}, {}
    for f in k["FLAVOURS"]:
        found[f] = {}
        for rel in k["CANDIDATES"]:
            if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):
                return fail_here(PHASE_REASONS["candidates"])
            line = take()
            m = re.fullmatch(rf"CRD FILE {re.escape(f)} {re.escape(rel)} ([0-9a-f]{{64}})", line or "")
            if m:
                found[f][rel] = m.group(1)
            elif line == f"CRD ABSENT {f} {rel}":
                found[f][rel] = None
            else:
                return INVALID
        if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):
            return fail_here(PHASE_REASONS["count"])
        m = re.fullmatch(rf"CRD COUNT {re.escape(f)} (0|[1-9][0-9]{{0,5}})", take() or "")
        if not m:
            return INVALID
        counts[f] = int(m.group(1))
    want_match, want_verdict = recompute(found, counts, k)
    for m in want_match:
        if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):
            return fail_here(PHASE_REASONS["match"])
        if take() != m:
            return INVALID
    if body[i:] == ["CRD VERDICT FAIL INTERNAL"] and want_verdict != "CRD VERDICT FAIL INTERNAL":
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
        print(judge(o, src))
    except Exception:  # noqa: BLE001  (any failure to judge is INVALID)
        print(INVALID)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
