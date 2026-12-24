#!/usr/bin/env python3
"""An independent, read-only check of setA139's batch tables b2-b4 (setA139-tablecheck-20261222).

    python3 -I -B check_batch_tables.py --rev <commit> [--repo DIR]

Reads the three committed tables at <commit> and holds them to the three frozen rosters, the argv template, the DEF 139 input list
and the release manifest, each at a sha256 written below. It shares no code with the package that makes or runs the tables. Exit 0
only if every check passes; any mismatch exits 1 and names the member.

  members   b51-b2000, 1,950 in all, each exactly once, in its own batch and in order; with the release manifest's set A rows
            (b1-b50 and the central) the replicas run b1-b2000 without a gap or an overlap
  each row  its name, stem, pair, argv, argv digest and roster row are one member's: the argv is rebuilt here from the template
            and its sha256 must be the roster's; its two input files are the argv's, at the input list's digests; every
            repository file it pins has those bytes at <commit>
  outputs   each member writes to {OUT} only, which the driver makes from the member's name, and no name repeats
  code      the pinned code files have those bytes at the producer commit; the cited validation fetch is the committed file
  commands  with the member's own fields and its batch's roster blanked, all 1,950 rows are equal. That one row is printed

NOT CHECKED: whether the validation that the tables cite passed, the driver, the plan, or that {OUT} is made as described. CANNOT AUTHORIZE: a run.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter

PAPER = "docs/orchestration/state/measurement-paper/5d-community-20261024"
ENS = f"{PAPER}/ensemble-20261207"
TABLES = f"{ENS}/arrays-a-20261210/tables"
BATCHES = {"setA139b2": (51, 690, "setA-139-b2.tsv", "f08c1a38ca5e6ba2944d311fd8e3d3ceab45efc31861dac5aa2b062fcbef195b"),
           "setA139b3": (691, 1330, "setA-139-b3.tsv", "2200ed5cebccafcf6709c47956c73b0d62442a204168c83cc527fc2e381ce6d9"),
           "setA139b4": (1331, 2000, "setA-139-b4.tsv", "e4994f143012682f9c8c199902cf57e2ca07c7c8d009d6b3ce05f4768a3c6b99")}
TEMPLATE = (f"{TABLES}/setA-139-argv-template.json", "1ced96c4f18aec363d1d75e73eab1623b741565e814795ab3fad01aa46d650c6")
INPUTS = (f"{ENS}/inputs-139-20261211/inputs-139.json", "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77")
RELEASE = (f"{PAPER}/release-finegrid-20261207/RELEASE-MANIFEST.tsv", "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b")
HEADER = ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"]
HEX = re.compile(r"[0-9a-f]{64}")


class Bad(Exception):
    pass


def need(ok, who, what):
    if not ok:
        raise Bad(f"{who}: {what}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def strict(raw, who):
    def pairs(items):
        need(len(dict(items)) == len(items), who, f"a JSON object repeats a key: {[k for k, _ in items][:8]}")
        return dict(items)
    return json.loads(raw, object_pairs_hook=pairs)


def option(cmd, key, who):
    """The one value of ``--key value`` in a command."""
    at = [i for i, t in enumerate(cmd) if t == key or str(t).startswith(key + "=")]
    need(len(at) == 1 and cmd[at[0]] == key and at[0] + 1 < len(cmd), who, f"{key} is not given exactly once")
    return cmd[at[0] + 1]


def blank(x, own):
    """x with every string that IS one of ``own`` replaced; a string that only contains one is left, and so shows as a difference."""
    if isinstance(x, dict):
        return {own.get(k, k): blank(v, own) for k, v in x.items()}
    if isinstance(x, list):
        return [blank(v, own) for v in x]
    return own.get(x, x) if isinstance(x, str) else x


def differences(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(set(a) | set(b)) for d in differences(a.get(k), b.get(k), f"{at}/{k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in differences(x, y, f"{at}[{i}]")]
    if isinstance(a, list) and isinstance(b, list):
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        return [f"{at}: {len(a)} entries, others {len(b)}; from entry {i} {a[i:i + 2]}, others {b[i:i + 2]}"]
    return [] if a == b and type(a) is type(b) else [f"{at}: {str(a)[:160]!r}, others {str(b)[:160]!r}"]


def check(read):
    """Every check on ``read(path, rev=None) -> bytes`` (None: the checked commit). Returns the report's lines."""
    def pinned(path, want):
        raw = read(path)
        need(sha(raw) == want, path, f"sha256 {sha(raw)}, not the pinned {want}")
        return raw
    tmpl = strict(pinned(*TEMPLATE), "the template")
    need(tmpl.count("--pairs={PAIR}") == 1, "the template", "does not hold its pair once")
    listed = Counter(e["sha256"] for e in strict(pinned(*INPUTS), "the input list")["inputs"])
    argv_reads = {option(tmpl, f"--{k}", "the template"): option(tmpl, f"--expect-{k}-sha256", "the template") for k in ("npz", "bkg")}
    need(len(argv_reads) == 2 and all(listed[s] for s in argv_reads.values()), "the template", "an input digest is not in the DEF 139 input list")
    old = [r.split("\t")[4] for r in pinned(*RELEASE).decode().splitlines()[1:] if r.startswith("C_stat set A\t") and r.split("\t")[3] == "fine-grid unfold"]
    need(sorted(old) == sorted(["data_b-_j-.npz"] * old.count("data_b-_j-.npz") + [f"data_b{b}_j{100 + b}.npz" for b in range(1, 51)]),
         "the release manifest", "its set A rows are not b1-b50 (and the central)")
    sums = dict(reversed(ln.split()) for ln in read(f"{TABLES}/SHA256SUMS").decode().splitlines())
    lines, names, digests, rows, tops, files = [], set(), set(), [], [], {}
    for cls, (lo, hi, rname, rsha) in BATCHES.items():
        rpath = f"{TABLES}/rosters/{rname}"
        roster = pinned(rpath, rsha).decode().split("\n")
        need(roster[:2] == HEADER and roster[-1] == "", rpath, "not an ensemble-roster/1 file")
        roster = [r.split("\t") for r in roster[2:-1]]
        raw = read(f"{TABLES}/arrays-a-{cls}.json")
        need(sums.get(f"arrays-a-{cls}.json") == sha(raw), cls, "the table is not the one SHA256SUMS names")
        t = strict(raw, cls)
        need(t.get("class") == cls and t.get("roster") == {"path": rpath, "sha256": rsha}, cls, "the table's class or roster is not its own")
        need(t.get("input_manifest") == {"path": INPUTS[0], "sha256": INPUTS[1]}, cls, "the table's input list is not the pinned one")
        need(t.get("argv_template") == {"path": TEMPLATE[0], "sha256": TEMPLATE[1]}, cls, "the table's argv template is not the pinned one")
        for k, v in t["validations"].items():
            need(sha(read(v["fetch"])) == v["fetch_sha256"], cls, f"its {k} validation's fetch is not the committed file")
        members = t.pop("members")
        want = [f"data_b{b}_j{100 + b}" for b in range(lo, hi + 1)]
        got = [m.get("name") for m in members]
        for n in got:
            need(n in want, n, f"is in {cls}, which holds b{lo}-b{hi}")
            need(n not in names, n, "appears twice")
            names.add(n)
        missing = [n for n in want if n not in names]
        need(not missing, (missing or [""])[0], f"is missing from {cls} ({len(missing)} missing)")
        need(got == want, next((g for g, w in zip(got, want) if g != w), ""), f"is out of order in {cls}")
        need(len(roster) == len(want), rpath, f"{len(roster)} rows, not {len(want)}")
        for b, m, row in zip(range(lo, hi + 1), members, roster):
            n, pair = f"data_b{b}_j{100 + b}", f"{b}:{100 + b}"
            argv = [f"--pairs={pair}" if x == "--pairs={PAIR}" else x for x in tmpl]
            d = sha((json.dumps(argv, indent=1) + "\n").encode())
            need(row == ["139", "C_stat set A", "s5p_numerics", n, d], n, f"its roster row is {row}, not the one its argv gives ({d})")
            need(d not in digests, n, "shares its argv digest with another member")
            digests.add(d)
            need(m.get("stem") == n and m.get("pair") == pair, n, f"its stem or pair is {m.get('stem')!r}, {m.get('pair')!r}")
            need("producer_argv" not in m, n, "it carries an argv of its own, which the driver would not run")
            need(m.get("task_argv_sha256") == d, n, f"its task_argv_sha256 is {m.get('task_argv_sha256')}, not {d}")
            need(m.get("reads") == argv_reads, n, "its input files or digests are not its argv's")
            cmd, token = m.get("cmd"), f"{{ARGV}}/{n}.argv.json"
            need(isinstance(cmd, list) and all(isinstance(x, str) for x in cmd), n, "its cmd is not a list of strings")
            for key, val in (("--argv-json", token), ("--out", "{OUT}"), ("--roster", f"{{W}}/{rpath}"), ("--expect-roster-sha256", rsha),
                             ("--input-manifest", f"{{W}}/{INPUTS[0]}"), ("--expect-input-manifest-sha256", INPUTS[1]),
                             ("--definition", "139"), ("--writer", "s5p_numerics")):
                need(option(cmd, key, n) == val, n, f"its {key} is {option(cmd, key, n)!r}, not {val!r}")
            need(sum("{OUT}" in x for x in cmd) == 1, n, "it names {OUT} more than once")
            roots = [cmd[i + 1] for i, x in enumerate(cmd[:-1]) if x == "--input-root"]
            need(sorted(roots) == sorted(p.rsplit("/", 1)[0] for p in argv_reads) and roots == t.get("input_roots"), n, f"its input roots are {roots}")
            pins = m.get("inputs_sha256")
            need(isinstance(pins, dict) and pins.get(rpath) == rsha and pins.get(INPUTS[0]) == INPUTS[1] and pins.get(TEMPLATE[0]) == TEMPLATE[1],
                 n, "it does not pin its roster, the input list and the argv template")
            for p, s in pins.items():
                if p not in files:
                    files[p] = sha(read(p))
                need(files[p] == s, n, f"it pins {p} at {s}, but the file is {files[p]}")
            v, fix = t["validations"].get(m.get("validation")) or {}, t["fix"]
            need(v and (option(cmd, "--validation", n), option(cmd, "--expect-validation-sha256", n)) == (v["done"], v["sha256"]) and m.get("code_sha256") == v["executed"],
                 n, "its validation or code set is not the table's")
            need((option(cmd, "--fix-files", n), option(cmd, "--expect-fix-files-sha256", n)) == (f"{{W}}/{fix['path']}", fix["sha256"]) and pins.get(fix["path"]) == fix["sha256"],
                 n, "its fix file is not the table's")
            own = {n: "<NAME>", pair: "<PAIR>", f"--pairs={pair}": "--pairs=<PAIR>", d: "<ARGV SHA256>", token: "{ARGV}/<NAME>.argv.json",
                   rpath: "<ROSTER>", f"{{W}}/{rpath}": "{W}/<ROSTER>", rsha: "<ROSTER SHA256>"}
            rows.append((n, blank(m, own)))
        first = f"{{ARGV}}/{want[0]}.argv.json"
        need(option(t["table"]["cmd"], "--argv-json", cls) == first, cls, f"its table step does not read {want[0]}'s argv")
        tops.append((cls, blank(t, {cls: "<CLASS>", rpath: "<ROSTER>", f"{{W}}/{rpath}": "{W}/<ROSTER>", rsha: "<ROSTER SHA256>", first: "<FIRST MEMBER'S ARGV>"})))
        lines.append(f"PASS {cls}: {len(members)} members, b{lo}-b{hi}; table sha256 {sha(raw)}; roster {rsha}")
    need(len(names) == 1950 and not names & {n[:-4] for n in old}, "the batches", f"{len(names)} members, or one of b1-b50")
    for kind, items in (("member", rows), ("table", tops)):
        keys = [json.dumps(x, sort_keys=True) for _, x in items]
        common, k = Counter(keys).most_common(1)[0]
        odd = [(n, x) for (n, x), key in zip(items, keys) if key != common]
        if odd:
            raise Bad(f"{odd[0][0]}: differs from the {k} other {kind} rows beyond its own fields ({len(odd)} do: {[n for n, _ in odd[:10]]}): "
                      + "; ".join(differences(odd[0][1], json.loads(common))[:5]))
    row, producer = rows[0][1], tops[0][1]["producer_commit"]
    need(row["producer_commit"] == producer and re.fullmatch(r"[0-9a-f]{40}", producer), "the one row", "its producer commit is not the tables'")
    need(row["code_sha256"], "the one row", "it pins no code")
    for p, s in row["code_sha256"].items():
        need(sha(read(p, producer)) == s, "the one row", f"it pins {p} at {s}, not the producer commit's bytes")
    lines += ["PASS members: 1950, b51-b2000, each once; with the release manifest's b1-b50 there is no gap and no overlap",
              "PASS rows: every name, pair, argv, digest, input file and roster row belongs to its member; no output is shared",
              f"PASS pinned files: {len(files)} repository files have the bytes the members pin",
              f"PASS code: the {len(row['code_sha256'])} pinned code files have those bytes at the producer commit {producer}",
              "PASS commands: all 1950 rows equal the one below; the three tables equal the one after it", "== THE ONE MEMBER ROW",
              json.dumps(rows[0][1], indent=1), "== THE ONE TABLE, WITHOUT ITS MEMBERS", json.dumps(tops[0][1], indent=1), "== END", "ALL PASS"]
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--rev", required=True, help="a full 40-hex commit")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.rev):
        ap.error("--rev must be a full 40-hex commit")

    def read(path, rev=None):
        r = subprocess.run(["git", "-C", a.repo, "show", f"{rev or a.rev}:{path}"], capture_output=True)
        need(r.returncode == 0, path, f"is not readable at {rev or a.rev}")
        return r.stdout
    print(f"checking {a.rev} with check_batch_tables.py {sha(open(__file__, 'rb').read())}")
    try:
        lines = check(read)
    except Bad as e:
        print(f"MISMATCH {e}")
        return 1
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
        print(f"MISMATCH the tables are malformed: {type(e).__name__}: {e}")
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
