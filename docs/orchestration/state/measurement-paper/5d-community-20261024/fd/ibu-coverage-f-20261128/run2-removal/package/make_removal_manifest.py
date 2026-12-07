#!/usr/bin/env python3
"""IBUCOV-F close-out, step 3: the literal-path removal manifest, generated from the committed run-2 listing.

    python3 -I -B make_removal_manifest.py            # write the three outputs (refuses to overwrite)
    python3 -I -B make_removal_manifest.py --check    # regenerate in memory; refuse unless the committed outputs equal it

Input: ``../../receipts/connects-20261207/run2-list-20261207T131558Z/raw.tsv``, refused unless its sha256 is RAW_SHA256.
It refuses unless the listing's END line has 0 errors and 0 xdev, every E row is raw-encoded, of kind d, f or l, and
strictly under ROOT, and no path repeats.

Rows (``kind<TAB>size<TAB>relative path``, size as listed):
1. every file and symlink, sorted by path;
2. every directory, deepest first, then by path;
3. the root, ``.``, last.

HOLD names the paths held back until the director rules. A held path must be a listed file. It, each of its ancestor
directories, and the root are left out (an rmdir of a non-empty directory would fail).

Outputs, next to this script:
- ``REMOVAL-MANIFEST.tsv`` (the rows);
- ``REMOVAL-TOTALS.txt`` (the input and manifest sha256, counts and bytes by kind, the held paths);
- ``ibucovf_run2_remove_payload.py``: ``ibucovf_run2_remove.py`` with its two placeholders filled by the manifest's
  sha256 and its zlib+base64 bytes. The payload is the program the driver sends.
"""
import base64
import hashlib
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "..", "receipts", "connects-20261207", "run2-list-20261207T131558Z", "raw.tsv")
RAW_SHA256 = "d03e5ade683866d52f7f69db86b238eb58c765c09161e887af3b706253ca6caa"
ROOT = "/pscratch/sd/j/josephrb/ibucov-f-run2"
HOLD = ("stage/g2r_map_uni-staged.npz",)
TEMPLATE = os.path.join(HERE, "ibucovf_run2_remove.py")
OUTS = ("REMOVAL-MANIFEST.tsv", "REMOVAL-TOTALS.txt", "ibucovf_run2_remove_payload.py")


