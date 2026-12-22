#!/usr/bin/env python3
"""Write this package's generated files, or check them (small139-20261222).

    python3 -B mk_small139.py            writes the seven files below
    python3 -B mk_small139.py --check    compares them; exit 1 on any difference

tasks-139.tsv        the 16 lines this job runs, each made from a line of the two 135 MeV lists (LINES).
tasks-diff.txt       for each line, every argument that differs from its old line, old and new (the two old input paths by digest). Only the arguments in MAY may differ.
INPUTS-S139.sha256   the two inputs (the ensemble's inputs-139.json) and v2's accepted central, for the control.
cone.txt, code.sha256  the code copy's directories, and the digests of the files these runs execute, at the producer commit.
submit_remote.sh     submit_head.sh, each sent file in a quoted heredoc with its sha256, submit_tail.sh.
connect_small139.sh  gencmp139's launcher (arrays-a's connect_arrays_a.sh) with its names changed.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
STATE = REPO / "docs/orchestration/state"
PS = "/pscratch/sd/j/josephrb"
C = "1a08792570e688c0ff428a5d0c57848559b49531"
NUM, CLO = STATE / "s5p/s2-num-tasks.tsv", STATE / "s5e/cand-assess-tasks.tsv"
NPZ, BKG = "eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz"
CENTRAL = f"{PS}/ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz"
CONE = ["2d-unfolding/universe_smoke", "nd-unfolding/mnv_guard_shim"]      # a cone also brings its parents' own files
ND = "nd-unfolding"
CODE = ["2d-unfolding/unfold_2d_omnifold_unbinned.py", *(f"{ND}/{n}.py" for n in (
    "mnv_guarded_run", "omnifold_nn_core", "s5c_pseudo", "s5c_unfold", "s5e_candidate", "s5e_deform", "s5e_trace", "s5n_pseudo", "s5p_numerics",
    "xsec_nd"))]
# tier3-design's request, 2026-12-22: new pseudo-experiment seeds for the closure runs; the old ones were 800000-800039 and 802000-802019
SEEDS = {"nominal": (800000, 816000, 40), "q3_given_eavail_w": (802000, 817000, 20)}
MAY = {"--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out"}
# the two old input paths are protected: tasks-diff.txt names them by digest, never by path
HIDE = {"--npz": "(the 135 MeV inputs, sha256 07fccc1a...; path not printed)", "--bkg": "(the 135 MeV background dump, sha256 2addac8f...; path not printed)"}
OUT = {"num": "@PW@/out/num", "ctrl": "@PW@/out/control", "nominal": "@PW@/out/closure/nominal", "q3_given_eavail_w": "@PW@/out/closure/q3"}


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


K = load(ENS / "gencmpH139-20261222/mk_gencmpH139.py")
M, sha, once = K.M, K.sha, K.once


def rows(p):
    return [ln.split("\t") for ln in p.read_text().splitlines() if ln.strip() and not ln.startswith("#")]


def pins():
    d = {r["name"]: r["sha256"] for r in json.loads((ENS / "inputs-139-20261211/inputs-139.json").read_text())["inputs"]}
    (cen,) = [r[1] for r in rows(ENS / "cmodel139-20261222/files.tsv") if r[3:] == [CENTRAL]]
    return {f"{PS}/{NPZ}": d[NPZ], f"{PS}/{BKG}": d[BKG], CENTRAL: cen}


def pairs(args):
    """[(option or None, value)] of a task line; ``--a=b`` and ``--a b`` read alike."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and "=" in a:
            out.append(tuple(a.split("=", 1)))
        elif a.startswith("--") and a != "--" and i + 1 < len(args) and not args[i + 1].startswith("--"):
            out.append((a, args[i + 1]))
            i += 1
        else:
            out.append((None, a))
        i += 1
    return out


