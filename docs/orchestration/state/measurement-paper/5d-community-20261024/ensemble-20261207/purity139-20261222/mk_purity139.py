#!/usr/bin/env python3
"""Write this package's generated files, or check them (purity139-20261222).

    python3 -B mk_purity139.py            writes the twelve files below
    python3 -B mk_purity139.py --check    compares them; exit 1 on any difference

tasks-139.tsv        the 14 lines this job runs, each made from a line of the 135 MeV lists (LINES).
tasks-diff.txt       for each line, every argument that differs from its old line, old and new (the two old input paths by digest).
integrals-153.txt    the quantities in which the data fit will be compared with version 2's central result, fixed before anyone reads either.
INPUTS-P139.sha256   the two inputs, from the ensemble's inputs-139.json.
cone.txt, code.sha256  the code copy's directories, and the digests of the files these runs execute, at the producer commit.
job.sh, submit_head.sh, submit_tail.sh, fetch_remote.sh   small139's scripts with the name changed and the edits in EDITS, each made exactly once.
submit_remote.sh, connect_purity139.sh   built from these files by small139's generator.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
SMALL = ENS / "small139-20261222"


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = load(SMALL / "mk_small139.py")
sha, once, rows, pairs, PS, C, STATE = S.sha, S.once, S.rows, S.pairs, S.PS, S.C, S.STATE
CODE = ["2d-unfolding/unfold_2d_omnifold_unbinned.py", *(f"nd-unfolding/{n}.py" for n in ("mnv_guarded_run", "omnifold_nn_core", "s5c_pseudo", "s5c_unfold", "xsec_nd"))]
SEEDS = range(73001, 73010)                       # tier3-design, 2026-12-22 (PURITY-RULES); the split key is the seed's own number
DEV = (1, 99999)                                  # this estimator's development seeds (state/s5c/contract.json, coverage.independence)
D1, D2, P3, P1 = (STATE / f"s5c/{n}-tasks.tsv" for n in ("d1", "d2", "p3", "p1"))
# (old list, its line counted from 0, new name, output folder, new seed)
LINES = [(D1, i, f"bkg_s{s}", "bkg", s) for i, s in enumerate(SEEDS[:8])] + [(P3, 0, f"bkg_s{SEEDS[8]}", "bkg", SEEDS[8])]
LINES += [(D2, i, f"nobkg_s{s}", "nobkg", s) for i, s in enumerate(SEEDS[:4])] + [(P1, 13, "data", "data", None)]

NAMES = [(b"small139", b"purity139"), (b"SMALL139", b"PURITY139"), (b"S139.sha256", b"P139.sha256"), (b"check139.py", b"check_purity139.py")]
TITLE = (b"The rounding repeats and the closure runs at 139.57 MeV", b"The purity-subtracted fits at 139.57 MeV")
EDITS = {
    "job.sh": [
        TITLE,
        (b"the 16 lines of", b"the 14 lines of"),
        (b", as the 135 MeV runs did (nd-unfolding/s5c_steps.sh)", b""),
        (b"NTASK=16; ", b"NTASK=14; "),
        (b"^s5[ep]_[a-z]+", b"^s5c_[a-z]+"),
        (b"mkdir tmp status inventory out ||", b"mkdir tmp status inventory out out/bkg out/nobkg out/data ||"),
        (b"echo \"PURITY139 rc=", b"""s=fail                                             # simulation only; it can't change the fits' verdicts or the exit status
