#!/usr/bin/env python3
"""BODY-MOVES: the move manifest of the body restructure into Ben's outline (PR #2, 2026-12-07) holds.

history-cuts/move-manifest-restructure-20261207.tsv (columns id, from, to, mode, sha256_utf8_no_newline, sentence) says
where every line of the removed body files went. This check proves it from git, fail-closed:

  1. the one base commit exists and is an ancestor of HEAD;
  2. every move row's source lines (git show BASE:file, lines a..b) hash to the stored sha, and the new file's lines
     c..d AS LANDED equal them: byte for byte (`verbatim move`), or with only the sectioning command name demoted
     exactly k levels (`verbatim move, demoted k`);
  3. every line of every source file is covered exactly once (moves, `dropped heading`, `dropped blank`);
  4. every line of every new file is covered exactly once (moves and `new line` rows), so nothing is undeclared;
  5. a `new line` is blank, a `%` comment, or a sectioning command whose title is in NEW_HEADINGS;
  6. no source file exists at HEAD or in the working tree, and every new file is in main_note's input closure;
  7. the \\label multiset of the source files at BASE equals that of the new files as landed.

The move is proved between two fixed sets of git objects: the BASE commit and, for each new file, its LANDING BLOB,
named in the manifest's header as `# landing <file> <blob id>` (the file's blob at the pure-move commit). Checks 2, 4,
5 and 7 read the new files from those blobs, never from the working tree, so later edits of the moved text (the cuts,
Ben's next round, readability fixes) do not turn this check red. A landing blob must exist and must have been the
content of its path in a commit reachable from HEAD. Checks 1 and 6 are made at HEAD.

SKIP only without docs/orchestration/ (the standalone note repository, as make_values_fived16 decides). In the
canonical checkout a missing manifest, base commit or file FAILS.

usage: check_move_manifest.py --check | --self-test
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = "history-cuts/move-manifest-restructure-20261207.tsv"
HEADER = ["id", "from", "to", "mode", "sha256_utf8_no_newline", "sentence"]
# The new heading titles (J1, DECISION-20261207 defaults; Joseph or Ben may change words: edit here and in the files).
NEW_HEADINGS = {
    "Datasets", "MINERvA data and detector-level simulations", "Measurement strategy", "OmniFold overview",
    "Background subtraction", "Uncertainty quantification", "Muon cross section", "Five-observable cross section",
    "Closure tests", "Hadronic observables and the five-observable cross section", "Cross-section measurement",
    "Comparison with the published muon cross section", "Hadronic observables",
}
ORDER = ["section", "subsection", "subsubsection", "paragraph"]
SECT = re.compile(r"^(\s*)\\(section|subsection|subsubsection)(\*?)\{")
NEWHEAD = re.compile(r"^\\(section|subsection|subsubsection|paragraph)\*?\{([^{}]*)\}\s*$")
LABEL = re.compile(r"\\label\{([^}]*)\}")
LANDING = re.compile(r"^# landing ([\w./-]+\.tex) ([0-9a-f]{40})$")
FROM = re.compile(r"^([\w./-]+\.tex):(\d+)-(\d+) @([0-9a-f]{40})$")
TO = re.compile(r"^([\w./-]+\.tex):(\d+)-(\d+)$")
MODE = re.compile(r"^(verbatim move(?:, demoted ([1-3]))?|dropped heading|dropped blank|new line)$")


def split_lines(text: str) -> list[str]:
    return (text[:-1] if text.endswith("\n") else text).split("\n")


def sha(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def demote(lines: list[str], k: int) -> list[str]:
    out = []
    for x in lines:
        m = SECT.match(x)
        if m:
            x = x[:m.start(2)] + ORDER[ORDER.index(m.group(2)) + k] + x[m.end(2):]
        out.append(x)
    return out


def labels(lines: list[str]) -> Counter:
    return Counter(LABEL.findall("\n".join(re.sub(r"(?<!\\)%.*", "", x) for x in lines)))


class GitTree:
    """The note directory of a git checkout: BASE files and landing blobs from git objects; HEAD and the working tree
    only for check 6 (sources absent, new files present) and the input closure."""

    def __init__(self, note_dir: Path):
        self.note = note_dir
        self.prefix = self._git("rev-parse", "--show-prefix").strip()

    def _git(self, *args: str, check: bool = True) -> str:
        r = subprocess.run(["git", "-C", str(self.note), *args], capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
        return r.stdout if r.returncode == 0 else ""

    def commit_ok(self, base: str) -> str:
        if subprocess.run(["git", "-C", str(self.note), "cat-file", "-e", f"{base}^{{commit}}"],
                          capture_output=True).returncode != 0:
            return f"base {base} is not a commit here"
        if subprocess.run(["git", "-C", str(self.note), "merge-base", "--is-ancestor", base, "HEAD"],
                          capture_output=True).returncode != 0:
            return f"base {base} is not an ancestor of HEAD"
        return ""

    def show(self, base: str, rel: str) -> str | None:
        r = subprocess.run(["git", "-C", str(self.note), "show", f"{base}:{self.prefix}{rel}"],
                           capture_output=True)
        return r.stdout.decode("utf-8") if r.returncode == 0 else None

    def at_head(self, rel: str) -> bool:
        tracked = subprocess.run(["git", "-C", str(self.note), "cat-file", "-e", f"HEAD:{self.prefix}{rel}"],
                                 capture_output=True).returncode == 0
        return tracked or (self.note / rel).exists()

    def blob(self, oid: str) -> str | None:
        t = subprocess.run(["git", "-C", str(self.note), "cat-file", "-t", oid], capture_output=True, text=True)
        if t.returncode != 0 or t.stdout.strip() != "blob":
            return None
        r = subprocess.run(["git", "-C", str(self.note), "cat-file", "blob", oid], capture_output=True)
        return r.stdout.decode("utf-8") if r.returncode == 0 else None

    def blob_was_path(self, rel: str, oid: str) -> bool:
        """True if some commit reachable from HEAD that touched <rel> holds exactly <oid> there."""
        commits = self._git("log", "--format=%H", "HEAD", "--", rel, check=False).split()  # pathspec: cwd-relative
        for c in commits:
            r = subprocess.run(["git", "-C", str(self.note), "rev-parse", "-q", "--verify", f"{c}:{self.prefix}{rel}"],
                               capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip() == oid:
                return True
        return False

    def closure(self) -> set[str]:
        sys.path.insert(0, str(HERE))
        import check_frozen_numbers as cfn
        return {p.name for p in cfn.input_closure(self.note)}


def verify(tree, manifest_text: str) -> tuple[list[str], dict]:
    fails: list[str] = []
    all_lines = split_lines(manifest_text)
    landing: dict[str, str] = {}
    for x in all_lines:
        if x.startswith("# landing "):
            m = LANDING.match(x)
            if not m:
                fails.append(f"malformed landing line: {x[:80]!r}")
            elif m.group(1) in landing:
                fails.append(f"{m.group(1)}: two landing lines")
            else:
                landing[m.group(1)] = m.group(2)
    rows = [x for x in all_lines if x.strip() and not x.startswith("#")]
    if not rows or rows[0].split("\t") != HEADER:
        return [f"manifest header is not {HEADER}"], {}
    parsed, bases = [], set()
    for n, raw in enumerate(rows[1:], 2):
        c = raw.split("\t")
        if len(c) != 6:
            fails.append(f"row {n}: {len(c)} columns, not 6")
            continue
        rid, fr, to, mode, digest, sentence = c
        m = MODE.match(mode)
        if not m:
            fails.append(f"{rid}: unknown mode {mode!r}")
            continue
        f = FROM.match(fr) if fr != "-" else None
        t = TO.match(to) if to != "-" else None
        kind = "new" if mode == "new line" else ("drop" if mode.startswith("dropped") else "move")
        if (kind == "new") != (f is None) or (kind == "drop") != (t is None) or (fr != "-" and not f) or \
                (to != "-" and not t):
            fails.append(f"{rid}: from/to {fr!r} / {to!r} do not fit mode {mode!r}")
            continue
        if f:
            bases.add(f.group(4))
        parsed.append((rid, f, t, mode, int(m.group(2) or 0), kind, digest))
    if len(bases) != 1:
        return fails + [f"the manifest names {len(bases)} base commits, not exactly one"], {}
    base = bases.pop()
    why = tree.commit_ok(base)
    if why:
        return fails + [why], {}

    src, new = {}, {}
    for rid, f, t, *_ in parsed:
        if f and f.group(1) not in src:
            text = tree.show(base, f.group(1))
            src[f.group(1)] = split_lines(text) if text is not None else None
            if text is None:
                fails.append(f"{f.group(1)} is not in base {base[:8]}")
        if t and t.group(1) not in new:
            oid = landing.get(t.group(1))
            text = tree.blob(oid) if oid else None
            new[t.group(1)] = split_lines(text) if text is not None else None
            if oid is None:
                fails.append(f"new file {t.group(1)} has no landing line")
            elif text is None:
                fails.append(f"landing blob {oid[:12]} of {t.group(1)} is not in the repository")
            elif not tree.blob_was_path(t.group(1), oid):
                fails.append(f"landing blob {oid[:12]} never was the content of {t.group(1)} in a commit reachable "
                             "from HEAD")
    for name in landing:
        if name not in new:
            fails.append(f"landing line for {name}, which no row lands in")
    if fails:
        return fails, {}

    scov = {k: Counter() for k in src}
    dcov = {k: Counter() for k in new}
    for rid, f, t, mode, k, kind, digest in parsed:
        if f:
            a, b = int(f.group(2)), int(f.group(3))
            s = src[f.group(1)]
            if not 1 <= a <= b <= len(s):
                fails.append(f"{rid}: source range {a}-{b} outside {f.group(1)} ({len(s)} lines)")
                continue
            piece = s[a - 1:b]
            scov[f.group(1)].update(range(a, b + 1))
            if sha(piece) != digest:
                fails.append(f"{rid}: stored sha {digest[:12]} != sha of {f.group(1)}:{a}-{b} at base ({sha(piece)[:12]})")
            if mode == "dropped heading" and not (b == a and SECT.match(piece[0])):
                fails.append(f"{rid}: 'dropped heading' is not one sectioning line: {piece[0][:60]!r}")
            if mode == "dropped blank" and not (b == a and piece[0].strip() == ""):
                fails.append(f"{rid}: 'dropped blank' is not one blank line")
        if t:
            c_, d_ = int(t.group(2)), int(t.group(3))
            d = new[t.group(1)]
            if not 1 <= c_ <= d_ <= len(d):
                fails.append(f"{rid}: destination range {c_}-{d_} outside {t.group(1)} ({len(d)} lines)")
                continue
            dcov[t.group(1)].update(range(c_, d_ + 1))
            got = d[c_ - 1:d_]
            if kind == "move":
                want = demote(piece, k) if k else piece
                if got != want:
                    i = next((j for j, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
                    fails.append(f"{rid}: {t.group(1)}:{c_ + i} differs from {f.group(1)}:{a + i} at base"
                                 + (f" (demoted {k})" if k else ""))
            if kind == "new":
                if d_ != c_:
                    fails.append(f"{rid}: a 'new line' row covers {d_ - c_ + 1} lines")
                line = got[0]
                h = NEWHEAD.match(line)
                if not (line.strip() == "" or line.lstrip().startswith("%") or (h and h.group(2) in NEW_HEADINGS)):
                    fails.append(f"{rid}: new line is not blank, a comment or a listed heading: {line[:70]!r}")
                if sha([line]) != digest:
                    fails.append(f"{rid}: stored sha {digest[:12]} != sha of the new line")
    for name, lines in src.items():
        gaps = [i for i in range(1, len(lines) + 1) if scov[name][i] == 0]
        over = [i for i in range(1, len(lines) + 1) if scov[name][i] > 1]
        if gaps:
            fails.append(f"source {name}: lines not covered: {gaps[:12]}")
        if over:
            fails.append(f"source {name}: lines covered 2 or more times: {over[:12]}")
        if tree.at_head(name):
            fails.append(f"source {name} still exists at HEAD or in the working tree")
    for name, lines in new.items():
        gaps = [i for i in range(1, len(lines) + 1) if dcov[name][i] == 0]
        over = [i for i in range(1, len(lines) + 1) if dcov[name][i] > 1]
        if gaps:
            fails.append(f"destination {name}: lines not covered (undeclared): {gaps[:12]}")
        if over:
            fails.append(f"destination {name}: lines covered 2 or more times: {over[:12]}")
    closure = tree.closure()
    for name in new:
        if not tree.at_head(name):
            fails.append(f"new file {name} does not exist at HEAD")
        if name not in closure:
            fails.append(f"new file {name} is not in main_note's input closure")
    for name in src:
        if name in closure:
            fails.append(f"source {name} is still in main_note's input closure")
    ls = sum((labels(v) for v in src.values()), Counter())
    ln = sum((labels(v) for v in new.values()), Counter())
    if ls != ln:
        fails.append(f"label multiset differs: only at base {sorted((ls - ln).elements())[:8]}, "
                     f"only in new files {sorted((ln - ls).elements())[:8]}")
    stats = {"rows": len(parsed), "src": sum(len(v) for v in src.values()), "dst": sum(len(v) for v in new.values()),
             "base": base}
    return fails, stats


def check(note_dir: Path) -> int:
    if not (note_dir.parent / "orchestration").is_dir():
        print("BODY-MOVES :: SKIP (no docs/orchestration: the standalone note repository; the canonical build enforces it)")
        return 0
    mpath = note_dir / MANIFEST
    if not mpath.is_file():
        print(f"BODY-MOVES :: FAIL ({MANIFEST} is missing)")
        return 1
    try:
        fails, st = verify(GitTree(note_dir), mpath.read_text(encoding="utf-8"))
    except RuntimeError as e:
        fails, st = [str(e)], {}
    if fails:
        print(f"BODY-MOVES :: FAIL ({len(fails)} failure(s))")
        for x in fails:
            print(f"  FAIL {x}")
        return 1
    print(f"BODY-MOVES :: PASS ({st['rows']} rows, {st['src']} source lines, {st['dst']} destination lines, "
          f"base {st['base'][:8]})")
    return 0


# ---------------------------------------------------------------------------------------------------- self-test
A = ["\\section{Alpha}", "\\label{sec:a}", "Alpha text one.", "", "\\subsection{Alpha sub}", "Alpha sub text."]
B = ["\\section{Beta}", "\\label{sec:b}", "Beta text."]
N1 = ["\\section{Datasets}", "% a.tex:2-6", "\\label{sec:a}", "Alpha text one.", "", "\\subsubsection{Alpha sub}",
      "Alpha sub text."]
N2 = ["\\section{Closure tests}", "\\label{sec:b}", "Beta text."]


def _manifest(base: str, l1: str, l2: str) -> list[str]:
    def row(rid, fr, to, mode, lines, sentence):
        return "\t".join([rid, fr, to, mode, sha(lines), sentence])
    return [f"# landing n1.tex {l1}", f"# landing n2.tex {l2}", "\t".join(HEADER),
            row("T-01", f"a.tex:1-1 @{base}", "-", "dropped heading", A[0:1], A[0]),
            row("T-02", "-", "n1.tex:1-1", "new line", N1[0:1], N1[0]),
            row("T-03", "-", "n1.tex:2-2", "new line", N1[1:2], N1[1]),
            row("T-04", f"a.tex:2-4 @{base}", "n1.tex:3-5", "verbatim move", A[1:4], A[1]),
            row("T-05", f"a.tex:5-6 @{base}", "n1.tex:6-7", "verbatim move, demoted 1", A[4:6], A[4]),
            row("T-06", f"b.tex:1-1 @{base}", "-", "dropped heading", B[0:1], B[0]),
            row("T-07", "-", "n2.tex:1-1", "new line", N2[0:1], N2[0]),
            row("T-08", f"b.tex:2-3 @{base}", "n2.tex:2-3", "verbatim move", B[1:3], B[1])]


class _Planted(GitTree):
    """A planted defect: the landing blob of a new file reads as other text (standing for a file that landed so), and
    is accepted as that path's content, so only the planted defect itself can fail; or a source file is 'at HEAD'."""

    def __init__(self, note_dir, blobs=None, head=()):
        super().__init__(note_dir)
        self.blobs, self.head = blobs or {}, set(head)

    def blob(self, oid):
        return self.blobs[oid] if oid in self.blobs else super().blob(oid)

    def blob_was_path(self, rel, oid):
        return oid in self.blobs or super().blob_was_path(rel, oid)

    def at_head(self, rel):
        return rel in self.head or super().at_head(rel)


