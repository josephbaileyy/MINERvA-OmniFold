#!/usr/bin/env python3
"""Make the copy of the note's source files that goes to arXiv: no comments, no reviewer remarks, no unused numbers.

  python3 make_arxiv_source.py OUT              # OUT must be new or empty; build_all.sh --export-deposit runs this
  python3 make_arxiv_source.py OUT --self-test  # also try the ways a remark can be written, and plant one fault of each kind

arXiv publishes the source files with the PDF. This script builds main_note.tex as released, takes only the files that
LaTeX read, and cleans the .tex files:
  1. every \\bencomment, \\bpn, \\jrb and \\gk piece goes, with the macros behind it;
  2. every source comment goes; a bare % stays where a line ended in one, because it suppresses a space;
  3. every value definition (values*.tex, estimator_names.tex, records_entry_numbers.tex) and every \\newcommand or
     \\providecommand that nothing uses goes, over however many lines it runs.
Then it builds the copy alone, without biber and without this folder on LaTeX's path, as arXiv does. It exits 1 if
  a. the copy doesn't build, or has an undefined reference or citation;
  b. its text or any page image differs from the release version;
  c. a source comment with text is left, or a file, a file name or a figure (its streams
     decompressed) holds a word of FORBIDDEN;
  d. a .tex file holds text that LaTeX reads but doesn't print (HIDING), or anything after \\end{document} or \\endinput;
  e. with --pdf FILE: FILE, the PDF that passed the gates of build_all.sh, differs from the release version built here.
It never uploads anything: posting is Joseph's.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = "main_note"
FORBIDDEN = ("bpn", "jrb", "bencomment", "tier3", "show-comments", "showcomments", "/home/agent", "/users/", "\\gk",
             "limitation-resolver", "director-note", "note-exec", "ibu-chi", "ben-draft", "known_issues")
HIDING = re.compile(r"\\(?:iffalse|@gobble\w*|typeout|message|h?phantom|vphantom|begin\s*\{comment\}|(?:text)?color\s*\{white\})(?![A-Za-z@])")
AFTER_END = re.compile(r"\\(?:end\s*\{document\}|endinput(?![A-Za-z@]))\s*\S")
SWITCH = (r"\newif\ifshowcomments", r"\IfFileExists{show-comments.tex}")   # the macros behind it go as unused definitions
NEWCOMMAND = re.compile(r"^[ \t]*\\(?:newcommand|providecommand)\*?\s*\{?\\([A-Za-z@]+)\}?\s*(?:\[\d\]\s*)?(?:\[[^\]]*\]\s*)?\{", re.M)
VALUES = re.compile(r"^(values\w*|estimator_names|records_entry_numbers)\.tex$")
DEF = re.compile(r"^\s*(?:\\(?:newcommand|providecommand|def)\{?\\([A-Za-z@]+)\}?(?:\[\d\])?\{|\\@namedef\{([^{}]+)\}\{).*\}\s*%?\s*$")
COMMENT = re.compile(r"(?<!\\)((?:\\\\)*)%(.*)$")

CASES = {  # what clean() must make of a remark, by where and how it is written
    "several lines": ("A \\bencomment{one\ntwo\nthree} B.", "A B."),
    "a blank line inside": ("A\\bencomment{one\n\ntwo} B.", "A B."),
    "nested and escaped braces": ("A \\jrb{\\textbf{x {y} z}, \\{1\\} and \\} alone} B.", "A B."),
    "inside a caption": ("\\caption{Left \\bencomment{why \\cite{x}?\n --bpn} right.}", "\\caption{Left right.}"),
    "a percent sign and a source comment inside": ("A \\bpn{5\\% of it % secret }\n more} B.", "A B."),
    "one remark in another": ("A \\bencomment{\\jrb{x} y} B.", "A B."),
    "a space before the brace": ("A \\jrb {x} B.", "A B."),
    "a comment and a new line before the brace": ("A \\gk% note\n{x} B.", "A B."),
    "a paragraph of its own": ("A.\n\n\\bencomment{x}\n\nB.", "A.\n\nB."),
    "a source comment at the end of a line": ("A 5\\% b% note\nc", "A 5\\% b%\nc"),
}

HIDDEN = {  # what find_words() must refuse, because LaTeX reads it and prints nothing
    "text after the end of the document": "\\end{document}\nremark",
    "text after \\endinput": "\\endinput\n\nremark",
    "a switch that is false": "\\iffalse remark \\fi",
    "a comment environment": "\\begin{comment}\nremark\n\\end{comment}",
    "a macro that swallows its argument": "\\makeatletter\\@gobble{remark}\\makeatother",
    "a line for the log": "\\typeout{remark}",
    "white text": "\\textcolor{white}{remark}",
    "a lane's name in a label": "\\label{sec:note-exec-remark}",
}


def close(t: str, k: int) -> int:
    """The place after the brace that closes the one just before k."""
    depth = 1
    while depth:
        c = t[k]
        if c == "\\":
            k += 1
        elif c in "{}":
            depth += 1 if c == "{" else -1
        k += 1
    return k


def drop_wrapped(t: str) -> str:
    """Remove each \\bencomment{...}, \\bpn{...}, \\jrb{...} and \\gk{...} with the space before it (the macro does
    \\unskip), but keep a paragraph break."""
    while m := re.search(r"\\(?:bencomment|bpn|jrb|gk)(?:\s|%\n)*\{", t):
        i, k = m.start(), close(t, m.end())
        head = t[:i]
        space = re.search(r"\s*$", head).group(0)
        if space.count("\n") < 2:
            head = head[:len(head) - len(space)]
        t = head + t[k:]
    return t


def drop_comments(t: str) -> str:
    out = []
    for line in t.split("\n"):
        if line.lstrip().startswith("%"):
            continue
        out.append(COMMENT.sub(lambda m: m.group(1) + "%", line))
    return "\n".join(out)


def clean(t: str) -> str:
    t = "\n".join(l for l in t.split("\n") if not l.startswith(SWITCH))
    return re.sub(r"\n{3,}", "\n\n", drop_wrapped(drop_comments(t)))


def drop_commands(tex: dict[str, str]) -> list[str]:
    """Drop each \\newcommand and \\providecommand that no text outside its own definition uses. Repeats until stable."""
    gone = []
    while True:
        spans = [(f, m.start(), close(t, m.end()), m.group(1)) for f, t in tex.items() for m in NEWCOMMAND.finditer(t)]
        for f, a, b, name in spans:
            use = re.compile(r"\\" + re.escape(name) + r"(?![A-Za-z@])")
            if not any(use.search(t[:a] + " " + t[b:] if g == f else t) for g, t in tex.items()):
                rest = tex[f][b:]
                tex[f] = tex[f][:a] + rest[1 if rest.startswith("\n") else 0:]
                gone.append(name)
                break
        else:
            return gone


def drop_unused(tex: dict[str, str]) -> tuple[int, int]:
    """Drop value definitions whose name (or, for \\@namedef, whose key) no other kept line uses. Repeats until stable."""
    total = sum(bool(DEF.match(l)) for f, t in tex.items() if VALUES.match(f) for l in t.split("\n"))
    while True:
        lines = [(f, l, DEF.match(l) if VALUES.match(f) else None) for f, t in tex.items() for l in t.split("\n")]
        words, keys = {}, {}
        for _, l, m in lines:
            body = l[m.end(1) if m and m.group(1) else m.end(2) if m else 0:]
            for w in re.findall(r"\\([A-Za-z@]+)", body):
                words[w] = words.get(w, 0) + 1
            for k in re.findall(r"[{,]\s*([^{},\\]+?)\s*(?=[},])", body):
                keys[k] = keys.get(k, 0) + 1

        def used(m) -> bool:
            if m.group(1):
                return m.group(1) in words
            name = m.group(2)
            return any(name[i:] in keys for i in range(len(name)) if i == 0 or not name[i - 1].isalnum())
        gone = {(f, l) for f, l, m in lines if m and not used(m)}
        if not gone:
            break
        for f in tex:
            tex[f] = "\n".join(l for l in tex[f].split("\n") if (f, l) not in gone)
    left = sum(bool(DEF.match(l)) for f, t in tex.items() if VALUES.match(f) for l in t.split("\n"))
    return total, left


def latex(d: Path, env: dict, biber: bool) -> str:
    cmd = ["pdflatex", "-interaction=nonstopmode", "-recorder", f"{MAIN}.tex"]
    for step in ([cmd, ["biber", MAIN]] if biber else []) + [cmd] * (2 if biber else 3):
        r = subprocess.run(step, cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log = (d / f"{MAIN}.log").read_text(errors="replace")
    bad = re.findall(r"^!.*|LaTeX Warning: (?:Reference|Citation).*undefined.*|There were undefined.*", log, re.M)
    return "" if r.returncode == 0 and not bad else f"rc {r.returncode}; {bad[:3]}"


def pages(pdf: Path) -> tuple[str, list[bytes]]:
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout.decode()
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", "60", str(pdf), f"{t}/p"], check=True)
        return text, [p.read_bytes() for p in sorted(Path(t).glob("p*"))]


def unpacked(blob: bytes) -> bytes:
    """A PDF with its compressed streams decompressed. Compressed bytes can hold a short word like \\GK by chance, and hide a real one.
    A stream that doesn't decompress stays as it is, so it is still searched."""
    def plain(m) -> bytes:
        z = zlib.decompressobj()
        try:
            text = z.decompress(m.group(1))
        except zlib.error:
            return m.group(0)
        rest = z.unused_data if z.eof else m.group(1)       # what follows the compressed data, or all of a stream cut short
        return b"stream\n" + text + b"\n" + rest + b"\nendstream"
    return re.sub(rb"stream\r?\n(.*?)endstream", plain, blob, flags=re.S)


