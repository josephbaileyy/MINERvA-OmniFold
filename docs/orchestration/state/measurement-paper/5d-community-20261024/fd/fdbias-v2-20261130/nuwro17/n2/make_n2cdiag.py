"""Fill n2cdiag-remote.sh's closure-name list from N2b's committed pre-flight (never typed).

  python3 -I -B make_n2cdiag.py        (run from this directory)

__NAMES__ <- out-n2b-fetch-20261201/listing.out, the preflight.txt block: every name on a FOUND, MISSING or SHIM-*
             line (sorted, unique; it must be 54, the closure count the job printed).
"""
import hashlib, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
lst = (HERE / "out-n2b-fetch-20261201/listing.out").read_text()
block = lst.split("\n--- preflight.txt sha256 ", 1)[1].split("\n--- preflight.rpath", 1)[0]
names = sorted(set(re.findall(r"^(?:FOUND|MISSING|SHIM-UNPINNED|SHIM-PIN|OUT-OF-POLICY|NON-ELF|WRONG-ARCH) (\S+) <- ", block, re.M)))
count = re.findall(r"^closure names (\d+)$", block, re.M)
assert count == ["54"] and len(names) == 54, (count, len(names))
assert all(re.fullmatch(r"[A-Za-z0-9_.+-]+", n) for n in names), names
t = (HERE / "n2cdiag-remote.template.sh").read_text()
assert t.count("__NAMES__") == 1
out = t.replace("__NAMES__", " ".join(names))
(HERE / "n2cdiag-remote.sh").write_text(out)
print(f"names {len(names)}\n{hashlib.sha256(out.encode()).hexdigest()}  n2cdiag-remote.sh")
src = (HERE / "connect-n2diag.sh").read_text()
b = re.findall(r"^BOUND=([0-9a-f]{64})$", src, re.M)
assert len(b) == 1, b
new = hashlib.sha256(out.encode()).hexdigest()
pairs = [(f"BOUND={b[0]}\n", f"BOUND={new}\n", 1), ("n2diag-remote.sh", "n2cdiag-remote.sh", src.count("n2diag-remote.sh")),
         ("connect-n2diag.sh", "connect-n2cdiag.sh", src.count("connect-n2diag.sh")),
         ("NuWro 17.01 N2-diag (read-only, after N2's OTHER-FAIL)", "NuWro 17.01 N2c-diag (read-only, after N2b's PREFLIGHT-FAIL)", 1),
         ("N2DIAG-EXIT", "N2CDIAG-EXIT", 1)]
c = src
for old, rep, n in pairs:
    assert n >= 1 and c.count(old) == n, (old, c.count(old), n)
    c = c.replace(old, rep)
(HERE / "connect-n2cdiag.sh").write_text(c)
print(f"{hashlib.sha256(c.encode()).hexdigest()}  connect-n2cdiag.sh")
