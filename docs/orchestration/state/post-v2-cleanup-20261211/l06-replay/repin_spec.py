#!/usr/bin/env python3
"""Re-pin a replay spec to a changed login, mechanically (README "Adding a package", step 3).

    python3 -I repin_spec.py --spec specs/<pkg>.json --sha <new M> [--repo .] [--write]

Reads the login named by the spec at the spec's current pin (found by sha256 among --old-sha, default: the commits
that touched the login, newest first) and at <new M>. Then:

* every gate class is carried to the new line whose stripped text is identical and unique in the new login;
* every ``FAIL@L<n>`` / ``STOPPED-LIVE@L<n>`` expect and every ``c_not_run_ok`` line is remapped the same way;
* ``login_digest`` becomes the new login's sha256.

It also refuses if a case's values (call_checks, plants, env) hold a word the old login had and the new one lacks,
e.g. a work dir, QOS or time limit the change replaced: a carried gate map can still leave such a case stale.

It refuses (exit 2) and writes nothing if a new gate is unclassified, an old classified gate cannot be carried, or a
case line cannot be remapped: those lines are printed for a hand review. With no refusal it prints the map and,
with --write, rewrites the spec. A re-pin is not a receipt: run one case locally, then the VM run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_login as rl  # noqa: E402


def show(repo: str, rev: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", repo, "show", "%s:%s" % (rev, path)], capture_output=True, check=True).stdout


def old_login(repo: str, path: str, digest: str, cands: list[str]) -> bytes:
    if not cands:
        cands = subprocess.run(["git", "-C", repo, "log", "--format=%H", "--all", "-n", "200", "--", path],
                               capture_output=True, text=True, check=True).stdout.split()
    for rev in cands:
        try:
            b = show(repo, rev, path)
        except subprocess.CalledProcessError:
            continue
        if hashlib.sha256(b).hexdigest() == digest:
            return b
    raise SystemExit("REFUSED: no candidate commit holds the login at the spec's pin %s" % digest[:12])


def line_map(old: list[str], new: list[str], lines) -> tuple[dict, list]:
    m, miss = {}, []
    for n in lines:
        t = old[n - 1].strip()
        hits = [i + 1 for i, l in enumerate(new) if l.strip() == t]
        if len(hits) == 1:
            m[n] = hits[0]
        else:
            miss.append((n, len(hits), t[:100]))
    return m, miss


WORD = re.compile(r"[A-Za-z0-9_:+-]{3,}")


def stale_values(spec: dict, old: str, new: str) -> list[str]:
    """Case values naming a word that left the login (a replaced dir, QOS or limit)."""
    gone = set(WORD.findall(old)) - set(WORD.findall(new))
    out = []

    def walk(name, v):
        if isinstance(v, str):
            for w in sorted(set(WORD.findall(v)) & gone):
                out.append("case %s value names %r, which the new login no longer has: %s" % (name, w, v[:100]))
        elif isinstance(v, dict):
            for x in v.values():
                walk(name, x)
        elif isinstance(v, list):
            for x in v:
                walk(name, x)
    for name, c in spec["cases"].items():
        for k in ("call_checks", "plants", "env"):
            walk(name, c.get(k))
    return out


def repin(spec: dict, old_b: bytes, new_b: bytes) -> tuple[dict, list, dict]:
    """The re-pinned spec, the problems (empty: carried in full) and the moved gate lines."""
    old, new = old_b.decode().split("\n"), new_b.decode().split("\n")
    problems = []
    gm, miss = line_map(old, new, [int(k) for k in spec["gates"]])
    problems += ["old gate L%d (%d matches in the new login): %s" % x for x in miss]
    gates = {str(gm[int(k)]): v for k, v in spec["gates"].items() if int(k) in gm}
    scanned = [g["line"] for g in rl.scan_gates(new_b.decode())]
    problems += ["new gate L%d is unclassified: %s" % (n, new[n - 1].strip()[:100]) for n in scanned if str(n) not in gates]
    problems += ["carried class at L%d is not a gate in the new scan" % int(k) for k in gates if int(k) not in scanned]
    case_lines = set()
    for c in spec["cases"].values():
        mm = re.fullmatch(r"([A-Z-]+)@L(\d+)", c.get("expect", ""))
        if mm:
            case_lines.add(int(mm.group(2)))
        case_lines.update(c.get("c_not_run_ok", []))
    cm, cmiss = line_map(old, new, sorted(case_lines))
    problems += ["case line L%d (%d matches): %s" % x for x in cmiss]
    problems += stale_values(spec, old_b.decode(), new_b.decode())
    out = json.loads(json.dumps(spec))
    out["login_digest"] = hashlib.sha256(new_b).hexdigest()
    out["gates"] = {k: gates[k] for k in sorted(gates, key=int)}
    for c in out["cases"].values():
        mm = re.fullmatch(r"([A-Z-]+)@L(\d+)", c.get("expect", ""))
        if mm and int(mm.group(2)) in cm:
            c["expect"] = "%s@L%d" % (mm.group(1), cm[int(mm.group(2))])
        if "c_not_run_ok" in c:
            c["c_not_run_ok"] = [cm.get(n, n) for n in c["c_not_run_ok"]]
    moved = {k: v for k, v in gm.items() if k != v}
    return out, problems, moved


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spec", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--old-sha", action="append", default=[])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec))
    new_b = show(a.repo, a.sha, spec["login"])
    if hashlib.sha256(new_b).hexdigest() == spec["login_digest"]:
        print("UNCHANGED login %s at %s: nothing to re-pin" % (spec["login_digest"][:12], a.sha[:12]))
        return 0
    old_b = old_login(a.repo, spec["login"], spec["login_digest"], a.old_sha)
    out, problems, moved = repin(spec, old_b, new_b)
    print("login %s -> %s; %d gates carried; %d moved: %s" % (spec["login_digest"][:12], out["login_digest"][:12],
          len(out["gates"]), len(moved), ", ".join("L%d->L%d" % kv for kv in sorted(moved.items())) or "none"))
    if problems:
        print("REFUSED: classify or remap by hand:\n  " + "\n  ".join(problems))
        return 2
    if a.write:
        with open(a.spec, "w") as f:
            f.write(json.dumps(out, indent=1) + "\n")
        print("WROTE %s" % a.spec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
