"""Build the removal list and its config from the fetched, committed manifest receipt (local; no NERSC).

Input: the manifest fetch's extracted out/ (every file checked against its SHA256SUMS, which must list every file) and
the manifest package's config.json (for each item's prefix). Only items whose summary verdict is ELIGIBLE, with an empty
problems file, go on the list; every other item is named in the config's "excluded" with its verdict and problem count.

For each listed item, every scratch entry from <item>.entries.tsv becomes one line of removal-list.tsv:

    item <TAB> kind <TAB> rel <TAB> size <TAB> mtime_ns <TAB> value

where rel is the key below the item's prefix, kind is f, l or d, and value is the sha256 (f), the link target (l) or
"-" (d). A file's scratch digest must equal its CFS digest; a link's CFS counterpart must be a link with the same
target; a directory's must be a directory. Any other entry kind, a missing digest, or counts that differ from
summary.json refuse.

The fetched out/SHA256SUMS must hash to SUMS_SHA256, the digest of the committed receipt's copy, so the large files
that stay out of git are the ones the receipt pins.

usage: python3 -I -B build_removal_list.py MANIFEST_OUT MANIFEST_CONFIG SUMS_SHA256 DEST_DIR
    writes DEST_DIR/removal-list.tsv, DEST_DIR/removal-list.tsv.gz (gzip level 9, mtime 0, no name) and
    DEST_DIR/removal-config.json; none may exist
"""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

HEX = re.compile(r"^[0-9a-f]{64}$")
SCHEMA = "ibucovf-removal-1"