timeout -k 30 600 python3 -I -B background_share.py "$PW" > /dev/null 2> logs/background_share.err && s=pass
echo "BACKGROUND-SHARE $s"
echo "PURITY139 rc=""")],
    "submit_head.sh": [
        TITLE,
        (b"both inputs and v2's central re-hashed in full", b"both inputs re-hashed in full"),
        (b"TL=02:30:00; NODE_H=2.5                            # one node; the director's cap for both runs is 3 node-hours",
         b"TL=01:00:00; NODE_H=1.0                            # one node; about 0.4 node-hours expected (README, \"Time\")"),
        (b"5 GiB: 0.75 GiB of clone, 81 products and the logs", b"5 GiB: 0.75 GiB of clone, 14 products and the logs")],
    "submit_tail.sh": [
        (b"# Both inputs and v2's central, hashed in full here; the drivers hash the inputs again before each step reads them.",
         b"# Both inputs, hashed in full here; the drivers hash them again before each step reads them."),
        (b'[ "$n" -eq 3 ] || stop "INPUTS-P139.sha256 lists [$n] files, not 3"', b'[ "$n" -eq 2 ] || stop "INPUTS-P139.sha256 lists [$n] files, not 2"'),
        (b"SENT=1\n", b"""# The clone and the hashing take minutes, so the two checks for another job are repeated here.
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
awk -v j="$J" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $J job was submitted meanwhile"
old=$(compgen -G "$P/$J-*/status") && stop "a $J job has started meanwhile: $old"
SENT=1
""")],
    "fetch_remote.sh": [
        TITLE,
        (b"A step's own output holds two refinement numbers per product, so it is not printed:", b"The data step's own output holds its total cross section, so no step's output is printed:"),
        (b'echo "== SIZES"', b"""f=out/background_share.json                        # its digest only; its content is not printed
if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then echo "== SHARE $f sha256=${s%% *}"
else echo "== SHARE $f missing"; tail -n 15 "$PW/logs/background_share.err"; fi
echo "== SIZES\"""")],
}


def script(name):
    b = (SMALL / name).read_bytes()
    for x, y in NAMES:
        b = b.replace(x, y)
    for x, y in EDITS[name]:
        b = once(b, x, y)
    return b


def pins():
    d = {r["name"]: r["sha256"] for r in json.loads((ENS / "inputs-139-20261211/inputs-139.json").read_text())["inputs"]}
    return {f"{PS}/{n}": d[n] for n in (S.NPZ, S.BKG)}


def tasks():
    """The 14 lines, and what each changes: the inputs, the digest, the output; a pseudo-experiment also its seed and split key; and the
    four without background lose --no-split and gain --split-key (tier3-design's change)."""
    npz, bkg = f"{PS}/{S.NPZ}", f"{PS}/{S.BKG}"
    lines, diff = [], []
    for src, i, name, folder, seed in LINES:
        old = rows(src)[i]
        args, vals = list(old[2:]), {"--npz": npz, "--expect-npz-sha256": pins()[npz], "--out": f"@PW@/out/{folder}/{name}.npz"}
        if folder == "nobkg":
            k = args.index("--no-split")
            args[k:k + 1] = ["--split-key", "none"]
        if seed is not None:
            vals |= {"--bkg": bkg, "--split-key": str(seed), "--pseudo-seed": str(seed)}
        for o, v in vals.items():
            if args.count(o) != 1:
                raise SystemExit(f"{src.name} line {i} has {args.count(o)} {o}")
            args[args.index(o) + 1] = v
        a, b = pairs(old[2:]), pairs(args)
        gone, new = [x for x in a if x not in b], [x for x in b if x not in a]
        if {o or v for o, v in gone} != set(vals) - ({"--split-key"} if folder == "nobkg" else set()) | ({"--no-split"} if folder == "nobkg" else set()) \
                or {o for o, _ in new} != set(vals):
            raise SystemExit(f"{src.name} line {i} changes {gone} to {new}")
        lines.append("\t".join([name, old[1], *args]))
        diff.append(f"{name}: {src.relative_to(S.REPO)} line {i} ({old[0]})")
        diff += [f"      - {o or v}{' ' + S.HIDE.get(o, v) if o else ''}" for o, v in gone] + [f"      + {o} {v}" for o, v in new]
    return "\n".join(lines) + "\n", "\n".join(diff) + "\n"


