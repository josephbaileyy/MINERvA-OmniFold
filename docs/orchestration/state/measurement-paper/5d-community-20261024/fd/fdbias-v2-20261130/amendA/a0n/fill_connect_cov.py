#!/usr/bin/env python3
"""Fills connect-a0cov.template.sh into connect-a0cov.sh (fill_connect_job.py's rules, for the coverage check), line-anchored (eavail139 binding 2/3's fill rules); every
sha and size by command, never typed.

Usage: fill_connect_cov.py fill     writes connect-a0cov.sh
       fill_connect_cov.py check    refills in memory and compares byte for byte

Only two template lines are filled, each matched EXACTLY once: NEED_BYTES= and FILES_SHA=. Every other line must be
byte-identical (the positive diff).
FILES_SHA: every file the job or the connect's local gates read from the repository:
  - the A0-N files (FIXED below);
  - the producer modules the recompute imports (PRODUCERS: the repo modules in sys.modules after
    recompute.producers(), listed in receipts/job-imports-*.txt);
  - every committed ratio or hypothesis file replay.json names (its `source` fields).
NEED_BYTES (the pscratch rule; a derived bound, labelled): the deploy clone, from receipts/deploy-size-20261206.txt
((size-pack + loose size) KiB x 1024 + the checked-out tree's blob bytes), plus OUT_PAD for out/ and tmp/ (the job writes one JSONL row
per product, a few JSON records and the per-group parts: under 2 MiB at 207 rows; the pad is 16 MiB).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
REPO = HERE.parents[len(Path(B).parts) - 1]
FIXED = ["a0n_coverage.py", "a0n_coverage.sbatch.template", "a0n_job.py", "recompute.py", "replay.json",
         "readset-job.tsv", "make_readset_job.py", "make_replay.py", "job_fence_check.py", "make_readset.py",
         "connect-a0n.sh", "readset.tsv"]
PRODUCERS = ["nd-unfolding/omnifold_nn_core.py", "nd-unfolding/pv-ladder/pvl_lib.py", "nd-unfolding/s5c_pseudo.py",
             "nd-unfolding/s5c_unfold.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/s5n_pseudo.py",
             "nd-unfolding/s5p_truths.py", "nd-unfolding/xsec_nd.py"]
SIZE = "receipts/deploy-size-20261206.txt"
OUT_PAD = 16 * 2**20


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def need_bytes() -> int:
    text = (HERE / SIZE).read_text()
    pack = re.findall(r"^size-pack: (\d+)$", text, re.M)
    loose = re.findall(r"^size: (\d+)$", text, re.M)
    tree = re.findall(r"^tree_bytes (\d+)$", text, re.M)
    if len(pack) != 1 or len(loose) != 1 or len(tree) != 1:
        raise SystemExit("%s has no single size-pack, size and tree_bytes line" % SIZE)
    return (int(pack[0]) + int(loose[0])) * 1024 + int(tree[0]) + OUT_PAD


def files() -> list:
    replay = json.loads((HERE / "replay.json").read_text())
    sources = sorted({e["source"] for e in replay["truths"].values() if e.get("source")})
    rels = [B + "/" + f for f in FIXED] + PRODUCERS + sources
    if len(set(rels)) != len(rels):
        raise SystemExit("a binding file is listed twice")
    return ["%s %s" % (sha256(REPO / r), r) for r in rels]


def fill() -> str:
    tmpl = (HERE / "connect-a0cov.template.sh").read_text().split("\n")
    want = {"NEED_BYTES=__NEED_BYTES__": "NEED_BYTES=%d" % need_bytes(),
            'FILES_SHA="__FILES_SHA__"': 'FILES_SHA="' + "\n".join(files()) + '"'}
    out = []
    for line in tmpl:
        if line in want:
            out.append(want.pop(line))
            if any(line == x for x in tmpl[tmpl.index(line) + 1:]):
                raise SystemExit("template line %r occurs more than once" % line)
        else:
            out.append(line)
    if want:
        raise SystemExit("template lines not found: %s" % sorted(want))
    text = "\n".join(out)
    if re.search(r"__[A-Z_]+__", re.sub(r"-e \"s\|__[A-Z_]+__\|", "", text).replace("'__[A-Z_]*__'", "")):
        raise SystemExit("an unfilled placeholder remains outside the sbatch sed list")
    return text


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv not in (["fill"], ["check"]):
        print(__doc__)
        return 2
    text = fill()
    target = HERE / "connect-a0cov.sh"
    if argv == ["fill"]:
        target.write_text(text)
        print(hashlib.sha256(text.encode()).hexdigest())
        return 0
    ok = target.is_file() and target.read_text() == text
    print("connect-a0cov.sh " + ("matches a fresh fill" if ok else "DIFFERS from a fresh fill"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
