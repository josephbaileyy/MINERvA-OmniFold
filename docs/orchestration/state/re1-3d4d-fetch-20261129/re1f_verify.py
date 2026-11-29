"""RE1F local verifier: unpack and check the fetched tar (laptop only; reads nothing on the cluster).

usage: python3 -I -B re1f_verify.py OUT_DIR

OUT_DIR holds fetch.tar (from re1f_fetch.sh) and pins/, the four RE-1 run-2 records that re1f_fetch.sh wrote there:
after checking that origin/main's path resolves to the pinned blob id, it writes each with
`git --no-replace-objects cat-file blob <id>` and refuses unless the written bytes' git blob id, computed in Python
(sha1 of "blob <len>\\0" + bytes), equals that id:
  pins/SHA256SUMS.nd  (receipts/SHA256SUMS.nd: 3d/p3.npz and 4d/p4.npz)
  pins/SHA256SUMS.f1  (f/SHA256SUMS.f1: new/xsec_3d_p3.root and new/xsec_4d_p4.root)
  pins/conv3.json, pins/conv4.json  (f/new/conv{3,4}.json: product_sha256 and out_sha256 of each conversion)
Each of the four files has two committed pins, one from a SHA256SUMS file and one from a conversion record. They must
agree, or the verifier refuses before reading the tar.

Checks, in order: the pins; every tar member is a regular file named once and expected; MANIFEST.tsv is present (the
remote side finished) and names exactly the four; each member's size and sha256 equal the manifest's and the pin's; the
manifest records atime unchanged across each read. Only then writes the files under a temporary directory,
OUT_DIR/data.partial-<pid> (exclusive creates), then OUT_DIR/MANIFEST.tsv and OUT_DIR/SHA256SUMS (exclusive), and last
renames the temporary directory to OUT_DIR/data, so OUT_DIR/data exists only complete (it must not exist before).
Prints "VERIFY OK 4" and exits 0 only if every check passes; any failure prints "VERIFY-REFUSED: ..." and exits 9.
"""
import hashlib
import json
import os
import sys
import tarfile

EXPECTED = ["3d/p3.npz", "4d/p4.npz", "f/new/xsec_3d_p3.root", "f/new/xsec_4d_p4.root"]
EXPECTED_SET = set(EXPECTED)
HEADER = "name\tsize\tsha256\tatime_ns_before\tatime_ns_after\tmtime_ns"
BASE = "/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/"
# name -> (SHA256SUMS file, its line name, conversion record, its key, the record's dim)
SOURCES = {
    "3d/p3.npz": ("SHA256SUMS.nd", "3d/p3.npz", "conv3.json", "product_sha256", 3),
    "4d/p4.npz": ("SHA256SUMS.nd", "4d/p4.npz", "conv4.json", "product_sha256", 4),
    "f/new/xsec_3d_p3.root": ("SHA256SUMS.f1", "new/xsec_3d_p3.root", "conv3.json", "out_sha256", 3),
    "f/new/xsec_4d_p4.root": ("SHA256SUMS.f1", "new/xsec_4d_p4.root", "conv4.json", "out_sha256", 4),
}


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_hex64(s: str) -> bool:
    return len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def read_sums(path: str) -> dict:
    rows = {}
    with open(path) as f:
        for ln in f:
            ln = ln.rstrip("\n")
            if not ln:
                continue
            h, sep, name = ln.partition("  ")
            if not sep or not is_hex64(h) or not name:
                raise Refused(f"{os.path.basename(path)}: malformed line {ln!r}")
            if name in rows:
                raise Refused(f"{os.path.basename(path)} names {name!r} twice")
            rows[name] = h
    return rows


def load_pins(pins_dir: str) -> dict:
    sums = {n: read_sums(os.path.join(pins_dir, n)) for n in ("SHA256SUMS.nd", "SHA256SUMS.f1")}
    conv = {n: json.load(open(os.path.join(pins_dir, n))) for n in ("conv3.json", "conv4.json")}
    for n, dim in (("conv3.json", 3), ("conv4.json", 4)):
        c = conv[n]
        if c.get("dim") != dim or c.get("readback_bitwise") is not True:
            raise Refused(f"{n}: not the dim-{dim} conversion with a bitwise readback")
        if c.get("product") != BASE + f"{dim}d/p{dim}.npz":
            raise Refused(f"{n}: product path {c.get('product')!r} is not {BASE}{dim}d/p{dim}.npz")
    pins = {}
    for name, (sf, line, cf, key, dim) in SOURCES.items():
        a = sums[sf].get(line)
        b = conv[cf].get(key)
        if a is None or b is None:
            raise Refused(f"{name}: no pin in {sf} ({line}) or {cf} ({key})")
        if not (is_hex64(a) and a == b):
            raise Refused(f"{name}: {sf} and {cf} disagree ({a} vs {b})")
        pins[name] = a
    return pins


