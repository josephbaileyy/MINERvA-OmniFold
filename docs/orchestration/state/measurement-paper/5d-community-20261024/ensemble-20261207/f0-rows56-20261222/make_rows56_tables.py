#!/usr/bin/env python3
"""F0 rows 5-6 member tables (eav139, 2026-12-22): 11 command templates and one row per retained reference.

    python3 -I -B make_rows56_tables.py --repo <checkout> --commit <40-hex sha> [--producers REPO_PATH] [--out DIR] [--check]

Members: SHA256SUMS.f0b lines 143-7318 (row 5, class f0r5, 7,176) and 7319-8465 (row 6, class f0r6, 1,147). Every value is read by
`git show <commit>:<path>`. The task lines of state/s5p/prod/tables/ differ only in the options of VARY, so all lines
with one --out are ONE group: its argv with the seed range replaced by {SEED}:{SEED} and --out by {OUT}. A member is a
group and a seed; `expand` gives the f0-members/2 record that rows 1-4's table holds for each of its members.

The rules are rows 1-4's, by the same code (../f0-20261213/gates/make_f0_tables.py): map_reads (every path is staged, in
place or a repo file), the JSON paths a writer opens, odd_paths and the protected-path fence. The references get a stage root of their own, REFROOT. The sizes are those of
htar's verify log of f0b.tar.

tables/rows56-groups.json   the 11 groups: argv, reads, class, counts; the sha256 of every source
tables/rows56-members.tsv   name, group, seed, f0b line, sha256, bytes, task table, line
tables/SHA256SUMS

producer_commit stays null until every reference's own code record has been read after the stage. gates/resolve_rows56.py then
writes a producers file, and --producers takes it from <commit>. It can give no other commit than PRODUCER.
It authorizes nothing. Exit 0; 1 when --check finds a difference; 2 refused.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "f0-20261213", "gates"))
import make_f0_tables as T  # noqa: E402

need, Refused = T.need, T.Refused
SEED = "{SEED}"
REFROOT = "/pscratch/sd/j/josephrb/eav139-f0-refs56-20261222"      # the references' own stage root
PRODUCER = "4f5a613f383d3776db0be64eccc05e2d89af4a86"               # the director's one producer (F0-ROWS56-1222)
S5P = "docs/orchestration/state/s5p/prod/tables/"
HTAR = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/"
        "cluster/logs/htar-f0b.log.txt")
CAL = ("GENIE_2_12_10_CV", "GENIE_2_12_10_MEC", "GiBUU_2019", "MnvTune_v1", "NuWro_21_09")
POW = ("P1", "P1g", "P2", "P2g", "P3", "P3g")
CLASSES = {"f0r5": {"row": 5, "f0b": (143, 7318), "n": 7176, "tables": [f"cal-{h}-b{k}.tsv" for h in CAL for k in range(10)]},
           "f0r6": {"row": 6, "f0b": (7319, 8465), "n": 1147, "tables": [f"pow-{p}_a1.0.tsv" for p in POW]}}
VARY = {"--pseudo-seeds", "--tag", "--out", "--hypothesis", "--alternative", "--alternative-truth", "--alternative-amplitude"}
HEAD = ["name", "group", "seed", "f0b_line", "sha256", "bytes", "table", "line"]


def group_reads(repo, commit, pairs, ctx, prot, where):
    """map_reads, plus every absolute path inside each repo JSON read, as rows 1-4's build() records them."""
    pairs, reads = T.map_reads(pairs, ctx, where)
    for r in [r for r in reads if r["kind"] == "repo" and r["path"].endswith(".json")]:
        doc = json.loads(T.show(repo, commit, r["path"]))
        for field, x in T.opened_values(doc):
            need(isinstance(x, str) and T.normal(x), f"{where}: {r['path']} {field} opens {x!r}, not an absolute normal path")
        for field, x in T.json_paths(doc):
            need(T.normal(x) and not any(T.under(x, q) for q in prot), f"{where}: {r['path']} names {x!r}, odd or protected")
            opened = field.endswith(T.OPENED)
            need(not opened or x in ctx["inplace"], f"{where}: {r['path']} opens {x}, which is not in place")
            rec = {"path": x, "kind": "indirect", "via": r["path"], "field": field, "opened": opened, "in_place_listed": x in ctx["inplace"]}
            reads.append(rec | ({"sha256": ctx["inplace"][x]} if opened else {}))
    return pairs, reads


