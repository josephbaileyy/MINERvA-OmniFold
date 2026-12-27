"""Faults put into this package on purpose; the tests must notice each one. Run it from the repository, with a scratch folder: faults_factor167.py DIR [JOBS [WORD]]
With WORD, only the faults with that word in their name; 1/2 and 2/2 are the two halves of the package's own faults, without the reader's.
Each fault changes one program in a copy of the repository's working files, writes the package again and runs the tests without the class Generated, which would notice any
change at once. A run that ends in another way than by failing tests counts as NO RESULT, never as noticed. The gates taken over unchanged from shapes139-20261225 had their
own faults there. Not a test file: the hosted checks don't run it."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
REL = PKG.relative_to(REPO)
MK, EN, RD = "mk_factor167.py", "entry167.py", "read_factor167.py"
FAULTS = [
    ("signal not multiplied", EN, 'MCreco=scale(inputs["MCreco"], mc), measured', 'MCreco=inputs["MCreco"], measured'),
    ("signal not multiplied, old window", EN, 'exp.update(MCreco=new["MCreco"], ', "exp.update("),
    ("data with the simulation's factor", EN, 'measured=scale(inputs["measured"], data)', 'measured=scale(inputs["measured"], mc)'),
    ("data not multiplied, old window", EN, 'obs=scale(exp["obs"], data), ', ""),
    ("background with the data's factor", EN, 'bkg_reco=scale(bkg["bkg_reco"], mc)', 'bkg_reco=scale(bkg["bkg_reco"], data)'),
    ("background not multiplied, old window", EN, ', tmpl=scale(exp["tmpl"], mc)', ""),
    ("always the old window", EN, 'if window == "scaled":', "if False:"),
    ("always the new window", EN, 'if window == "scaled":', "if True:"),
    ("the mark for no value multiplied", EN, "np.where(c > NOTHING, c * (factor / WAS), c)", "c * (factor / WAS)"),
    ("another column", EN, "COL, WAS, NOTHING = 2,", "COL, WAS, NOTHING = 3,"),
    ("the caller's array changed", EN, "    out = np.array(x)\n", "    out = np.asarray(x)\n"),
    ("the finer number format lost", EN, "    out = np.array(x)\n", "    out = np.array(x, np.float32)\n"),
    ("factor upside down", EN, "(factor / WAS)", "(WAS / factor)"),
    ("factor from 1 instead of 1.17", EN, "(factor / WAS)", "factor"),
    ("inputs opened plainly", EN, "    noatime139.install()\n", ""),
    ("the driver's way not checked", EN, 'if rc == 0 and calls != ["build_data", "write_product"]:', "if False:"),
    ("the record doesn't name the entry program", EN, "**note, \"code_sha256\": code}", "**note}"),
    ("the record doesn't name the factors", EN, "{**meta, **note,", "{**meta,"),
    ("moved events counted without the reco flag", EN, 'new["MCreco"], np.asarray(inputs["pass_reco"], bool))', 'new["MCreco"]) + 1'),
    ("one rounding seed for all", MK, '("1.67", "1.67", "scaled", str(j))', '("1.67", "1.67", "scaled", "1")'),
    ("control with the new factor", MK, '"c117": ("1.17", "1.17"', '"c117": ("1.67", "1.67"'),
    ("line 7 with the new window", MK, '"same_r1": ("1.67", "1.67", "stored"', '"same_r1": ("1.67", "1.67", "scaled"'),
    ("line 8 with the factor everywhere", MK, '"data167": ("1.17",', '"data167": ("1.67",'),
    ("check ignores factors and window", MK, '"        want.update(eavail_factor_mc=float(opt(a, \\"--factor-mc\\")), eavail_factor_data=float(opt(a, \\"--factor-data\\")), eavail_window=opt(a, \\"--window\\"))\\n', '"'),
    ("check doesn't demand both programs", MK, 'if not {\\"entry167.py\\", \\"s5p_numerics.py\\"} <= set(got)', "if False"),
    ("central opened plainly in the check", MK, "\\n    noatime139.install()          ", "\\n    pass          "),
    ("no control comparison", MK, 'if n == \\"c117\\"]', 'if n == \\"m167\\"]'),
    ("the long time limit", MK, "TL=00:30:00;", "TL=02:30:00;"),
    ("fetch ignores the check's count", MK, "\"'PRODUCTS 8 of 8 pass'\"", "\"'PRODUCTS . of 8 pass'\""),
    ("fetch ignores the names", MK, '"[ \\"$n\\" -eq 8 ] && [', '"['),
    ("reader: control not compared", RD, 'if not np.array_equal(x["c117"], central):', "if False:"),
    ("reader: control only roughly equal", RD, 'if not np.array_equal(x["c117"], central):', 'if not np.allclose(x["c117"], central):'),
    ("reader: blind test not noticed", RD, 'if not (np.abs(n["D"]) > LIMIT * sd)[cells].any():', "if False:"),
    ("reader: same events not looked at", RD, "return 3 if not same else int", "return int"),
    ("reader: same events only roughly equal", RD, 'np.array_equal(x["same_r1"], rep[1])', 'np.allclose(x["same_r1"], rep[1])'),
    ("reader: limit 0.11", RD, "LIMIT, NOISE = 0.1, 3.5", "LIMIT, NOISE = 0.11, 3.5"),
    ("reader: limit 3 for rounding", RD, "LIMIT, NOISE = 0.1, 3.5", "LIMIT, NOISE = 0.1, 3"),
    ("reader: A as if it were a mean", RD, 'NOISE * n["s"] * np.sqrt(2)', 'NOISE * n["s"] / np.sqrt(2)'),
    ("reader: B as if it were one pair", RD, 'NOISE * n["s"] / np.sqrt(2)', 'NOISE * n["s"] * np.sqrt(2)'),
    ("reader: the two shifts mixed", RD, "(big & over).any(0)", "big.any(0) & over.any(0)"),
    ("reader: divisor 20", RD, "axis=0, ddof=1)", "axis=0, ddof=0)"),
    ("reader: B against the control", RD, '- P(rep[j]) for j', "- g for j"),
    ("reader: projections decide too", RD, "int(classes(n, sd)[cells].min())", "int(classes(n, sd).min())"),
    ("reader: factors not checked", RD, 'need([m.get(k) for k in ("eavail_factor_mc"', 'need(1 or [m.get(k) for k in ("eavail_factor_mc"'),
    ("reader: the last uncertainties decide", RD, 'out = {"case": got[0]', 'out = {"case": got[-1]'),
    ("reader: other uncertainties in the file's order", RD, "u = np.array([d[t[0]] for t in tab])", "u = np.array([float(r[1]) for r in q])"),
    ("reader: sizes printed although blind", RD, "    if c == 2:\n        return c\n", ""),
]


def one(k, fault, base):
    name, f, old, new = fault
    d = base / f"f{k:02d}"
    shutil.copytree(REPO, d, symlinks=True)
    p = d / REL / f
    try:
        t = p.read_text()
        if t.count(old) != 1:
            return name, f"NO RESULT: the text is there {t.count(old)} times"
        p.write_text(t.replace(old, new))
        g = subprocess.run([sys.executable, "-B", str(d / REL / MK)], capture_output=True, text=True, timeout=120)
        if g.returncode:
            return name, "NO RESULT: the generator stops: " + g.stderr[-200:]
        cmd = ["test_read_factor167.py"] if f == RD else ["test_factor167.py", "Lines", "Entry", "Remote", "Launcher"]
        try:
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests" / cmd[0]), "-f", *cmd[1:]], capture_output=True, text=True, timeout=400)
        except subprocess.TimeoutExpired:
            return name, "NO RESULT: time limit"
        end = r.stderr.strip().splitlines()[-1]
        failed = sorted(set(re.findall(r"(?m)^(?:FAIL|ERROR): (\w+)", r.stderr)))
        return name, f"noticed: {', '.join(failed)}" if end.startswith("FAILED") and failed else ("NOT NOTICED" if end.startswith("OK") else "NO RESULT: " + end[:100])
    finally:
        shutil.rmtree(d)


def main():
    base, jobs = Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 4
    word = sys.argv[3] if len(sys.argv) > 3 else ""
    half = re.fullmatch(r"([12])/2", word)
    faults = [f for f in FAULTS if f[1] != RD][int(half[1]) - 1::2] if half else [f for f in FAULTS if word in f[0]]
    todo = [("nothing changed", EN, "import argparse\n", "import argparse\n"), ("nothing changed, reader", RD, "import argparse\n", "import argparse\n"), *faults]
    with ThreadPoolExecutor(jobs) as ex:
        got = list(ex.map(lambda a: one(a[0], a[1], base), enumerate(todo)))
    for name, what in got:
        print(f"{name}: {what}")
    good = sum(w.startswith("noticed") for _, w in got[2:])
    print(f"{good} of {len(faults)} faults noticed; without a fault: {got[0][1]}, {got[1][1]}")
    return 0 if good == len(faults) and {got[0][1], got[1][1]} == {"NOT NOTICED"} else 1


if __name__ == "__main__":
    sys.exit(main())
