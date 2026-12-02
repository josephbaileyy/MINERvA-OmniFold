#!/usr/bin/env python3
"""Fill eavail139_b1_connect.sh from eavail139_b1_connect.template.sh, and check a filled script (the director, 12-02).

It replaces the ad-hoc per-line sed of 2026-12-02T02:05Z. That sed rewrote the runtime sed PATTERNS on template line
122, and the absence check after it ("no __X_SHA__ left") passed because it had destroyed what it looked for.

fill:  only the four anchored assignment lines change, each exactly once:
         ^JOB_SHA=__JOB_SHA__$  ^CONFIG_SHA=__CONFIG_SHA__$  ^PL_SHA=__PL_SHA__$  ^SBT_SHA=__SBT_SHA__$
       Each sha is computed here from the file beside the template; none is typed. Every other byte is copied
       unchanged. A fill placeholder may also occur in exactly one runtime sed expression, `-e "s|__X__|$X|g"`, for
       X in JOB, CONFIG and PL (connect :122 fills the job template with them at submit). That expression is
       left byte-identical. Any other occurrence of any of the four refuses, and nothing is written.
check: a POSITIVE diff, not an absence grep. The filled script has the template's line count. It differs from the
       template on exactly the four assignment lines, and each holds the 64-hex sha of its file. Anything else fails.

Usage: fill_connect.py fill OUT     write OUT (it must not exist), then run check on it
       fill_connect.py check SCRIPT  exit 0 only if SCRIPT passes the check
"""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "eavail139_b1_connect.template.sh"
FILES = {"JOB": "eavail139_b1_job.py", "CONFIG": "config.json", "PL": "protected-list.txt",
         "SBT": "eavail139_b1.sbatch.template"}
RUNTIME = ("JOB", "CONFIG", "PL")


class Refused(Exception):
    pass


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def shas(base: Path = None) -> dict:
    base = HERE if base is None else base
    return {k: sha256(base / f) for k, f in FILES.items()}


def assignment(k: str) -> str:
    return f"{k}_SHA=__{k}_SHA__"


def runtime_expr(k: str) -> str:
    return f'-e "s|__{k}_SHA__|${k}_SHA|g"'


def template_slots(lines: list) -> dict:
    """The line index of each anchored assignment. Refuses unless every placeholder occurrence is an allowed one."""
    where = {}
    for k in FILES:
        hits = [i for i, ln in enumerate(lines) if ln == assignment(k)]
        if len(hits) != 1:
            raise Refused(f"{assignment(k)!r} occurs as a whole line {len(hits)} times, not once")
        where[k] = hits[0]
        token = f"__{k}_SHA__"
        allowed = 1 + (1 if k in RUNTIME else 0)
        total = sum(ln.count(token) for ln in lines)
        runtime = sum(ln.count(runtime_expr(k)) for ln in lines)
        if k in RUNTIME and runtime != 1:
            raise Refused(f"the runtime expression {runtime_expr(k)!r} occurs {runtime} times, not once")
        if total != allowed:
            raise Refused(f"{token} occurs {total} times; only its assignment line"
                          + (" and its one runtime sed expression" if k in RUNTIME else "") + " may hold it")
    return where


def fill(template_text: str, values: dict) -> str:
    lines = template_text.split("\n")
    where = template_slots(lines)
    for k, i in where.items():
        if not re.fullmatch(r"[0-9a-f]{64}", values[k]):
            raise Refused(f"{k}: {values[k]!r} is not a 64-hex sha256")
        lines[i] = f"{k}_SHA={values[k]}"
    return "\n".join(lines)


def check(filled_text: str, template_text: str, values: dict) -> list:
    """Every way the filled script departs from the template other than the four pins. Empty means pass."""
    t, f = template_text.split("\n"), filled_text.split("\n")
    errors = []
    try:
        where = template_slots(t)
    except Refused as e:
        return [f"the template: {e}"]
    if len(f) != len(t):
        errors.append(f"{len(f)} lines, the template has {len(t)}")
    pins = {i: k for k, i in where.items()}
    for i, (a, b) in enumerate(zip(t, f)):
        if i in pins:
            k = pins[i]
            if b != f"{k}_SHA={values[k]}":
                errors.append(f"line {i + 1}: {b[:80]!r} is not {k}_SHA=<the sha of {FILES[k]}>")
        elif a != b:
            errors.append(f"line {i + 1} differs from the template: {b[:100]!r}")
    return errors


def main(argv: list) -> int:
    if len(argv) != 2 or argv[0] not in ("fill", "check"):
        print(__doc__.split("Usage:")[1].strip(), file=sys.stderr)
        return 2
    mode, path = argv[0], Path(argv[1])
    template_text, values = TEMPLATE.read_text(), shas()
    try:
        if mode == "fill":
            if path.exists() or path.is_symlink():
                raise Refused(f"{path} exists")
            path.write_text(fill(template_text, values))
            path.chmod(0o755)
        errors = check(path.read_text(), template_text, values)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"FILL-CHECK :: PASS {path.name} = template + 4 pins: "
          + " ".join(f"{k} {v}" for k, v in values.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