def expand(groups, row):
    """The f0-members/2 record of one member: the group's argv with its seed and its staged reference."""
    g = groups["groups"][row["group"]]
    original = f"{g['original_dir']}/{row['name']}.npz"
    staged = f"{REFROOT}/f0b/{original[len(T.P) + 1:]}"
    fill = {"{REFERENCE}": staged, f"{SEED}:{SEED}": f"{row['seed']}:{row['seed']}"}
    return {"name": row["name"], "class": g["class"], "row": g["row"], "writer": "s5p_nullexp", "wrapper": T.WRAPPER["s5p_nullexp"],
            "argv": [fill.get(t, t) for t in g["argv"]], "product": row["name"] + ".npz", "pkey": g["class"], "reads": g["reads"],
            "reference": {"original": original, "staged": staged, "sha256": row["sha256"], "bytes": int(row["bytes"]), "f0b_line": int(row["f0b_line"])},
            "source": {"table": S5P + row["table"], "line": int(row["line"])}}


def read_members(text):
    return [dict(zip(HEAD, r)) for r in T.tsv(text.encode(), HEAD)]


def producers(raw):
    d = json.loads(raw)
    need(d.get("schema") == "f0-rows56-producers/1" and set(d.get("classes", {})) == set(CLASSES), "not an f0-rows56-producers/1 for both rows")
    for c, x in d["classes"].items():
        need(x["producer_commit"] == PRODUCER and x["n_members"] == CLASSES[c]["n"], f"{c}: not {CLASSES[c]['n']} members at {PRODUCER}")
    return {c: PRODUCER for c in CLASSES}


