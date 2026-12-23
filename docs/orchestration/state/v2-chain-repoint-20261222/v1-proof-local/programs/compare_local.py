#!/usr/bin/env python3
"""Every file of the local proof against version 1's committed run (the rule is in RULE.md, written before the run).
argv: LAYOUT V1RUN V1SUMS RUN SCRATCH OUT_DIR [MADE_AT]   (MADE_AT: where RUN was made, if it was copied since)
1 what the four left-out steps wrote is removed from version 1's side, by the lists below and nothing else;
2 in the new files, this proof's three folders are replaced by version 1's, and the sha256 of a new file by that of
  version 1's file of the same name (each replacement of a file that isn't bit for bit equal is counted);
3 then bit for bit. A file that still differs is read number by number: each different number goes to numbers.tsv with its
  absolute and relative difference. Different text, or a different structure, is never called a small difference.
Exit 0: all bit for bit equal. 6: only numbers differ (the director judges). 1: something else differs. 2: refused."""
import hashlib, io, json, math, re, sys
from pathlib import Path
import numpy as np

V1 = "/pscratch/sd/j/josephrb/vf-20261125-p1"
LEFT = ("f0", "f0b", "f1", "figures", "figures_check")
GONE = re.compile(r"^(S/[\w-]+/(readout/)?fd_f(0|0b|1)_(readout\.json|experiments\.npz)|E/[\w-]+/figures/fd_g_fig_\w+\.(json|pdf)|"
                  r"(logs|pins)/[\w-]+-(f0|f0b|f1|figures|figures_check)\.(out|err|json))$")
PAIR = re.compile(r"F0|S (with|nopl)/(f0b|f1)")                       # the table's labels of the left-out readouts
RECORD = re.compile(r"R (F0|S old-(with|nopl) (f0b|f1)|(old|vf)-\w+ (f0|f0b|f1)|E old-with figure \S+): .*|"      # chain.json's controls
                    r"C vf-\w+ (f0|f0b|f1): .*|S vf-\w+ f0b: .*")
NUM = re.compile(r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.]*[A-Za-z_])")
SHA = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
sha = lambda b: hashlib.sha256(b).hexdigest()


class Refused(Exception):
    pass


def tree(d):
    if any(q.is_symlink() for q in d.rglob("*")):
        raise Refused(f"{d} holds a symlink")
    return {q.relative_to(d).as_posix(): q.read_bytes() for q in sorted(d.rglob("*")) if q.is_file()
            and q.relative_to(d).parts[0] not in ("tmp", "mpl")}              # caches: version 1's list leaves them out too


def old_run(d, sums):
    out = {}
    for ln in sums.read_text().splitlines():
        h, name = ln.split("  ./", 1)
        out[name] = (d / name).read_bytes()
        if sha(out[name]) != h:
            raise Refused(f"{name} is not the file version 1 listed")
    return out


def without(name, text, table_md):
    """Version 1's text of a file that quotes left-out readouts, without them."""
    if name == "chain.json":
        d = json.loads(text)
        d["steps"] = [s for s in d["steps"] if not (s["step"] in LEFT or (s.get("check") and RECORD.fullmatch(s["step"])))]
        for s in d["steps"]:
            if s["step"] == "table":
                s["pins"] = {k: v for k, v in s["pins"].items() if not re.search(r"/fd_f(0|0b|1)_readout\.json$", k)}
        return json.dumps(d, indent=1, allow_nan=False) + "\n"
    if name == "pins/table-pairs.json":
        return json.dumps([p for p in json.loads(text) if not PAIR.fullmatch(p[0])], indent=1) + "\n"
    if name == "pins/vf-table.json":
        return json.dumps({k: v for k, v in json.loads(text).items() if not re.search(r"/fd_f(0|0b|1)_readout\.json$", k)}, indent=1) + "\n"
    if name in ("table/fd_vf_table.json", "table/fd_vf_table.md"):
        d = json.loads(text if name.endswith("json") else without.table)
        for part in ("blocks", "listings", "truths", "stage_g"):
            d["curated"][part] = {k: v for k, v in d["curated"][part].items() if not PAIR.fullmatch(k)}
        d["curated"]["f0_sigma"] = None
        d["inputs_sha256"] = {k: v for k, v in d["inputs_sha256"].items() if not re.search(r"/fd_f(0|0b|1)_readout\.json$", k)}
        return json.dumps(d, indent=1, allow_nan=False) + "\n" if name.endswith("json") else table_md(d["curated"])
    if name == "logs/vf-table.out":
        return "".join(ln for ln in text.splitlines(True) if not re.match(r"PASS control T (F0|S (with|nopl)/(f0b|f1))\b", ln))
    return text


