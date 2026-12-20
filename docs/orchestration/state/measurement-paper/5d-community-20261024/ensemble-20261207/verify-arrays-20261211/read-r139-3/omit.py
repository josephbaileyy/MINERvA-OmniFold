"""(eav139's omit.py, via laterals139 read 2; ibu-chi, seeds139 package read 1; roster-139 verify rev reads 1-3.) DIR-RULING-P01-OMIT-MARKED-20261215: replace ONLY the lines that trip the P01 filter, each by one line
`[line omitted: <kind>]` (the original line's leading whitespace, and in a .diff its one-character diff marker, are
kept so the structure stays readable). Writes omissions.txt: file:line, kind, sha256 of the ORIGINAL line (never its
text). Usage: python3 -I omit.py <packet dir> <omissions.txt>"""
import hashlib
import importlib.util
import os
import re
import sys

spec = importlib.util.spec_from_file_location("f", os.path.expanduser("~/director-tools/hub/outside_packet_filter.py"))
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)

AWK = ("sets cv to sacct's rows (last 14 days) whose job name starts with the protected lane's prefix and whose state "
       "is not one of COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE, i.e. that "
       "lane's unended jobs; the next line STOPs if cv is non-empty")
ROOTS = ("roots = the list under the fence JSON's key that names the protected lane's protected paths (36 entries), "
         "parsed from the bytes just checked against FENCE_SHA")
LOGIC = {   # (basename, a distinctive fragment of the original line) -> neutral description (ibu-chi, laterals139 s1)
    ("login_rebind.sh", "awk -F'|' '$2 ~ /^"): AWK,
    ("login_arrays_a.sh", "awk -F'|' '$2 ~ /^"): AWK,
    ("login_verify.sh", "awk -F'|' '$2 ~ /^"): AWK,
    ("mk_login.py", "awk -F'|' '$2 ~ /^"): AWK + " (inside mk_login.py's glue string)",
    ("rebind_139.py", "roots = json.loads(raw)["): ROOTS,
    ("make_pilot_tables.py", "roots = json.loads(raw)["): ROOTS,
    ("mutants_rebind139.py", '"LG-cov2d"'): "mutant LG-<lane>: the login's STOP on a non-empty cv (the protected lane's "
        "unended jobs) replaced by `true ||`",
    ("test_rebind139.py", "def test_the_login_refuses_a_queued_ensrbd_job_or_an_unended_"): "def of the test that a "
        "queued ensrbd job, or an unended job of the protected lane, STOPs the login before the PW (its body follows)",
    ("test_rebind139.py", '("", "88|'): "the second case: no queued job, and fake sacct prints one RUNNING job of the "
        "protected lane (id 88); expected STOP text: that lane's job is unended",
}


def trips(name, line):
    masked = f.mask_allowed(line, None, name)
    for rx, why, cat, use_mask in f.RULES:
        if rx.search(masked if use_mask else line):
            return cat, why
    return None


def kind_of(path, line, cat):
    base = os.path.basename(path)
    for (b, frag), desc in LOGIC.items():
        if frag in line and (base == b or base.endswith(".diff")):
            return desc
    if cat.startswith("(2)") or "ACK-" in line.upper():
        return "token fixture"
    return "protected path fixture"


def main(pkt, out):
    rows = []
    for root, _, files in sorted(os.walk(pkt)):
        for n in sorted(files):
            p = os.path.join(root, n)
            rel = os.path.relpath(p, pkt)
            if n == "PROMPT.md":
                continue
            text = open(p).read()
            lines = text.split("\n")
            changed = False
            for i, line in enumerate(lines):
                t = trips(rel, line)
                if not t:
                    continue
                diff = n.endswith(".diff") and line[:1] in "+- "
                body = line[1:] if diff else line
                indent = re.match(r"\s*", body).group(0)
                kind = kind_of(rel, line, t[0])
                lines[i] = (line[0] if diff else "") + indent + f"[line omitted: {kind}]"
                rows.append(f"{rel}:{i + 1}\t{kind}\t{hashlib.sha256(line.encode()).hexdigest()}")
                changed = True
            if changed:
                open(p, "w").write("\n".join(lines))
    with open(out, "w") as fh:
        fh.write("# DIR-RULING-P01-OMIT-MARKED-20261215: lines omitted from the roster-139 verify rev read-3 packet (git archive "
                 "30594c0dc035b1e0fe59d0742d43ae9312afc29a).\n# file:line\tkind\tsha256 of the original line "
                 "(UTF-8, no newline). The text is never recorded.\n")
        fh.write("\n".join(rows) + "\n")
    print(len(rows), "lines omitted")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
