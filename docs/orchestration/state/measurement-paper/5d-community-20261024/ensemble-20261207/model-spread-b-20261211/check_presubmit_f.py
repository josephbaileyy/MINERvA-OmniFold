"""The FINAL-MEMBERS login's last check before any sbatch, after the preflight (codex-school delta reads 1-3; ENSEMBLE
§6: "genie_mec.json on pscratch has no receipt. The final pilot's login checks it with `stat` before the submit").

For the committed tables of the mode and its roster:
* every ``--input-root`` that a table step's or a scheduled attempt's command declares is an existing directory (the
  wrapper resolves each root strictly at start, and accepts an alias spelling of one);
* every read of a scheduled attempt (``reads`` and ``reads_receipted``) without a placeholder is a regular file after
  following links (a dangling link fails);
* each of those roots and reads, DECLARED and RESOLVED, lies outside the cov2d fence. The fence is the job's one
  ``fence`` entry (run_pilot's rule: exactly one across a job's tables), read through the runner's ``fence_roots``
  and ``fenced``, so this script names no protected path. Each fence root counts in its own spelling and resolved
  (delta read 5). ``--input-root PATH`` and ``--input-root=PATH`` are both read. The runner's preflight fences the
  declared spelling only; an alias could resolve into the fence (delta read 3, finding 4).

Usage: python3 -I -B check_presubmit_f.py WRAPPER RUNNER ROSTER TABLE.json [TABLE.json ...]  (0 OK, 1 refused, 2 usage)
"""
import importlib.util
import json
import os
import sys


def load_runner(path):
    spec = importlib.util.spec_from_file_location("run_pilot_presubmit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def problems(wrapper, runner, roster, tables):
    names = set(roster.split(","))
    bad = []
    docs = []
    for t in tables:
        with open(t) as fh:
            docs.append(json.load(fh))
    fences = [d["fence"] for d in docs if d.get("fence")]
    if len(fences) != 1:                         # run_pilot's own rule: one fence across a job's tables
        return [f"the tables carry {len(fences)} fences, not one"]
    fence = runner.fence_roots(wrapper, fences[0])
    fence = sorted(set(fence) | {os.path.realpath(r) for r in fence})     # a fence root may itself be an alias
    for doc in docs:

        def outside(path, what):
            for spelled in (os.path.abspath(path), os.path.realpath(path)):
                if runner.fenced(spelled, fence):
                    bad.append(f"{what} {path}: resolves into the cov2d fence")
                    return False
            return True

        attempts = [a for a in doc["attempts"] if a["attempt"] in names and not a.get("deferred")]
        cmds = ([doc["table"]["cmd"]] if doc.get("table") else []) + [a["cmd"] for a in attempts]
        for cmd in cmds:
            roots = [cmd[i + 1] for i in range(len(cmd) - 1) if cmd[i] == "--input-root"]
            roots += [c.split("=", 1)[1] for c in cmd if c.startswith("--input-root=")]
            for root in roots:
                if outside(root, "input root") and not os.path.isdir(root):
                    bad.append(f"input root {root}: not a directory")
        for a in attempts:
            for path in sorted({**(a.get("reads") or {}), **(a.get("reads_receipted") or {})}):
                if "{" in path:
                    continue
                if outside(path, f"{a['attempt']}: read") and not os.path.isfile(path):
                    bad.append(f"{a['attempt']}: read {path}: not a regular file (missing, a directory, or a dangling link)")
    return sorted(set(bad))


def main(argv):
    if len(argv) < 4:
        print("usage: check_presubmit_f.py WRAPPER RUNNER ROSTER TABLE.json [TABLE.json ...]")
        return 2
    wrapper, runner_path, roster, tables = argv[0], argv[1], argv[2], argv[3:]
    try:
        bad = problems(wrapper, load_runner(runner_path), roster, tables)
    except Exception as exc:           # a fence that will not load is a refusal, not a pass
        bad = [f"cannot check: {exc!r}"]
    for line in bad:
        print(f"REFUSED: {line}")
    print(f"presubmit: {'REFUSED' if bad else 'OK'} ({len(tables)} tables, roster {roster})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
