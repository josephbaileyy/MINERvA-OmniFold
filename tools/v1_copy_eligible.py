#!/usr/bin/env python3
"""tools/v1_copy_eligible.py <main-head> <v1-base> <v1-head> [--main-base SHA] [--repo DIR] [--main-ref REF]
v1_copy_eligible.py --self-test

Decides, by code, whether a note/v1 copy of a main-lineage note change may run the REDUCED v1 gate (build_all +
check_sec4 + self-test + RECORDS-MOVE + sync_build's text checks) instead of full vm_gates (laptop director's approval,
2026-12-10, on this condition). Prints exactly one verdict line, last:
    V1-COPY :: ELIGIBLE <reason>        (exit 0)
    V1-COPY :: FULL-GATES <reason>      (exit 1; also on ANY error: it fails closed)

main-base B = --main-base (full sha; must be an ancestor of main-head), else git merge-base <main-head> <main-ref>
(default origin/main). B == main-head (e.g. the PR already merged and no --main-base given) => FULL-GATES.
Every path that differs between <v1-base> and <v1-head> must be one of:
  (a) a byte copy: blob(v1-head) == blob(main-head) and blob(v1-base) == blob(B) (a missing path counts as a value,
      so a deletion copied from main qualifies under the same rule);
  (b) docs/analysis-note/check_sec4_receipts.py or test_check_sec4_receipts.py from a CLEAN 3-way merge: the merge
      is re-run with `git merge-tree --write-tree` on synthetic commits (base tree B, ours v1-base, theirs main-head;
      git 2.39 has no --merge-base), the path must not be conflicted, and blob(v1-head) must equal the merged blob.
Anything else (an extra file, a conflicted merge, a resolver-edited merge result, a non-ancestor v1-base) => FULL-GATES.
--repo defaults to the current directory. Tests: tools/test_v1_copy_eligible.py (one pytest test per case and per mutant);
mutant record: tools/v1_copy_eligible.MUTANTS.md.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

MERGED = {"docs/analysis-note/check_sec4_receipts.py", "docs/analysis-note/test_check_sec4_receipts.py"}
SHA40 = set("0123456789abcdef")


def git(repo: str, *args: str, ok=(0,), env=None) -> tuple[int, str]:
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=env)
    if p.returncode not in ok:
        raise RuntimeError(f"git {' '.join(args)} rc={p.returncode}: {p.stderr.strip()[:200]}")
    return p.returncode, p.stdout


def blob(repo: str, rev: str, path: str) -> str:
    rc, out = git(repo, "rev-parse", "--verify", "-q", f"{rev}:{path}", ok=(0, 1))
    return out.strip() if rc == 0 else "MISSING"


def decide(repo: str, H: str, V: str, W: str, main_ref: str, main_base: str | None = None) -> tuple[bool, str]:
    for name, x in (("main-head", H), ("v1-base", V), ("v1-head", W)) + ((("main-base", main_base),) if main_base else ()):
        if len(x) != 40 or not set(x) <= SHA40:
            return False, f"{name} is not a full 40-hex sha: {x!r}"
        git(repo, "cat-file", "-e", f"{x}^{{commit}}")
    if main_base:
        if git(repo, "merge-base", "--is-ancestor", main_base, H, ok=(0, 1))[0] != 0:
            return False, f"main-base {main_base[:8]} is not an ancestor of main-head {H[:8]}"
        B = main_base
    else:
        B = git(repo, "merge-base", H, main_ref)[1].strip()
    if B == H:
        return False, f"main-base equals main-head {H[:8]} (already merged into {main_ref}?): pass --main-base"
    rc, _ = git(repo, "merge-base", "--is-ancestor", V, W, ok=(0, 1))
    if rc != 0:
        return False, f"v1-base {V[:8]} is not an ancestor of v1-head {W[:8]}"
    changed = [p for p in git(repo, "diff", "--name-only", "--no-renames", V, W)[1].split("\n") if p]
    if not changed:
        return False, "v1-head changes nothing relative to v1-base"
    merged_tree, conflicted = None, set()
    reasons = []
    for p in changed:
        bw, bh, bv, bb = blob(repo, W, p), blob(repo, H, p), blob(repo, V, p), blob(repo, B, p)
        if p in MERGED:
            if merged_tree is None:
                env = dict(os.environ, GIT_AUTHOR_NAME="v1-copy-eligible", GIT_AUTHOR_EMAIL="x@invalid",
                           GIT_COMMITTER_NAME="v1-copy-eligible", GIT_COMMITTER_EMAIL="x@invalid",
                           GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
                cb = git(repo, "commit-tree", f"{B}^{{tree}}", "-m", "base", env=env)[1].strip()
                co = git(repo, "commit-tree", f"{V}^{{tree}}", "-p", cb, "-m", "ours", env=env)[1].strip()
                ct = git(repo, "commit-tree", f"{H}^{{tree}}", "-p", cb, "-m", "theirs", env=env)[1].strip()
                rc, out = git(repo, "merge-tree", "--write-tree", "--name-only", co, ct, ok=(0, 1))
                lines = out.split("\n")
                merged_tree = lines[0].strip()
                # with --name-only, the conflicted paths follow the tree line up to the first blank line
                for ln in lines[1:]:
                    if not ln.strip():
                        break
                    conflicted.add(ln.strip())
            if p in conflicted:
                return False, f"{p}: the 3-way merge (base {B[:8]}, ours {V[:8]}, theirs {H[:8]}) has conflicts"
            bm = blob(repo, merged_tree, p)
            if bw != bm:
                return False, f"{p}: v1-head blob {bw[:8]} != clean-merge blob {bm[:8]} (resolver or hand edit)"
            reasons.append(f"3WAY {p}")
            continue
        if bw == bh and bv == bb:
            reasons.append(f"COPY {p}")
            continue
        why = []
        if bw != bh:
            why.append(f"v1-head {bw[:8]} != main-head {bh[:8]}")
        if bv != bb:
            why.append(f"v1-base {bv[:8]} != main-base {bb[:8]}")
        return False, f"{p}: not a byte copy ({'; '.join(why)})"
    return True, f"{len(changed)} path(s), main-base {B[:8]}: " + ", ".join(reasons)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    try:
        repo, main_ref, main_base, pos = ".", "origin/main", None, []
        it = iter(argv)
        for a in it:
            if a == "--repo":
                repo = next(it)
            elif a == "--main-ref":
                main_ref = next(it)
            elif a == "--main-base":
                main_base = next(it)
            else:
                pos.append(a)
        if len(pos) != 3:
            raise RuntimeError("usage: v1_copy_eligible.py <main-head> <v1-base> <v1-head> [--main-base SHA] [--repo DIR] [--main-ref REF]")
        ok, why = decide(repo, *pos, main_ref, main_base)
    except Exception as e:  # fail closed
        ok, why = False, f"error: {e}"
    print(f"V1-COPY :: {'ELIGIBLE' if ok else 'FULL-GATES'} {why}")
    return 0 if ok else 1


# ---------------------------------------------------------------- self-test (each branch, each with a mutant)
CK = "docs/analysis-note/check_sec4_receipts.py"
TX = "docs/analysis-note/main_note.tex"


def _fixture(tmp: str) -> dict:
    r = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(r, "docs/analysis-note"))
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@invalid")

    def run(*a):
        return subprocess.run(["git", "-C", r, *a], capture_output=True, text=True, env=env, check=True).stdout.strip()

    def put(path, text):
        with open(os.path.join(r, path), "w") as f:
            f.write(text)

    def commit(msg):
        run("add", "-A")
        run("commit", "-q", "-m", msg)
        return run("rev-parse", "HEAD")

    run("init", "-q", "-b", "main")
    ck = "".join(f"row {i}\n" for i in range(40))
    put(CK, ck)
    put(TX, "old disclosure\n")
    put("docs/analysis-note/other.tex", "other\n")
    B = commit("base")
    # main change: one row edited near the top, the disclosure edited
    put(CK, ck.replace("row 3\n", "row 3 retired\n"))
    put(TX, "new disclosure\n")
    H = commit("main change")
    run("update-ref", "refs/remotes/origin/main", B)  # the change is not yet on main
    run("update-ref", "refs/remotes/merged/main", H)  # the same change after its PR merged
    # v1 lineage: from B, v1 lacks a guard near the bottom (row 35)
    run("checkout", "-q", "-b", "v1", B)
    put(CK, ck.replace("row 35\n", ""))
    V = commit("v1 base")
    clean_ck = ck.replace("row 3\n", "row 3 retired\n").replace("row 35\n", "")

    def variant(name, ck_text, tx_text, extra=None, base=V):
        run("checkout", "-q", "-B", f"w-{name}", base)
        put(CK, ck_text)
        put(TX, tx_text)
        if extra:
            put(*extra)
        return commit(name)

    cases = {
        "eligible": (variant("eligible", clean_ck, "new disclosure\n"), True),
        "extra-file": (variant("extra", clean_ck, "new disclosure\n", ("docs/analysis-note/other.tex", "edited\n")), False),
        "resolver-touched": (variant("resolver", clean_ck + "resolver line\n", "new disclosure\n"), False),
        "not-a-copy": (variant("notcopy", clean_ck, "new disclosure, hand-edited\n"), False),
    }
    # conflicting: v1 base edits the same row main edits
    run("checkout", "-q", "-b", "v1c", B)
    put(CK, ck.replace("row 3\n", "row 3 v1-only\n"))
    Vc = commit("v1 base conflicting")
    run("checkout", "-q", "-B", "w-conflict", Vc)
    put(CK, ck.replace("row 3\n", "row 3 retired\n"))
    put(TX, "new disclosure\n")
    cases["conflicting"] = (commit("conflict"), False, Vc)
    # v1 diverged from main-base in a copied file: the copy would overwrite v1-only text
    run("checkout", "-q", "-b", "v1d", B)
    put(CK, ck.replace("row 35\n", ""))
    put(TX, "v1-only disclosure\n")
    Vd = commit("v1 base diverged")
    cases["v1-diverged"] = (variant("diverged", clean_ck, "new disclosure\n", base=Vd), False, Vd)
    # conflict markers committed: v1-head carries exactly the conflicted merge-tree blob
    env2 = dict(env, GIT_AUTHOR_NAME="v1-copy-eligible", GIT_AUTHOR_EMAIL="x@invalid", GIT_COMMITTER_NAME="v1-copy-eligible",
                GIT_COMMITTER_EMAIL="x@invalid", GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
    def ct(tree, parent, msg):
        a = ["git", "-C", r, "commit-tree", f"{tree}^{{tree}}", "-m", msg] + (["-p", parent] if parent else [])
        return subprocess.run(a, capture_output=True, text=True, env=env2, check=True).stdout.strip()
    cb = ct(B, None, "base")
    mt = subprocess.run(["git", "-C", r, "merge-tree", "--write-tree", "--name-only", ct(Vc, cb, "ours"), ct(H, cb, "theirs")],
                        capture_output=True, text=True).stdout.split("\n")[0].strip()
    marked = subprocess.run(["git", "-C", r, "show", f"{mt}:{CK}"], capture_output=True, text=True, check=True).stdout
    assert "<<<<<<<" in marked
    run("checkout", "-q", "-B", "w-markers", Vc)
    put(CK, marked)
    put(TX, "new disclosure\n")
    cases["conflict-markers-committed"] = (commit("markers"), False, Vc)
    # an explicit main-base that is not an ancestor of main-head but has main-base's blobs for every changed path
    run("checkout", "-q", "-b", "side", B)
    put("docs/analysis-note/unrelated.txt", "side\n")
    Vx = commit("side")
    W = cases["eligible"][0]
    cases["merged-no-base"] = (W, False, V, "merged/main", None)
    cases["merged-explicit-base"] = (W, True, V, "merged/main", B)
    cases["bad-explicit-base"] = (W, False, V, "origin/main", Vx)
    return {"repo": r, "H": H, "V": V, "cases": cases}


def _run_cases(decide_fn, fx) -> list[str]:
    bad = []
    for name, spec in fx["cases"].items():
        W, want = spec[0], spec[1]
        V = spec[2] if len(spec) > 2 else fx["V"]
        ref = spec[3] if len(spec) > 3 else "origin/main"
        mb = spec[4] if len(spec) > 4 else None
        try:
            got, why = decide_fn(fx["repo"], fx["H"], V, W, ref, mb)
        except Exception as e:
            got, why = False, f"error {e}"
        if got != want:
            bad.append(f"{name}: want {'ELIGIBLE' if want else 'FULL-GATES'}, got {'ELIGIBLE' if got else 'FULL-GATES'} ({why})")
    return bad


MUTANTS = (  # (name, old, new): each must make at least one case give the wrong verdict
    ("conflict check skipped", "            if p in conflicted:\n", "            if False:\n"),
    ("merged-blob check skipped", "            if bw != bm:\n", "            if False:\n"),
    ("copy rule ignores main-head", "        if bw == bh and bv == bb:\n", "        if bv == bb:\n"),
    ("copy rule ignores v1-base", "        if bw == bh and bv == bb:\n", "        if bw == bh:\n"),
    # (the "B == H" guard has no mutant: on that input the copy and 3-way rules always reject too; it only names the cause)
    ("explicit base not ancestry-checked", "        if git(repo, \"merge-base\", \"--is-ancestor\", main_base, H, ok=(0, 1))[0] != 0:\n", "        if False:\n"),
    ("unlisted file passes", "        return False, f\"{p}: not a byte copy", "        continue\n        return False, f\"{p}: not a byte copy"),
)


def self_test() -> int:
    src = open(os.path.abspath(__file__)).read()
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        fx = _fixture(tmp)
        bad = _run_cases(decide, fx)
        for b in bad:
            ok = False
            print(f"  FAIL  {b}")
        if not bad:
            print(f"  ok    {len(fx['cases'])} cases give the expected verdict ({', '.join(fx['cases'])})")
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                ok = False
                print(f"  NOT FOUND  mutant '{name}'")
                continue
            ns: dict = {}
            exec(compile(src.replace(old, new), "<mutant>", "exec"), ns)
            caught = _run_cases(ns["decide"], fx)
            if caught:
                print(f"  caught      mutant '{name}' ({caught[0].split(':')[0]})")
            else:
                ok = False
                print(f"  NOT CAUGHT  mutant '{name}'")
    print(f"V1-COPY SELF-TEST :: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
