#!/usr/bin/env python3
"""IBUCOV-F close-out, step 3, PHASE 1: the literal-path removal manifest and the held list, from committed records.

    python3 -I -B make_removal_manifest.py            # write the four outputs (refuses to overwrite)
    python3 -I -B make_removal_manifest.py --check    # regenerate in memory; refuse unless the committed outputs equal it

The director's ruling (2026-12-07): phase 1 removes only what has a recorded copy elsewhere, so nothing is lost.
- the 12 stage files staged from CFS (stage/laterals/ x 10, runEventLoopOmniFold_MEFHC.root, runEventLoopMC_MEFHC.root),
  each only if a committed record holds its CFS source path and the stager's sha256 on one line (STAGE_RECORDS); a
  file without that equality moves to the held list;
- deploy/ whole: kept-deploy.tsv must list exactly the listing's deploy/.git files and links (the work tree matched
  git at 6eff18d0 by name, kind and size; see KEPT-ELSEWHERE.md (c));
- the output and job files kept-outputs.tsv marks "matched" (a committed file of the same name and size).
Every other listed path is held, with one reason per row. A directory is in the manifest only if every listed path
under it is; otherwise it is held ("holds a held path"), and so is the root.

Every input file is pinned by sha256 (PINS). Rows: ``kind<TAB>size<TAB>relative path``, files and links by path,
then directories deepest first (no root row while anything is held).

Outputs, next to this script:
- ``REMOVAL-MANIFEST.tsv``;
- ``HELD.tsv``: ``kind<TAB>size<TAB>relative path<TAB>reason``, every listed path not in the manifest, and the root;
- ``REMOVAL-TOTALS.txt``: the input pins, both sha256s, counts and bytes;
- ``ibucovf_run2_remove_payload.py``: ``ibucovf_run2_remove.py`` with the manifest and the held list filled in.
"""
import base64
import hashlib
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "..", "..", "..")
ROOT = "/pscratch/sd/j/josephrb/ibucov-f-run2"
RAW = os.path.join(HERE, "..", "..", "receipts", "connects-20261207", "run2-list-20261207T131558Z", "raw.tsv")
STAGED = os.path.join(HERE, "..", "..", "receipts", "connects-20261202", "stage-20261202T130521Z", "staged.txt")
CFS_STAGING = os.path.join(FD, "receipts-cov2d", "staging", "manifest.tsv")
IBUB_LOG = os.path.join(FD, "receipts-ibub", "connect", "run-61924744", "connect-run.log.txt")
KEPT_OUTPUTS = os.path.join(HERE, "kept-outputs.tsv")
KEPT_DEPLOY = os.path.join(HERE, "kept-deploy.tsv")
PINS = {
    RAW: "d03e5ade683866d52f7f69db86b238eb58c765c09161e887af3b706253ca6caa",
    STAGED: "9a8d2ac2312df6bac04a1f8a9e83c2de9b848021c3eb4b7da46242db9d0cfb29",
    CFS_STAGING: "55481aba72cbb82aa1c12357875eee200312ce513b36efc9a2d300e5e6e96933",
    IBUB_LOG: "467271c72ad19e11938f626ac8d7412f0f02bfdc121bf4501c9b216baa43210a",
    KEPT_OUTPUTS: "9bd3f4b55e278bc3512fe0099c0a93dea5339feed520392c2af8b61ccb331692",
    KEPT_DEPLOY: "1220a83037ee73f2e018b1eccff66b68dca03bd010c9769510fea7e5caed504f",
}
LATERALS = ["stage/laterals/runEventLoopOmniFold_5D_MEFHC_active_%s_%d.root" % (b, e)
            for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")
            for e in (0, 1)]
STAGE_RECORDS = {**{p: CFS_STAGING for p in LATERALS},
                 "stage/runEventLoopOmniFold_MEFHC.root": CFS_STAGING,
                 "stage/runEventLoopMC_MEFHC.root": IBUB_LOG}
HELD_STAGE = {
    "stage/runEventLoopOmniFold_MEFHC_universes_full.root":
        "the only second copy of the protected original (staged sha256 220c479e...). It stays until a copy of those "
        "bytes on the project disk has been made and checked; the plan approved on 2026-12-07 is to make that copy "
        "from this file, so that the protected original is not opened.",
    "stage/g2r_map.npz":
        "its source is said to be on tape in cov2d's protected-stream archive, but no committed record of that "
        "member's sha256 equal to the staged one was found; held until one is shown",
    "stage/g2r_map_uni-staged.npz":
        "generated here (remap.txt:1); no kept copy; cov2d will put it on tape from this copy; held until that job ends",
    "stage/data_5721000.root": "no kept copy; cov2d will put it on tape from this copy; held until that job ends",
    "stage/data_5731000.root": "no kept copy; cov2d will put it on tape from this copy; held until that job ends",
    "stage/libRooUnfold.so": "no kept copy; cov2d will put it on tape from this copy; held until that job ends",
    "stage/flux_integral_universes_MEFHC.root":
        "no kept copy; cov2d will put it on tape from this copy; held until that job ends",
}
TEMPLATE = os.path.join(HERE, "ibucovf_run2_remove.py")
OUTS = ("REMOVAL-MANIFEST.tsv", "HELD.tsv", "REMOVAL-TOTALS.txt", "ibucovf_run2_remove_payload.py")


