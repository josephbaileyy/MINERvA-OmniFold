#!/usr/bin/env python3
"""F0 stage tables (eav139, 2026-12-13): what the F0 rows 1-4 DEF 135 reproduction reads, and where from.

    python3 -I make_f0_stage_table.py --repo <checkout> --commit <sha> [--out DIR] [--check]

Every value is read by `git show <commit>:<path>` from a committed record named in R below; nothing is typed.

THE SPLIT. The direct inputs of the three F0 writers (s5n_pseudo, pvl_unfold, s5p_nullexp) are the rows of
ensemble-inputs-inventory-20261207/INPUTS.tsv for those classes. Each absolute path is matched against cov2d's 36
protected paths (prot.txt, sha256 9de02274, matched by path prefix in both directions). The protected ones must be
EXACTLY: the 701 bank_sweep_5d_bkgaware files, the 24 s5p-20260926/bank_detector files, of_inputs_5d.npz and the
s5c p2 bkg_dump.npz. They are staged to ROOT and read only there. Every other pscratch path is read in place
(f0-inplace.tsv; the connect lstats each one for its purge age). Repo paths are read from the checkout.

THE PINS, cross-checked (any disagreement refuses):
- bank (701): the 12-08 staging table's bank rows (name, size, sha256, pinned|listed), which are what
  stage_bank_dtn.py embeds; each sha256 equal to INPUTS.tsv and to the sf1 manifest 3a50f502; each pinned row's
  sha256 and size equal to pins.json 5adcd576; each row's size and sha256 equal to the 12-08 run's c.out RECEIPT of
  the staged copy (ensemble-stage-20261208/bank/<name>).
- bank_detector (24, tar B'): the 12-08 table's B' rows for those names (member, sha256, size); each equal to
  pins.json, to INPUTS.tsv and to the c.out RECEIPT of the 12-08 copy.
- inputs (2, tar shared_inputs): the 12-08 table's shared rows; each sha256 equal to INPUTS.tsv and to its c.out
  RECEIPT, and its size equal to the RECEIPT's.
- the tars: B' path, bytes and stream sha256 from its protected-stream hpss-stdout.txt, whose read-back line must say
  that sha256 EQUAL; its path and bytes equal the 12-08 table's record (which holds no sha256). shared_inputs: path
  and bytes from the 12-08 table, which hsi-ls-after.txt must list at that size; md5 from its hashcreate log.
- f0b (222, tar f0b.tar): the rows 1-4 references (C-BIND's --reference), SHA256SUMS.f0b lines 1-142 and
  8466-8545 as ENSEMBLE-DECLARATION.md gives them (rows 2, 3, 1 and 4); each member's sha256 from that line, its size
  from htar's verify line in htar-f0b.log.txt. f0b.tar's path and bytes come from the 12-08 table; hsi-ls-after.txt
  AND archive.log.txt (its listing at line 130) must each list it once, under its directory, at that size; md5 from
  hashcreate-f0b.log.txt. None of the 222 originals or destinations is (under) a protected path, and none is also an
  F0 direct input (f0b_clear). They land at ROOT/f0b/<path below /pscratch/sd/j/josephrb/>.
- counts: 760 absolute F0 inputs, 727 protected, 33 in place, 222 references; the 12-08 tape rows name each
  original once. B' has no md5 value on record, so its md5 is null (stage_tape_f0.py: md5 optional when the stream
  sha256 is pinned).

OUTPUT (DIR, default tables/ next to this file): f0-stage-table.json (stage_tape_f0.py's table, tapestage/1),
f0-bank.json (the 701 rows stage_bank_dtn.py embeds, with each row's CFS source path and ROOT dest path),
f0-read-set.tsv, f0-references.tsv (the 222), f0-inplace.tsv, f0-stage-index.json.
--check regenerates and compares byte for byte with DIR; exit 1 on any difference."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

P = "/pscratch/sd/j/josephrb"
ROOT = P + "/eav139-f0-stage-20261213"
OLD = P + "/ensemble-stage-20261208"
CFS = "/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207"   # read on dtn01 by step a
BANKDIR = P + "/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
DETDIR = P + "/s5p-20260926/bank_detector"
OFI = P + "/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
BKG = P + "/s5c-20260924/runs/p2/bkg_dump.npz"
CLASSES = ("s5n_pseudo", "pvl_unfold", "s5p_nullexp")
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
PINS_SHA = "5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248"
SF1_SHA = "3a50f502b5a425bc4d116245c36f79bbc279cbd876b87aa72bd0298b001b5031"
M = "docs/orchestration/state/measurement-paper/5d-community-20261024"
E = M + "/ensemble-20261207/staging-20261208"
RET = M + "/fd/retention-20261110/hpss-20261111/cluster/logs"
R = {
    "inputs": "docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv",
    "prot": "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt",
    "stage_table": E + "/tables/stage-tables.json",
    "c_out": E + "/run-20261208T094415Z/c.out",
    "pins": M + "/fd/receipts-1b/stage2/pins.json",
    "sf1": "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt",
    "bprime_out": "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/hpss-stdout.txt",
    "shared_md5": RET + "/hashcreate-shared_inputs.log.txt",
    "shared_ls": RET + "/hsi-ls-after.txt",
    "f0b_sums": M + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b",
    "f0b_htar": RET + "/htar-f0b.log.txt",
    "f0b_md5": RET + "/hashcreate-f0b.log.txt",
    "f0b_archive": RET + "/archive.log.txt",
    "declaration": M + "/ensemble-20261207/ENSEMBLE-DECLARATION.md",
}
F0B_ROWS = ((1, 142), (8466, 8545))    # rows 2, 3, 1 (f0b:1-20, 21-22, 23-142) and row 4 (f0b:8466-8545), D:218-221
HEX64 = re.compile(r"[0-9a-f]{64}")


def hsi_ls_sizes(text, hpss):
    """The sizes an `hsi ls -l` listing gives for hpss: a file line naming its basename, under the directory header
    line `<dirname>:`, fields split by spaces or tabs only (no field can span a line)."""
    d, b = os.path.dirname(hpss), os.path.basename(hpss)
    cur, out = None, []
    for ln in text.splitlines():
        if ln.startswith("/") and ln.endswith(":"):
            cur = ln[:-1]
            continue
        f = re.split(r"[ \t]+", ln.strip())
        if not (len(f) == 9 and f[0][:1] in ("-", "d", "l") and f[4].isdigit()):
            cur = None                                  # any other line (blank, another header) ends the section
            continue
        if cur == d and f[0].startswith("-") and f[8] == b:
            out.append(int(f[4]))
    return out


class Refused(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def one(xs, what):
    need(len(xs) == 1, f"{what}: {len(xs)} matches, not 1")
    return xs[0]


def show(repo, commit, path):
    return subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], check=True,
                          stdout=subprocess.PIPE).stdout


def under(p, q):
    return p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")



def f0b_clear(f0b, prot, abs_paths):
    """cov2d's f0b condition 3: no reference's original or destination is, or lies under, a protected path (prefix
    match both ways); and no reference is also an F0 direct input (those are staged or read in place already)."""
    hit = sorted(x for m_ in f0b for x in ("/" + m_["member"], ROOT + "/" + m_["dest"]) if any(under(x, q) for q in prot))
    need(not hit, f"f0b: {len(hit)} references are (under) a protected path, e.g. {hit[:2]}")
    both = sorted({"/" + m_["member"] for m_ in f0b} & set(abs_paths))
    need(not both, f"f0b: {len(both)} references are also F0 direct inputs, e.g. {both[:2]}")

def build(repo, commit):
    raw = {k: show(repo, commit, v) for k, v in R.items()}
    prot_raw = raw["prot"]
    prot = [x.strip() for x in prot_raw.decode().splitlines() if x.strip()]
    need(hashlib.sha256(prot_raw).hexdigest() == PROT_SHA and len(set(prot)) == 36 == len(prot),
         f"prot.txt is not the 36 at {PROT_SHA[:8]}")
    need(hashlib.sha256(raw["pins"]).hexdigest() == PINS_SHA, "pins.json is not 5adcd576")
    need(hashlib.sha256(raw["sf1"]).hexdigest() == SF1_SHA, "the sf1 manifest is not 3a50f502")

    # INPUTS.tsv: the F0 classes' direct inputs
    lines = raw["inputs"].decode().splitlines()
    head = lines[0].split("\t")
    need(head[:8] == ["class", "producer_read", "input_path", "bytes", "bytes_evidence", "sha256",
                      "sha256_evidence", "filesystem"], "INPUTS.tsv header changed")
    inv = {}
    for ln in lines[1:]:
        f = ln.split("\t")
        if f[0] not in CLASSES:
            continue
        path, nbytes, sha = f[2], f[3], f[5]
        rec = inv.setdefault(path, {"bytes": nbytes, "sha256": sha, "classes": set(), "filesystem": f[7]})
        need((rec["bytes"], rec["sha256"]) == (nbytes, sha), f"{path}: two INPUTS rows disagree")
        rec["classes"].add(f[0])
    abs_paths = sorted(p for p in inv if p.startswith("/"))
    need(all(p.startswith(P + "/") for p in abs_paths), "an absolute F0 input outside pscratch")
    protected = sorted(p for p in abs_paths if any(under(p, q) for q in prot))
    bank_in = sorted(os.path.basename(p) for p in protected if os.path.dirname(p) == BANKDIR)
    det_in = sorted(os.path.basename(p) for p in protected if os.path.dirname(p) == DETDIR)
    rest = sorted(set(protected) - {BANKDIR + "/" + n for n in bank_in} - {DETDIR + "/" + n for n in det_in})
    need(len(bank_in) == 701 and len(det_in) == 24 and rest == sorted([OFI, BKG]),
         f"the protected F0 inputs are {len(bank_in)} bank / {len(det_in)} detector / {rest}, not 701 / 24 / "
         "of_inputs_5d + bkg_dump")
    inplace = [p for p in abs_paths if p not in protected]
    need(len(abs_paths) == 760 and len(inplace) == 33, f"{len(abs_paths)} absolute F0 inputs, {len(inplace)} in place; "
         "not 760 and 33 (the inventory changed: re-scope)")

    t = json.loads(raw["stage_table"])
    pins = json.loads(raw["pins"])["files"]
    sf1 = {}
    for ln in raw["sf1"].decode().splitlines():
        if ln.strip():
            s, p = ln.split(None, 1)
            sf1[p.strip()] = s
    rec = {}
    for ln in raw["c_out"].decode().splitlines():
        if ln.startswith("RECEIPT\t"):
            _, p, size, _mt, s = ln.split("\t")
            need(p not in rec, f"c.out: {p} twice")
            rec[p] = (int(size), s)

    # bank: the 12-08 rows, every cross-check
    bank = [list(r) for r in t["bank"]]
    need(sorted(r[0] for r in bank) == bank_in, "the 12-08 bank rows are not the 701 INPUTS names")
    for name, size, sha, kind in bank:
        orig = BANKDIR + "/" + name
        need(HEX64.fullmatch(sha) and inv[orig]["sha256"] == sha, f"bank {name}: INPUTS sha256 differs")
        need(sf1.get(orig) == sha, f"bank {name}: sf1 manifest sha256 differs")
        need(rec.get(OLD + "/bank/" + name) == (size, sha), f"bank {name}: the 12-08 c.out RECEIPT differs")
        if kind == "pinned":
            need((pins[orig]["sha256"], pins[orig]["size"]) == (sha, size), f"bank {name}: pins.json differs")
        else:
            need(kind == "listed" and orig not in pins, f"bank {name}: kind {kind!r} vs pins.json")

    # the tars
    bp = t["tars"]["bprime"]
    out = raw["bprime_out"].decode()
    target = one(re.findall(r"^node \S+ \S+ lane \S+ target (\S+)$", out, re.M), "B' target")
    final = one(re.findall(r"^renamed to (\S+) and listed$", out, re.M), "B' renamed")
    nbytes, ssha = one(re.findall(r"^stream: \d+ members, (\d+) bytes, sha256 ([0-9a-f]{64})$", out, re.M),
                       "B' stream line")
    need(target == final == bp["hpss"] and int(nbytes) == bp["size"], "B' record vs the 12-08 table")
    need(re.search(rf"^read-back: (\d+) of \1 members equal to the manifest; stream sha256 {ssha} EQUAL$", out, re.M),
         "B' read-back not EQUAL")
    sh = t["tars"]["shared"]
    ls = raw["shared_ls"].decode()
    need(hsi_ls_sizes(ls, sh["hpss"]) == [sh["size"]],
         "shared_inputs.tar: hsi-ls-after.txt does not list it, once, under its directory at the 12-08 table's size")
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(sh['hpss'])}$", raw["shared_md5"].decode(), re.M),
              "shared_inputs md5")

    def members(tar, origs, group):
        tr = [r for r in t["tape"] if r["tar"] == tar]
        rows = {r["orig"]: r for r in tr}
        need(len(rows) == len(tr), f"{tar}: two 12-08 rows name the same original")
        out = []
        for orig in origs:
            r = rows.get(orig)
            need(r is not None, f"{orig}: no 12-08 {tar} row")
            name = os.path.basename(orig)
            need(inv[orig]["sha256"] == r["sha256"], f"{orig}: INPUTS sha256 differs from the 12-08 row")
            need(inv[orig]["bytes"] in ("unrecorded", str(r["size"])), f"{orig}: INPUTS bytes differ from the 12-08 row")
            need(rec.get(r["dest"]) == (r["size"], r["sha256"]), f"{orig}: the 12-08 c.out RECEIPT differs")
            if group == "bank_detector":
                need((pins[orig]["sha256"], pins[orig]["size"]) == (r["sha256"], r["size"]),
                     f"{orig}: pins.json differs")
            need(r["member"] == orig[1:], f"{orig}: member {r['member']} is not the path without its slash")
            out.append({"member": r["member"], "dest": f"{group}/{name}", "sha256": r["sha256"],
                        "bytes": r["size"], "pin": r["source"]})
        return out

    det = members("bprime", [DETDIR + "/" + n for n in det_in], "bank_detector")

    # f0b: the rows 1-4 references (C-BIND's --reference), SHA256SUMS.f0b lines F0B_ROWS; sizes from htar's verify
    decl = raw["declaration"].decode()
    for a_, b_ in (("23-142", "row 1"), ("1-20", "row 2"), ("21-22", "row 3"), ("8466-8545", "row 4")):
        rows_ = [ln.split("|") for ln in decl.splitlines() if ln.startswith(f"| F0 {b_}, ")]
        need(len(rows_) == 1 and len(rows_[0]) > 4 and rows_[0][3].strip().startswith(f"`SHA256SUMS.f0b:{a_}`"),
             f"D does not give {b_} as f0b:{a_} in its references cell")
    sums = raw["f0b_sums"].decode().splitlines()
    need(len(sums) == 8545, f"SHA256SUMS.f0b has {len(sums)} lines, not 8545")
    need(one(re.findall(r"^manifest f0b sha256 ([0-9a-f]{64}) lines (\d+)$", raw["f0b_archive"].decode(), re.M),
             "archive.log f0b manifest line") == (hashlib.sha256(raw["f0b_sums"]).hexdigest(), "8545"),
         "SHA256SUMS.f0b is not the manifest archive.log.txt recorded (sha256, 8545 lines)")
    htar = {}
    for m_ in re.finditer(r"^HTAR: v (\S+), (\d+) bytes, \d+ media blocks$", raw["f0b_htar"].decode(), re.M):
        need(m_.group(1) not in htar, f"htar-f0b: {m_.group(1)} verified twice")
        htar[m_.group(1)] = int(m_.group(2))
    f0b = []
    for lo, hi in F0B_ROWS:
        for ln in sums[lo - 1:hi]:
            s_, p_ = ln.split(None, 1)
            p_ = p_.strip()
            need(HEX64.fullmatch(s_) and p_.startswith(P + "/"), f"SHA256SUMS.f0b: a malformed line {ln[:80]!r}")
            mem = p_[1:]
            need(mem in htar, f"{p_}: no htar verify line (size)")
            f0b.append({"member": mem, "dest": "f0b/" + p_[len(P) + 1:], "sha256": s_, "bytes": htar[mem],
                        "pin": "SHA256SUMS.f0b"})
    need(len(f0b) == 222 and len({m_["dest"] for m_ in f0b}) == 222, "the rows 1-4 references are not 222 distinct")
    f0b_clear(f0b, prot, abs_paths)
    fb = t["tars"]["f0b"]
    need(hsi_ls_sizes(ls, fb["hpss"]) == [fb["size"]],
         "f0b.tar: hsi-ls-after.txt does not list it, once, under its directory at the 12-08 table's size")
    need(hsi_ls_sizes(raw["f0b_archive"].decode(), fb["hpss"]) == [fb["size"]],
         "f0b.tar: archive.log.txt (the listing at its line 130) does not give the 12-08 table's size")
    md5f = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(fb['hpss'])}$", raw["f0b_md5"].decode(), re.M),
               "f0b md5")
    inp = members("shared", [OFI, BKG], "inputs")
    stage = {"schema": "tapestage/1", "dest_top": ROOT, "groups": {
        "f0b": {"source": {"hpss": fb["hpss"], "bytes": fb["size"], "md5": md5f, "sha256": None,
                           "pscratch_copy": None, "records": [fb["source"], R["f0b_archive"], R["f0b_md5"], R["f0b_htar"]]},
                "members": f0b},
        "inputs": {"source": {"hpss": sh["hpss"], "bytes": sh["size"], "md5": md5, "sha256": None,
                              "pscratch_copy": None, "records": [sh["source"], R["shared_md5"]]},
                   "members": inp},
        "bank_detector": {"source": {"hpss": bp["hpss"], "bytes": int(nbytes), "md5": None, "sha256": ssha,
                                     "pscratch_copy": None, "records": [R["bprime_out"]]},
                          "members": det}}}

    read_set = [(BANKDIR + "/" + n, ROOT + "/bank/" + n, s, z) for n, z, s, _k in bank]
    read_set += [(DETDIR + "/" + os.path.basename(m["dest"]), ROOT + "/" + m["dest"], m["sha256"], m["bytes"])
                 for m in det]
    read_set += [("/" + m["member"], ROOT + "/" + m["dest"], m["sha256"], m["bytes"]) for m in inp]
    need(len(read_set) == 727 and len({r[1] for r in read_set}) == 727, "the read set is not 727 distinct files")
    refs = "".join(f"/{m_['member']}\t{ROOT}/{m_['dest']}\t{m_['sha256']}\t{m_['bytes']}\n" for m_ in f0b)
    files = {
        "f0-stage-table.json": json.dumps(stage, indent=1, sort_keys=True) + "\n",
        "f0-bank.json": json.dumps({"rows": bank,
                                    "source_paths": [CFS + "/" + r[0] for r in bank],
                                    "dest_paths": [ROOT + "/bank/" + r[0] for r in bank]},
                                   indent=0, sort_keys=True) + "\n",
        "f0-read-set.tsv": "protected_original\tread_from\tsha256\tbytes\n"
                           + "".join(f"{a}\t{b}\t{c}\t{d}\n" for a, b, c, d in read_set),
        "f0-references.tsv": "original\treference_at\tsha256\tbytes\n" + refs,
        "f0-inplace.tsv": "path\tbytes\tsha256\tclasses\tunder_any_of_the_36\n"
                          + "".join(f"{p}\t{inv[p]['bytes']}\t{inv[p]['sha256']}\t{','.join(sorted(inv[p]['classes']))}"
                                    f"\tno\n" for p in inplace),
    }
    index = {"schema": "f0-stage-index/1", "commit": commit, "root": ROOT, "sources": R,
             "counts": {"f0_direct_inputs_abs": len(abs_paths), "protected": len(protected), "bank": len(bank),
                        "bank_detector": len(det), "inputs": len(inp), "f0b_references": len(f0b),
                        "inplace": len(inplace),
                        "repo": len([p for p in inv if not p.startswith("/")])},
             "bank_bytes": sum(r[1] for r in bank),
             "sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}}
    files["f0-stage-index.json"] = json.dumps(index, indent=1, sort_keys=True) + "\n"
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "tables"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    need(re.fullmatch(r"[0-9a-f]{40}", a.commit) is not None, "--commit must be a full 40-hex sha")
    try:
        files = build(a.repo, a.commit)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    bad = []
    for name, text in files.items():
        p = os.path.join(a.out, name)
        if a.check:
            try:
                with open(p, encoding="utf-8") as fh:
                    if fh.read() != text:
                        bad.append(name)
            except FileNotFoundError:
                bad.append(name)
        else:
            os.makedirs(a.out, exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(text)
    if bad:
        print("CHECK FAILED: " + ", ".join(bad), file=sys.stderr)
        return 1
    print(("checked " if a.check else "wrote ") + ", ".join(sorted(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