def tasks():
    """The 16 lines, and what each changes. A rounding line may change MAY only; the control also its --pairs; a closure also its seeds."""
    pin = pins()
    num, clo = rows(NUM), rows(CLO)
    new = {"--npz": f"{PS}/{NPZ}", "--bkg": f"{PS}/{BKG}", "--expect-npz-sha256": pin[f"{PS}/{NPZ}"], "--expect-bkg-sha256": pin[f"{PS}/{BKG}"]}
    todo = [(NUM, i, num[i], "num", num[i][0]) for i in (1, 2, 3)] + [(NUM, 0, num[0], "ctrl", "ctrl_central")]
    for i in (*range(8), *range(12, 16)):
        truth = dict(pairs(clo[i][2:]))["--truth"]
        todo.append((CLO, i, clo[i], truth, None))
    lines, diff = [], []
    for src, i, old, kind, name in todo:
        old_p, vals = pairs(old[2:]), dict(new, **{"--out": OUT[kind]})
        may = set(MAY)
        if kind == "ctrl":
            vals["--pairs"] = "-:-"
            may.add("--pairs")
        if kind in SEEDS:
            a, b = map(int, dict(old_p)["--pseudo-seeds"].split(":"))
            was, now, n = SEEDS[kind]
            if not (was <= a <= b < was + n and b == a + 4):
                raise SystemExit(f"{src.name} line {i} is not five of the {kind} seeds")
            vals["--pseudo-seeds"] = f"{a - was + now}:{b - was + now}"
            may.add("--pseudo-seeds")
            name = old[0].replace(str(a), str(a - was + now))
        args, seen = list(old[2:]), []
        for k in range(len(args)):                       # change values in place, so the order and every other byte stay
            opt = args[k].split("=", 1)[0]
            if opt in vals:
                if "=" in args[k]:
                    args[k] = f"{opt}={vals[opt]}"
                else:
                    args[k + 1] = vals[opt]
                seen.append(opt)
        if sorted(seen) != sorted(vals):
            raise SystemExit(f"{src.name} line {i} lacks {sorted(set(vals) - set(seen))} or repeats one")
        new_p = pairs(args)
        ch = [(o, x, y) for (o, x), (o2, y) in zip(old_p, new_p, strict=True) if (o, x) != (o2, y)]
        if {o for o, _, _ in ch} - may:
            raise SystemExit(f"{src.name} line {i} changes {ch}")
        lines.append("\t".join([name, old[1], *args]))
        diff.append(f"{name}: {src.relative_to(REPO)} line {i} ({old[0]})")
        diff += [f"    {o}\n      - {HIDE.get(o, x)}\n      + {y}" for o, x, y in ch]
    names = [ln.split("\t")[0] for ln in lines]
    if len(set(names)) != 16:
        raise SystemExit("task names repeat")
    return "\n".join(lines) + "\n", "\n".join(diff) + "\n"


def seeds_unused():
    """Stop if a new closure seed lies outside s5e's range for this estimator, or in a pseudo-experiment range of a committed task list."""
    lo, hi = json.loads((STATE / "s5e/contract.json").read_text())["seed_roles"]["ranges"]["assessment_fresh"]["candidate_1"]
    want = [(new, new + n - 1) for _, new, n in SEEDS.values()]
    if any(not lo <= a <= b <= hi for a, b in want):
        raise SystemExit("a closure seed is outside s5e's range")
    used = 0
    for d in ("s5c", "s5e", "s5n", "s5p"):
        for p in sorted((STATE / d).rglob("*.tsv")):
            for x, y in re.findall(r"--pseudo-seeds?[\t =](\d+)(?::(\d+))?", p.read_text()):
                used += 1
                if any(int(x) <= b and a <= int(y or x) for a, b in want):
                    raise SystemExit(f"{p.name} already uses closure seeds {x}:{y or x}")
    if not used:
        raise SystemExit("no committed task list names a pseudo-experiment seed: the check read nothing")
    return used


def code():
    out = []
    for f in [*CODE, *shim()]:
        raw = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{C}:{f}"], capture_output=True, check=True).stdout
        out.append(f"{sha(raw)}  {f}\n")
    return "".join(out).encode()


def shim():
    r = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", C, "--", f"{ND}/mnv_guard_shim"], capture_output=True, text=True, check=True)
    return [f for f in r.stdout.splitlines() if f]


def submit(gen):
    sent = [(n, gen[n]) for n in ("INPUTS-S139.sha256", "tasks-139.tsv", "cone.txt", "code.sha256")]
    sent += [(n, (HERE / n).read_bytes()) for n in ("job.sh", "check139.py")]
    out = [(HERE / "submit_head.sh").read_bytes()]
    for name, raw in sent:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    return b"".join(out) + (HERE / "submit_tail.sh").read_bytes()


def connect(sub):
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes())).replace(b"gencmp139", b"small139")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"The rounding repeats and the closure runs at 139.57 MeV")
    return once(con, b"writes the package's code there and submits ONE debug job; fetch prints its logs and record.",
                b"writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425; fetch prints its logs.")


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_small139.py [--check]")
    print(f"closure seeds unused: checked against {seeds_unused()} committed task arguments")
    lines, diff = tasks()
    gen = {"tasks-139.tsv": lines.encode(), "tasks-diff.txt": diff.encode(), "cone.txt": "".join(f"{d}\n" for d in CONE).encode(),
           "INPUTS-S139.sha256": "".join(f"{h}  {p}\n" for p, h in pins().items()).encode(), "code.sha256": code()}
    gen["submit_remote.sh"] = submit(gen)
    gen["connect_small139.sh"] = connect(gen["submit_remote.sh"])
    rc = 0
    for name, body in gen.items():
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
