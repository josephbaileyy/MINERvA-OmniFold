"""The FINAL-MEMBERS login's last check before any sbatch, after the preflight (codex-school delta read 1, findings 3
and 4; ENSEMBLE §6: "genie_mec.json on pscratch has no receipt. The final pilot's login checks it with `stat` before
the submit").

For the committed tables of the mode and its roster:
* every ``--input-root`` that a table step's or a scheduled attempt's command declares is an existing directory that
  is its own real path (the wrapper resolves each root strictly at start);
* every read of a scheduled attempt (``reads`` and ``reads_receipted``) without a placeholder is a regular file, after
  following links, that is its own real path. The runner's preflight only ``lstat``s unreceipted reads and tests the
  DECLARED path against the cov2d fence, so a link could pass both and point elsewhere; with no link anywhere on the
  path, what the preflight checked is the file the wrapper opens.

Usage: python3 -I -B check_presubmit_f.py ROSTER TABLE.json [TABLE.json ...]   (exit 0 OK, 1 refused, 2 usage)
"""
import json
import os
import stat
import sys


def problems(roster, tables):
    names = set(roster.split(","))
    bad = []
    for t in tables:
        with open(t) as fh:
            doc = json.load(fh)
        attempts = [a for a in doc["attempts"] if a["attempt"] in names and not a.get("deferred")]
        cmds = ([doc["table"]["cmd"]] if doc.get("table") else []) + [a["cmd"] for a in attempts]
        for cmd in cmds:
            for i in range(len(cmd) - 1):
                if cmd[i] == "--input-root":
                    root = cmd[i + 1]
                    if not (os.path.isdir(root) and os.path.realpath(root) == root):
                        bad.append(f"input root {root}: not a directory, or not its own real path")
        for a in attempts:
            for path in sorted({**(a.get("reads") or {}), **(a.get("reads_receipted") or {})}):
                if "{" in path:
                    continue
                try:
                    ok = stat.S_ISREG(os.stat(path).st_mode) and os.path.realpath(path) == path
                except OSError:
                    ok = False
                if not ok:
                    bad.append(f"{a['attempt']}: read {path}: not a regular file, or not its own real path")
    return sorted(set(bad))


def main(argv):
    if len(argv) < 2:
        print("usage: check_presubmit_f.py ROSTER TABLE.json [TABLE.json ...]")
        return 2
    bad = problems(argv[0], argv[1:])
    for line in bad:
        print(f"REFUSED: {line}")
    print(f"presubmit: {'REFUSED' if bad else 'OK'} ({len(argv) - 1} tables, roster {argv[0]})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
