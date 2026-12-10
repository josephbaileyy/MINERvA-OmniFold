#!/usr/bin/env python3
"""Build the RC12 replay tarball from RC11's: the note's symbols in data/twod/result_2d.npz, and the figure subset.

usage: python3 -I build_rc12_replay.py REPO RC11_TARBALL SUBSET_DIR OUT
  REPO          the analysis repository (build_rc.py is read from git at the commit RC10 and RC11 used; RENAMES.tsv and
                src/replay/ are read from this directory)
  RC11_TARBALL  minerva-omnifold-article-release-rc11.tar.gz (sha256 77b63784...)
  SUBSET_DIR    the figure subset's directory: fig_arrays_fig2fig3.npz and check_subset.py (sha256s pinned below)
  OUT           where to write minerva-omnifold-article-release-rc12.tar.gz and RC12-SHA256SUMS.txt (must not exist)

Assembled as rc11/build_rc11_replay.py assembled RC11: build_rc.py's build() imported unchanged, the package's
SHA256SUMS regenerated in the same format, two builds that must be byte-identical. Checks, each fatal:
  1. RC11's sha256; build_rc.py's sha256; the subset's and check_subset.py's sha256s;
  2. data/twod/result_2d.npz: RC11's with the RENAMES.tsv keys of its "replay:" container renamed, every .npy member's
     bytes RC11's (rc12_names.rename_npz), and no old name left;
  3b. expected/values.tex is the analysis note's docs/analysis-note/values.tex at M, origin/main when the build runs
     (the compute-director's ruling (a), 2026-12-09, as RC10 did): its bytes equal `git show M:...`, it defines every
     macro RC11's defines with the same value, once, outside comments; the macros it adds are exactly ADDED_MACROS;
     and README.md names M;
  3. the four edited sources (src/replay/) have the sha256s in SRC_SHA, the versions reviewed; code/twod_numbers.py is
     RC11's with exactly the substitutions in TWOD_SUBS; code/figs/make_figs.py and code/verify_rc.py contain RC11's
     lines in order, with lines only added, except the lines in EDITED; README.md differs from RC11's;
  4. the subset: check_subset.py passes on it with --parent against RC11's data/figs/fig_arrays.npz, which compares
     its 8 arrays (dtype, shape, bytes) and reads no other array of the parent;
  5. every other member's bytes are RC11's; the members are RC11's plus ADDED;
  6. two builds are byte-identical; reading the built tarball back gives these bytes, with RC11's member metadata.
Tarballs (RC11's and the built one) are read as regular files and directories only, no path twice.
"""
import difflib
import re
import hashlib
import importlib.util
import io
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rc12_names as rn  # noqa: E402

RC11_SHA = "77b637843e16915d99c895dfb532b682de0519c96027bef95d7a7c4ff472077e"
BUILD_RC_COMMIT = "9e116f555d99e53a69f10fd0c093c361c916796d"  # as rc10/build_rc10.py and rc11/build_rc11_replay.py
BUILD_RC_SHA = "94497cb4ca4f2cb99ec149ecae05689d552d09c6a386a33630abec60199eafd6"
SUBSET_SHA = "1c5072b3f2f55303fce72fa7bf8f5a45d77cd22d8fee849f4ecc0a30f9eae98e"  # cov2d's export, 2026-12-09
CHECK_SUBSET_SHA = "f104f969849acf04e8c13c8c742625bdde0f0da9baee426c1a729881ed46265b"
OLD, NEW = "minerva-omnifold-article-release-rc11", "minerva-omnifold-article-release-rc12"
NPZ = "data/twod/result_2d.npz"
SRC = {"README.md", "code/twod_numbers.py", "code/figs/make_figs.py", "code/verify_rc.py"}
VALUES = "expected/values.tex"
MACRO = re.compile(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}")
ADDED_MACROS = {"tuneVoneTot"}  # main's macros since RC11 (55e6fb98); the README's change list names it
SRC_SHA = {  # the reviewed src/replay/ files; a changed byte changes the pin, which goes back to review
    "README.md": "0f1fc08af2bacca421d03dfad1939c5a340d5b5507f95a1451625859936ab029",
    "code/twod_numbers.py": "08928f225731ea4d62f5ccc15ea748a968ad36c09bbbaee9e029410a95af0eb4",
    "code/figs/make_figs.py": "c48453d003c62b5b06ca421760806e8e39d52efbca53b26fb341813af2d4a471",
    "code/verify_rc.py": "10b2164e3ae3b8b9c85c34a5e58159ae75e95d7c1a08b6f5790509c2b0a2ed93",
}
ADDED = {"data/figs/fig_arrays_fig2fig3.npz": "fig_arrays_fig2fig3.npz", "code/figs/check_subset.py": "check_subset.py"}
TWOD_SUBS = [
    ("Q_R is its covariance, with its blocks and the separately labeled C_model.",
     "V_2D is its covariance, with its terms and the separately labeled V_prior."),
    ('t["Q_R"]', 't["V_2D"]'),
    ('t["Q_R_without_run_period"]', 't["V_2D_without_run_period"]'),
    ('t["C_model_abs"]', 't["V_prior_abs"]'),
]
# RC11 lines that RC12 replaces (all other RC11 lines are kept, in order)
EDITED = {
    "code/figs/make_figs.py": {
        "    if a.twod:  # RC9: draw the reported 2D result in Fig. 1, on the same 14 x 16 grid and reported cells",
        "    fig1(z1, a.outdir, uq); fig2(z, a.outdir); fig3(z, a.outdir)",
        '    print("wrote", sorted(p.name for p in a.outdir.glob("fig*.pdf")))',
    },
    "code/verify_rc.py": set(),
}
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"build_rc12_replay: {msg}")