def read(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if hashlib.sha256(data).hexdigest() != PINS[path]:
        raise SystemExit("REFUSED: %s is not its pinned sha256" % os.path.relpath(path, HERE))
    return data


def lines(data):
    text = data.decode("utf-8")
    return text[:-1].split("\n") if text.endswith("\n") else text.split("\n")


def parse(data):
    """The listing's E rows as {relative path: (kind, size)}."""
    ls = lines(data)
    if not ls or ls[0].split("\t")[:2] != ["ROOT", ROOT]:
        raise SystemExit("REFUSED: the first line is not this root's ROOT line")
    end = ls[-1].split("\t")
    if len(end) != 6 or end[0] != "END" or end[3] != "0" or end[4] != "0":
        raise SystemExit("REFUSED: the END line is not one with 0 errors and 0 xdev")
    rows = {}
    for i, line in enumerate(ls[1:-1], 2):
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
    if not end[1].isdigit() or len(rows) != int(end[1]):
        raise SystemExit("REFUSED: the E rows are not the END line's entry count")
    return rows


def ancestors(rel):
    parts = rel.split("/")
    return ["/".join(parts[:k]) for k in range(1, len(parts))]


def select(rows, staged, records, kept_outputs, kept_deploy):
    """(the phase-1 files and links, {held file or link: reason}).

    staged: the stager's lines; records: {record path: its lines}; kept_outputs, kept_deploy: the TSVs' lines."""
    st = {}
    for line in staged:
        f = line.split("\t")
        if len(f) != 5 or f[0] != "STAGED" or not f[2].startswith(ROOT + "/"):
            raise SystemExit("REFUSED: a staged.txt line is not a STAGED row under the root")
        st[f[2][len(ROOT) + 1:]] = (f[1], f[3], f[4])
    leaves = {r for r, (k, _) in rows.items() if k in ("f", "l")}
    keep, held = set(), {}
    for p, rec in STAGE_RECORDS.items():
        src, sha, size = st.get(p, ("", "", ""))
        ok = (rows.get(p) == ("f", int(size or -1)) and src.startswith("/global/cfs/")
              and any(src in l and sha in l for l in records[rec]))
        if ok:
            keep.add(p)
        else:
            held[p] = "no committed record of its CFS source with the staged sha256"
    for p, why in HELD_STAGE.items():
        if p not in leaves:
            raise SystemExit(f"REFUSED: the held stage file {p} is not listed")
        held[p] = why
    hdr, *body = kept_outputs
    if hdr.split("\t")[:3] != ["path", "listed_bytes", "status"]:
        raise SystemExit("REFUSED: kept-outputs.tsv has another header")
    for line in body:
        f = line.split("\t")
        if f[0] not in leaves or rows[f[0]][1] != int(f[1]):
            raise SystemExit(f"REFUSED: kept-outputs.tsv names {f[0]}, which is not a listed file of that size")
        if f[2] == "matched":
            keep.add(f[0])
        else:
            held[f[0]] = "no committed copy (%s); for the rescue fetch after phase 1" % f[2]
    hdr, *body = kept_deploy
    gitset = {"deploy/" + l.split("\t")[0] for l in body}
    listed_git = {r for r in leaves if r.startswith("deploy/.git/")}
    if hdr.split("\t")[:4] != ["path", "kind", "listed_bytes", "status"] or gitset != listed_git or any(
            l.split("\t")[3] != "the deploy clone's .git (not a work-tree file)" for l in body):
        raise SystemExit("REFUSED: kept-deploy.tsv is not exactly the listing's deploy/.git files and links")
    keep.update(r for r in leaves if r.startswith("deploy/"))
    rest = leaves - keep - set(held)
    if rest:
        raise SystemExit(f"REFUSED: {len(rest)} listed files or links are neither kept nor held, e.g. {min(rest)}")
    if keep & set(held):
        raise SystemExit("REFUSED: a path is both in phase 1 and held")
    return keep, held


def build(rows, keep, held):
    """(manifest bytes, held bytes, counts) for phase-1 leaves keep and held reasons."""
    for r in keep:
        if rows.get(r, ("",))[0] not in ("f", "l"):
            raise SystemExit(f"REFUSED: {r} is not a listed file or link")
        for a in ancestors(r):
            if rows.get(a, ("",))[0] != "d":
                raise SystemExit(f"REFUSED: {r} has an ancestor {a} that is not a listed directory")
    blocked = set()
    for h in held:
        if h not in rows:
            raise SystemExit(f"REFUSED: the held path {h} is not listed")
        blocked.update(ancestors(h))
    dirs = sorted((r for r, (k, _) in rows.items() if k == "d" and r not in blocked),
                  key=lambda r: (-r.count("/"), r))
    order = sorted(keep) + dirs
    pos = {r: i for i, r in enumerate(order)}
    for r in order:
        for a in ancestors(r):
            if a in pos and pos[a] < pos[r]:
                raise SystemExit(f"REFUSED: directory {a} comes before its descendant {r}")
    mlines = [f"{rows[r][0]}\t{rows[r][1]}\t{r}" for r in order]
    with_root = len(order) == len(rows)
    hrows = [(r, held[r]) for r in sorted(held)]
    hrows += [(d, "holds a held path") for d in sorted(r for r, (k, _) in rows.items() if k == "d" and r in blocked)]
    if with_root:
        mlines.append("d\t0\t.")
    hlines = [f"{rows[r][0]}\t{rows[r][1]}\t{r}\t{why}" for r, why in hrows]
    if not with_root:
        hlines.append("d\t0\t.\tthe root: holds a held path")
    inm = set(order)
    inh = {r for r, _ in hrows}
    if inm & inh or (inm | inh) != set(rows):
        raise SystemExit("REFUSED: the manifest and the held list do not split the listing exactly")
    mdata = ("\n".join(mlines) + "\n").encode("utf-8")
    hdata = ("\n".join(hlines) + "\n").encode("utf-8") if hlines else b""
    n = {k: sum(1 for r in order if rows[r][0] == k) for k in "fld"}
    b = {k: sum(rows[r][1] for r in order if rows[r][0] == k) for k in "fl"}
    hn = {k: sum(1 for r in inh if rows[r][0] == k) for k in "fld"}
    hb = sum(rows[r][1] for r in inh if rows[r][0] == "f")
    return mdata, hdata, {"rows": len(mlines), "n": n, "b": b, "hn": hn, "hb": hb, "root": with_root}


def payload(mdata, hdata, template):
    for ph in ('"__MANIFEST_SHA256__"', '"__MANIFEST_B64__"', '"__HELD_SHA256__"', '"__HELD_B64__"'):
        if template.count(ph) != 1:
            raise SystemExit(f"REFUSED: the template does not hold {ph} once")
    def b64(d):
        return base64.b64encode(zlib.compress(d, 9)).decode("ascii")
    return (template.replace('"__MANIFEST_SHA256__"', '"%s"' % hashlib.sha256(mdata).hexdigest())
            .replace('"__MANIFEST_B64__"', '"%s"' % b64(mdata))
            .replace('"__HELD_SHA256__"', '"%s"' % hashlib.sha256(hdata).hexdigest())
            .replace('"__HELD_B64__"', '"%s"' % b64(hdata)))


def generate():
    rows = parse(read(RAW))
    keep, held = select(rows, lines(read(STAGED)), {CFS_STAGING: lines(read(CFS_STAGING)),
                                                    IBUB_LOG: lines(read(IBUB_LOG))},
                        lines(read(KEPT_OUTPUTS)), lines(read(KEPT_DEPLOY)))
    mdata, hdata, c = build(rows, keep, held)
    totals = "\n".join(
        [f"input\t{os.path.relpath(p, HERE)}\t{s}" for p, s in PINS.items()] + [
            f"manifest\tREMOVAL-MANIFEST.tsv\t{hashlib.sha256(mdata).hexdigest()}",
            f"held\tHELD.tsv\t{hashlib.sha256(hdata).hexdigest()}",
            f"manifest rows\t{c['rows']}",
            f"manifest files\t{c['n']['f']}\t{c['b']['f']} B",
            f"manifest symlinks\t{c['n']['l']}\t{c['b']['l']} B (link sizes)",
            f"manifest directories\t{c['n']['d']}",
            f"freed\t{c['b']['f'] + c['b']['l']} B",
            f"root\t{'last row' if c['root'] else 'held'}",
            f"held rows\t{c['hn']['f'] + c['hn']['l'] + c['hn']['d'] + (0 if c['root'] else 1)} (files {c['hn']['f']}, "
            f"symlinks {c['hn']['l']}, directories {c['hn']['d']}{'' if c['root'] else ', and the root'})",
            f"held file bytes\t{c['hb']} B",
            f"listed\t{len(rows)} entries"]) + "\n"
    with open(TEMPLATE, encoding="utf-8") as fh:
        pay = payload(mdata, hdata, fh.read())
    return {OUTS[0]: mdata, OUTS[1]: hdata, OUTS[2]: totals.encode("utf-8"), OUTS[3]: pay.encode("utf-8")}


def main(argv):
    outs = generate()
    if argv == ["--check"]:
        for name, want in outs.items():
            with open(os.path.join(HERE, name), "rb") as fh:
                if fh.read() != want:
                    raise SystemExit(f"REFUSED: {name} is not what the generator writes")
        print("CHECK OK: the four outputs equal the generator's")
        return 0
    if argv:
        raise SystemExit("REFUSED: usage: make_removal_manifest.py [--check]")
    for name, want in outs.items():
        with open(os.path.join(HERE, name), "xb") as fh:
            fh.write(want)
    print(outs[OUTS[2]].decode("utf-8"), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
