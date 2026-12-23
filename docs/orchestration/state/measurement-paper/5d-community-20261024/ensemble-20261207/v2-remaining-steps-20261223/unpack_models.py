"""The four data-prior model products at 139 MeV, decoded from the fetch of 2026-12-22 into a new directory.   unpack_models.py REPO NEW_DIR"""
import base64, hashlib, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "nd-unfolding"))
import v2_projection as pj  # noqa: E402
want = {p: v for v, (p, _) in pj.MODELS.items()}
text = Path("/home/agent/ibu-chi-data/cmodel139/fetch-20261222T044854Z/s.out").read_text()
out = Path(sys.argv[2])
out.mkdir(mode=0o700)
for n, h, body in re.findall(r"^== FILE 139 (\S+) sha256=([0-9a-f]{64}) bytes=\d+\n([A-Za-z0-9+/=\n]*?)^== END 139 \1$", text, re.M):
    if h in want:
        raw = base64.b64decode(body.replace("\n", ""), validate=True)
        if hashlib.sha256(raw).hexdigest() != h:
            raise SystemExit(f"[FAIL] {n}: the decoded bytes are not the pinned file's")
        (out / n).write_bytes(raw)
        want.pop(h)
if want:
    raise SystemExit(f"[FAIL] not in the fetch: {sorted(want.values())}")
print("4 products at their pinned sha256")