def read_tar(path: str) -> dict:
    data = {}
    with tarfile.open(path, mode="r:") as t:
        for m in t:
            if not m.isreg():
                raise Refused(f"tar member {m.name!r} is not a regular file")
            if m.name in data:
                raise Refused(f"tar member {m.name!r} appears twice")
            if m.name != "MANIFEST.tsv" and m.name not in EXPECTED_SET:
                raise Refused(f"unexpected tar member {m.name!r}")
            b = t.extractfile(m).read()
            if len(b) != m.size:
                raise Refused(f"{m.name}: short read")
            data[m.name] = b
    return data


def parse_manifest(b: bytes) -> dict:
    lines = b.decode().splitlines()
    if len(lines) < 2 or not lines[0].startswith("# host ") or lines[1] != HEADER:
        raise Refused("MANIFEST.tsv has no header")
    rows = {}
    for ln in lines[2:]:
        p = ln.split("\t")
        if len(p) != 6:
            raise Refused(f"MANIFEST row {ln!r} has {len(p)} fields")
        if p[0] in rows:
            raise Refused(f"MANIFEST names {p[0]!r} twice")
        rows[p[0]] = {"size": int(p[1]), "sha256": p[2], "atime_before": int(p[3]), "atime_after": int(p[4])}
    if sorted(rows) != sorted(EXPECTED):
        raise Refused("MANIFEST names are not the expected four")
    return rows


def check(out: str) -> list:
    pins = load_pins(os.path.join(out, "pins"))
    data = read_tar(os.path.join(out, "fetch.tar"))
    if "MANIFEST.tsv" not in data:
        raise Refused("no MANIFEST.tsv: the remote side did not finish")
    manifest = data.pop("MANIFEST.tsv")
    rows = parse_manifest(manifest)
    if sorted(data) != sorted(EXPECTED):
        raise Refused("the tar does not hold exactly the four expected files")
    for n in EXPECTED:
        r, s = rows[n], sha(data[n])
        if len(data[n]) != r["size"] or s != r["sha256"]:
            raise Refused(f"{n}: size or sha256 differs from the remote manifest")
        if s != pins[n]:
            raise Refused(f"{n}: sha256 {s} is not its committed pin {pins[n]}")
        if r["atime_before"] != r["atime_after"]:
            raise Refused(f"{n}: atime moved on the cluster")
    final = os.path.join(out, "data")
    if os.path.lexists(final):
        raise Refused("OUT_DIR/data exists")
    tmp = os.path.join(out, f"data.partial-{os.getpid()}")
    os.mkdir(tmp)
    for d in ("3d", "4d", "f", "f/new"):
        os.mkdir(os.path.join(tmp, d))
    for n in EXPECTED:
        with open(os.path.join(tmp, n), "xb") as f:
            f.write(data[n])
    with open(os.path.join(out, "MANIFEST.tsv"), "xb") as f:
        f.write(manifest)
    with open(os.path.join(out, "SHA256SUMS"), "x") as f:
        f.writelines(f"{rows[n]['sha256']}  data/{n}\n" for n in sorted(EXPECTED))
    if os.path.lexists(final):
        raise Refused("OUT_DIR/data appeared during the write")
    os.rename(tmp, final)
    return EXPECTED


def main(argv) -> int:
    if len(argv) != 2:
        print("VERIFY-REFUSED: usage: re1f_verify.py OUT_DIR")
        return 9
    try:
        n = check(argv[1])
    except Exception as e:  # every refusal, expected or not, is exit 9 with nothing reported OK
        print(f"VERIFY-REFUSED: {type(e).__name__}: {e}")
        return 9
    print(f"VERIFY OK {len(n)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