class Refuse(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def text(p: Path) -> str:
    t = p.read_bytes().decode("utf-8", "surrogateescape")
    if t and not t.endswith("\n"):
        raise Refuse(f"{p.name} does not end with a newline")
    return t


def lines(p: Path) -> list:
    t = text(p)
    return t.split("\n")[:-1] if t else []


def verify_sums(out: Path) -> str:
    sums = out / "SHA256SUMS"
    listed = {}
    for ln in lines(sums):
        h, sep, n = ln[:64], ln[64:66], ln[66:]
        if not HEX.match(h) or sep != "  " or not n or "/" in n or n in listed:
            raise Refuse(f"a bad SHA256SUMS line: {ln[:120]!r}")
        listed[n] = h
    present = {p.name for p in out.iterdir()} - {"SHA256SUMS"}
    if set(listed) != present:
        raise Refuse(f"SHA256SUMS lists {sorted(set(listed) ^ present)[:5]} differently from the directory")
    for n, h in listed.items():
        p = out / n
        if p.is_symlink() or not p.is_file() or sha(p.read_bytes()) != h:
            raise Refuse(f"{n} does not match SHA256SUMS")
    return sha(sums.read_bytes())


def entries(p: Path) -> dict:
    out = {}
    for ln in lines(p):
        f = ln.split("\t")
        if len(f) != 5 or f[0] not in ("f", "l", "d", "o") or f[1] in out:
            raise Refuse(f"a bad entries line in {p.name}: {ln[:120]!r}")
        out[f[1]] = (f[0], int(f[2]), int(f[3]), f[4])
    return out


def digests(p: Path) -> dict:
    out = {}
    for ln in lines(p):
        h, sep, k = ln[:64], ln[64:66], ln[66:]
        if not HEX.match(h) or sep != "  " or not k or k in out:
            raise Refuse(f"a bad digest line in {p.name}: {ln[:120]!r}")
        out[k] = h
    return out


def build(out: Path, mcfg_path: Path, sums_sha: str):
    receipt = verify_sums(out)
    if receipt != sums_sha:
        raise Refuse(f"out/SHA256SUMS is {receipt}, not the committed receipt's {sums_sha}")
    sbytes = (out / "summary.json").read_bytes()
    summary = json.loads(sbytes)["items"]
    mcfg = {it["name"]: it for it in json.loads(mcfg_path.read_bytes())["items"]}
    if [s["item"] for s in summary] != list(mcfg):
        raise Refuse("summary.json's items are not the manifest config's, in order")
    rows, items, excluded = [], [], []
    for s in summary:
        name, pre = s["item"], mcfg[s["item"]]["prefix"]
        probs = lines(out / f"{name}.problems.tsv")
        if s["verdict"] != "ELIGIBLE" or probs or s["problems"] != 0:
            excluded.append({"name": name, "verdict": s["verdict"], "problems": s["problems"],
                             "problems_lines": len(probs)})
            continue
        if s["src_dir"] != mcfg[name]["src_dir"] or s["cfs_dir"] != mcfg[name]["cfs_dir"]:
            raise Refuse(f"{name}: summary.json's directories differ from the manifest config")
        scr, cfs = entries(out / f"{name}.entries.tsv"), entries(out / f"{name}.cfs.entries.tsv")
        sd, cd = digests(out / f"{name}.scratch.sha256"), digests(out / f"{name}.cfs.sha256")
        mine = []
        for key in sorted(scr, key=lambda k: k.encode("utf-8", "surrogateescape")):
            kind, size, mt, target = scr[key]
            if not key.startswith(pre) or len(key) == len(pre):
                raise Refuse(f"{name}: key {key[:120]!r} is not below the prefix {pre!r}")
            rel = key[len(pre):]
            c = cfs.get(key)
            if kind == "f":
                if key not in sd or sd[key] != cd.get(key) or c is None or c[0] != "f":
                    raise Refuse(f"{name}: {key[:120]!r} has no equal scratch and CFS digest")
                value = sd[key]
            elif kind == "l":
                if c is None or c[0] != "l" or c[3] != target or not target:
                    raise Refuse(f"{name}: {key[:120]!r} has no equal CFS link")
                value = target
            elif kind == "d":
                if c is None or c[0] != "d":
                    raise Refuse(f"{name}: {key[:120]!r} is not a directory on CFS")
                value = "-"
            else:
                raise Refuse(f"{name}: {key[:120]!r} is neither a file, a link nor a directory")
            mine.append((kind, rel, size, mt, value))
        got = tuple(sum(1 for m in mine if m[0] == k) for k in ("f", "l", "d"))
        if got != (s["regular"], s["links"], s["dirs"]) or s["other"] != 0:
            raise Refuse(f"{name}: counts {got} differ from summary.json")
        rows += [f"{name}\t{k}\t{rel}\t{size}\t{mt}\t{v}\n" for k, rel, size, mt, v in mine]
        items.append({"name": name, "src_dir": s["src_dir"], "cfs_dir": s["cfs_dir"], "prefix": pre,
                      "files": got[0], "links": got[1], "dirs": got[2], "bytes": s["bytes"]})
    if not items:
        raise Refuse("no ELIGIBLE item")
    lbytes = "".join(rows).encode("utf-8", "surrogateescape")
    gz = gzip_bytes(lbytes)
    cfg = {"schema": SCHEMA, "list_sha256": sha(lbytes), "list_gz_sha256": sha(gz), "summary_sha256": sha(sbytes),
           "manifest_sums_sha256": receipt, "items": items, "excluded": excluded}
    return lbytes, gz, (json.dumps(cfg, indent=1, sort_keys=True) + "\n").encode()


def gzip_bytes(b: bytes) -> bytes:
    """Deterministic: level 9, mtime 0, no file name."""
    return gzip.compress(b, compresslevel=9, mtime=0)


def main(argv) -> int:
    if len(argv) != 4 or not HEX.match(argv[2]):
        print("REFUSED: usage: build_removal_list.py MANIFEST_OUT MANIFEST_CONFIG SUMS_SHA256 DEST_DIR")
        return 2
    dest = Path(argv[3])
    try:
        lbytes, gz, cbytes = build(Path(argv[0]), Path(argv[1]), argv[2])
        with open(dest / "removal-list.tsv", "xb") as f:
            f.write(lbytes)
        with open(dest / "removal-list.tsv.gz", "xb") as f:
            f.write(gz)
        with open(dest / "removal-config.json", "xb") as f:
            f.write(cbytes)
    except (Refuse, OSError, ValueError, KeyError) as e:
        print(f"REFUSED: {e}")
        return 7
    cfg = json.loads(cbytes)
    for it in cfg["items"]:
        print(f"LISTED {it['name']}: {it['files']} files, {it['links']} links, {it['dirs']} dirs, {it['bytes']} bytes")
    for x in cfg["excluded"]:
        print(f"EXCLUDED {x['name']}: {x['verdict']}, {x['problems']} problems")
    print(f"list sha256 {cfg['list_sha256']}, gz sha256 {cfg['list_gz_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
