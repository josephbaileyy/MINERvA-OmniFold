"""Write the ONE ROWS block of list_deploy.sh and delete_deploy.sh from rows.tsv (rev 2, DD rows); --check refuses on
any drift. rows.tsv is validated strictly first, in both modes (one bad row: exit 1, nothing written):
  - each row is DD|M|producers|receipt; DD is /pscratch/sd/j/josephrb/<pw>/deploy or .../<pw>/verify-<UTC>/deploy,
    <pw> neither . nor .. and of [A-Za-z0-9_][A-Za-z0-9._-]*; no DD twice;
  - M is 40 hex; producers are space-separated 40 hex, none twice;
  - a <PW>/deploy row has receipt "-"; a verify row has NO producers (a verify deploy is its wrapper only) and its
    receipt is a repo path TRACKED in this checkout (git ls-files --error-unmatch) whose bytes contain the row's
    <PW>/verify-<UTC> literal (the committed fetch OUT of that verify job). Rows are added only after the job's sacct
    END and after that OUT has passed out_commit_check and cov2d's CLEAR; the filler prints no byte of the receipt.
Run: python3 -I -B fill_cleanup_rows.py [--check]"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = "/pscratch/sd/j/josephrb"
DD_RE = re.compile(r"^" + re.escape(P) + r"/([A-Za-z0-9_][A-Za-z0-9._-]*)(/verify-[0-9]{8}T[0-9]{6}Z)?/deploy$")
HEX = re.compile(r"^[0-9a-f]{40}$")
BEGIN = "# --- ROWS (written by fill_cleanup_rows.py from rows.tsv; its --check fails on any drift): DD|M|producers\n"
END = "# --- end ROWS\n"
SCRIPTS = ("list_deploy.sh", "delete_deploy.sh")


def die(msg):
    sys.exit(f"fill_cleanup_rows: {msg}")


def repo_root():
    r = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        die("not inside a git checkout")
    return Path(r.stdout.strip())


def rows(tsv: Path):
    out, seen, root = [], set(), None
    for k, line in enumerate(tsv.read_text().split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        f = line.split("|")
        if len(f) != 4:
            die(f"rows.tsv:{k}: {len(f)} fields, not 4 (DD|M|producers|receipt)")
        dd, m, prods, receipt = f
        g = DD_RE.match(dd)
        if not g or g.group(1) in (".", ".."):
            die(f"rows.tsv:{k}: DD is not {P}/<pw>/deploy or {P}/<pw>/verify-<UTC>/deploy: {dd!r}")
        if dd in seen:
            die(f"rows.tsv:{k}: DD listed twice: {dd}")
        seen.add(dd)
        if not HEX.match(m):
            die(f"rows.tsv:{k}: M is not 40 hex: {m!r}")
        ps = prods.split(" ") if prods else []
        if any(not HEX.match(c) for c in ps) or len(set(ps)) != len(ps):
            die(f"rows.tsv:{k}: producers must be distinct 40-hex commits, single-space separated: {prods!r}")
        if g.group(2) is None:
            if receipt != "-":
                die(f"rows.tsv:{k}: a <PW>/deploy row takes receipt '-', not {receipt!r}")
        else:
            if ps:
                die(f"rows.tsv:{k}: a verify deploy is its wrapper only; producers must be empty")
            vdir = P + "/" + g.group(1) + g.group(2)
            if receipt in ("", "-") or receipt.startswith("/") or ".." in receipt.split("/"):
                die(f"rows.tsv:{k}: a verify row needs the repo path of its committed fetch OUT, not {receipt!r}")
            root = root or repo_root()
            t = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", receipt],
                               capture_output=True, text=True)
            if t.returncode != 0:
                die(f"rows.tsv:{k}: the receipt {receipt} is not a tracked file (no committed fetch OUT)")
            if vdir.encode() not in (root / receipt).read_bytes():
                die(f"rows.tsv:{k}: the receipt {receipt} does not name {vdir}")
        out.append(f"{dd}|{m}|{prods}")
    if not out:
        die("rows.tsv has no rows")
    return out


def block(rs):
    return BEGIN + "ROWS='" + "\n".join(rs) + "'\n" + END


def split(text, name):
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        die(f"{name}: the ROWS markers must each appear exactly once")
    a = text.index(BEGIN)
    b = text.index(END, a) + len(END)
    return text[:a], text[a:b], text[b:]


def main():
    check = sys.argv[1:] == ["--check"]
    if sys.argv[1:] not in ([], ["--check"]):
        die("usage: fill_cleanup_rows.py [--check]")
    want = block(rows(HERE / "rows.tsv"))
    bad = []
    for name in SCRIPTS:
        p = HERE / name
        pre, have, post = split(p.read_text(), name)
        if have != want:
            bad.append(name)
            if not check:
                p.write_text(pre + want + post)
    if check:
        if bad:
            die(f"--check: DRIFT {bad}")
        print(f"fill_cleanup_rows --check: OK ({want.count(chr(10)) - 2} rows, both scripts)")
    else:
        print("rows written:", bad or "none changed")


if __name__ == "__main__":
    main()