def self_test() -> int:
    def git(*a, cwd):
        return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    with tempfile.TemporaryDirectory(prefix="body-moves-selftest-") as tmp:
        d = Path(tmp)
        git("init", "-q", cwd=d)
        git("config", "user.name", "self-test", cwd=d)
        git("config", "user.email", "self-test@invalid", cwd=d)
        (d / "a.tex").write_text("\n".join(A) + "\n")
        (d / "b.tex").write_text("\n".join(B) + "\n")
        (d / "main_note.tex").write_text("\\input{a}\n\\input{b}\n")
        git("add", "-A", cwd=d)
        git("commit", "-q", "-m", "base", cwd=d)
        base = git("rev-parse", "HEAD", cwd=d)
        git("rm", "-q", "a.tex", "b.tex", cwd=d)
        (d / "n1.tex").write_text("\n".join(N1) + "\n")
        (d / "n2.tex").write_text("\n".join(N2) + "\n")
        (d / "main_note.tex").write_text("\\input{n1}\n\\input{n2}\n")
        git("add", "-A", cwd=d)
        git("commit", "-q", "-m", "pure move", cwd=d)
        l1, l2 = git("rev-parse", "HEAD:n1.tex", cwd=d), git("rev-parse", "HEAD:n2.tex", cwd=d)
        a_blob = git("rev-parse", f"{base}:a.tex", cwd=d)
        man = _manifest(base, l1, l2)
        text = "\n".join(man) + "\n"

        fails, _ = verify(GitTree(d), text)
        if fails:
            print("BODY-MOVES SELF-TEST :: FAIL (the baseline does not pass)")
            for x in fails:
                print(f"  {x}")
            return 1
        print("  passed  baseline: the pure-move commit")

        # NEGATIVE CONTROL: a later commit edits one word in a moved file; the proof is about the landing blobs.
        (d / "n1.tex").write_text("\n".join(N1).replace("Alpha text one.", "Alpha text 1.") + "\n")
        git("commit", "-q", "-am", "a later word edit", cwd=d)
        fails, _ = verify(GitTree(d), text)
        if fails:
            print("BODY-MOVES SELF-TEST :: FAIL (a later edit of a moved file turned the check red)")
            for x in fails:
                print(f"  {x}")
            return 1
        print("  passed  negative control: a later one-word edit of n1.tex (HEAD differs from the landing blob)")

        def nfile(lines):
            return "\n".join(lines) + "\n"

        def with_row(rid, **ch):
            out = []
            for r in man:
                if r.startswith(rid + "\t"):
                    c = r.split("\t")
                    for key, val in ch.items():
                        c[HEADER.index(key)] = val
                    r = "\t".join(c)
                out.append(r)
            return out

        def edited(i, line):
            x = list(N1); x[i] = line; return {l1: nfile(x)}

        plants = [
            ("P1 a line changed (one byte, in a verbatim slice)", edited(3, "Alpha text One."), man, (), "differs"),
            ("P2 a line dropped (a source line no row covers)", {}, [r for r in man if not r.startswith("T-06\t")], (),
             "not covered"),
            ("P3 a line duplicated (a source range copied twice)", {},
             man + [r.replace("T-04\t", "T-99\t") for r in man if r.startswith("T-04\t")], (), "2 or more times"),
            ("P4 a wrong base sha", {}, [r.replace(base, "0" * 40) for r in man], (), "not a commit"),
            ("P5 an undeclared line in a new file", {l1: nfile(N1 + ["An undeclared sentence."])}, man, (),
             "undeclared"),
            ("P6 a stored sha altered", {}, with_row("T-04", sha256_utf8_no_newline="f" * 64), (), "stored sha"),
            ("P7 a demote that changes a non-heading byte", edited(6, "Alpha sub text!"), man, (), "demoted 1"),
            ("P8 a new line with prose", edited(1, "A new sentence in prose."),
             with_row("T-03", sha256_utf8_no_newline=sha(["A new sentence in prose."])), (),
             "not blank, a comment or a listed heading"),
            ("P9 a label dropped (renamed)", edited(2, "\\label{sec:a-renamed}"), man, (), "label multiset"),
            ("P10 a removed source still at HEAD", {}, man, ("a.tex",), "still exists at HEAD"),
            ("P11 a landing blob id that is not in the repository", {}, [r.replace(l1, "1" * 40) for r in man], (),
             "not in the repository"),
            ("P12 a landing blob that never was that path's content", {}, [r.replace(l1, a_blob) for r in man], (),
             "never was the content"),
            ("P13 a heading level changed beyond the declared one (declared demoted 1, landed demoted 2)",
             edited(5, "\\paragraph{Alpha sub}"), man, (), "demoted 1"),
        ]
        caught = 0
        for name, blobs, rows, head, reason in plants:
            fails, _ = verify(_Planted(d, blobs, head), "\n".join(rows) + "\n")
            hit = any(reason in x for x in fails)
            caught += hit
            print(f"  {'caught' if hit else 'MISSED'}  {name}" + ("" if hit else f": {fails}"))
    ok = caught == len(plants)
    print(f"BODY-MOVES SELF-TEST :: {'PASS' if ok else 'FAIL'} ({caught} of {len(plants)} planted defects caught; "
          "baseline and the later-edit control passed)")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        sys.exit(check(HERE))
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    print(__doc__)
    sys.exit(2)
