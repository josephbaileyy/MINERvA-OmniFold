"""The combined re-pilot's --input-root check (codex lane B, REPORT-11; the director's binding list, 2026-12-09).

Since #1913, ``ensemble_data.py`` refuses, before its guard is installed, any read its invocation names outside the
roots it was given: --out-root, the wrapper checkout, --producer-repo, the table's directory and each --input-root.
The pilot's committed tables carried no --input-root, so every ensemble_data entry would stop at the node. This check
runs at LOGIN, on the committed tables of the deploy, before the preflight and before any sbatch, and in the package's
tests. It refuses (exit 1) unless:

* every ensemble_data entry (the table step and each attempt whose command runs ``ensemble_data.py``) carries exactly
  the four stage roots ``ROOTS`` as --input-root, in that order, each as a separate ``--input-root VALUE`` pair;
* every absolute path the entry's producer argv names (inline ``producer_argv``, and the committed ``--argv-json``
  file), every relocation target, and every read-pins key lies inside one of those roots, and each value of a producer
  file option (``FILE_OPTIONS``, as ``ensemble_data.FILE_OPTIONS``) is absolute (read 1 B1: the node refuses a relative
  one);
* a command that runs ensemble_data in any other spelling (``./``, ``//``, ``-m ensemble_data``) is refused, so no
  ensemble_data entry escapes the check (read 1 B1);
* at least one ensemble_data entry was checked (an empty check refuses).

Commands of other wrappers (limitation-resolver's m5-m7) are not checked: they install no read guard
(``ensemble_data.py`` is the only caller of ``install_guard``, inside its ``main``; ``ens_capture.py`` imports the
module for ``check_union_published`` only).

    python3 -I -B check_input_roots.py TABLE.json [TABLE.json ...]
"""
import json
import posixpath
import sys
from pathlib import Path

STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]
WRAPPER = Path(__file__).resolve().parents[7]
ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"
FILE_OPTIONS = ("--npz", "--bkg", "--bank", "--weights-dir", "--flux-universe-file", "--eavail-ratio")


class Refused(Exception):
    pass


def inside(path):
    norm = posixpath.normpath(path)
    if norm != path.rstrip("/") or "/../" in path or path.endswith("/.."):
        return False
    return any(norm == r or norm.startswith(r + "/") for r in ROOTS)


def argv_paths(argv):
    for tok in argv:
        value = tok.split("=", 1)[1] if tok.startswith("--") and "=" in tok else tok
        if value.startswith("/"):
            yield value


def file_values(argv, label):
    for i, tok in enumerate(argv):
        for opt in FILE_OPTIONS:
            if tok == opt:
                if i + 1 >= len(argv) or not argv[i + 1].startswith("/"):
                    raise Refused(f"{label}: {opt} needs an absolute path, not {argv[i + 1:i + 2]}")
            elif tok.startswith(opt + "=") and not tok[len(opt) + 1:].startswith("/"):
                raise Refused(f"{label}: {tok} is not an absolute path")


def runs_ensemble_data(cmd):
    return any(posixpath.basename(posixpath.normpath(t.split("=", 1)[-1])) in ("ensemble_data.py", "ensemble_data")
               for t in cmd)


def option_values(cmd, name):
    values = []
    for i, tok in enumerate(cmd):
        if tok == name:
            if i + 1 >= len(cmd):
                raise Refused(f"{name} has no value")
            values.append(cmd[i + 1])
        elif tok.startswith(name + "="):
            raise Refused(f"{name} must be a separate pair, not {tok!r}")
    return values


def committed(cmd, option, label):
    values = option_values(cmd, option)
    if len(values) > 1:
        raise Refused(f"{label}: {option} given {len(values)} times")
    if not values:
        return None
    if not values[0].startswith("{W}/"):
        raise Refused(f"{label}: {option} {values[0]} is not a committed file of the wrapper")
    return json.loads((WRAPPER / values[0][len("{W}/"):]).read_text())


def check_entry(cmd, label, attempt=None):
    roots = option_values(cmd, "--input-root")
    if roots != ROOTS:
        raise Refused(f"{label}: --input-root is {roots}, not the stage roots {ROOTS}")
    argvs = [committed(cmd, "--argv-json", label)]
    relocations = [committed(cmd, "--relocation", label)]
    pins = [committed(cmd, "--read-pins", label)]
    if attempt is not None:
        argvs.append(attempt.get("producer_argv"))
        relocations.append(attempt.get("relocation"))
        pins.append(attempt.get("read_pins"))
    paths = []
    for argv in argvs:
        if argv is not None:
            if not (isinstance(argv, list) and all(isinstance(t, str) for t in argv)):
                raise Refused(f"{label}: a producer argv is not a list of strings")
            file_values(argv, label)
            paths += argv_paths(argv)
    for reloc in relocations:
        for kind, mapping in (reloc or {}).items():
            paths += list(mapping.values())
    for pin in pins:
        paths += list((pin or {}).keys())
    outside = sorted({p for p in paths if not inside(p)})
    if outside:
        raise Refused(f"{label}: outside the stage roots: {outside}")
    return len(paths)


def check(files):
    entries = paths = 0
    for f in files:
        doc = json.loads(Path(f).read_text())
        rows = []
        if doc.get("table"):
            rows.append((doc["table"]["cmd"], f"{Path(f).name}: the table step", None))
        rows += [(a["cmd"], f"{Path(f).name}: {a['attempt']}", a) for a in doc.get("attempts", [])]
        for cmd, label, attempt in rows:
            if cmd and cmd[0] == ENTRY:
                paths += check_entry(cmd, label, attempt)
                entries += 1
            elif runs_ensemble_data(cmd):
                raise Refused(f"{label}: runs ensemble_data by another spelling than {ENTRY}: {cmd[:3]}")
            elif any(t == "--input-root" or t.startswith("--input-root=") for t in cmd):
                raise Refused(f"{label}: --input-root on a command that is not ensemble_data's")
    if not entries:
        raise Refused("no ensemble_data entry in the tables")
    return entries, paths


def main(argv=None):
    files = sys.argv[1:] if argv is None else argv
    if not files:
        print("REFUSED: usage: check_input_roots.py TABLE.json [...]")
        return 1
    try:
        entries, paths = check(files)
    except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"REFUSED: input roots: {exc}")
        return 1
    print(f"input roots: {entries} ensemble_data entries carry the {len(ROOTS)} stage roots; {paths} named paths inside")
    return 0


if __name__ == "__main__":
    sys.exit(main())