def members(blob, top):
    out = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
        for m in t.getmembers():
            if m.name != top and not m.name.startswith(top + "/"):
                stop(f"member {m.name} is outside {top}/")
            if not (m.isfile() or m.isdir()):
                stop(f"member {m.name} is not a regular file or directory")
            rel = m.name[len(top) + 1:]
            if rel in out:
                stop(f"member {m.name} occurs twice")
            data = t.extractfile(m).read() if m.isfile() else None
            out[rel] = ((m.type, m.mode, m.mtime, m.uid, m.gid, m.uname, m.gname), data)
    return out


def additive(old: str, new: str, edited: set[str]) -> list[str]:
    """New's lines minus old's: stops unless every old line not in `edited` survives, in order."""
    a, b = old.splitlines(), new.splitlines()
    removed, added = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op in ("delete", "replace"):
            removed += a[i1:i2]
        if op in ("insert", "replace"):
            added += b[j1:j2]
    if sorted(removed) != sorted(edited):
        stop(f"removed lines {removed} are not exactly the listed edits {sorted(edited)}")
    return added


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    repo, rc11p, subdir, out = (Path(a) for a in argv[1:])
    if out.exists():
        stop(f"{out} exists")
    br_src = subprocess.run(["git", "-C", str(repo), "show", f"{BUILD_RC_COMMIT}:publication/release/build_rc.py"],
                            check=True, capture_output=True).stdout
    if sha(br_src) != BUILD_RC_SHA:
        stop("build_rc.py is not the one RC10 and RC11 used")
    b11 = rc11p.read_bytes()
    if sha(b11) != RC11_SHA:
        stop(f"{rc11p} is not RC11")
    sub = {rel: (subdir / src).read_bytes() for rel, src in ADDED.items()}
    if sha(sub["data/figs/fig_arrays_fig2fig3.npz"]) != SUBSET_SHA or sha(sub["code/figs/check_subset.py"]) != CHECK_SUBSET_SHA:
        stop("the subset or check_subset.py is not the pinned one")
    print(f"[1] RC11 {RC11_SHA[:16]}...; build_rc.py {BUILD_RC_SHA[:16]}... (git {BUILD_RC_COMMIT[:8]}); "
          f"subset {SUBSET_SHA[:16]}...; check_subset.py {CHECK_SUBSET_SHA[:16]}...")
    m11 = members(b11, OLD)
    rc11 = {r: d for r, (_, d) in m11.items() if d is not None}
    files = {r: d for r, d in rc11.items() if r != "SHA256SUMS"}

    # 2. the renamed npz
    keymap = rn.key_maps(rn.read_table())[f"replay:{NPZ}"]
    new_npz = rn.rename_npz(rc11[NPZ], keymap)
    a_m, b_m = rn.npz_members(rc11[NPZ]), rn.npz_members(new_npz)
    inv = {v: k for k, v in keymap.items()}
    if [inv.get(n[:-4], n[:-4]) for n in b_m] != [n[:-4] for n in a_m]:
        stop(f"{NPZ}: the renamed member list is not RC11's under RENAMES.tsv")
    for n, v in b_m.items():
        if v != a_m[inv.get(n[:-4], n[:-4]) + ".npy"]:
            stop(f"{NPZ}: {n}'s bytes or compression differ from RC11's")
    left = [n for n in b_m if rn.OLD_NAME.search(n)]
    if left:
        stop(f"{NPZ}: old names left: {left}")
    files[NPZ] = new_npz
    print(f"[2] {NPZ}: {len(keymap)} keys renamed ({', '.join(f'{k}->{v}' for k, v in keymap.items())}); "
          f"all {len(b_m)} members' bytes are RC11's")

    # 3. the edited sources
    src = {r: (HERE / "src/replay" / r).read_bytes() for r in SRC}
    bad = sorted(r for r in SRC if sha(src[r]) != SRC_SHA[r])
    if bad or set(SRC_SHA) != SRC:
        stop(f"src/replay/ {bad} are not the reviewed versions (SRC_SHA)")
    t = rc11["code/twod_numbers.py"].decode()
    for a, b in TWOD_SUBS:
        if t.count(a) != 1:
            stop(f"twod_numbers.py: {a!r} occurs {t.count(a)} times in RC11's")
        t = t.replace(a, b)
    if t.encode() != src["code/twod_numbers.py"]:
        stop("src/replay/code/twod_numbers.py is not RC11's with TWOD_SUBS applied")
    if rn.OLD_NAME.search(t) or any(f'"{k}"' in t for k in keymap):
        stop("twod_numbers.py still reads an old key")
    for r, ed in EDITED.items():
        add = additive(rc11[r].decode(), src[r].decode(), ed)
        print(f"[3] {r}: RC11's lines kept in order except {len(ed)} edited; {len(add)} lines added")
    if src["README.md"] == rc11["README.md"]:
        stop("README.md is unchanged")
    print("[3] code/twod_numbers.py = RC11's with the 4 listed substitutions; README.md replaced")
    files.update(src)

    # 3b. the note's values.tex at M
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True).stdout
    M = git("rev-parse", "origin/main^{commit}").decode().strip()
    vt = git("show", f"{M}:docs/analysis-note/values.tex")
    def macros(text):
        live = "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in text.splitlines())  # comments dropped
        found = MACRO.findall(live)
        if len(found) != len({k for k, _ in found}):
            stop(f"values.tex defines a macro twice: {sorted(k for k, _ in found if [x for x, _ in found].count(k) > 1)}")
        return dict(found)
    old_m, new_m = macros(rc11[VALUES].decode()), macros(vt.decode())
    moved = sorted(k for k in old_m if new_m.get(k) != old_m[k])
    if moved or not old_m:
        stop(f"values.tex at {M}: RC11's macros missing or changed: {moved}")
    if set(new_m) - set(old_m) != ADDED_MACROS:
        stop(f"values.tex at {M} adds {sorted(set(new_m) - set(old_m))}, not ADDED_MACROS {sorted(ADDED_MACROS)}: "
             "the README's change list and ADDED_MACROS must be updated first")
    if f"main {M[:8]}" not in src["README.md"].decode():
        stop(f"README.md does not name main {M[:8]}")
    files[VALUES] = vt
    print(f"[3b] {VALUES} = docs/analysis-note/values.tex at main {M} (sha256 {sha(vt)}): RC11's {len(old_m)} "
          f"macros unchanged; added {sorted(set(new_m) - set(old_m))}")

    # 4. the subset against RC11's figure arrays (its 8 arrays only)
    work = out.parent / (out.name + ".tool")
    work.mkdir(parents=True)
    (work / "build_rc.py").write_bytes(br_src)
    for rel, b in sub.items():
        (work / Path(rel).name).write_bytes(b)
    (work / "parent.npz").write_bytes(rc11["data/figs/fig_arrays.npz"])
    r = subprocess.run([sys.executable, "-I", "check_subset.py", "fig_arrays_fig2fig3.npz", SUBSET_SHA, "--parent",
                        "parent.npz"], cwd=work, capture_output=True, text=True)
    (work / "parent.npz").unlink()
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
    if r.returncode != 0 or not last.startswith("SUBSET CHECK: OK (8 keys: "):
        stop(f"check_subset.py --parent: rc {r.returncode}: {last}")
    print(f"[4] check_subset.py --parent RC11's data/figs/fig_arrays.npz: {last}")
    files.update(sub)

    # 5. every other member
    same = [n for n in files if n in rc11 and files[n] == rc11[n]]
    changed = sorted(n for n in files if n in rc11 and files[n] != rc11[n])
    if changed != sorted(SRC | {NPZ, VALUES}) or sorted(set(files) - set(rc11)) != sorted(ADDED) or set(rc11) - set(files) != {"SHA256SUMS"}:
        stop(f"members: changed {changed}, added {sorted(set(files) - set(rc11))}")
    print(f"[5] {len(same)} members byte-identical to RC11's; changed {changed}; added {sorted(ADDED)}")
    files["SHA256SUMS"] = ("\n".join(f"{sha(b)}  ./{rel}" for rel, b in sorted(files.items())) + "\n").encode()

    # 6. build twice, read back
    spec = importlib.util.spec_from_file_location("build_rc", work / "build_rc.py")
    br = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(br)
    a, b = br.build(files, NEW), br.build(dict(files), NEW)
    if a != b:
        stop("two builds differ")
    m12 = members(a, NEW)
    for rel, (meta, data) in m12.items():
        if data is not None and data != files.get(rel):
            stop(f"{rel}: read back differs")
        if rel in m11 and meta != m11[rel][0]:
            stop(f"{rel}: metadata {meta} != RC11's {m11[rel][0]}")
    if {r for r, (_, d) in m12.items() if d is not None} != set(files):
        stop("read back: the file list differs")
    print(f"[6] two builds byte-identical: {sha(a)}; read back: {len(m12)} members, RC11's metadata where RC11 had them")
    out.mkdir(parents=True)
    (out / f"{NEW}.tar.gz").write_bytes(a)
    outer = [f"# RC12 tarball (byte-reproducible; assembled with publication/release/build_rc.py, sha256 "
             f"{BUILD_RC_SHA[:8]}...)", f"{sha(a)}  {NEW}.tar.gz",
             "# contents (the package's own SHA256SUMS)"] + files["SHA256SUMS"].decode().splitlines()
    (out / "RC12-SHA256SUMS.txt").write_text("\n".join(outer) + "\n")
    print(f"{NEW}.tar.gz {sha(a)} {len(a)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
