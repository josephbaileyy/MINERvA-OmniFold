#!/usr/bin/env python3
"""The F0 rows 1-4 class verdict, scoped (DIR-RULING-F0-VERDICT-SCOPE-1219): the callee verify_guard.py --mode f0 runs.

    python3 -I -B verify_f0_class.py --pw PW --gate-dir preverdict-run-<YYYYMMDD>[-<a-z>] --expect-gate-sha256 SHA --out DIR

PW is the held F0 production PW, ``eav139-f0-submit-<UTC>`` (login_f0.sh step 4). The gate receipt is eav139's
committed f0_preverdict.py stdout, ``<this clone>/<F0>/gates/<gate-dir>/out.txt``, at the GO's sha256. DIR must not
exist. The tool writes, exclusively, under DIR: ``class-manifest.tsv`` (``ensemble-class-manifest/2``),
``class-inputs.tsv`` (``ensemble-class-inputs/1``), the consumer's ``class-verify.json`` (class_verify_f0.main in this
process, ``--scope rows``) and ``f0-class.json`` (``ensemble-f0-class/1``).

Pins, none typed by the caller beyond the receipt's sha256:
- the gate code: the sha256 of this clone's ``gates/f0_preverdict.py`` (the revision at M);
- the receipt's fetch=, submit= and anchor=: each the ONE committed ``fetch-run-*/*/s.out`` or ``submit-run-*/*/s.out``
  in this clone at that sha256 (class_verify_f0 re-hashes them); the submit receipt must name ``PW=<this PW>``;
- f0-members.json at F0_MEMBERS_SHA (eav139's committed table);
- samecode-validation.json at SAMECODE_SHA, the consumer's ``--expect-code-sha256`` (C-SAMECODE per writer and role,
  G5). While SAMECODE_SHA is None (the re-validation has not landed) the tool refuses before it writes anything.

Per BIND member <m> (the receipt's BIND block is the scope), from the PW, every path below it with no symlink:
- ``out-gpu-<m>/`` holds exactly five files: ``<m>.npz``, one ``<stem>.done``, ``<stem>.SHA256SUMS``, and, in
  ``ensemble-union/``, exactly ``<stem>.json`` and one ``*.union.npz``. The stem is taken from the directory, never
  built from <m> (eav139: it differs by writer). The manifest takes the done, product and side paths and digests from
  the bytes read here; the release (B) check binds the done marker's products and run record to them;
- ``rerun-gpu-<m>.json`` at the PW's top: the input table's rerun, its sha256 the manifest's rerun_sha256;
- reference_sha256: f0-members.json's ``reference.sha256``;
- input_npz_sha256: the member's ``reads[]`` entry whose path is the writer argv's ``--npz`` value (the argv after its
  first ``--``), of kind ``staged``, at the argv's ``--expect-npz-sha256`` (eav139, 2026-12-19: each writer refuses
  any other npz and records that digest as meta input_npz_sha256; reproduction capture does not check it, so the
  table, not the product, is the source). One ``--npz``, one ``--expect-npz-sha256``, one such read, or this refuses.

Exit 0: the consumer printed verdict=SCOPED_PASS (rows 1-4, 222 of 8,545; never the F0 class); 3: SCOPED_INCOMPLETE;
2: refused (inputs wrong, a consumer refusal). MEASURES the packaged records under these pins; CANNOT AUTHORIZE.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
F0 = ENS / "f0-20261213"
CONSUMER = ENS / "class-verifier-20261209" / "class_verify_f0.py"
GATE_CODE = F0 / "gates" / "f0_preverdict.py"
F0_MEMBERS = F0 / "gates" / "tables" / "f0-members.json"
F0_MEMBERS_SHA = "75d86a1a25afb16b9bbae748ae874fb9f0d0eacc968d5f2d06ea9eb350da1c29"
#: C-SAMECODE's per-(writer, role) reference (DIR-RULING-F0-SAMECODE-1220 (a), -REF-1220 (i), DIR-RULING-F0-ROLE-1220):
#: writer -> {role -> {file -> sha256}}, each (writer, role)'s PASSING 135 validation code set, generated from the
#: re-validation (pilot members 5/6/7 and a row-4 expectation member) at the current code and committed with its
#: receipt. make_samecode.py writes the map and this pin; with None the tool refuses (no verdict without the reference).
SAMECODE = HERE / "samecode-validation.json"
SAMECODE_SHA = "7d9dbdd8c9f1fca41abed8838f01a78ddec6c81bd5a34efec0d70d8126f96475"
SCHEMA = "ensemble-f0-class/1"
PW_RE = re.compile(r"eav139-f0-submit-[0-9]{8}T[0-9]{6}Z")
# applied ONLY by fullmatch (run()), so the pattern needs no ^/$; the same names as the three verify scripts'
# ^preverdict-run-[0-9]{8}(-[a-z])?$ (DIR-RULING-F0-GATEDIR-SUFFIX-1220; test_the_gate_dir_names)
GATE_DIR_RE = re.compile(r"preverdict-run-[0-9]{8}(?:-[a-z])?")
HEX = re.compile(r"[0-9a-f]{64}")
NAME_RE = re.compile(r"[A-Za-z0-9_.-]+")
STEM_RE = re.compile(r"RUN-[A-Za-z0-9_.+-]+")
RECEIPTS = ("fetch-run-*/*/s.out", "submit-run-*/*/s.out")
#: the record the guard reads back: {"path", "sha256"} of f0-class.json as written in THIS process
WRITTEN: dict = {}
SCOPE_LIMIT = ("SCOPE: rows 1-4 (222 of 8,545), never the F0 class; the gate's criteria are taken by digest, not "
               "re-derived; rows 5-6 are not verified here.")


class Refused(Exception):
    pass


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def below(pw: Path, path: Path) -> None:
    norm = Path(os.path.normpath(path))
    if not norm.is_absolute() or ".." in Path(path).parts or not norm.is_relative_to(pw) or norm == pw:
        raise Refused(f"{path} is not a path inside the PW {pw}")
    q = pw
    for name in norm.relative_to(pw).parts:
        q = q / name
        try:
            st = os.lstat(q)
        except OSError as exc:
            raise Refused(f"{q}: {exc.strerror}") from None
        if stat.S_ISLNK(st.st_mode):
            raise Refused(f"{q} is a symlink")


def read_regular(path: Path, pw: Path | None = None) -> bytes:
    if pw is not None:
        below(pw, path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        raise Refused(f"{path}: {exc.strerror}") from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(f"{path} is not a regular file")
        chunks = []
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def entries(d: Path, pw: Path) -> dict:
    """name -> 'f' | 'd' for one plain directory below the PW (lstat; a symlink, or any other type, refuses)."""
    below(pw, d)
    out = {}
    for name in sorted(os.listdir(d)):
        st = os.lstat(d / name)
        if stat.S_ISREG(st.st_mode):
            out[name] = "f"
        elif stat.S_ISDIR(st.st_mode):
            out[name] = "d"
        else:
            raise Refused(f"{d / name} is neither a regular file nor a directory")
    return out


def strict(raw: bytes, what: str) -> dict:
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise Refused(f"{what} repeats a key")
        return dict(items)
    doc = json.loads(raw, object_pairs_hook=pairs)
    if not isinstance(doc, dict):
        raise Refused(f"{what} is not a JSON object")
    return doc


def input_npz(member: dict) -> str:
    argv = member.get("argv")
    if not isinstance(argv, list) or "--" not in argv:
        raise Refused(f"{member.get('name')}: its argv has no '--'")
    w = argv[argv.index("--") + 1:]
    if w.count("--npz") != 1 or w.count("--expect-npz-sha256") != 1:
        raise Refused(f"{member.get('name')}: its writer argv does not hold exactly one --npz and --expect-npz-sha256")
    i, j = w.index("--npz"), w.index("--expect-npz-sha256")
    if i + 1 >= len(w) or j + 1 >= len(w):
        raise Refused(f"{member.get('name')}: --npz or --expect-npz-sha256 has no value")
    path, want = w[i + 1], w[j + 1]
    hits = [r for r in member.get("reads", []) if isinstance(r, dict) and r.get("path") == path]
    if len(hits) != 1 or hits[0].get("kind") != "staged" or hits[0].get("sha256") != want or not HEX.fullmatch(want):
        raise Refused(f"{member.get('name')}: its reads[] do not hold exactly one staged read of its --npz at "
                      "--expect-npz-sha256")
    return want


def receipt(digest: str, what: str) -> Path:
    hits = sorted({p for pat in RECEIPTS for p in F0.glob(pat) if sha(read_regular(p)) == digest})
    if len(hits) != 1:
        raise Refused(f"the receipt's {what}={digest} is {len(hits)} committed fetch/submit s.out, not one")
    return hits[0]


def member_row(pw: Path, m: str, ref: str) -> dict:
    d = f"out-gpu-{m}"
    top = entries(pw / d, pw)
    stems = [n[:-5] for n in top if n.endswith(".done") and top[n] == "f"]
    if len(stems) != 1 or not STEM_RE.fullmatch(stems[0]):
        raise Refused(f"{d}: not exactly one RUN-*.done")
    stem = stems[0]
    if top != {f"{m}.npz": "f", f"{stem}.done": "f", f"{stem}.SHA256SUMS": "f", "ensemble-union": "d"}:
        raise Refused(f"{d}: holds {sorted(top)}, not exactly {m}.npz, {stem}.done, {stem}.SHA256SUMS, ensemble-union/")
    union = entries(pw / d / "ensemble-union", pw)
    sides = [n for n in union if n.endswith(".union.npz")]
    if len(sides) != 1 or union != {f"{stem}.json": "f", sides[0]: "f"}:
        raise Refused(f"{d}/ensemble-union: holds {sorted(union)}, not exactly {stem}.json and one *.union.npz")
    done_rel = f"{d}/{stem}.done"                     # its products are bound by the release (B) check, not here
    done_raw = read_regular(pw / done_rel, pw)
    side_rel = f"ensemble-union/{sides[0]}"
    product_raw = read_regular(pw / d / f"{m}.npz", pw)
    side_raw = read_regular(pw / d / side_rel, pw)
    rerun_rel = f"rerun-gpu-{m}.json"
    rerun_raw = read_regular(pw / rerun_rel, pw)
    return {"member": f"{m}.npz", "reference_sha256": ref, "done": done_rel, "done_sha256": sha(done_raw),
            "product": f"{d}/{m}.npz", "product_sha256": sha(product_raw), "side": f"{d}/{side_rel}",
            "side_sha256": sha(side_raw), "column": "-", "column_sha256": "-", "attempt": d,
            "rejected_attempts": "-", "rerun_sha256": sha(rerun_raw), "rerun": rerun_rel}


def tsv(schema: str, columns, rows) -> str:
    for r in rows:
        if any("\t" in str(r[c]) or "\n" in str(r[c]) for c in columns):
            raise Refused(f"a cell of {r.get('member')} holds a tab or newline")
    return f"# {schema}\n" + "".join("\t".join(map(str, line)) + "\n"
                                   for line in [columns, *([r[c] for c in columns] for r in rows)])


def write_x(path: Path, text: str) -> str:
    with path.open("x", encoding="utf-8") as fh:
        fh.write(text)
    return sha(text.encode("utf-8"))


def run(pw: Path, gate_dir: str, gate_sha: str, out: Path, f=None) -> tuple[int, dict]:
    f = f or load(CONSUMER, "class_verify_f0")
    v = f.v
    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw.name} is not an F0 production PW (eav139-f0-submit-<UTC>)")
    if not GATE_DIR_RE.fullmatch(gate_dir) or not HEX.fullmatch(gate_sha):
        raise Refused("--gate-dir is not preverdict-run-<YYYYMMDD>[-<a-z>] or --expect-gate-sha256 is not 64 hex")
    if os.path.lexists(out):
        raise Refused(f"{out} exists")
    gate = F0 / "gates" / gate_dir / "out.txt"
    graw = read_regular(gate)
    if sha(graw) != gate_sha:
        raise Refused(f"{gate} is {sha(graw)}, not the GO's {gate_sha}")
    last = graw.decode("utf-8").rstrip("\n").rsplit("\n", 1)[-1]
    gm = f.GATE_RESULT.fullmatch(last)
    if gm is None:
        raise Refused("the receipt's last line is not a GATE-RESULT of the consumer's grammar")
    code = sha(read_regular(GATE_CODE))
    fetch, submit, anchor = (receipt(gm.group(i), k) for i, k in ((2, "fetch"), (3, "submit"), (4, "anchor")))
    if f"PW={pw}".encode() not in read_regular(submit).split():
        raise Refused(f"the submit receipt {submit.relative_to(REPO)} does not name PW={pw}")
    if SAMECODE_SHA is None:
        raise Refused("no pinned per-(writer, role) validation code map (SAMECODE_SHA is None): C-SAMECODE's reference "
                      "is the re-validation (DIR-RULING-F0-SAMECODE-REF-1220, DIR-RULING-F0-ROLE-1220), not yet landed")
    craw = read_regular(SAMECODE)
    if sha(craw) != SAMECODE_SHA:
        raise Refused(f"samecode-validation.json is {sha(craw)}, not {SAMECODE_SHA}")
    strict(craw, "samecode-validation.json")
    mraw = read_regular(F0_MEMBERS)
    if sha(mraw) != F0_MEMBERS_SHA:
        raise Refused(f"f0-members.json is {sha(mraw)}, not {F0_MEMBERS_SHA}")
    members = {x["name"]: x for x in strict(mraw, "f0-members.json")["members"]}
    try:                                              # the consumer's G1, so the scope is the receipt's BIND block
        _, binds = f.read_gate(gate, gate_sha, code, fetch, submit, anchor)
    except f.Refused as exc:
        raise Refused(f"the F0 consumer refused the receipt: {exc}") from None
    missing = sorted(set(binds) - set(members))
    if missing:
        raise Refused(f"{len(missing)} BIND member(s) are not in f0-members.json: {missing[:5]}")
    rows = [member_row(pw, m, members[m]["reference"]["sha256"]) for m in sorted(binds)]
    inputs = [{"member": r["member"], "input_npz_sha256": input_npz(members[r["member"][:-4]]), "rerun": r["rerun"]}
              for r in rows]
    out.mkdir()
    ms = write_x(out / "class-manifest.tsv", tsv(v.MANIFEST_SCHEMA, v.MANIFEST_COLUMNS, rows))
    its = write_x(out / "class-inputs.tsv", tsv(v.INPUTS_SCHEMA, v.INPUTS_COLUMNS, inputs))
    argv = ["--scope", "rows", "--class", f.F0_CLASS, "--manifest", str(out / "class-manifest.tsv"),
            "--expect-manifest-sha256", ms, "--root", str(pw), "--input-table", str(out / "class-inputs.tsv"),
            "--expect-input-table-sha256", its, "--gate", str(gate), "--expect-gate-sha256", gate_sha,
            "--expect-gate-code-sha256", code, "--gate-fetch", str(fetch), "--gate-submit", str(submit),
            "--gate-anchor", str(anchor), "--f0-members", str(F0_MEMBERS), "--expect-f0-members-sha256",
            F0_MEMBERS_SHA, "--expect-code-sha256", str(SAMECODE), "--report", str(out / "class-verify.json")]
    rc = f.main(argv)
    if rc not in (0, 3) or not (out / "class-verify.json").is_file():
        raise Refused(f"the F0 consumer refused (rc {rc})")
    raw = read_regular(out / "class-verify.json")
    rep = json.loads(raw)
    ok = rc == 0
    if rep.get("schema") != f.SCOPED_SCHEMA or rep["C-COMPLETE-SCOPED"]["pass"] is not ok:
        raise Refused("the consumer's report disagrees with its return code")
    rec = {"schema": SCHEMA, "verdict": f.SCOPED_TOKEN[ok], "mode": "f0-gate-rows", "claim": f.claim(rep["scope"]),
           "pw": pw.name, "gate": {"path": str(gate.relative_to(REPO)), "sha256": gate_sha, "code_sha256": code,
                                   "fetch": str(fetch.relative_to(REPO)), "submit": str(submit.relative_to(REPO)),
                                   "anchor": str(anchor.relative_to(REPO))},
           "f0_members_sha256": F0_MEMBERS_SHA, "samecode_sha256": SAMECODE_SHA,
           "code_error": rep.get("code_error"), "n_members": len(rows), "manifest_sha256": ms,
           "inputs_sha256": its, "report_sha256": sha(raw), "consumer_rc": rc,
           "C-COMPLETE-SCOPED": rep["C-COMPLETE-SCOPED"], "C-GATE": {"pass": rep["C-GATE"]["pass"],
                                                                     "failed": len(rep["C-GATE"]["failed"])},
           "scope_limit": SCOPE_LIMIT}
    WRITTEN.clear()
    WRITTEN.update(path=str(out / "f0-class.json"),
                   sha256=write_x(out / "f0-class.json", json.dumps(rec, indent=1, sort_keys=True) + "\n"))
    return (0 if ok else 3), rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--gate-dir", required=True)
    ap.add_argument("--expect-gate-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if os.path.islink(a.pw):
            raise Refused(f"{a.pw} is a symlink")
        rc, rec = run(Path(os.path.realpath(a.pw)), a.gate_dir, a.expect_gate_sha256, a.out)
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
            RecursionError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(f"f0 class: verdict={rec['verdict']} {rec['claim']} ({rec['n_members']} members held to the gate)")
    print(SCOPE_LIMIT)
    return rc


if __name__ == "__main__":
    sys.exit(main())
