"""The frozen rosters of set A's 1,950 added replicas, b51-b2000 (DIR-RULING SETA139-BATCHES-1222; ENSEMBLE-DECLARATION
section 4: "The 1,950 added stat replicas need a new frozen roster, named before their array").

    python3 -I -B make_setA139_rosters.py --repo <repo> --commit <40-hex> --out <empty dir>      write the three files
    python3 -I -B make_setA139_rosters.py --repo <repo> --commit <40-hex> --check                compare the committed ones

One ensemble-roster/1 file a batch, in the format and by the rule of setA139's own (make_arrays_a_tables.build_setA139):
a row is (139, C_stat set A, s5p_numerics, data_b{b}_j{100+b}, sha256 of the member's argv.json). The argv is the ONE
template the driver binds (run_arrays_a.SA139_ARGV_TEMPLATE): each of s2-num-tasks.tsv's lines 6-15 re-pointed at the
inputs-139 pins gives the same template once its pair is taken out, and a member's argv is that template with its own
--pairs=b:100+b. Nothing here depends on the setA fix validation, so the rosters are frozen before any of the runs.
Every input is read from --commit. It writes no table and no argv.json: those are generated with the batch tables, whose
members must then equal these rows."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE_DIR))
import make_arrays_a_tables as mt  # noqa: E402
import run_arrays_a as ra  # noqa: E402

FIRST, LAST = 51, 2000                                       # b1-b50 are setA139's own roster
#: class: (first b, last b, roster file); contiguous, in order, together FIRST..LAST (checked)
BATCHES = {"setA139b2": (51, 690, "setA-139-b2.tsv"), "setA139b3": (691, 1330, "setA-139-b3.tsv"),
           "setA139b4": (1331, 2000, "setA-139-b4.tsv")}
PAIR = "--pairs={PAIR}"


def check_batches(batches: dict) -> None:
    nxt = FIRST
    for cls, (lo, hi, _) in batches.items():
        if lo != nxt or hi < lo:
            raise mt.Refused(f"{cls}: b{lo}-b{hi} does not follow b{nxt - 1}")
        nxt = hi + 1
    if nxt != LAST + 1 or len({f for _, _, f in batches.values()}) != len(batches):
        raise mt.Refused(f"the batches end at b{nxt - 1}, not b{LAST}, or share a file")


def template(repo, commit) -> list:
    """The class's one argv with its pair taken out, derived from every one of the ten task lines, at the driver's digest."""
    ec = mt.load_common(repo, commit)
    entries = ec.input_manifest(mt.mpt.show(repo, commit, mt.INPUTS139, binary=True), "139")
    got = set()
    for line in mt.SA139["lines"]:
        argv = mt.mpt.task_argv(repo, commit, mt.mpt.NUM_TASKS, line, mt.SA139["writer"])
        pairs = [t for t in argv if t.startswith("--pairs=")]
        if len(pairs) != 1:
            raise mt.Refused(f"line {line}: --pairs= occurs {len(pairs)} times")
        one = mt.argv_139(mt.mpt.restage(mt.one_pair(argv, pairs[0][len("--pairs="):].split(",")[0])), entries, ec)
        got.add(json.dumps([PAIR if t.startswith("--pairs=") else t for t in one], separators=(",", ":")))
    if len(got) != 1:
        raise mt.Refused(f"the task lines give {len(got)} argv templates, not one")
    [text] = got
    if hashlib.sha256(text.encode()).hexdigest() != ra.SA139_ARGV_TEMPLATE:
        raise mt.Refused("the argv template is not the one the driver binds (run_arrays_a.SA139_ARGV_TEMPLATE)")
    out = json.loads(text)
    if out.count(PAIR) != 1:
        raise mt.Refused("the template does not hold its pair once")
    return out


def member_argv(tmpl: list, b: int) -> list:
    return [f"--pairs={b}:{100 + b}" if t == PAIR else t for t in tmpl]


def rows(tmpl: list, lo: int, hi: int) -> list:
    return [("139", mt.SA139["ensemble"], mt.SA139["writer"], f"data_b{b}_j{100 + b}",
             hashlib.sha256(mt.dump(member_argv(tmpl, b)).encode()).hexdigest()) for b in range(lo, hi + 1)]


def rosters(repo, commit) -> dict:
    check_batches(BATCHES)
    tmpl = template(repo, commit)
    return {name: mt.roster_text(rows(tmpl, lo, hi)) for lo, hi, name in BATCHES.values()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit):
        raise SystemExit(f"REFUSED: {a.commit} is not a 40-hex commit")
    try:
        files = rosters(a.repo, a.commit)
    except mt.Refused as exc:
        raise SystemExit(f"REFUSED: {exc}") from None
    bad = 0
    for name, text in files.items():
        if a.check:
            p = HERE_DIR / "tables" / "rosters" / name
            same = p.is_file() and p.read_bytes() == text.encode()
            bad += not same
            print(f"{'OK' if same else 'DIFFERS'} {name}")
        else:
            with open(a.out / name, "x") as fh:
                fh.write(text)
            print(f"{hashlib.sha256(text.encode()).hexdigest()}  {name}  rows={text.count(chr(10)) - 2}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
