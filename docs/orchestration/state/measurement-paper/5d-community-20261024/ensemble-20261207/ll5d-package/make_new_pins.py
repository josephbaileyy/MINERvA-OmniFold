#!/usr/bin/env python3
"""ENSEMBLE (B) LL5D: new pins for STAGED copies of the bank and detector dump (director's ruling of 2026-12-07:
the reruns read staged copies, never the protected originals; tier3-design writes the amendment A3). DRAFT rev 2
(tier3-design's A3 read 1, 2026-12-08: the full receipt, protected roots, bound inputs, byte-exact manifest, atomic
outputs). Binds nothing.

Inputs (all required):
* ``--old-pins`` with ``--expect-old-pins-sha256``: the committed ``fd/receipts-1b/stage2/pins.json`` (5adcd576…);
* ``--old-manifest`` with ``--expect-old-manifest-sha256``: the committed sf1 manifest (3a50f502…), read as BYTES;
  the old pins' ``manifest_sha256`` must equal the sha256 of exactly those bytes;
* ``--staged``: the staging step's FULL receipt, i.e. ``stage_receipt_login.py``'s stdout (``c.out``): every
  ``RECEIPT<TAB>path<TAB>size<TAB>mtime_ns<TAB>sha256`` line is a row; JSON lines (``{...}``), the ``ENS-STAGE-C``
  line, blank lines and ``#`` comments are skipped; any other line refuses. The last ``ENS-STAGE-C`` line must be
  ``DONE``. Every row must lie under ``--stage-root``. The rows under the new bank and the new detector dir are the
  directory part (projected here); the others are the inputs part, which the staging step itself checks and which
  this tool only counts and lists in relocation.json;
* ``--stage-root``, ``--new-bank``, ``--new-detector-dir``: canonical absolute paths (no relative path, no ``.`` or
  ``..`` component, no ``//``, no trailing ``/``); the two directories distinct, neither under the other, both
  directly or deeper under the stage root; no root equal to, under or above any of ``--protected``'s paths;
* ``--protected``: cov2d's 36 protected paths, one per line (``fence-pg-r19/prot.txt``, 9de02274…), with
  ``--expect-protected-sha256``. (Whether a root is a symlink cannot be checked from the laptop; the staging scripts
  refuse unless $S is its own realpath, and the receipt's rows are measured there.)

Outputs, written atomically: everything goes to ``<out>.tmp.<pid>/`` and that directory is renamed to ``--out``,
which must not exist (a crash leaves only the temp directory):
* ``pins.json``: schema ``fd-1b-pins/1``; ``bank`` / ``detector_dir`` the new directories; every pinned file re-keyed,
  its ``sha256`` and ``size`` the OLD pin's (asserted equal to the staged copy's), its ``mtime_ns`` the staged copy's;
  ``manifest_sha256`` the new manifest's; ``receipt_sha256`` unchanged;
* ``inputs-sha256.txt``: the old manifest's bytes with ONLY the old-bank path prefixes replaced by the new bank's
  (``ll5d.load_tdw_ref`` looks the six GEANT ``tdw`` files up by their literal path, ``ll5d.py:266-272``);
* ``relocation.json``: old -> new for every pinned path and every unpinned bank file, the sha256s of every input and
  output file's bytes, the counts, and the inputs part of the receipt.

Refuses unless: counts 669 pinned bank / 32 pinned detector / 701 bank manifest lines (asserted independently of
each other); no duplicate or malformed manifest line or receipt row; the staged directory part is EXACTLY the old
pins re-keyed plus the bank's listed-but-unpinned manifest files re-keyed; each pinned file's staged sha256 and size
equal the old pin's; each unpinned bank file's staged sha256 equals its manifest line; every new path is unique;
load_tdw_ref's six GEANT ``tdw`` files are listed at the new bank with ``TDW_REF_SHA256`` and staged with it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path


class Refused(RuntimeError):
    pass


TDW_TAGS = tuple(f"{b}_{i}" for b in ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton") for i in (0, 1))  # ll5d.py:92-93
TDW_REF_SHA256 = "c0ae3c18b7dde9261509e4b6f1007d7578f028e9bee4fc3619291565b601524b"                  # ll5d.py:94
N_BANK_PINNED, N_DET_PINNED, N_BANK_LISTED = 669, 32, 701
HEX = re.compile(rb"[0-9a-f]{64}")
LINE = re.compile(rb"^([0-9a-f]{64})([ \t]+)(\S(?:.*\S)?)(\r?\n)?$")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def need(ok, msg):
    if not ok:
        raise Refused(msg)


def canonical(p: str, what: str) -> str:
    need(p.startswith("/") and p == os.path.normpath(p) and "//" not in p and p != "/", f"{what} {p!r} is not a "
         "canonical absolute path")
    return p


def under(a: str, b: str) -> bool:
    return a == b or a.startswith(b.rstrip("/") + "/")


def parse_manifest(raw: bytes) -> list[tuple[bytes, bytes, bytes, bytes]]:
    """(digest, separator, path, line ending) per line; any malformed non-empty line or duplicate path refuses"""
    out, seen = [], set()
    for i, line in enumerate(raw.splitlines(keepends=True), 1):
        m = LINE.match(line)
        need(m is not None, f"manifest line {i} is malformed: {line[:80]!r}")
        need(m.group(3) not in seen, f"manifest line {i}: duplicate path {m.group(3)[:100]!r}")
        seen.add(m.group(3))
        out.append((m.group(1), m.group(2), m.group(3), m.group(4) or b""))
    need(raw.endswith(b"\n"), "the manifest does not end with a newline")
    return out


def read_receipt(text: str) -> dict[str, dict]:
    rows, last = {}, None
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#") or line.startswith("{"):
            continue
        if line.startswith("ENS-STAGE-C "):
            last = line
            continue
        t = line.split("\t")
        need(len(t) == 5 and t[0] == "RECEIPT", f"receipt line {i} is neither a RECEIPT row nor skippable: {line[:80]!r}")
        _, path, size, mtime_ns, digest = t
        need(path not in rows, f"{path} appears twice in the receipt")
        need(size.isdigit() and mtime_ns.isdigit() and HEX.fullmatch(digest.encode()) is not None,
             f"receipt line {i} is malformed")
        rows[path] = {"size": int(size), "mtime_ns": int(mtime_ns), "sha256": digest}
    need(last is not None and last.startswith("ENS-STAGE-C DONE "), f"the receipt's last ENS-STAGE-C line is {last!r}")
    return rows


def check_roots(root: str, nb: str, nd: str, ob: str, od: str, protected: list[str]):
    for p, w in ((root, "--stage-root"), (nb, "--new-bank"), (nd, "--new-detector-dir")):
        canonical(p, w)
    need(nb != nd and not under(nb, nd) and not under(nd, nb), "the new bank and detector dirs are not disjoint")
    need(under(nb, root) and nb != root and under(nd, root) and nd != root, "a new directory is not under --stage-root")
    for p in (root, nb, nd):
        for q in protected + [ob, od]:
            need(not under(p, q) and not under(q, p), f"{p} is equal to, under or above the protected {q}")


def build(old_pins: dict, old_man: bytes, receipt: dict[str, dict], root: str, nb: str, nd: str,
          protected: list[str]):
    need(old_pins.get("schema") == "fd-1b-pins/1", f"old pins schema {old_pins.get('schema')}")
    need(old_pins.get("manifest_sha256") == sha(old_man), "the old pins' manifest_sha256 is not the old manifest's bytes")
    ob, od = old_pins["bank"], old_pins["detector_dir"]
    check_roots(root, nb, nd, ob, od, protected)
    pb = [p for p in old_pins["files"] if p.startswith(ob + "/")]
    pd = [p for p in old_pins["files"] if p.startswith(od + "/")]
    need(len(pb) == N_BANK_PINNED, f"{len(pb)} pinned bank files, not {N_BANK_PINNED}")
    need(len(pd) == N_DET_PINNED, f"{len(pd)} pinned detector files, not {N_DET_PINNED}")
    need(len(old_pins["files"]) == len(pb) + len(pd), "a pinned file lies under neither directory")
    lines = parse_manifest(old_man)
    obb, nbb = ob.encode() + b"/", nb.encode() + b"/"
    listed_old = {p.decode(): d.decode() for d, _s, p, _e in lines if p.startswith(obb)}
    need(len(listed_old) == N_BANK_LISTED, f"{len(listed_old)} bank manifest lines, not {N_BANK_LISTED}")
    rk = lambda p: (nb + p[len(ob):]) if p.startswith(ob + "/") else (nd + p[len(od):])
    for p in receipt:
        need(under(p, root) and p != root, f"receipt row {p} lies outside --stage-root")
    dir_rows = {p: r for p, r in receipt.items() if under(p, nb) or under(p, nd)}
    inputs_part = sorted(p for p in receipt if p not in dir_rows)
    files, reloc = {}, {}
    for old_path, rec in old_pins["files"].items():
        new_path = rk(old_path)
        st = dir_rows.get(new_path)
        need(st is not None, f"{new_path} was not staged")
        need(st["sha256"] == rec["sha256"] and st["size"] == rec["size"], f"{new_path}: staged ({st['sha256'][:12]}…, "
             f"{st['size']} B) is not the pinned ({rec['sha256'][:12]}…, {rec['size']} B)")
        if old_path in listed_old:
            need(listed_old[old_path] == rec["sha256"], f"{old_path}: the pin and its manifest line differ")
        files[new_path] = {"sha256": rec["sha256"], "size": rec["size"], "mtime_ns": st["mtime_ns"]}
        reloc[old_path] = new_path
    unpinned = {}
    for old_path, digest in listed_old.items():
        if old_path not in old_pins["files"]:
            new_path = rk(old_path)
            st = dir_rows.get(new_path)
            need(st is not None, f"{new_path} (listed in the bank's manifest, not pinned) was not staged")
            need(st["sha256"] == digest, f"{new_path}: staged sha256 {st['sha256'][:12]}… is not the manifest's")
            unpinned[old_path] = new_path
    need(len(unpinned) == N_BANK_LISTED - N_BANK_PINNED, f"{len(unpinned)} unpinned bank files, not 32")
    new_paths = list(files) + list(unpinned.values())
    need(len(set(new_paths)) == len(new_paths), "two old paths re-key to one new path")
    extra = sorted(set(dir_rows) - set(new_paths))
    need(not extra, f"{len(extra)} staged directory rows are neither pinned nor in the bank's manifest: {extra[:3]}")
    out, n = [], 0
    for d, s, p, e in lines:
        if p.startswith(obb):
            p, n = nbb + p[len(obb):], n + 1
        out.append(d + s + p + e)
    man = b"".join(out)
    need(n == N_BANK_LISTED and len(man) == len(old_man) + n * (len(nbb) - len(obb)), "manifest re-key count/length")
    listed_new = {p.decode(): d.decode() for d, _s, p, _e in parse_manifest(man)}
    for p in (q for q in new_paths if q.startswith(nb + "/")):    # the manifest lists the bank, not the detector dir
        need(listed_new.get(p) == dir_rows[p]["sha256"], f"{p} is not listed in the new manifest with its staged sha256")
    for tag in TDW_TAGS:
        p = f"{nb}/{tag}_tdw.npy"
        need(listed_new.get(p) == TDW_REF_SHA256 and dir_rows.get(p, {}).get("sha256") == TDW_REF_SHA256,
             f"{p}: not listed and staged with TDW_REF_SHA256 (load_tdw_ref would refuse)")
    pins = {"schema": "fd-1b-pins/1", "bank": nb, "detector_dir": nd, "manifest_sha256": sha(man),
            "receipt_sha256": old_pins["receipt_sha256"], "files": files}
    return pins, man, reloc, unpinned, inputs_part


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("old-pins", "old-manifest", "staged", "protected", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    for k in ("expect-old-pins-sha256", "expect-old-manifest-sha256", "expect-protected-sha256", "stage-root",
              "new-bank", "new-detector-dir"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists() or a.out.is_symlink():
            raise Refused(f"{a.out} exists; nothing is overwritten")
        raw = {k: p.read_bytes() for k, p in (("pins", a.old_pins), ("man", a.old_manifest), ("prot", a.protected),
                                              ("staged", a.staged))}
        for k, want in (("pins", a.expect_old_pins_sha256), ("man", a.expect_old_manifest_sha256),
                        ("prot", a.expect_protected_sha256)):
            need(sha(raw[k]) == want, f"--{k}: sha256 {sha(raw[k])} is not the bound {want}")
        protected = [ln.strip() for ln in raw["prot"].decode().splitlines() if ln.strip()]
        need(len(protected) == 36 and len(set(protected)) == 36, f"{len(protected)} protected paths, not 36")
        old_pins = json.loads(raw["pins"])
        pins, man, reloc, unpinned, inputs_part = build(old_pins, raw["man"], read_receipt(raw["staged"].decode()),
                                                        a.stage_root, a.new_bank, a.new_detector_dir, protected)
    except (Refused, ValueError, KeyError) as exc:
        print(json.dumps({"new_pins": "STOP", "refused": f"{type(exc).__name__}: {exc}"}))
        return 9
    pins_b = (json.dumps(pins, indent=1, sort_keys=True) + "\n").encode()
    rel = {"schema": "ll5d-pins-relocation/2",
           "old_pins_sha256": sha(raw["pins"]), "new_pins_sha256": sha(pins_b),
           "old_manifest_sha256": sha(raw["man"]), "new_manifest_sha256": sha(man),
           "receipt_file_sha256": sha(raw["staged"]), "protected_sha256": sha(raw["prot"]),
           "stage_root": a.stage_root, "bank": [old_pins["bank"], pins["bank"]],
           "detector_dir": [old_pins["detector_dir"], pins["detector_dir"]],
           "n_files": len(reloc), "files": reloc, "n_staged_unpinned": len(unpinned), "staged_unpinned": unpinned,
           "n_manifest_lines_rekeyed": N_BANK_LISTED, "receipt_inputs_part": inputs_part}
    tmp = Path(f"{a.out}.tmp.{os.getpid()}")
    tmp.mkdir(parents=True)
    for name, data in (("pins.json", pins_b), ("inputs-sha256.txt", man),
                       ("relocation.json", (json.dumps(rel, indent=1, sort_keys=True) + "\n").encode())):
        with open(tmp / name, "xb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    if a.out.exists() or a.out.is_symlink():
        print(json.dumps({"new_pins": "STOP", "refused": f"{a.out} appeared; outputs left in {tmp}"}))
        return 9
    os.rename(tmp, a.out)
    print(json.dumps({"new_pins": "PASS", "n_files": len(reloc), "n_staged_unpinned": len(unpinned),
                      "receipt_inputs_part": len(inputs_part), "new_pins_sha256": rel["new_pins_sha256"],
                      "new_manifest_sha256": rel["new_manifest_sha256"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
