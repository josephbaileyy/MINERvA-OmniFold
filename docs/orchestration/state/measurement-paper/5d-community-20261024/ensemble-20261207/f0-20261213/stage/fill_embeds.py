#!/usr/bin/env python3
"""Copy tables/ into the embedded TABLE blocks of put_table_login.py and lstat_inplace_login.py, then set the
launcher's five pin lines (four script sha256s and the table's) from the files.

    python3 -I fill_embeds.py [--check]

--check exits 1 if either script's block differs from what tables/ would put there."""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
_rp_spec = importlib.util.spec_from_file_location(
    "render_power", os.path.join(HERE, *[".."] * 8, "docs/orchestration/fleet-power/render_power.py"))
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
T = os.path.join(HERE, "tables")


def block_for(name):
    if name == "put_table_login.py":
        with open(os.path.join(T, "f0-stage-table.json"), encoding="utf-8") as fh:
            text = fh.read()
        assert "'''" not in text and "\\" not in text
        return ("TABLE = r'''" + text + "'''\n"
                + "TABLE_SHA = \"" + hashlib.sha256(text.encode("utf-8")).hexdigest() + "\"\n")
    with open(os.path.join(T, "f0-inplace.tsv"), encoding="utf-8") as fh:
        rows = fh.read().splitlines()[1:]
    return "PATHS = " + json.dumps([r.split("\t")[0] for r in rows], indent=0) + "\n"


def filled(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        src = fh.read()
    start = src.index("\n", src.index("# --- TABLE")) + 1
    stop = src.index("# --- end of TABLE")
    return src, src[:start] + block_for(name) + src[stop:]


PINS = (("SA_SHA", "stage_bank_dtn.py"), ("SB1_SHA", "put_table_login.py"), ("SB2_SHA", "stage_tape_f0.py"),
        ("SC_SHA", "lstat_inplace_login.py"))


def sha_file(name):
    with open(os.path.join(HERE, name), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def filled_launcher():
    """the launcher with its five pin lines set from the files (run after the embeds are filled)"""
    name = "connect_f0_stage.sh"
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        src = fh.read()
    with open(os.path.join(T, "f0-stage-table.json"), "rb") as fh:
        pins = [(k, sha_file(f)) for k, f in PINS] + [("TABLE_SHA", hashlib.sha256(fh.read()).hexdigest())]
    out = []
    for line in src.split("\n"):
        for k, v in pins:
            if line.startswith(k + "="):
                line = f"{k}={v}"
        out.append(line)
    new = "\n".join(out)
    for k, v in pins:
        assert new.count(f"\n{k}={v}\n") == 1, k
    return src, render_power.apply(new)       # the fleet power predicate (docs/orchestration/fleet-power/)


def main(argv):
    bad = []
    for name in ("put_table_login.py", "lstat_inplace_login.py", "connect_f0_stage.sh"):
        old, new = filled_launcher() if name.endswith(".sh") else filled(name)
        if "--check" in argv:
            if old != new:
                bad.append(name)
        elif old != new:
            with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
                fh.write(new)
    if bad:
        print("CHECK FAILED: " + ", ".join(bad), file=sys.stderr)
        return 1
    print("embeds " + ("checked" if "--check" in argv else "filled"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
