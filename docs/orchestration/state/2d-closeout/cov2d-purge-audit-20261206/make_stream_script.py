#!/usr/bin/env python3
"""Build cov2d_protected_stream_hpss.sh from its template: the protected list (copied from cov2d_protected_hpss.sh,
whose sha the script re-checks) and the file list (JSON rows [path, size, mtime_ns]) embedded, LIST_SHA pinned to the
bytes the heredoc writes (the JSON plus its newline).
usage: make_stream_script.py LIST.json OUT.sh   |   make_stream_script.py LIST.json OUT.sh --check"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
lst, out = sys.argv[1], sys.argv[2]
check = len(sys.argv) > 3 and sys.argv[3] == "--check"
rows = json.load(open(lst))
assert all(isinstance(r, list) and len(r) == 3 and isinstance(r[0], str) and isinstance(r[1], int) and isinstance(r[2], int) for r in rows)
text = json.dumps(rows, separators=(",", ":"))
assert "\n" not in text and "LISTEOF" not in text and "'" not in text
src = open(os.path.join(HERE, "cov2d_protected_hpss.sh")).read()
prot = src.split("PROTECTED='", 1)[1].split("'", 1)[0]
t = open(os.path.join(HERE, "cov2d_protected_stream_hpss.template.sh")).read()
for k in ("__LIST_SHA__", "__PROTECTED__", "__LIST__"):
    assert t.count(k) == 1, k
t = t.replace("__LIST_SHA__", hashlib.sha256((text + "\n").encode()).hexdigest()).replace("__PROTECTED__", prot).replace("__LIST__", text)
if check:
    sys.exit(0 if open(out).read() == t else "the script does not rebuild byte for byte")
with open(out, "x") as f:
    f.write(t)
print("built", out, "rows", len(rows), "sha256", hashlib.sha256(t.encode()).hexdigest())