def parse(data):
    """The listing's E rows as {relative path: (kind, size)}."""
    if hashlib.sha256(data).hexdigest() != RAW_SHA256:
        raise SystemExit("REFUSED: raw.tsv is not its pinned sha256")
    lines = data.decode("utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[0].split("\t")[:2] != ["ROOT", ROOT]:
        raise SystemExit("REFUSED: the first line is not this root's ROOT line")
    end = lines[-1].split("\t")
    if len(end) != 6 or end[0] != "END" or end[3] != "0" or end[4] != "0":
        raise SystemExit("REFUSED: the END line is not one with 0 errors and 0 xdev")
    rows = {}
    for i, line in enumerate(lines[1:-1], 2):
        f = line.split("\t")
        if f[0] != "E" or len(f) not in (7, 9):
            raise SystemExit(f"REFUSED: raw.tsv line {i} is not an E row")
        kind, size, enc, path = f[1], f[2], f[5], f[6]
        if kind not in ("d", "f", "l") or not size.isdigit() or enc != "raw":
            raise SystemExit(f"REFUSED: raw.tsv line {i}: kind {kind!r}, size {size!r}, enc {enc!r}")
        if not path.startswith(ROOT + "/"):
            raise SystemExit(f"REFUSED: raw.tsv line {i} is not under the root")
        rel = path[len(ROOT) + 1:]
        if any(p in ("", ".", "..") for p in rel.split("/")) or "\t" in rel:
            raise SystemExit(f"REFUSED: raw.tsv line {i} is not a plain path")
        if rel in rows:
            raise SystemExit(f"REFUSED: raw.tsv line {i} repeats a path")
        rows[rel] = (kind, int(size))
    if len(rows) != int(end[1]):
        raise SystemExit("REFUSED: the E rows are not the END line's entry count")
    return rows


def ancestors(rel):
    parts = rel.split("/")
    return ["/".join(parts[:k]) for k in range(1, len(parts))]


def build(rows, hold=HOLD):
    """(manifest bytes, totals text) for the listing rows with the held paths left out."""
    out = set()
    for h in hold:
        if rows.get(h, ("",))[0] != "f":
            raise SystemExit(f"REFUSED: the held path {h} is not a listed file")
        out.add(h)
        out.update(ancestors(h))
    keep = {r: v for r, v in rows.items() if r not in out}
    for r in keep:
        for a in ancestors(r):
            if rows.get(a, ("",))[0] != "d":
                raise SystemExit(f"REFUSED: {r} has an ancestor {a} that is not a listed directory")
    leaves = sorted(r for r, (k, _) in keep.items() if k in ("f", "l"))
    dirs = sorted((r for r, (k, _) in keep.items() if k == "d"), key=lambda r: (-r.count("/"), r))
    order = leaves + dirs
    lines = [f"{keep[r][0]}\t{keep[r][1]}\t{r}" for r in order]
    with_root = not hold
    if with_root:
        lines.append("d\t0\t.")
    pos = {r: i for i, r in enumerate(order)}
    for r in order:
        for a in ancestors(r):
            if a in pos and pos[a] < pos[r]:
                raise SystemExit(f"REFUSED: directory {a} comes before its descendant {r}")
    data = ("\n".join(lines) + "\n").encode("utf-8")
    n = {k: sum(1 for r in order if keep[r][0] == k) for k in "fld"}
    b = {k: sum(keep[r][1] for r in order if keep[r][0] == k) for k in "fl"}
    totals = "\n".join([
        f"input\t{os.path.relpath(RAW, HERE)}\t{RAW_SHA256}",
        f"manifest\tREMOVAL-MANIFEST.tsv\t{hashlib.sha256(data).hexdigest()}",
        f"rows\t{len(lines)}",
        f"files\t{n['f']}\t{b['f']} B",
        f"symlinks\t{n['l']}\t{b['l']} B (link sizes)",
        f"directories\t{n['d']}",
        f"root\t{'last row' if with_root else 'not in the manifest (a path is held)'}",
        *[f"held\t{h}\t{rows[h][1]} B; with ancestors {', '.join(ancestors(h)) or '(none)'} and the root" for h in hold],
        f"listed\t{len(rows)} entries; left out {len(rows) - len(order)}",
    ]) + "\n"
    return data, totals


def payload(data, template):
    for ph in ('"__MANIFEST_SHA256__"', '"__MANIFEST_B64__"'):
        if template.count(ph) != 1:
            raise SystemExit(f"REFUSED: the template does not hold {ph} once")
    b64 = base64.b64encode(zlib.compress(data, 9)).decode("ascii")
    return (template.replace('"__MANIFEST_SHA256__"', '"%s"' % hashlib.sha256(data).hexdigest())
            .replace('"__MANIFEST_B64__"', '"%s"' % b64))


def generate():
    with open(RAW, "rb") as fh:
        rows = parse(fh.read())
    data, totals = build(rows)
    with open(TEMPLATE, encoding="utf-8") as fh:
        pay = payload(data, fh.read())
    return {OUTS[0]: data, OUTS[1]: totals.encode("utf-8"), OUTS[2]: pay.encode("utf-8")}


def main(argv):
    outs = generate()
    if argv == ["--check"]:
        for name, want in outs.items():
            with open(os.path.join(HERE, name), "rb") as fh:
                if fh.read() != want:
                    raise SystemExit(f"REFUSED: {name} is not what the generator writes")
        print("CHECK OK: the three outputs equal the generator's")
        return 0
    if argv:
        raise SystemExit("REFUSED: usage: make_removal_manifest.py [--check]")
    for name, want in outs.items():
        with open(os.path.join(HERE, name), "xb") as fh:
            fh.write(want)
    print(outs[OUTS[1]].decode("utf-8"), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