def pdf_cases() -> dict[str, tuple[bytes, bool]]:
    """What find_words() must make of a figure: its bytes, and whether they must be refused."""
    def pdf(data: bytes) -> bytes:
        return b"%PDF-1.4\n1 0 obj\n<< /Length " + str(len(data)).encode() + b" /Filter /FlateDecode >>\nstream\n" + data + b"\nendstream\nendobj\n"
    chance = next(z for i in range(10 ** 6) if b"\\gk" in (z := zlib.compress(hashlib.sha512(str(i).encode()).hexdigest().encode()
                  + b"".join(hashlib.sha512(f"{i}.{j}".encode()).hexdigest().encode() for j in range(8)))).lower())
    remark = zlib.compress(b"BT (text text text) Tj ET " * 20 + b"(\\gk{a remark}) Tj")
    assert b"\\gk" not in remark.lower()
    return {"a remark inside a figure's compressed data": (pdf(remark), True),
            "a remark after a figure's compressed data": (pdf(zlib.compress(b"text") + b"(\\gk{a remark})"), True),
            "a remark in a stream that doesn't decompress": (pdf(b"(\\gk{a remark}) Tj"), True),
            "a marker that compressed data hold by chance": (pdf(chance), False)}


def find_words(d: Path, names: list[str]) -> list[str]:
    bad = []
    for n in names:
        blob = (d / n).read_bytes()
        if n.endswith(".pdf"):
            blob = unpacked(blob)
            for tool in (["pdfinfo", str(d / n)], ["pdftotext", str(d / n), "-"]):
                blob += subprocess.run(tool, capture_output=True).stdout
        low = blob.lower()
        bad += [f"{n}: holds {w!r}" for w in FORBIDDEN if w.encode() in low or w in n.lower()]
        if n.endswith(".tex"):
            text = blob.decode()
            bad += [f"{n}: holds {m.group(0)!r}, which hides text" for m in HIDING.finditer(text)]
            bad += [f"{n}: something follows its end" for _ in AFTER_END.finditer(text)]
            bad += [f"{n}:{i}: a comment is left" for i, l in enumerate(blob.decode().split("\n"), 1)
                    if (m := COMMENT.search(l)) and m.group(2).strip()]
    return bad


