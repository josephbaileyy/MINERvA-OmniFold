"""Faults put into this package on purpose; the tests must notice each one. Run it from the repository, with a scratch folder: faults_shapes139.py DIR [JOBS [WORD]]
With WORD, only the faults with that word in their name.
Each fault changes the generator or a program in a copy of the repository's working files, writes the package again and runs the tests without the class Generated, which would
notice any change at once. A run that ends in another way than by failing tests counts as NO RESULT, never as noticed. Not a test file: the hosted checks don't run it."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
REL = PKG.relative_to(REPO)
MK, EN, UN = "mk_shapes139.py", "entry139.py", "unpack139.py"
FAULTS = [
    ("inputs opened plainly in the runs", EN, "noatime139.install()\nimport", "import"),
    ("inputs hashed plainly at login", MK, "iflag=noatime ", ""),
    ("central opened plainly in the check", MK, '"    noatime139.install()                              #', '"    #'),
    ("an input's sum not compared", MK, '&& [ \\"${s%% *}\\" = \\"${row:0:64}\\" ] || stop', '|| stop'),
    ("clone's extra files not looked at, login", MK, 'st=$(git -C \\"$W\\" status --porcelain --untracked-files=all) && [ \\"$st\\" = \\"$(cat \\"$PW/added.txt\\")\\" ] || stop', 'true || stop'),
    ("clone's extra files not looked at, job", MK, '&& [ \\"$st\\" = \\"$(cat added.txt)\\" ]', '&& [ -n \\"$st\\" ]'),
    ("ratio file not checked", MK, '                                 eavail_ratio_sha256=ratios[Path(opt(a, \\"--eavail-ratio\\")).name]', '                                 amplitude_=0) if 0 else dict(want, schema=\\"s5n-unfold/1\\", bkg_mode=\\"negweight-refined\\", truth=truth, amplitude=amp, pseudo_seed=s'),
    ("definition not checked", MK, 'if got.pop(\\"eavail_definition\\", None) != \\"139\\" or not', 'if got.pop(\\"eavail_definition\\", None) is None or not'),
    ("139 programs not demanded", MK, 'or not {\\"s5e_candidate139.py\\", \\"ratio_guard139.py\\"} <= set(got)', ''),
    ("W1 with GiBUU's ratio", MK, '"--eavail-ratio": f"@PW@/{ratio}"', '"--eavail-ratio": f"@PW@/{TRUTHS[\'stage0c_gibuu\'][4] if truth == \'W1\' else ratio}"'),
    ("W1's seeds at W2's", MK, '"eavail_shape", 803000, 818100', '"eavail_shape", 803000, 818200'),
    ("a used seed", MK, '"ratio_nd", 805000, 818300', '"ratio_nd", 805000, 804000'),
    ("one folder for all truths", MK, 'f"@PW@/out/shapes/{truth}"', 'f"@PW@/out/shapes/W1"'),
    ("old entry program", MK, '"\\t".join([name, "entry139.py", *args])', '"\\t".join([name, "s5e_candidate.py", *args])'),
    ("fetch sends from a running job", MK, '  ! grep -qx \\"$id\\" <<< \\"$q\\" || {', '  true || {'),
    ("fetch ignores the check's count", MK, "grep -qx 'PRODUCTS 80 of 80 pass'", "grep -q 'PRODUCTS'"),
    ("fetch ignores the job's verdict", MK, "&& grep -qE '^SHAPES139 rc=[01] ' \\\"$PW/logs/job-$id.out\\\" ", ""),
    ("fetch ignores the names", MK, '&& [ \\"$n\\" -eq 80 ]', ''),
    ("fetch ignores the number of rows", MK, '&& [ \\"$n\\" -eq 80 ] && [ \\"$(wc -l < \\"$PW/products.sha256\\")\\" -eq 80 ]', '&& [ \\"$n\\" -ge 79 ]'),
    ("fetch ignores the sums", MK, 'sha256sum -c --quiet --strict products.sha256 ) || {', 'true ) || {'),
    ("log mixed into the tar", MK, "exec 3>&1 1>&2\\n", "exec 3>&1\\n"),
    ("stop file not looked at", MK, '"[ ! -e \\"$STOPFILE\\" ] && [ ! -L \\"$STOPFILE\\" ] ||', '"true ||'),
    ("stop file as a dead link", MK, ' && [ ! -L \\"$STOPFILE\\" ]', ''),
    ("closed folder's mode not looked at", MK, '&& [ \\"$st\\" = \\"$ME 700\\" ]', ''),
    ("products into the open folder", MK, '"  SOUT=$CLOSEDROOT/$MODE-$TS\\n"', '"  SOUT=$OUT/x\\n"'),
    ("unpacker ignores the list's sum", UN, "need(hashlib.sha256(got[LIST]).hexdigest() == want[0]", "need(want[0]"),
    ("unpacker ignores a product's sum", UN, "need(hashlib.sha256(got[n]).hexdigest() == h", "need(h"),
    ("unpacker ignores the names", UN, "need(set(got) == {LIST, *names()}", "need(set(got) >= {LIST}"),
    ("the job doesn't print the two sums", MK, "same || exit 2\\ngrep -E '  (entry139|noatime139)\\\\.py$' sent.sha256\\n", "same || exit 2\\n"),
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
        mk = d / REL / MK
        t = mk.read_text()
        mk.write_text(re.sub(r'(?m)^SENDROOT = .*$', lambda _: f'SENDROOT = Path("{d}/send")', t))
        (d / "send").mkdir()
        g = subprocess.run([sys.executable, "-B", str(mk)], capture_output=True, text=True, timeout=120)
        if g.returncode:
            return name, "noticed: the generator stops: " + (g.stderr.strip().splitlines() or ["?"])[-1][:110] if "Traceback" not in g.stderr else "NO RESULT: " + g.stderr[-200:]
        try:
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests/test_shapes139.py"), "Lines", "Remote", "Launcher"], capture_output=True, text=True, timeout=400)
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
    faults = [f for f in FAULTS if word in f[0]]
    todo = [("nothing changed", MK, "import re\n", "import re\n"), *faults]
    with ThreadPoolExecutor(jobs) as ex:
        got = list(ex.map(lambda a: one(a[0], a[1], base), enumerate(todo)))
    for name, what in got:
        print(f"{name}: {what}")
    good = sum(w.startswith("noticed") for _, w in got[1:])
    print(f"{good} of {len(faults)} faults noticed; without a fault: {got[0][1]}")
    return 0 if good == len(faults) and got[0][1] == "NOT NOTICED" else 1


if __name__ == "__main__":
    sys.exit(main())
