#!/usr/bin/env python3
"""Replay the generated hook_remote.sh, unmodified, on cresp135's COMMITTED fetch records, in a bwrap sandbox that has
the PW at its real /pscratch path. Local; no NERSC.

    python3 -I -B replay_cresp135.py <s.out of fetch-20261217T132458Z> <new empty work dir>

REAL (from the fetch, each checked against its printed sha256): the preflight, first, main and repeat records, the sacct
rows, the job ids; the committed table and plan at the preflight's digests. RECONSTRUCTED: SHA256SUMS, from the MANIFEST's digests and
the repeat record's column digest, compared with the digest the fetch printed. STAND-INS: the npz files (a placeholder
that hashes to the recorded digest), run.json and the done marker (the fetch printed only their digests). So a PASS here
shows the identity, layout and digest chain agree with the records; it does NOT certify the products or run.json.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ARR = PKG.parent / "arrays-a-20261210"
sha = lambda b: hashlib.sha256(b).hexdigest()   # noqa: E731
S = Path(sys.argv[1]).read_bytes()
assert sha(S) == "f5132eb42c372ce6ef6326a828b6f2bfd5ad0c808cd34334ef4382933ca21f83", "not the committed fetch"
W = Path(sys.argv[2]).resolve()
W.mkdir(parents=True)
text = S.decode()
PWN = "ensemble-arraysa-cresp135-20261216T122341Z"
PW = W / "pscratch/sd/j/josephrb" / PWN
NAME = "mp1s1_zero_b-_j-"
man = {rel: d for d, _, rel in (ln.split("\t") for ln in text[text.index("== MANIFEST"):].splitlines()[1:-1])}


def put(rel, raw):
    p = PW / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)


for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", S, re.M):   # every printed file, checked
    raw = S[m.end():m.end() + int(m[3])]
    assert sha(raw) == m[2].decode(), m[1]
    put(m[1].decode(), raw)
for k in ("first", "main", "repeat"):
    jid = re.search(rf"^{k} job (\d+)$", text, re.M)[1]
    raw = f"{jid}\n".encode()
    assert sha(raw) == man[f"{k}.jobid"]
    put(f"{k}.jobid", raw)
pre = json.loads((PW / "preflight/preflight.json").read_text())
for what, src in (("table", ARR / "tables/arrays-a-cresp135.json"), ("plan", ARR / "plan.json")):
    raw = src.read_bytes()
    if sha(raw) != pre[what]["sha256"]:   # the committed blob the PW was deployed from (M 4f5e7267)
        raw = subprocess.run(["git", "-C", str(PKG), "show", "4f5e7267caa2aaef68fda991a94832ee77c5d12d:./../" +
                              str(src.relative_to(PKG.parent))], check=True, capture_output=True).stdout
    assert sha(raw) == pre[what]["sha256"], what
    put(Path(pre[what]["path"]).relative_to(Path("/pscratch/sd/j/josephrb") / PWN), raw)
fake = lambda d: b"DIGEST:" + d.encode()   # noqa: E731
first, rep = (json.loads((PW / f).read_text()) for f in ("first/arrays-run.json", "repeat/task-0/arrays-run.json"))
main = json.loads((PW / "main/task-0/arrays-run.json").read_text())
put("first/table/lat_zero.table.npz", fake(first["table_step"]["sha256"]))
bit = rep["c_repeat"]["attempts"][NAME]["bitwise"]
table = json.loads((PW / "tables/arrays-a-cresp135.json").read_text())
for i, (root, rec) in enumerate((("main", main), ("repeat", rep))):
    a = f"{root}/task-0/{NAME}/"
    prod = {f"product/{NAME}.npz": man[a + f"product/{NAME}.npz"], "run.json": man[a + "run.json"],
            **{rel: pair[i] for rel, pair in bit.items()}}
    sums = "".join(f"{d}  {rel}\n" for rel, d in sorted(prod.items())).encode()
    print("SHA256SUMS", root, "RECONSTRUCTED = the fetch's digest" if sha(sums) == man[a + "SHA256SUMS"] else "DIFFERS")
    run = json.dumps({"verdict": "PASS", "controls": {"C-BIND": {"pass": True}}, "stem": NAME, "node": rec["node"],
                      "reference_sha256": table["members"][0]["reference_sha256"], "writer": "x", "mode": "x",
                      "product_sha256": prod[f"product/{NAME}.npz"], "slurm_job": rep["c_repeat"]["attempts"][NAME]["jobs"][i],
                      "product_identity_sha256": "0" * 64}).encode()
    prod["run.json"] = sha(run)   # the stand-in's digest, so its own SHA256SUMS too
    sums = "".join(f"{d}  {rel}\n" for rel, d in sorted(prod.items())).encode()
    for rel, d in prod.items():
        put(a + rel, run if rel == "run.json" else fake(d))
    put(a + "SHA256SUMS", sums)
    put(a + "ensemble_data.done", json.dumps({"verdict": "PASS", "products": prod, "sha256sums_sha256": sha(sums)}).encode())
rows = [ln.split("|") for ln in text.splitlines() if re.match(r"^\d+(_\d+)?\|", ln)]
(W / "bin").mkdir()
(W / "bin/sacct").write_text("#!/bin/bash\ncat <<'R'\n" + "\n".join("|".join(r[:4]) for r in rows) + "\nR\n")
(W / "bin/py").write_text(f"""#!{sys.executable} -IB
import hashlib, runpy, sys
real = hashlib.sha256
class Fake:
    def __init__(self, d): self.d = d
    def hexdigest(self): return self.d
hashlib.sha256 = lambda b=b"": Fake(b[7:].decode()) if b[:7] == b"DIGEST:" else real(b)
sys.argv = [a for a in sys.argv[1:] if a not in ("-I", "-B")]
runpy.run_path(sys.argv[0], run_name="__main__")
""")
for f in ("sacct", "py"):
    (W / "bin" / f).chmod(0o755)
binds = [x for d in ("/usr", "/etc", "/lib", "/lib64", "/bin", "/home", "/Users") if os.path.exists(d) for x in ("--ro-bind", d, d)]
r = subprocess.run(["bwrap", *binds, "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--unshare-net",
                    "--ro-bind", str(W / "pscratch"), "/pscratch", "--ro-bind", str(W / "bin"), "/opt/b",
                    "--ro-bind", str(W / "bin/py"), "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3",
                    "--setenv", "PATH", "/opt/b:/usr/bin:/bin", "bash", "-s", "hook", PWN],
                   stdin=open(PKG / "hook_remote.sh", "rb"), capture_output=True, text=True)
for ln in (r.stdout + r.stderr).splitlines():   # never mistakable for the run's own verdict line
    print("REPLAY, NOT A VERDICT |", ln)
print("replay rc", r.returncode)
sys.exit(r.returncode)