def untimed(text):
    return re.sub(r'("start_utc": )"[^"]*"|("wall_s": )[\d.]+', lambda m: (m.group(1) or m.group(2)) + "0", text)


def number(where, x, y, rows):
    d = abs(y - x)
    rows.append((where, x, y, d, d / abs(x) if x else math.inf))


def text_diff(where, a, b, rows, bad):
    """Two texts: the same but for numbers, or listed as different."""
    if a == b:
        return
    x, y = NUM.findall(a), NUM.findall(b)
    if NUM.sub("#", a) != NUM.sub("#", b) or len(x) != len(y):
        la, lb = a.splitlines(), b.splitlines()
        i = next((i for i, (p, q) in enumerate(zip(la, lb)) if NUM.sub("#", p) != NUM.sub("#", q)), min(len(la), len(lb)))
        bad.append((where, f"line {i + 1}", (la[i:i + 1] or ["(end)"])[0][:200], (lb[i:i + 1] or ["(end)"])[0][:200]))
        return
    for k, (p, q) in enumerate(zip(x, y)):
        if p != q:
            if float(p) == float(q):
                bad.append((where, f"number {k}", p, q))                          # the same value, written differently
            else:
                number(f"{where} number {k}", float(p), float(q), rows)


def walk(where, a, b, rows, bad):
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if isinstance(a, dict) and isinstance(b, dict) and list(a) == list(b):
        for k in a:
            walk(f"{where}/{k}", a[k], b[k], rows, bad)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (p, q) in enumerate(zip(a, b)):
            walk(f"{where}/{i}", p, q, rows, bad)
    elif num(a) and num(b) and type(a) is type(b):
        if a != b:
            number(where, a, b, rows)
    elif isinstance(a, str) and isinstance(b, str):
        text_diff(where, a, b, rows, bad)
    elif a != b or type(a) is not type(b):
        bad.append((where, "structure", repr(a)[:200], repr(b)[:200]))


def arrays(name, a, b, rows, bad):
    x, y = (dict(np.load(io.BytesIO(r), allow_pickle=False)) for r in (a, b))
    if list(x) != list(y) or any(x[k].dtype != y[k].dtype or x[k].shape != y[k].shape for k in x):
        return bad.append((name, "structure", str(list(x))[:200], str(list(y))[:200]))
    n = len(rows) + len(bad)
    for k in x:
        if x[k].tobytes() != y[k].tobytes():
            if x[k].dtype.kind not in "fiu":
                bad.append((f"{name}:{k}", "array", "not numbers", ""))
                continue
            for i in map(tuple, np.argwhere(x[k] != y[k])):
                number(f"{name}:{k}{list(map(int, i))}", float(x[k][i]), float(y[k][i]), rows)
    if len(rows) + len(bad) == n:
        bad.append((name, "bytes", "the arrays are equal, the file isn't", ""))


