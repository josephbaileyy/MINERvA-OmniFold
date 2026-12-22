#!/usr/bin/env python3
"""Mutants of fd_chain_profile.py, fd_chain_omit.py and fd_chain_compare.py, and one of a tool, each run against tests/test_fd_chain_profile.py.

Run in a scratch clone, never in a working tree: it writes the mutated file there and puts it back.
    python3 -I -B mutants_profile.py --clone DIR     (DIR/.scratch-clone must exist)
Exit 0 when the unmutated tests pass before and after and every mutant is killed."""
import argparse
import signal
import subprocess
import sys
import time
from pathlib import Path

P, C, O = "fd_chain_profile.py", "fd_chain_compare.py", "fd_chain_omit.py"
GRADE = "    import fd_f0_regrade as F\n    dp = json.loads("
MUTANTS = [
    ("the values are never set", P, "            setattr(M, k, new[id(v)])\n", "            pass\n"),
    ("bound defaults keep the old value", P, "tuple(new.get(id(d), d) for d in fn.__defaults__)", "fn.__defaults__"),
    ("a pinned step runs without the profile", P, "cmd = [*cmd[:4], head + cmd[4], *cmd[5:]]", "pass"),
    ("a script step runs without the profile", P, 'cmd = [*cmd[:3], "-c", head + "_P.script(sys.argv[1:])\\n", *cmd[3:]]', "pass"),
    ("the inline inputs stay v1's", P, "            if out[i] in prof[\"flags\"]:", "            if False:"),
    ("the path inputs stay v1's", P, "            setattr(self, k, rooted(v, self))", "            pass"),
    ("half-changed copies pass", P, "if len(v) > 1 and k not in split]", "if False]"),
    ("$todo passes", P, "        todo.append(at)\n", "        pass\n"),
    ("the running machine is not checked", P, 'for role in ("runs_on", "upstream_made_on"):', 'for role in ("upstream_made_on",):'),
    ("the upstream's machine is not checked", P, 'for role in ("runs_on", "upstream_made_on"):', 'for role in ("runs_on",):'),
    ("a short digest passes", P, "HEX.fullmatch(new) and len(new) == len(base)", "HEX.fullmatch(new)"),
    ("the profile's digest is not checked", P, "if want_sha is not None and h != want_sha:", "if False:"),
    ("an unnamed pin passes", P, "if set(have) != set(want):", "if set(want) - set(have):"),
    ("a script step loses its argv[0]", P, "    sys.argv = list(argv)\n", "    sys.argv = list(argv[1:])\n"),
    ("an early import passes", P, "    if early:\n", "    if False:\n"),
    ("another length passes", P, "        if len(new) != len(base):", "        if False:"),
    ("a split needs no reason", P, "isinstance(v, str) and v.strip() for v", "True for v"),
    ("a stale split passes", P, "for k in unused]", "for k in ()]"),
    ("numbers are compared to 6 decimals", C, "            if a == b:\n",
     "            if re.sub(rb'(\\.\\d{6})\\d+', rb'\\1', a) == re.sub(rb'(\\.\\d{6})\\d+', rb'\\1', b):\n"),
    ("digests of different files are replaced too", C, "    todo = sorted(set(old) & set(new))\n",
     "    todo = sorted(set(old) & set(new))\n    SEED = {sha(new[n]): (sha(old[n]), n) for n in todo}\n"),
    ("a longer directory name is replaced", C, 'END = rb"(?![A-Za-z0-9._+-])"', 'END = rb""'),
    ("times are left out everywhere", C, "                if name in times:\n", "                if True:\n"),
    ("times cover every number", C, '("wall_s": )', '("[a-z_]+": )'),
    ("a missing file passes", C, 'len(rep["missing"]) + ', ""),
    ("a missing file is not reported", C, "sorted(set(old) - set(new))", "[]"),
    ("an extra file is not reported", C, "sorted(set(new) - set(old) - NEW_ONLY)", "[]"),
    ("a new run that names the old directory passes", C, "re.search(re.escape(o) + END, b)", "False"),
    ("the old run's list is not checked", C, "        if sha(out[name]) != h:", "        if False:"),
    ("an input written in a function is not set", P, "                fn.__code__ = recoded(fn.__code__, values, f)\n",
     "                pass\n"),
    ("a tool gains an input written in a function", "prior_retention/prr_read.py", GRADE,
     GRADE.replace("    dp", '    _ = "docs/new/input.json"\n    dp')),
    ("a literal a function lost passes", P, "    if left:\n", "    if False:\n"),
    ("a replaced file can be opened", P, "            if p in replaced:", "            if False:"),
    ("changed bytes can be opened", P, "            if p in want and not sha256(p)", "            if False and not sha256(p)"),
    ("the base's inline literals count as named", P, 'if k != "inline"} | {"inline": [list(d.values()) for d in prof["inline"].values()]}',
     "}"),
    ("a function no command runs still runs", P, '            setattr(M, f, stopped(f"{name}.{f}"))\n', "            pass\n"),
    ("two spellings of one path may differ", P, "else (place(b), place(n))", "else (b, n)"),
    ("a wrong omit passes", P, '        bad += omitted.problems(prof.setdefault("omit", {}))\n', ""),
    ("nothing is left out", P, '        omitted.apply(name, M, self.prof["omit"])\n', ""),
    ("PROFILE.json does not say what was left out", P, ' "omit": prof["omit"],', ""),
    ("a short phase 2 run passes", P, '        omitted.check_p2(M, args, prof["omit"])\n', "        pass\n"),
    ("a step is left out without a reason", O, "isinstance(v, str) and v.strip()", "True"),
    ("half the closure grades are left out", O, "CLOSURE & set(omit) and not CLOSURE <= set(omit)", "False"),
    ("the readers of F0b and F1 stay without them", O, '"f0b" in omit and left', "False"),
    ("vatlas stays without F0b", O, 'READ_CLOSURE = ("figures", "vatlas", "prr", "rsn")', 'READ_CLOSURE = ("figures", "prr", "rsn")'),
    ("eav can't be left out", O, '"figures", "vatlas", "eav", "prr"', '"figures", "vatlas", "prr"'),
    ("PROFILE.json does not name the code that makes the edits", P, '"omit_sha256": sha256(omitted.__file__), ', ""),
    ("PROFILE.json does not name the base profile", P, 'sha256(omitted.__file__), "base_sha256": BASE_SHA256,',
     "sha256(omitted.__file__),"),
    ("phase 2 runs on v1's records", P, "        if old:\n", "        if False:\n"),
    ("a phase 2 record is not checked", O, '"gdefs": ("GDEFS", "E1_VF", ', '"gdefs": ("GDEFS", '),
    ("an edit that finds no text passes", O, "            if text.count(old) != 1:", "            if False:"),
    ("an edit takes control S with it", O, '        check_s(cS, arm, out["g"], None, blk, side)\n', ""),
    ("an edit takes the chdefs readouts' control R with it", O, """            if side == "with":
                check_r_figures(cE, f"E {arm}", D, res["fig"])
\'\'\', "")""", """            for k in E_STEPS:
                check_r(cE, f"E {arm} {k}", D, *OLD_E[side][k], res["out"][k], strings=(side == "with"))
            if side == "with":
                check_r_figures(cE, f"E {arm}", D, res["fig"])
\'\'\', "")"""),
    ("cr keeps an outcome", O, '                d["outcome"] = None\n', "                pass\n"),
    ("a changed binary passes", C, "            if a == b:\n", "            if a == b or Path(name).suffix not in TEXT:\n"),
]
SECOND = {"digests of different files are replaced too": ("equal, digests, replaced = {}, {}, {}", "equal, digests, replaced = {}, dict(SEED), {}")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--first", type=int, default=1, help="start at this mutant, to finish a run that was stopped")
    args = ap.parse_args()
    nd = args.clone.resolve() / "nd-unfolding"
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("STOP: SIGTERM"))    # so a stopped run puts the file back
    if not (nd.parent / ".scratch-clone").is_file():
        sys.exit("STOP: not a scratch clone")

    def tests() -> tuple:
        t = time.time()
        r = subprocess.run([sys.executable, "-B", "tests/test_fd_chain_profile.py", "-f"], cwd=nd, capture_output=True, text=True,
                           timeout=300)
        last = [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran", "OK"))]
        return r.returncode, " | ".join(last)[:200], time.time() - t
    rc, last, s = tests()
    print(f"unmutated: rc {rc}, {last}, {s:.0f} s", flush=True)
    if rc:
        return 1
    bad, run = 0, list(enumerate(MUTANTS, 1))[args.first - 1:]
    for i, (name, f, a, b) in run:
        src = (nd / f).read_text()
        new = src
        for x, y in ((a, b), *([SECOND[name]] if name in SECOND else [])):
            if new.count(x) != 1:
                sys.exit(f"STOP: mutant {i} {name}: its text is in {f} {new.count(x)} times")
            new = new.replace(x, y)
        try:
            (nd / f).write_text(new)
            rc, last, s = tests()
        finally:
            (nd / f).write_text(src)
        bad += rc == 0
        print(f"{i:2d} {'KILLED  ' if rc else 'SURVIVED'} {name}: {last}, {s:.0f} s", flush=True)
    rc, last, s = tests()
    print(f"unmutated again: rc {rc}, {last}, {s:.0f} s")
    print(f"{len(run) - bad} of {len(run)} killed, mutants {args.first} to {len(MUTANTS)}")
    return 1 if bad or rc else 0


if __name__ == "__main__":
    sys.exit(main())
