"""Mutation runner for extract-classes.py (package (b) step 0b). Local only.

    python3 -I mutants-extract.py

For each mutant it copies extract-classes.py to a temp dir, applies one replacement whose anchor must occur exactly
once, and runs harness-extract.py against the copy. A mutant counts as killed only if the harness exits nonzero, its
inventory equals the baseline's, its CASES tally agrees with its CASE lines, and the mutant's NAMED case fails.

Not mutated (equivalent): keeping XML comments as nodes, since a comment node is never a <param> element.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "extract-classes.py")
HARNESS = os.path.join(HERE, "harness-extract.py")

MUTANTS = [
    ("config-kept", 'head = (el.text or "").strip().split("/", 1)[0]', 'head = (el.text or "").strip()', "pass"),
    ("class-re-loose", 'CLASS_RE = re.compile(r"^genie::[A-Za-z][A-Za-z0-9_]*$")', 'CLASS_RE = re.compile(r"^genie::\\S+$")', "pass"),
    ("class-re-unanchored", 'CLASS_RE = re.compile(r"^genie::[A-Za-z][A-Za-z0-9_]*$")', 'CLASS_RE = re.compile(r"^genie::[A-Za-z][A-Za-z0-9_]*")', "pass"),
    ("alg-filter-gone", 'if el.get("type") != "alg":\n            continue', "pass", "only-alg-type"),
    ("pin-check-gone", 'if hashlib.sha256(data).hexdigest() != sha:\n        raise Fail("PIN-MISMATCH")', "pass", "pin-mismatch"),
    ("file-set-gone", 'if sorted(os.listdir(d)) != want:\n        raise Fail("FILE-SET")', "pass", "extra-file"),
    ("file-symlink-ok", "if os.path.islink(p) or not os.path.isfile(p):", "if not os.path.isfile(p):", "symlinked-file"),
    ("dir-symlink-ok", "if os.path.islink(d) or not os.path.isdir(d):", "if not os.path.isdir(d):", "symlinked-dir"),
    ("not-dir-unchecked", "if os.path.islink(d) or not os.path.isdir(d):", "if os.path.islink(d):", "not-dir"),
    ("internal-text-printed", 'print("EXTRACT FAIL INTERNAL", flush=True)', 'print("EXTRACT FAIL INTERNAL " + str(sys.exc_info()[1]), flush=True)', "internal-no-text"),
    ("print-as-you-go", 'lines.append("CLASS " + label + " " + c)', 'print("CLASS " + label + " " + c, flush=True)', "no-partial-output-on-fail"),
    ("parse-reason", 'except ET.ParseError:\n        raise Fail("XML-PARSE")', 'except ET.ParseError:\n        raise', "malformed-xml"),
    ("pin-constant", '"36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4eda"', '"36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4edb"', "production-pins"),
    ("stderr-open", '    sys.stderr = open(os.devnull, "w")\n', "", "stderr-silenced"),
    ("usage-unchecked", 'if len(argv) != 2:\n        raise Fail("USAGE")', "pass", "usage"),
    ("manifest-not-required", 'EXTRA = ("SHA256SUMS", "manifest.txt")', 'EXTRA = ("SHA256SUMS",)', "missing-manifest"),
    ("count-wrong", '"EXTRACT PASS classes=" + str(len(lines))', '"EXTRACT PASS classes=" + str(len(datas))', "pass"),
    ("dedupe-gone", "out.add(head)", "out = list(out) + [head] if isinstance(out, list) else [*out, head]", "pass"),
    ("writes-a-file", '    print("EXTRACT PASS classes=" + str(len(lines)), flush=True)\n', '    print("EXTRACT PASS classes=" + str(len(lines)), flush=True)\n    open(os.path.join(d, "classes.txt"), "w").close()\n', "writes-nothing"),
]


def run(path):
    p = subprocess.run([sys.executable, "-I", "-B", HARNESS, path], capture_output=True, text=True, timeout=600)
    cases = dict(re.findall(r"^CASE ([a-z0-9-]+): (PASS|FAIL)", p.stdout, re.M))
    inv = re.search(r"^INVENTORY (.*)$", p.stdout, re.M)
    tally = re.search(r"^CASES (\d+) PASS (\d+) FAIL (\d+)$", p.stdout, re.M)
    return p.returncode, cases, (inv.group(1).split() if inv else None), tally


def main():
    rc, base, inv0, tally = run(SRC)
    if rc != 0 or not base or any(v != "PASS" for v in base.values()) or tally is None or int(tally.group(1)) != len(base):
        print("BASELINE FAIL")
        return 2
    print("BASELINE: %d cases, all PASS" % len(base))
    with open(SRC) as f:
        src = f.read()
    survivors = anchor_errors = 0
    for name, old, new, target in MUTANTS:
        if target not in base:
            print("MUTANT %s: ANCHOR-ERROR target %s not in inventory" % (name, target))
            anchor_errors += 1
            continue
        if src.count(old) != 1:
            print("MUTANT %s: ANCHOR-ERROR anchor occurs %d times" % (name, src.count(old)))
            anchor_errors += 1
            continue
        d = tempfile.mkdtemp(prefix="fetch-mut-")
        path = os.path.join(d, "fetch-g1802b.py")
        with open(path, "w") as f:
            f.write(src.replace(old, new))
        mrc, cases, inv, t = run(path)
        shutil.rmtree(d)
        nfail = sum(v == "FAIL" for v in cases.values())
        ok = (mrc != 0 and inv == inv0 and t is not None and int(t.group(1)) == len(cases) == len(inv0)
              and int(t.group(3)) == nfail and cases.get(target) == "FAIL")
        others = nfail - (1 if cases.get(target) == "FAIL" else 0)
        if ok:
            print("MUTANT %s: KILLED by %s (%d other failing cases)" % (name, target, others))
        else:
            survivors += 1
            print("MUTANT %s: NOT KILLED by %s (rc %s, target %s, %d failing)" % (name, target, mrc, cases.get(target), nfail))
    print("MUTANTS %d; not killed by their target: %d; anchor errors: %d" % (len(MUTANTS), survivors, anchor_errors))
    return 0 if survivors == 0 and anchor_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
