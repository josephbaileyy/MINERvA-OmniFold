"""A3R16 local verifier: unpack and check the fetched tar (laptop only; reads nothing on the cluster).

usage: python3 -I -B a3r16_verify.py OUT_DIR PINS_JSON

OUT_DIR holds fetch.tar (from a3r16_fetch.sh). PINS_JSON is the committed a3_rounding_shifts.json, whose "inputs" map
each of the 103 absolute pscratch paths to its sha256 and bytes (pinned on 2026-11-09).

Checks, in order: every member is a regular file named once and expected; MANIFEST.tsv is present (the remote side
finished) and names exactly the 103; each member's size and sha256 equal the manifest's and the pin's; the manifest
records atime unchanged across each read. Only then writes OUT_DIR/data/<name> (exclusive creates; OUT_DIR/data must
not exist; the layout A3's producer lines read), OUT_DIR/MANIFEST.tsv and OUT_DIR/SHA256SUMS. Prints "VERIFY OK 103" and exits 0 only if every check passes;
any failure prints "VERIFY-REFUSED: ..." and exits 9.
"""
import hashlib
import json
import os
import sys
import tarfile

PREFIX = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"
EXPECTED = (["data_R_upcast.npz", "data_R_jitteredge1.npz", "data_R_jitteredge2.npz"]
            + [f"boot/boot_b{b}.npz" for b in range(1, 101)])
EXPECTED_SET = set(EXPECTED)
HEADER = "name\tsize\tsha256\tatime_ns_before\tatime_ns_after\tmtime_ns"


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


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
        raise Refused("MANIFEST names are not the expected 103")
    return rows


def load_pins(path: str) -> dict:
    inputs = json.load(open(path))["inputs"]
    pins = {}
    for n in EXPECTED:
        v = inputs.get(PREFIX + n)
        if v is None:
            raise Refused(f"the pins file has no entry for {PREFIX + n}")
        pins[n] = (v["sha256"], int(v["bytes"]))
    if len(inputs) != len(EXPECTED):
        raise Refused(f"the pins file has {len(inputs)} inputs, not {len(EXPECTED)}")
    return pins


def check(out: str, pins_json: str) -> list:
    pins = load_pins(pins_json)
    data = read_tar(os.path.join(out, "fetch.tar"))
    if "MANIFEST.tsv" not in data:
        raise Refused("no MANIFEST.tsv: the remote side did not finish")
    manifest = data.pop("MANIFEST.tsv")
    rows = parse_manifest(manifest)
    if sorted(data) != sorted(EXPECTED):
        raise Refused("the tar does not hold exactly the 103 expected files")
    for n in EXPECTED:
        r, s = rows[n], sha(data[n])
        if len(data[n]) != r["size"] or s != r["sha256"]:
            raise Refused(f"{n}: size or sha256 differs from the remote manifest")
        if (s, len(data[n])) != pins[n]:
            raise Refused(f"{n}: sha256 or size differs from its 2026-11-09 pin")
        if r["atime_before"] != r["atime_after"]:
            raise Refused(f"{n}: atime moved on the cluster")
    files = os.path.join(out, "data")
    os.mkdir(files)
    os.mkdir(os.path.join(files, "boot"))
    for n in EXPECTED:
        with open(os.path.join(files, n), "xb") as f:
            f.write(data[n])
    with open(os.path.join(out, "MANIFEST.tsv"), "xb") as f:
        f.write(manifest)
    with open(os.path.join(out, "SHA256SUMS"), "x") as f:
        f.writelines(f"{rows[n]['sha256']}  data/{n}\n" for n in sorted(EXPECTED))
    return EXPECTED


def main(argv) -> int:
    if len(argv) != 3:
        print("VERIFY-REFUSED: usage: a3r16_verify.py OUT_DIR PINS_JSON")
        return 9
    try:
        n = check(argv[1], argv[2])
    except (Refused, OSError, ValueError, KeyError, tarfile.TarError, json.JSONDecodeError) as e:
        print(f"VERIFY-REFUSED: {type(e).__name__}: {e}")
        return 9
    print(f"VERIFY OK {len(n)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
