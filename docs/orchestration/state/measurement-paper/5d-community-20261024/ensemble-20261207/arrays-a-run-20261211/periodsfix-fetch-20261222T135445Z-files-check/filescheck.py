"""filescheck.py FETCH_S_OUT: D2's check by hand. For every repeat witness, its main run's and its own files are in the
fetch's MANIFEST: SHA256SUMS' four files, SHA256SUMS and the done marker, each at the sha256 its own run recorded; a file
the fetch lists size-only (the column) present, not empty, and the same size in both runs."""
import hashlib, json, re, sys
raw = open(sys.argv[1], "rb").read()
at = raw.rfind(b"\n== MANIFEST")
assert at > 0, "no MANIFEST"
man = {}
for line in raw[at + 1:].split(b"\n")[1:]:
    p = line.decode().split("\t")
    if len(p) == 3:
        assert p[2] not in man, p[2]
        man[p[2]] = (p[0], int(p[1]))
blocks = {}
for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw[:at], re.M):
    body = raw[m.end():m.end() + int(m[3])]
    if hashlib.sha256(body).hexdigest() == m[2].decode():
        blocks.setdefault(m[1].decode(), body)
bad, n = [], 0
for path in sorted(b for b in blocks if re.fullmatch(r"repeat/task-\d+/arrays-run\.json", b)):
    k = path.split("/")[1]
    for name, w in json.loads(blocks[path])["c_repeat"]["attempts"].items():
        n += 1
        want = {f: v[0] for f, v in w["bitwise"].items()}            # equal in both runs
        col = [f for f in want if "/ensemble-columns/" in f]
        uni = [f for f in want if "/ensemble-union/" in f]
        if len(col) != 1 or len(uni) != 1:
            bad.append((name, "bitwise files", sorted(want)))
            continue
        files = [col[0], uni[0], f"product/{name}.npz", "run.json", "SHA256SUMS", "ensemble_data.done"]
        size = {}
        for run in ("main", "repeat"):
            base = f"{run}/{k}/{name}"
            sums = blocks.get(f"{base}/SHA256SUMS")
            rec = dict(reversed(l.split("  ", 1)) for l in sums.decode().splitlines()) if sums else None
            for f in files:
                got = man.get(f"{base}/{f}")
                if got is None or got[1] <= 0:
                    bad.append((base, f, "absent or empty"))
                    continue
                size[run, f] = got[1]
                exp = (rec or {}).get(f, want.get(f))
                if got[0] == "size-only":
                    if f != col[0]:
                        bad.append((base, f, "size-only"))
                elif not re.fullmatch(r"[0-9a-f]{64}", got[0]) or (exp and got[0] != exp):
                    bad.append((base, f, "not its recorded sha256"))
            print(base, "files", sum((run, f) in size for f in files), "of 6; SHA256SUMS", "read" if rec else "not dumped by this fetch")
        if size.get(("main", col[0])) != size.get(("repeat", col[0])):
            bad.append((name, "column sizes differ", size))
        else:
            print(name, "column", size.get(("main", col[0])), "bytes in both runs")
print("FILES", "PASS" if n and not bad else "FAIL", n, "witness(es)", bad)
sys.exit(0 if n and not bad else 1)