def seeds_unused():
    """Stop if a seed is outside the development range, or is a pseudo-experiment seed or a split key of a committed task list."""
    want, used = set(SEEDS), 0
    if not all(DEV[0] <= s <= DEV[1] for s in want):
        raise SystemExit("a seed is outside this estimator's development range")
    for d in ("s5c", "s5e", "s5n", "s5p"):
        for p in sorted((STATE / d).rglob("*.tsv")):
            for x, y in re.findall(r"--(?:pseudo-seeds?|split-key)[\t =](\d+)(?::(\d+))?", p.read_text()):
                used += 1
                if any(int(x) <= s <= int(y or x) for s in want):
                    raise SystemExit(f"{p.name} already uses {x}:{y or x}")
    if not used:
        raise SystemExit("no committed task list names a pseudo-experiment seed: the check read nothing")
    return used


def integrals():
    """The 153 reported quantities of the 135 MeV comparison, from the contract; the development summary must name the same ones in the same order."""
    path = STATE / "s5c/contract.json"
    j = json.loads(path.read_text())["measurement"]["partition_J"]
    names = [f"EW{i}" for i in range(42)] + ["EW_all_ones"] + [f"J{i}" for i in j["supported_cells"]] + ["total_integrated"]
    if len(set(names)) != 153 or names != json.loads((STATE / "s5c/d1/d1_summary.json").read_text())["functional_names"]:
        raise SystemExit("the list of integrals is not the 135 MeV one")
    head = f"""# The 153 quantities of Sec. 3.2's data comparison (PURITY-RULES, section 3). Fixed before the data fit runs and before version 2's central is summed.
# Definition: nd-unfolding/s5c_coverage.py reported_functionals(), read with docs/orchestration/state/s5c/contract.json, sha256 {sha(path.read_bytes())}.
#   EW<i>: cell (i // 6, i % 6) of the 7 x 6 (E_avail, W) plane; EW_all_ones: the plain sum of all 65,856 cells, without bin widths;
#   total_integrated: the integral over all five axes.
#   J<i>: cell i, in C order over (pT, p_par, E_avail, q3, W), of the grid of three bins per axis whose edges the contract gives (partition_J).
# Relative change of each: (purity fit - version 2's central) / version 2's central. At 135 MeV the purity fit was
# the denominator. Reported: the median and the largest absolute change over all 153, whatever they are (the director, 2026-12-22). None is dropped or added.
"""
    return (head + "\n".join(names) + "\n").encode()


def code():
    out = []
    for f in [*CODE, *S.shim()]:
        raw = subprocess.run(["git", "-C", str(S.REPO), "cat-file", "blob", f"{C}:{f}"], capture_output=True, check=True).stdout
        out.append(f"{sha(raw)}  {f}\n")
    return "".join(out).encode()


def submit(gen, here=HERE):
    """here: where the two checking programs are read from (the tests give another folder)."""
    sent = [(n, gen[n]) for n in ("INPUTS-P139.sha256", "tasks-139.tsv", "cone.txt", "code.sha256", "job.sh")]
    sent += [(n, (here / n).read_bytes()) for n in ("check_purity139.py", "background_share.py")]
    out, end = [gen["submit_head.sh"]], S.M.END
    for name, raw in sent:
        if not raw.endswith(b"\n") or end.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{end}'\n".encode() + raw + f"{end}\n".encode())
    return b"".join(out) + gen["submit_tail.sh"]


def connect(sub, fetch):
    con = S.connect(sub).replace(b"small139", b"purity139")
    con = once(con, sha((SMALL / "fetch_remote.sh").read_bytes()).encode(), sha(fetch).encode())
    return once(con, *TITLE)


def generate():
    lines, diff = tasks()
    gen = {"tasks-139.tsv": lines.encode(), "tasks-diff.txt": diff.encode(), "cone.txt": "".join(f"{d}\n" for d in S.CONE).encode(),
           "INPUTS-P139.sha256": "".join(f"{h}  {p}\n" for p, h in pins().items()).encode(), "code.sha256": code(), "integrals-153.txt": integrals(), **{n: script(n) for n in EDITS}}
    gen["submit_remote.sh"] = submit(gen)
    gen["connect_purity139.sh"] = connect(gen["submit_remote.sh"], gen["fetch_remote.sh"])
    return gen


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_purity139.py [--check]")
    print(f"seeds unused: checked against {seeds_unused()} committed task arguments")
    rc = 0
    for name, body in generate().items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
