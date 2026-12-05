"""FDBIAS Amendment A, R1 item 2: the local validator of the closure_nuwro fetch, built from package (a)'s bound
validate-tid.py. Run by connect-cnf.sh as `/usr/bin/python3 -I -B -S validate-cnf.py <OUT>`. It reads OUT/listing.out,
OUT/listing.err, OUT/ssh-rc.txt and OUT/remote-command.txt (the bound remote, from which it takes PIN) and prints exactly
one line:
  transcript=VALID verdict=<PASS|FAIL> remote-python=<M.m>   or   transcript=INVALID verdict=NONE remote-python=NONE
On a VALID PASS, and only then, it writes the decoded bytes to OUT/nuwro.json (O_EXCL, 0600) after checking that their
sha256 equals PIN and their length equals the size both STAT lines carry.
VALID needs:
- ssh rc 0 and empty stderr, checked in main() before either raw capture is read (the one gate);
- ASCII with no NUL, every line newline-terminated, the last line exactly `CNF END`;
- `CNF HDR v1 <M.m>`, 3.6 or later;
- one of these sequences:
  - HDR, then FAIL with a walk reason (MISSING, LINK, NOT-DIR, NOT-REGULAR, ACCESS-ERROR, TOO-LARGE, NO-NOATIME, TIMEOUT,
    INTERNAL);
  - HDR, STAT before, STAT after, then:
    - FAIL ATIME-MOVED, exactly when the atimes differ;
    - FAIL GUARD-CHANGED, only when the atimes agree (the other fields may differ, or the bytes read did not match the
      size);
    - FAIL INTERNAL;
    - or, when the STAT lines agree, SHA <h>, then either FAIL MISMATCH (exactly when h != PIN; no DATA line), or DATA
      lines and PASS, with h == PIN and the decoded bytes' sha256 and length checked; FAIL INTERNAL may also follow SHA
      or any DATA line.
It reads the raw stdout only after the ssh rc is 0 and stderr is empty (by size): an INVALID run's bytes are not read."""
import ast
import base64
import binascii
import hashlib
import os
import re
import sys

INVALID = "transcript=INVALID verdict=NONE remote-python=NONE"
WALK_REASONS = ("MISSING", "LINK", "NOT-DIR", "NOT-REGULAR", "ACCESS-ERROR", "TOO-LARGE", "NO-NOATIME", "TIMEOUT", "INTERNAL")
INT = r"(0|[1-9][0-9]{0,24})"
STAT_RE = re.compile(rf"CNF STAT (before|after) {INT} {INT} {INT} {INT} {INT} {INT}")
DATA_RE = re.compile(r"CNF DATA ([A-Za-z0-9+/]{1,76}={0,2})")


def remote_pin(src):
    """PIN: a single top-level literal assignment in the bound remote."""
    got = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id == "PIN":
            got.append(ast.literal_eval(node.value))
    if len(got) != 1 or not isinstance(got[0], str) or not re.fullmatch(r"[0-9a-f]{64}", got[0]):
        raise ValueError("remote PIN")
    return got[0]


def judge(out_bytes, remote_src):
    """(the one line, the decoded bytes or None)."""
    if b"\0" in out_bytes or any(b > 0x7E or (b < 0x20 and b != 0x0A) for b in out_bytes):
        return INVALID, None
    if not out_bytes.endswith(b"\n"):
        return INVALID, None
    lines = out_bytes.decode("ascii")[:-1].split("\n")
    if lines[-1] != "CNF END":
        return INVALID, None
    pin = remote_pin(remote_src)
    body = lines[:-1]
    hdr = re.fullmatch(r"CNF HDR v1 ([1-9][0-9]*)\.(0|[1-9][0-9]*)", body[0] if body else "")
    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):
        return INVALID, None
    py = f"{int(hdr.group(1))}.{int(hdr.group(2))}"
    fail = f"transcript=VALID verdict=FAIL remote-python={py}"
    rest = body[1:]

    def reason(line):
        m = re.fullmatch(r"CNF VERDICT FAIL ([A-Z-]+)", line)
        return m.group(1) if m else None
    if len(rest) == 1:
        return (fail, None) if reason(rest[0]) in WALK_REASONS else (INVALID, None)
    if len(rest) < 3:
        return INVALID, None
    b, a = STAT_RE.fullmatch(rest[0]), STAT_RE.fullmatch(rest[1])
    if not b or not a or b.group(1) != "before" or a.group(1) != "after":
        return INVALID, None
    before = tuple(int(x) for x in b.groups()[1:])
    after = tuple(int(x) for x in a.groups()[1:])
    rest = rest[2:]
    if len(rest) == 1:
        r = reason(rest[0])
        if r == "ATIME-MOVED" and after[0] != before[0]:
            return fail, None
        if r == "GUARD-CHANGED" and after[0] == before[0]:
            return fail, None
        if r == "INTERNAL":
            return fail, None
        return INVALID, None
    if after != before:
        return INVALID, None
    m = re.fullmatch(r"CNF SHA ([0-9a-f]{64})", rest[0])
    if not m:
        return INVALID, None
    h, rest = m.group(1), rest[1:]
    if rest[-1:] == ["CNF VERDICT FAIL INTERNAL"] and all(DATA_RE.fullmatch(x) for x in rest[:-1]):
        return fail, None
    if h != pin:
        return (fail, None) if rest == ["CNF VERDICT FAIL MISMATCH"] else (INVALID, None)
    if rest[-1:] != ["CNF VERDICT PASS -"]:
        return INVALID, None
    chunks = []
    for x in rest[:-1]:
        d = DATA_RE.fullmatch(x)
        if not d:
            return INVALID, None
        chunks.append(d.group(1))
    if any(len(c) != 76 for c in chunks[:-1]):
        return INVALID, None
    try:
        data = base64.b64decode("".join(chunks), validate=True)
    except (binascii.Error, ValueError):
        return INVALID, None
    if len(data) != before[3] or hashlib.sha256(data).hexdigest() != pin:
        return INVALID, None
    return f"transcript=VALID verdict=PASS remote-python={py}", data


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
        line, data = judge(o, src)
        if data is not None:
            fd = os.open(f"{out}/nuwro.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
        print(line)
    except Exception:  # noqa: BLE001  (any failure to judge is INVALID)
        print(INVALID)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