def compare(ref, d: Path, env: dict, names: list[str]) -> list[str]:
    bad = find_words(d, names)
    if err := latex(d, env, biber=False):
        return bad + [f"the copy doesn't build cleanly: {err}"]
    text, img = pages(d / f"{MAIN}.pdf")
    if text != ref[0]:
        bad.append("the PDF text differs from the release version")
    if img != ref[1]:
        diff = [i + 1 for i, (a, b) in enumerate(zip(img, ref[1])) if a != b]
        bad.append(f"page images differ: {len(img)} and {len(ref[1])} pages, pages {diff[:8]}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--pdf", type=Path, help="the PDF that passed build_all.sh's gates; the release version built here must equal it")
    a = ap.parse_args()
    if a.out.exists() and any(a.out.iterdir()):
        sys.exit(f"{a.out} exists and is not empty; a copy must not mix with old files")
    if (HERE / "show-comments.tex").exists():
        sys.exit("show-comments.tex is here, so comments would print: this is not the release version")
    env = {**os.environ, "SOURCE_DATE_EPOCH": "0", "FORCE_SOURCE_DATE": "1"}
    with tempfile.TemporaryDirectory() as t:
        rel = Path(t) / "release"
        rel.mkdir()
        if err := latex(rel, {**env, "TEXINPUTS": f".:{HERE}::", "BIBINPUTS": f"{HERE}:"}, biber=True):
            sys.exit(f"the release version doesn't build cleanly: {err}")
        read = {Path(l[6:]) for l in (rel / f"{MAIN}.fls").read_text().splitlines() if l.startswith("INPUT ")}
        names = sorted({str(p.relative_to(HERE)) for p in read if p.is_absolute() and p.is_relative_to(HERE)})
        tex = {n: clean((HERE / n).read_text()) for n in names if n.endswith(".tex")}
        total, left = drop_unused(tex)
        cut = drop_commands(tex)
        a.out.mkdir(parents=True, exist_ok=True)
        for n in names:
            (a.out / n).parent.mkdir(parents=True, exist_ok=True)
            if n in tex:
                (a.out / n).write_text(tex[n])
            else:
                shutil.copyfile(HERE / n, a.out / n)
        shutil.copyfile(rel / f"{MAIN}.bbl", a.out / f"{MAIN}.bbl")
        names.append(f"{MAIN}.bbl")
        ref = pages(rel / f"{MAIN}.pdf")

        def trial(plant=None) -> list[str]:
            with tempfile.TemporaryDirectory() as u:
                d = Path(u) / "copy"
                shutil.copytree(a.out, d)
                if plant:
                    f, old, new = plant
                    s = (d / f).read_text()
                    if old not in s:
                        return []
                    (d / f).write_text(s.replace(old, new, 1))
                return compare(ref, d, env, names)
        bad = trial()
        if a.pdf and pages(a.pdf) != ref:
            bad.append(f"{a.pdf} is not the release version built here")
        print(f"{len(names)} files; {left} of {total} value definitions kept; {len(cut)} unused commands dropped; {len(ref[1])} pages")
        for b in bad:
            print("  FAIL", b)
        if a.self_test:
            for what, (old, new) in CASES.items():
                good = clean(old) == new
                print(f"  {'removed' if good else 'NOT REMOVED'}  {what}")
                bad += [] if good else [what]
            for what, line in HIDDEN.items():
                with tempfile.TemporaryDirectory() as u:
                    (Path(u) / "x.tex").write_text(clean("Text.\n" + line + "\n"))
                    good = bool(find_words(Path(u), ["x.tex"]))
                print(f"  {'refused' if good else 'NOT REFUSED'}  {what}")
                bad += [] if good else [what]
            for what, (raw, refuse) in pdf_cases().items():
                with tempfile.TemporaryDirectory() as u:
                    (Path(u) / "x.pdf").write_bytes(raw)
                    good = bool(find_words(Path(u), ["x.pdf"])) == refuse
                print(f"  {('refused' if refuse else 'accepted') if good else 'WRONG'}  {what}")
                bad += [] if good else [what]
            t2 = {"a.tex": "\\newcommand{\\bpn}[1]{%\n  \\textbf{#1}\n}\n\\newcommand{\\used}{x}\n\\used\n"}
            good = drop_commands(t2) == ["bpn"] and t2["a.tex"] == "\\newcommand{\\used}{x}\n\\used\n"
            print(f"  {'removed' if good else 'NOT REMOVED'}  an unused command over several lines")
            bad += [] if good else ["an unused command over several lines"]
            end = "\\end{document}"
            plants = {"a source comment": (f"{MAIN}.tex", end, "% a remark\n" + end),
                      "a reviewer's name": (f"{MAIN}.tex", end, "\\typeout{BPN}\n" + end),
                      "a word more in the text": (f"{MAIN}.tex", end, "extra\n" + end),
                      "a rule that only the page image shows": (f"{MAIN}.tex", end, "\\noindent\\rule{5cm}{3pt}\n" + end),
                      "an undefined reference": (f"{MAIN}.tex", end, "\\ref{sec:nowhere}\n" + end)}
            with ThreadPoolExecutor(2) as ex:
                for (what, _), got in zip(plants.items(), ex.map(trial, plants.values())):
                    print(f"  {'caught' if got else 'NOT CAUGHT'}  {what}")
                    if not got:
                        bad.append(what)
    print("ARXIV-SOURCE ::", "FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