def build(repo, commit, producers_path=None):
    src = {k: T.SRC[k] for k in ("read_set", "inplace", "prot", "f0b_sums")} | {"f0b_htar": HTAR}
    src |= {t: S5P + t for c in CLASSES.values() for t in c["tables"]}
    if producers_path:
        src["producers"] = producers_path
    raw = {k: T.show(repo, commit, v) for k, v in src.items()}
    for k in ("read_set", "inplace", "prot"):
        need(hashlib.sha256(raw[k]).hexdigest() == T.PINS[k], f"{src[k]} is not {T.PINS[k][:8]} (re-scope)")
    prot = [x.strip() for x in raw["prot"].decode().splitlines() if x.strip()]
    need(len(prot) == 36 == len(set(prot)), "prot.txt is not 36 paths")
    sums = [ln.split("  ", 1) for ln in raw["f0b_sums"].decode().splitlines()]
    need(len(sums) == 8545 and hashlib.sha256(raw["f0b_sums"]).hexdigest().startswith(T.F0B_SHA), "SHA256SUMS.f0b is not the 07d248ef manifest")
    sizes = {}
    for m in re.finditer(r"^HTAR: v (\S+), (\d+) bytes, \d+ media blocks$", raw["f0b_htar"].decode(), re.M):
        need(sizes.setdefault("/" + m[1].lstrip("/"), m[2]) == m[2], f"{m[1]}: two sizes in htar's log")
    staged = {r[0]: {"read_from": r[1], "sha256": r[2], "bytes": r[3]}
              for r in T.tsv(raw["read_set"], ["protected_original", "read_from", "sha256", "bytes"])}
    inplace = {r[0]: r[2] for r in T.tsv(raw["inplace"], ["path", "bytes", "sha256", "classes", "under_any_of_the_36"])}
    need((len(staged), len(inplace)) == (727, 33), "the read set or the in-place list changed length")
    shas = {}

    def repo_sha(rel):
        if rel not in shas:
            shas[rel] = hashlib.sha256(T.show(repo, commit, rel)).hexdigest()
        return shas[rel]
    ctx = {"staged": staged, "inplace": inplace, "repo_sha": repo_sha}

    groups, made, fixed = {}, {}, set()
    for cls, spec in CLASSES.items():
        for t in spec["tables"]:
            for k, f in T.task_lines(raw[t], None, src[t]):
                where = f"{src[t]}:{k}"
                need(len(f) > 2 and f[1] == "s5p_nullexp.py", f"{where}: not an s5p_nullexp.py line")
                pairs = T.opts(f[2:], where)
                need(all(o not in ("--no-nuisance", "--mc-fraction", "--expectation") for o, _ in pairs),
                     f"{where}: the line changes the nuisance draw or cuts the MC")
                need(T.get(pairs, "--threads") == T.THREADS, f"{where}: --threads is not {T.THREADS}")
                m = re.fullmatch(r"(\d+):(\d+)", T.get(pairs, "--pseudo-seeds") or "")
                need(m is not None and int(m[1]) <= int(m[2]), f"{where}: --pseudo-seeds is not first:last")
                fixed.add(tuple((o, v) for o, v in pairs if o not in VARY))
                d, tag = T.get(pairs, "--out"), T.get(pairs, "--tag")
                need(d is not None and tag is not None and T.normal(d), f"{where}: no --out or --tag")
                cut = T.put(T.put(pairs, "--pseudo-seeds", f"{SEED}:{SEED}"), "--out", T.OUT)
                g = groups.setdefault(tag, {"class": cls, "pairs": cut, "original_dir": d})
                need((g["class"], g["pairs"], g["original_dir"]) == (cls, cut, d), f"{where}: two different commands with the tag {tag}")
                for s in range(int(m[1]), int(m[2]) + 1):
                    need(f"{d}/{tag}_s{s}.npz" not in made, f"{where}: a second line for {tag}_s{s}")
                    made[f"{d}/{tag}_s{s}.npz"] = (tag, s, t, k)
    need(len(fixed) == 1, f"the options outside VARY take {len(fixed)} sets of values")
    need(len(groups) == len(CAL) + len(POW), f"{len(groups)} groups")

    out = {}
    for tag, g in groups.items():
        pairs, reads = group_reads(repo, commit, g["pairs"], ctx, prot, tag)
        argv = ["run", "--definition", "135", "--producer-repo", T.PRODUCER, "--class", T.F0_CLASS, "--code-reference", "{REFERENCE}",
                "--", *T.flat(pairs)]
        odd, hit = T.odd_paths(argv), T.fence(argv, prot)
        need(not odd and not hit, f"{tag}: the argv has odd paths {odd[:3]} or reaches protected paths {hit[:3]}")
        out[tag] = {"class": g["class"], "row": CLASSES[g["class"]]["row"], "original_dir": g["original_dir"], "argv": argv, "reads": reads,
                    "n_members": 0}
    rows, names = [], set()
    for cls, spec in CLASSES.items():
        lo, hi = spec["f0b"]
        need(hi - lo + 1 == spec["n"], f"{cls}: the f0b lines are not {spec['n']}")
        for ln in range(lo, hi + 1):
            s, p = sums[ln - 1]
            need(p in made, f"f0b:{ln} {p}: no task line makes it")
            tag, seed, t, k = made[p]
            name = p.rsplit("/", 1)[1][:-4]
            need(out[tag]["class"] == cls and name not in names and T.HEX64.fullmatch(s), f"f0b:{ln} {p}: wrong class, a second member or no sha256")
            need(p in sizes, f"f0b:{ln} {p}: no size in htar's verify log")
            need(not any(T.under(p, q) for q in prot), f"f0b:{ln} {p}: under a protected path")
            names.add(name)
            out[tag]["n_members"] += 1
            rows.append((name, tag, str(seed), str(ln), s, sizes[p], t, str(k)))
    need(len({r[4] for r in rows}) == len(rows) == 8323, "the members are not 8,323 distinct references")
    doc = {"schema": "f0-rows56-groups/1", "root": T.ROOT, "reference_root": REFROOT, "class_name": T.F0_CLASS, "groups": out,
           "classes": {c: {"row": s["row"], "n_members": s["n"], "f0b_lines": list(s["f0b"])} for c, s in CLASSES.items()},
           "producer_commit": producers(raw["producers"]) if producers_path else {c: None for c in CLASSES},
           "sources": {k: {"path": v, "sha256": hashlib.sha256(raw[k]).hexdigest()} for k, v in sorted(src.items())}}
    files = {"rows56-groups.json": json.dumps(doc, indent=1, sort_keys=True) + "\n",
             "rows56-members.tsv": "\t".join(HEAD) + "\n" + "".join("\t".join(r) + "\n" for r in rows)}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(t.encode()).hexdigest()}  {n}\n" for n, t in sorted(files.items()))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producers")
    ap.add_argument("--out", default=os.path.join(HERE, "tables"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        need(re.fullmatch(r"[0-9a-f]{40}", a.commit) is not None, "--commit must be a full 40-hex sha")
        files = build(a.repo, a.commit, a.producers)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    bad = 0
    for name, text in files.items():
        p = Path(a.out, name)
        if a.check:
            same = p.is_file() and not p.is_symlink() and p.read_bytes() == text.encode()
            bad |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {hashlib.sha256(text.encode()).hexdigest()}")
        else:
            p.write_text(text, encoding="utf-8")
            print(f"wrote {name} {hashlib.sha256(text.encode()).hexdigest()}")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
