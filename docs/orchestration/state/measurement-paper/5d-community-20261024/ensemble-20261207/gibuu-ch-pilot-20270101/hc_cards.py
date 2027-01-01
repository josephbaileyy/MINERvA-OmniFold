"""Prepare and check the smoke test and the four pilot cards."""
import difflib
import hashlib
import re
import sys
from pathlib import Path

import hc_flux as flux

FROZEN = "d00a622c0f732a6089aae9e4b7c0cceb500a1b3133a53142462f01dc7cefeb63"
TASKS = {3000: "in/neutrino/MINERvA_MEflux.dat", 3001: "f.dat", 3101: "f.dat", 3002: "c.dat", 3102: "c.dat"}


def reference():
    raw = Path("frozen.job").read_bytes()
    flux.require(hashlib.sha256(raw).hexdigest() == FROZEN, "old card digest")
    return raw.decode()


def edits(n, folder):
    flux.require(re.fullmatch(r"/tmp/ch[a-zA-Z0-9]{8}", str(folder)), "node folder")
    changes = dict(path_to_input=f"'{folder}/in'", FileNameFlux=f"'{folder}/{TASKS[n]}'")
    if n == 3000:
        changes.update(numEnsembles="400")
    else:
        changes.update(Enu_upper_cut="100.0")
    if n in (3101, 3102):
        changes.update(target_A="1", target_Z="1", include2p2hQE="F", numEnsembles="48000")
    return changes


def seed_block(n):
    return f"&initRandom\n      SEED={7919*n+12345}\n/\n"


def make(n, folder):
    txt = reference()
    for key, value in edits(n, folder).items():
        pat = rf"(?m)^([ \t]*{key}[ \t]*=[ \t]*)('[^']*'|[\w.]+)"
        txt, count = re.subn(pat, rf"\g<1>{value}", txt)
        flux.require(count == 1, f"old setting {key}")
    return seed_block(n)+txt


def check(n, folder, raw, show=False):
    old, new = reference(), raw.decode()
    if show:
        print("".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                            "frozen.job", f"gen/{n}/task.job")), flush=True)
    prefix = seed_block(n)
    flux.require(new.startswith(prefix), f"seed {n}")
    rows, got = old.splitlines(True), new[len(prefix):].splitlines(True)
    flux.require(len(rows) == len(got), "card length")
    allowed = edits(n, folder)
    for a, b in zip(rows, got):
        if a == b:
            continue
        key, eq, rhs = a.partition("=")
        flux.require(eq and key.strip() in allowed, f"unexpected card edit {a}")
        value = allowed.pop(key.strip())
        token = rhs.split()[0]
        flux.require(b == key+eq+rhs.replace(token, value, 1), f"wrong {key}")
    flux.require(not allowed, f"missing changes {allowed}")


def prepare(folder, write):
    if write:
        flux.write_grids(folder)
    tables = flux.checked(folder)
    for k, (report, _) in tables.items():
        print("CHECKED", k/10, report["sha256"], report["integral"], flush=True)
    for n in TASKS:
        p = Path("gen", str(n), "task.job")
        if write:
            p.parent.mkdir()
            with p.open("xb") as out:
                out.write(make(n, folder).encode())
        check(n, folder, p.read_bytes(), show=write)


if __name__ == "__main__":
    op, path = sys.argv[1:]
    flux.require(op in ("prepare", "check"), "operation")
    prepare(Path(path), op == "prepare")
