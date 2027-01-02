"""Prepare and check the 160 production cards against the frozen pilot base."""
import difflib
import hashlib
import re
import sys
from pathlib import Path

import hc_flux as flux
import production

def reference(data):
    raw = Path("frozen.job").read_bytes()
    flux.require(hashlib.sha256(raw).hexdigest() == data["pilot"]["package_files"]["frozen.job"], "old card digest")
    return raw.decode()


def edits(n, folder, data):
    flux.require(re.fullmatch(r"/tmp/ch[a-zA-Z0-9]{8}", str(folder)), "node folder")
    name, spec = production.target(data, n)
    cut = data["production"]["limits"]["upper_cut_GeV"]
    changes = dict(path_to_input=f"'{folder}/in'",
                   FileNameFlux=f"'{folder}/{flux.FILES[production.step(data)]}'",
                   Enu_upper_cut=f"{cut:.1f}")
    timing = data["production"]["card"]
    for key, fmt in (("numTimeSteps", "d"), ("delta_T", ".12g")):
        value = format(timing[key], fmt)
        old, = re.findall(rf"(?m)^[ 	]*{key}[ 	]*=[ 	]*([\w.]+)",reference(data))
        if value != old:
            changes[key] = value
    if name == "H":
        changes.update(target_A="1", target_Z="1", include2p2hQE="F",
                       numEnsembles=str(spec["ensembles"]))
    return changes


def seed_block(n, data):
    return f"&initRandom\n      SEED={production.seed(data, n)}\n/\n"


def make(n, folder, data):
    txt = reference(data)
    for key, value in edits(n, folder, data).items():
        pat = rf"(?m)^([ \t]*{key}[ \t]*=[ \t]*)('[^']*'|[\w.]+)"
        txt, count = re.subn(pat, rf"\g<1>{value}", txt)
        flux.require(count == 1, f"old setting {key}")
    return seed_block(n, data)+txt


def check(n, folder, raw, data, show=False):
    old, new = reference(data), raw.decode()
    if show:
        print("".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                            "frozen.job", f"gen/{n}/task.job")), flush=True)
    prefix = seed_block(n, data)
    flux.require(new.startswith(prefix), f"seed {n}")
    rows, got = old.splitlines(True), new[len(prefix):].splitlines(True)
    flux.require(len(rows) == len(got), "card length")
    allowed = edits(n, folder, data)
    for a, b in zip(rows, got):
        if a == b:
            continue
        key, eq, rhs = a.partition("=")
        flux.require(eq and key.strip() in allowed, f"unexpected card edit {a}")
        value = allowed.pop(key.strip())
        token = rhs.split()[0]
        flux.require(b == key+eq+rhs.replace(token, value, 1), f"wrong {key}")
    flux.require(not allowed, f"missing changes {allowed}")


def prepare(folder, write, data):
    production.step(data)
    if write:
        flux.write_grids(folder)
    tables = flux.checked(folder)
    for k, (report, _) in tables.items():
        flux.require(report["sha256"] == data["pilot"]["grid_sha256"][str(k)], "pilot grid digest")
        print("CHECKED", k/10, report["sha256"], report["integral"], flush=True)
    if not write:
        production.directory_ids(Path("gen"), data)
    for n in production.run_ids(data):
        p = Path("gen", str(n), "task.job")
        if write:
            p.parent.mkdir()
            with p.open("xb") as out:
                out.write(make(n, folder, data).encode())
        check(n, folder, p.read_bytes(), data, show=write)


if __name__ == "__main__":
    op, path = sys.argv[1:]
    flux.require(op in ("prepare", "check"), "operation")
    data = production.settings()
    production.resources(data)
    prepare(Path(path), op == "prepare", data)