def compare(old, new, dirs, table_md):
    missing = sorted(n for n in set(old) - set(new) if not GONE.fullmatch(n))
    extra = sorted(n for n in set(new) - set(old) if n != "PROFILE.json") + sorted(n for n in new if GONE.fullmatch(n))
    both = sorted(set(old) & set(new))
    without.table = old["table/fd_vf_table.json"].decode()
    swap = {}
    for n in both:
        if old[n] != new[n]:
            swap[sha(new[n])] = (sha(old[n]), n)
    result, rows, bad, quoted = {}, [], [], {}
    for n in both:
        a, b = old[n], new[n]
        if a == b:
            result[n] = "bit for bit"
            continue
        r0, b0 = len(rows), len(bad)
        if n.endswith((".npz", ".pdf")):
            arrays(n, a, b, rows, bad) if n.endswith(".npz") else bad.append((n, "bytes", "", ""))
        else:
            x, y = without(n, a.decode(), table_md), b.decode()
            for new_dir, old_dir in dirs:
                y = re.sub(re.escape(new_dir) + r"(?![\w.+-])", old_dir, y)
            used = []
            y = SHA.sub(lambda m: used.append(swap[m.group()][1]) or swap[m.group()][0] if m.group() in swap else m.group(), y)
            quoted[n] = sorted(set(used))
            if n == "chain.json":
                x, y = untimed(x), untimed(y)
            if x != y:
                if n.endswith(".json"):
                    walk(n, json.loads(x), json.loads(y), rows, bad)
                    if len(rows) == r0 and len(bad) == b0:
                        bad.append((n, "bytes", "equal as JSON, not as text", ""))
                else:
                    text_diff(n, x, y, rows, bad)
        result[n] = "something else differs" if len(bad) > b0 else "numbers differ" if len(rows) > r0 else "equal after the replacements"
    return {"missing": missing, "extra": extra, "files": result, "left_out": sorted(n for n in old if GONE.fullmatch(n)), "quoted": quoted}, rows, bad


def main():
    lay, v1run, sums, run, scratch, out = map(Path, sys.argv[1:7])
    out.mkdir(exist_ok=False)
    sys.path.insert(0, str(lay / "nd-unfolding"))
    from fd_vf_addition import table_md
    dirs = [(sys.argv[7] if len(sys.argv) > 7 else str(run.resolve()), V1 + "/run"), (str(lay.resolve()), V1 + "/deploy"), (str(scratch.resolve()), "/pscratch/sd/j/josephrb")]
    rep, rows, bad = compare(old_run(v1run, sums), tree(run), dirs, table_md)
    same = {n for n, r in rep["files"].items() if r in ("bit for bit", "equal after the replacements")}
    rep["quotes_a_file_that_differs"] = {n: [q for q in v if q not in same] for n, v in rep.pop("quoted").items() if any(q not in same for q in v)}
    rep["counts"] = {k: list(rep["files"].values()).count(k) for k in ("bit for bit", "equal after the replacements", "numbers differ", "something else differs")}
    fin = [r for r in rows if math.isfinite(r[4])]
    rep["by_file"] = {n: {"numbers": len(q), "largest_absolute": max(r[3] for r in q), "largest_relative": max(r[4] for r in q)}
                      for n in rep["files"] if (q := [r for r in rows if re.match(re.escape(n) + r"[/: ]", r[0])])}
    rep["results_that_differ"] = [n for n, v in rep["files"].items() if v not in ("bit for bit", "equal after the replacements") and not n.startswith("logs/")]
    rep["numbers_that_differ"] = len(rows)
    rep["largest_absolute"] = max(rows, key=lambda r: r[3], default=None)
    rep["largest_relative"] = max(fin, key=lambda r: r[4], default=None)
    rep["from_zero"] = len(rows) - len(fin)
    rep["something_else"] = bad
    (out / "compare.json").write_text(json.dumps(rep, indent=1) + "\n")
    (out / "numbers.tsv").write_text("where\tversion_1\there\tabsolute\trelative\n" + "".join("\t".join([r[0], *map(repr, r[1:])]) + "\n" for r in rows))
    print(f"left out {len(rep['left_out'])} of version 1's files; {rep['counts']}; missing {rep['missing']}; extra {rep['extra']}")
    print(f"numbers that differ {len(rows)}; largest absolute {rep['largest_absolute']}; largest relative {rep['largest_relative']}")
    print(f"results (all but logs/) that differ: {rep['results_that_differ']}")
    for b in bad[:20]:
        print("  differs:", *b, sep=" | ")
    return 1 if bad or rep["missing"] or rep["extra"] else 6 if rows else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refused as e:
        print("REFUSED", e)
        sys.exit(2)
