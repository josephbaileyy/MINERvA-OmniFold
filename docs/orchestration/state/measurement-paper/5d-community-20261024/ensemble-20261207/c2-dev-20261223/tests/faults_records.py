"""Run the tests against one source edit at a time.

Usage: python3 -B faults_records.py [first] [last]
Fault numbers are one-based and both endpoints are included.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile


# Each entry is a description, an exact source fragment, and its replacement.
FAULTS = [
    ("reverse class priority", '("D256", "D128", "D64", "B0")', '("B0", "D64", "D128", "D256")'),
    ("swap middle classes", '("D256", "D128", "D64", "B0")', '("D256", "D64", "D128", "B0")'),
    ("sort equal classes by row name", "key=lambda r: ORDER.index(group(r[0]))",
     "key=lambda r: (ORDER.index(group(r[0])), r[0])"),
    ("always use the main queue", 'if stage == "smoke" else "queue.tsv"', 'if False else "queue.tsv"'),
    ("use smoke queue for redo", 'if stage == "smoke" else "queue.tsv"',
     'if stage in ("smoke", "redo") else "queue.tsv"'),
    ("keep existing products in todo", "if not result(r[1])]", 'if result(r[1]) != "refused"]'),
    ("keep refusals in todo", "if not result(r[1])]", 'if result(r[1]) != "product"]'),
    ("allow product and refusal together", "if has and refused:", "if False:"),
    ("read the wrong queue column", 'cols.index("--out") + 1', 'cols.index("--out") - 1'),
    ("read overlap path from top-level metadata", 'json.loads(str(z["meta"])).get("refinement") or {}',
     '{"identity": json.loads(str(z["meta"]))}'),
    ("leak metadata as overlap path", 'return (ref.get("identity") or {}).get("overlap_path")',
     'return ref.get("identity")'),
    ("print row stderr", 'read("time") or "")', 'read("time") or "")\n        print(read("stderr"))'),
    ("omit not-started records", 'out[row] = {"started": False}', "pass"),
    ("treat a missing end as a cut without a start", "cut = bool(a) and not b", "cut = not b"),
    ("forget the cutoff flag", "cut = bool(a) and not b", "cut = False"),
    ("lose elapsed time for cutoffs", "int(b or time.time()) - int(a)", "int(b or a) - int(a)"),
    ("flip elapsed time subtraction", "int(b or time.time()) - int(a)", "int(a) - int(b or time.time())"),
    ("force missing exit codes to zero", "None if rc is None else int(rc)", "int(rc or 0)"),
    ("keep exit codes as strings", "None if rc is None else int(rc)", "rc"),
    ("record CPU count instead of affinity", '"cpus": read("cpus")', '"cpus": 1'),
    ("use decimal units for resident memory", "int(peak[1]) / 2**20", "int(peak[1]) / 10**6"),
    ("round resident memory to whole GiB", "2**20, 2) if peak", "2**20) if peak"),
    ("use zero for missing peak", "2**20, 2) if peak else None", "2**20, 2) if peak else 0"),
    ("omit refusal result", 'else "refused" if refused else None', 'else None'),
    ("try to read metadata from refusals", 'overlap(product) if res == "product" else None',
     'overlap(product) if res else None'),
    ("omit node count in billed time", '* nodes / 3600', '/ 3600'),
    ("miscount cutoffs and failed rows", "sum(d['started'] for d in out.values()) - len(done)",
     "len(out) - len(done)"),
    ("omit STOP reasons", 'read_text().splitlines() if (s / "STOP").exists() else []',
     'read_text().splitlines()[:1] if (s / "STOP").exists() else []'),
    ("give missing rows precedence over STOP", "    if stop:\n        return 3\n    if len(done) < len(out):\n        return 1",
     "    if len(done) < len(out):\n        return 1\n    if stop:\n        return 3"),
    ("always report successful end", "    if len(done) < len(out):\n        return 1",
     "    if len(done) < len(out):\n        return 0"),
    ("warn at equal memory", "if peak > smoke else", "if peak >= smoke else"),
    ("warn on every non-smoke peak", "if peak > smoke else", 'if stage != "smoke" else'),
    ("write manifest after smoke", '    if stage != "smoke":', "    if True:"),
    ("write manifest after STOP", "    if stop:\n        return 3", "    if stop and len(done) < len(out):\n        return 3"),
    ("skip manifest if todo is empty", '    if stage != "smoke":', '    if stage != "smoke" and out:'),
    ("list only results from current todo", 'for _, p in rows(root / "queue/queue.tsv")}',
     'for row, p in rows(root / "queue/queue.tsv") if row in out}'),
    ("a queue row without a result", "if None in kinds.values():", "if False:"),
    ("a cut-off smoke row", 'not d["cut_off"] and ', ""),
    ("drop refusal suffix in manifest", '"refused": ".refused.json"', '"refused": ""'),
    ("leave manifest in queue order", "for f in sorted(files)", "for f in files"),
    ("write absolute manifest paths", "Path(f).relative_to(root)", "Path(f)"),
    ("hash product path instead of contents", "Path(f).read_bytes()", "f.encode()"),
    ("leave the partial manifest behind", 'os.replace(root / "k1/part", root / "k1/SHA256SUMS")',
     '(root / "k1/SHA256SUMS").write_bytes((root / "k1/part").read_bytes())'),
    ("exclude rows that start exactly at deadline", "if t > usable_s:", "if t >= usable_s:"),
    ("schedule the lightest rows first", "    for g in ORDER:\n", "    for g in reversed(ORDER):\n"),
    ("count only rows that finish by deadline", "if t > usable_s:", "if t + seconds[g] > usable_s:"),
    ("discard each previous lane time", "heapq.heappush(free, t + seconds[g])",
     "heapq.heappush(free, seconds[g])"),
    ("start with one fewer lane", "free, n = [0.0] * lanes, 0", "free, n = [0.0] * max(1, lanes - 1), 0"),
    ("put one fewer row of each class on the schedule", "range(n_rows[g])", "range(n_rows[g] - 1)"),
    ("allow memory over 48 GiB", "if peak > MAX_PEAK:", "if peak > MAX_PEAK + 1:"),
    ("reject memory at 48 GiB", "if peak > MAX_PEAK:", "if peak >= MAX_PEAK:"),
    ("use 191 GiB per node", "192.0, 8, 48.0", "191.0, 8, 48.0"),
    ("allow nine lanes", "192.0, 8, 48.0", "192.0, 9, 48.0"),
    ("round lanes instead of flooring", "int(NODE_GIB // peak)", "round(NODE_GIB / peak)"),
    ("always use smoke hours", 'doc["node_hours"] if used is None else used', 'doc["node_hours"]'),
    ("ignore zero used hours", 'if used is None else used', 'if not used else used'),
    ("reject price at the budget", "if price + before > BUDGET:", "if price + before >= BUDGET:"),
    ("ignore earlier charges in price check", "if price + before > BUDGET:", "if price > BUDGET:"),
    ("round total before checking budget", "if price + before > BUDGET:", "if round(price + before, 2) > BUDGET:"),
    ("charge single row time", '2 * seen[g]["seconds"] * n', 'seen[g]["seconds"] * n'),
    ("omit the lane divisor for price", "/ lanes / 3600", "/ 3600"),
    ("take redo rows from the first earlier stage", 'earlier[-1]["rows"]', 'earlier[0]["rows"]'),
    ("keep refused rows on redo", 'if not d.get("result")]',
     'if d.get("result") != "product"]'),
    ("ignore earlier stages for peak and time", "enumerate((doc, *earlier))", "enumerate((doc,))"),
    ("ignore the smoke for redo peak and time", "enumerate((doc, *earlier))", "enumerate(earlier or (doc,))"),
    ("merge observations that share a row id", 'f"{i} {r}": d', "r: d"),
    ("allow a non-smoke input", 'doc["stage"] != "smoke" or doc["stop"]', 'doc["stop"]'),
    ("allow a smoke STOP", 'or doc["stop"] or sorted(seen)', "or sorted(seen)"),
    ("allow a missing smoke class", "sorted(seen) != sorted(ORDER) or ", ""),
    ("allow extra smoke rows", 'len(doc["rows"]) != 4 or ', ""),
    ("allow a missing smoke result", 'd.get("result") and not d["cut_off"]', 'not d["cut_off"]'),
    ("allow unknown or zero smoke seconds", 'and d["seconds"] and d["peak_gib"]', 'and d["peak_gib"]'),
    ("allow unknown or zero smoke peak", 'd["seconds"] and d["peak_gib"] for', 'd["seconds"] for'),
    ("halve variable reserve", "max(2 * slowest, 240)", "max(slowest, 240)"),
    ("reduce reserve floor", "max(2 * slowest, 240)", "max(2 * slowest, 239)"),
    ("omit time before first row starts", "limit_s - 120 - reserve", "limit_s - reserve"),
    ("ignore node count for available lanes", "n_rows, lanes * nodes, usable", "n_rows, lanes, usable"),
    ("use the same durations for both start estimates", 'f * seen[g]["seconds"]', 'seen[g]["seconds"]'),
    ("keep B0 overlap path", 'for g, d in seen.items() if g != "B0"', 'for g, d in seen.items()'),
    ("keep duplicate overlap paths", 'sorted({str(d["overlap_path"]) for g, d in seen.items() if g != "B0"})',
     'sorted(str(d["overlap_path"]) for g, d in seen.items() if g != "B0")'),
    ("change main queue size", '"D256": 59, "B0": 19', '"D256": 60, "B0": 19'),
    ("lose earlier files in plan command", '[json.loads(Path(p).read_text()) for p in argv[2:]]', "[]"),
]


def run_tests(source, tests):
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "tests").mkdir()
        (work / "records.py").write_text(source, encoding="utf-8")
        (work / "tests/test_records.py").write_bytes(tests)
        return subprocess.run([sys.executable, "-B", "tests/test_records.py"], cwd=work,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=int, nargs="?", default=1)
    parser.add_argument("last", type=int, nargs="?", default=len(FAULTS))
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= len(FAULTS):
        parser.error(f"require 1 <= first <= last <= {len(FAULTS)}")

    here = Path(__file__).resolve().parent
    source = (here.parent / "records.py").read_text(encoding="utf-8")
    tests = (here / "test_records.py").read_bytes()
    try:
        baseline = run_tests(source, tests)
    except subprocess.TimeoutExpired:
        print("ERROR: baseline tests timed out")
        return 2
    summary = re.search(r"^Ran ([1-9]\d*) tests? in ([\d.]+)s$", baseline.stdout, re.MULTILINE)
    if baseline.returncode != 0 or not summary:
        print("ERROR: unmodified copy did not pass the tests")
        print(baseline.stdout, end="")
        return 2
    status = baseline.stdout.strip().splitlines()[-1]
    print(f"Baseline: {summary[1]} tests in {summary[2]}s on unmodified copy. {status}", flush=True)

    caught = missed = errors = 0
    for number in range(args.first, args.last + 1):
        name, old, new = FAULTS[number - 1]
        label = f"{number}: {name}"
        occurrences = source.count(old)
        if occurrences != 1:
            print(f"ERROR {label}: source occurrence count is {occurrences}, expected 1")
            errors += 1
            continue
        changed = source.replace(old, new, 1)
        try:
            compile(changed, "records.py", "exec")
        except SyntaxError as error:
            print(f"ERROR {label}: {error}")
            errors += 1
            continue
        try:
            run = run_tests(changed, tests)
        except subprocess.TimeoutExpired:
            print(f"ERROR {label}: tests timed out")
            errors += 1
            continue
        full_run = re.search(rf"^Ran {summary[1]} tests? in ", run.stdout, re.MULTILINE)
        failure = re.search(r"^FAILED \([^\n]*(?:failures|errors)=[1-9]", run.stdout, re.MULTILINE)
        if full_run and run.returncode == 1 and failure:
            caught += 1
        elif full_run and run.returncode == 0:
            print(f"MISSED {label}")
            missed += 1
        else:
            print(f"ERROR {label}: abnormal test run (exit {run.returncode})")
            print(run.stdout, end="")
            errors += 1

    print(f"Faults {args.first}-{args.last}: {caught} caught, {missed} missed, {errors} errors.")
    return 2 if errors else int(bool(missed))


if __name__ == "__main__":
    sys.exit(main())
