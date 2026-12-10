#!/usr/bin/env python3
"""Negative controls for check_rc12.py: each mutant must FAIL, and only at the check named for it.

usage: python3 -I negctl_rc12.py RC11_PKG RC12_PKG REPO SCRATCH
SCRATCH must not exist; mutant packages are copies of RC12_PKG written there (removed at the end). A package mutant's
SHA256SUMS is regenerated, so the check that catches it is the one named, not [2]. Prints one line per mutant and
"NEGCTL RC12: PASS" if every mutant fails at exactly its check, and the unmutated inputs pass. A replay mutant is
repacked with its own SHA256SUMS and the companion regenerated, so the check named is the one that must catch it.
"""
import hashlib
import io
import shutil
import tarfile
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rc12_names as rn  # noqa: E402

CHECK = HERE / "check_rc12.py"
sha = lambda b: hashlib.sha256(b).hexdigest()


def run(p11, p12, repo, *extra):
    r = subprocess.run([sys.executable, "-I", str(CHECK), str(p11), str(p12), str(repo), *extra],
                       capture_output=True, text=True)
    return r.returncode, [ln[5:] for ln in r.stdout.splitlines() if ln.startswith("FAIL ")]


def resum(d: Path):
    names = ["README.md"] * (d / "README.md").is_file() + sorted(str(p.relative_to(d)) for p in d.rglob("*")
                                   if p.is_file() and p.name != "SHA256SUMS" and str(p.relative_to(d)) != "README.md")
    (d / "SHA256SUMS").write_text("".join(f"{sha((d / n).read_bytes())}  {n}\n" for n in names))


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    p11, p12, repo, scratch = (Path(a) for a in argv[1:])
    if scratch.exists():
        raise SystemExit(f"{scratch} exists")
    scratch.mkdir(parents=True)
    table = rn.TABLE.read_text().splitlines(keepends=True)
    tex = subprocess.run(["git", "-C", str(repo), "show", f"{__import__('check_rc12').D3_COMMIT}:{rn.APPD}"],
                         check=True, capture_output=True, text=True).stdout
    results = []

    def expect(name, tag, rc_fails, must=None):
        rc, fails = rc_fails
        tags = tag if isinstance(tag, tuple) else (tag,)
        ok = rc == 1 and bool(fails) and all(f.startswith(tags) for f in fails) and all(any(f.startswith(t) for f in fails) for t in tags)
        ok = ok and (must is None or any(must in f for f in fails))
        results.append(ok)
        print(f"[{'ok' if ok else 'BAD'}] {name}: rc={rc}, {len(fails)} FAIL lines, all {'/'.join(tags)}: "
              f"{fails[0][:150] if fails else '(none)'}")

    rc, fails = run(p11, p12, repo)
    base_ok = rc == 0 and not fails
    results.append(base_ok)
    print(f"[{'ok' if base_ok else 'BAD'}] unmutated (the baseline, not a mutant): rc={rc}, {len(fails)} FAIL lines; "
          f"RENAMES.tsv sha256 {sha(rn.TABLE.read_bytes())}; check_rc12.py sha256 {sha(CHECK.read_bytes())}; "
          f"rc12_names.py sha256 {sha((HERE / 'rc12_names.py').read_bytes())}; "
          f"build_rc12_replay.py sha256 {sha((HERE / 'build_rc12_replay.py').read_bytes())}; "
          f"negctl_rc12.py sha256 {sha(Path(__file__).read_bytes())}; "
          f"package SHA256SUMS {sha((p12 / 'SHA256SUMS').read_bytes())}")

    def table_without(pred):
        t = scratch / f"t{len(results)}.tsv"
        t.write_text("".join(table[:1] + [ln for ln in table[1:] if not pred(ln.rstrip("\n").split("\t"))]))
        return t

    expect("a D.3 pair missing from the table (C_Z)", "[1]",
           run(p11, p12, repo, "--table", str(table_without(lambda c: c[0] == "$C_Z$"))))
    expect("a renamed array missing from the table (Q_R_systematic, package)", "[4]",
           run(p11, p12, repo, "--table", str(table_without(lambda c: c[3].startswith("pkg:") and c[4] == "Q_R_systematic"))))
    t12 = scratch / "tex12.tex"
    t12.write_text(tex.replace(", and $C_{EW}$ is $V_{EW}$", ", $C_{EW}$ is $V_{EW}$, and $C_X$ is $V_X$", 1))
    expect("D.3 with a 12th pair", "[1]", run(p11, p12, repo, "--tex", str(t12)))

    def pkg_mutant(name, fn):
        d = scratch / f"pkg{len(results)}"
        shutil.copytree(p12, d)
        fn(d)
        resum(d)
        r = run(p11, d, repo)
        shutil.rmtree(d)
        return r

    def add_member(d):
        f = d / "sixteen-cell/sixteen_cell.npz"
        m = rn.npz_members(f.read_bytes())
        m["extra.npy"] = m["V_5D.npy"]
        f.write_bytes(rn.write_npz(m))

    def flip_member(d):
        f = d / "sixteen-cell/sixteen_cell.npz"
        m = rn.npz_members(f.read_bytes())
        b, c = m["V_5D.npy"]
        m["V_5D.npy"] = (b[:-1] + bytes([b[-1] ^ 1]), c)
        f.write_bytes(rn.write_npz(m))

    def flip_csv(d):
        f = d / "sixteen-cell/V_5D.csv"
        b = f.read_bytes()
        f.write_bytes(b[:-2] + bytes([b[-2] ^ 1]) + b[-1:])

    expect("an extra array in sixteen_cell.npz", "[4]", pkg_mutant("extra", add_member))
    expect("one bit changed in V_5D's .npy bytes", "[4]", pkg_mutant("flip", flip_member))
    expect("one bit changed in sixteen-cell/V_5D.csv", "[3]", pkg_mutant("csv", flip_csv))
    expect("an extra file in the package", "[3]", pkg_mutant("file", lambda d: (d / "sixteen-cell/extra.csv").write_text("x\n")))
    expect("an old name left as a file (V_5D.csv also as C_rep.csv)", ("[3]", "[6]"),
           pkg_mutant("old", lambda d: shutil.copyfile(d / "sixteen-cell/V_5D.csv", d / "sixteen-cell/C_rep.csv")))
    def table_edit(fn):
        t = scratch / f"t{len(results)}.tsv"
        rows = [ln.rstrip("\n").split("\t") for ln in table[1:]]
        t.write_text("".join(table[:1] + ["\t".join(c) + "\n" for c in fn(rows)]))
        return t

    def reassign(rows):  # the reader's case: C_eavailW -> V_EW filed under C_Z, C_EW marked "-"
        out = [c for c in rows if c[0] not in ("$C_Z$", "$C_{EW}$")]
        return out + [["$C_Z$", "$V_Z$", "V_Z", "pkg:result-products-5d/covariance_eavailW.npz", "C_eavailW", "V_EW"],
                      ["$C_{EW}$", "$V_{EW}$", "V_EW", "-", "-", "-"]]
    expect("a row moved to another pair (C_eavailW under C_Z, C_EW '-'): the pair binding", "[1]",
           run(p11, p12, repo, "--table", str(table_edit(reassign))), must="its stem C_eavailW is not C_Z")
    expect("a row twice", "[1]", run(p11, p12, repo, "--table", str(table_edit(lambda r: r + [r[0]]))))
    expect("a pair marked '-' whose old stem RC11 names (C_EW)", ("[1]", "[3]"),
           run(p11, p12, repo, "--table", str(table_edit(lambda r: [c for c in r if c[0] != "$C_{EW}$"]
                                                         + [["$C_{EW}$", "$V_{EW}$", "V_EW", "-", "-", "-"]]))))

    def swap_rows(rows):
        for c in rows:
            if c[3] == "pkg:result-products-2d/result_2d.npz" and c[4] in ("Q_R_systematic", "Q_R_statistical"):
                c[5] = {"Q_R_systematic": "V_2D_statistical", "Q_R_statistical": "V_2D_systematic"}[c[4]]
        return rows

    def swap_members(d):
        f = d / "result-products-2d/result_2d.npz"
        m = rn.npz_members(f.read_bytes())
        sw = {"V_2D_systematic.npy": "V_2D_statistical.npy", "V_2D_statistical.npy": "V_2D_systematic.npy"}
        f.write_bytes(rn.write_npz({sw.get(k, k): v for k, v in m.items()}))
    tsw = table_edit(swap_rows)
    d = scratch / "swap"
    shutil.copytree(p12, d); swap_members(d); resum(d)
    expect("systematic and statistical swapped in the table and the package alike", "[1]",
           run(p11, d, repo, "--table", str(tsw)))
    shutil.rmtree(d)

    def drop_member(d):
        f = d / "sixteen-cell/sixteen_cell.npz"
        m = rn.npz_members(f.read_bytes())
        del m["V_resp.npy"]
        f.write_bytes(rn.write_npz(m))
    expect("an array deleted from sixteen_cell.npz", "[4]", pkg_mutant("drop", drop_member))
    expect("README.md missing", "[3]", pkg_mutant("readme", lambda d: (d / "README.md").unlink()))
    expect("the replay companion missing", "[3]", pkg_mutant("comp", lambda d: (d / "replay/RC12-SHA256SUMS.txt").unlink()))

    def bad_digest(d):
        f = d / "replay/RC12-SHA256SUMS.txt"
        ls = f.read_text().splitlines()
        i = next(i for i, ln in enumerate(ls) if ln.endswith("  ./README.md"))
        ls[i] = ("0" if ls[i][0] != "0" else "1") + ls[i][1:]
        f.write_text("\n".join(ls) + "\n")
    expect("a wrong member digest in the replay companion", "[3]", pkg_mutant("digest", bad_digest),
           must="does not name the tarball's sha256")

    top = "minerva-omnifold-article-release-rc12"
    tname = "replay/minerva-omnifold-article-release-rc12.tar.gz"

    def repack(d, fn):
        """Rewrite the replay tarball: fn(list of (TarInfo, bytes or None)) -> list; inner SHA256SUMS and the companion
        are regenerated from the result."""
        with tarfile.open(d / tname, "r:gz") as t:
            ms = [(m, t.extractfile(m).read() if m.isfile() else None) for m in t.getmembers()]
        ms = fn(ms)
        files = {}
        for m, b in ms:
            if m.isfile() and m.name != f"{top}/SHA256SUMS":
                files[m.name[len(top) + 1:]] = b
        inner = "".join(f"{sha(b)}  ./{n}\n" for n, b in sorted(files.items())).encode()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            for m, b in ms:
                if m.name == f"{top}/SHA256SUMS":
                    b = inner; m.size = len(b)
                t.addfile(m, io.BytesIO(b) if b is not None else None)
        (d / tname).write_bytes(buf.getvalue())
        (d / "replay/RC12-SHA256SUMS.txt").write_text(
            f"# mutant\n{sha(buf.getvalue())}  {Path(tname).name}\n# contents\n" + inner.decode())

    def replay_mutant(name, fn, table_path=None):
        d = scratch / f"rep{len(results)}"
        shutil.copytree(p12, d)
        repack(d, fn)
        resum(d)
        r = run(p11, d, repo, *(["--table", str(table_path)] if table_path else []))
        shutil.rmtree(d)
        return r

    def change_replay_array(ms):
        out = []
        for m, b in ms:
            if m.name == f"{top}/data/twod/result_2d.npz":
                mm = rn.npz_members(b)
                v, c = mm["V_2D.npy"]
                mm["V_2D.npy"] = (v[:-1] + bytes([v[-1] ^ 1]), c)
                b = rn.write_npz(mm); m.size = len(b)
            out.append((m, b))
        return out
    expect("the replay's rename rows removed (its npz then differs from RC11's unexplained; one array also changed)", "[5]",
           replay_mutant("rep-array", change_replay_array,
                         table_without(lambda c: c[3].startswith("replay:"))))

    def dup(ms):
        readme = next((m, b) for m, b in ms if m.name == f"{top}/README.md")
        m2 = tarfile.TarInfo(readme[0].name); m2.size = len(readme[1]); m2.mode = readme[0].mode
        return ms + [(m2, readme[1])]

    def link(ms):
        ln = tarfile.TarInfo(f"{top}/code/link"); ln.type = tarfile.SYMTYPE; ln.linkname = "../README.md"
        return ms + [(ln, None)]

    def dir_under_file(ms):
        d = tarfile.TarInfo(f"{top}/README.md/extra"); d.type = tarfile.DIRTYPE; d.mode = 0o755
        return ms + [(d, None)]

    def edit_member(rel, fn):
        def f(ms):
            out = []
            for m, b in ms:
                if m.name == f"{top}/{rel}":
                    b = fn(b); m.size = len(b)
                out.append((m, b))
            return out
        return f
    expect("the replay with README.md twice", "[5]", replay_mutant("rep-dup", dup), must="occurs twice")
    expect("the replay with a symlink", "[5]", replay_mutant("rep-link", link), must="not a regular file or directory")
    expect("the replay with a directory under README.md", "[5]", replay_mutant("rep-dir", dir_under_file),
           must="lies under a regular file")
    expect("a value changed in expected/values.tex (checksums regenerated)", "[5]",
           replay_mutant("rep-values", edit_member("expected/values.tex",
                         lambda b: b.replace(b"\\newcommand{\\uqMedian}{", b"\\newcommand{\\uqMedian}{9", 1))),
           must="RC11's macros changed")
    expect("a line added to code/verify_rc.py (checksums regenerated)", "[5]",
           replay_mutant("rep-src", edit_member("code/verify_rc.py", lambda b: b + b"ok = True\n")),
           must="is not the reviewed version")

    d = scratch / "inner"
    shutil.copytree(p12, d)
    repack(d, lambda ms: ms)
    tb = d / tname
    with tarfile.open(tb, "r:gz") as t:
        ms = [(m, t.extractfile(m).read() if m.isfile() else None) for m in t.getmembers()]
    out = []
    for m, b in ms:
        if m.name == f"{top}/SHA256SUMS":
            ls = b.decode().splitlines()
            i = next(i for i, ln in enumerate(ls) if ln.endswith("  ./README.md"))
            ls[i] = ("0" if ls[i][0] != "0" else "1") + ls[i][1:]
            b = ("\n".join(ls) + "\n").encode(); m.size = len(b)
        out.append((m, b))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for m, b in out:
            t.addfile(m, io.BytesIO(b) if b is not None else None)
    tb.write_bytes(buf.getvalue())
    inner = next(b for m, b in out if m.name == f"{top}/SHA256SUMS").decode()
    (d / "replay/RC12-SHA256SUMS.txt").write_text(f"# mutant\n{sha(buf.getvalue())}  {Path(tname).name}\n# contents\n" + inner)
    resum(d)
    expect("the tarball's own SHA256SUMS wrong for one member, the companion agreeing with it", "[3]",
           run(p11, d, repo), must="does not name the tarball's sha256")
    shutil.rmtree(d)

    shutil.rmtree(scratch)
    ok = all(results)
    print("NEGCTL RC12:", "PASS" if ok else "FAIL", f"({sum(results) - 1}/{len(results) - 1} mutants caught at their check; "
          f"baseline {'passes' if results[0] else 'FAILS'})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
