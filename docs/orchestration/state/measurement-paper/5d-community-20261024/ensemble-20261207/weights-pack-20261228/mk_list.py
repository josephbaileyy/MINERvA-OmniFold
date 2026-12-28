#!/usr/bin/env python3
"""LIST for pack_weights.py, from ens-build's list of files and the array jobs' records on main. It opens no result.

    python3 mk_list.py REPO REV FILES.tsv SHA256 NEW.tsv SHA256 CONSTANTS_DIR REMOTE_DIR OUT.tsv

FILES.tsv: unfoldings-files.tsv. NEW.tsv: weights-and-results-180.tsv, the unfoldings that FILES.tsv has no path for yet. CONSTANTS_DIR: mk_constants.py's folder here; REMOTE_DIR: where it will lie when the packing runs.
OUT.tsv is LIST; beside it central-table.txt gets the central event table's sum and path. An unfolding without a path in either list stops the program. Every path and sum comes from a file; none is typed here.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    from pack_weights import COLUMNS, sha
except ImportError:          # no h5py: only the names are usable
    COLUMNS = sha = None

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
TABLES = {  # which record names the event tables of which runs
    E + "arrays-a-run-20261211/setA139-fetch-20261222T104103Z/s.out.txt": 1,
    E + "arrays-a-run-20261211/fetch-20261218T152426Z/s.out": 10,
    E + "arrays-a-run-20261211/fetch-20261219T130251Z/s.out": 3,
    E + "arrays-a-run-20261211/fetch-20261222T065228Z/s.out.txt": 8}
WANTED = re.compile(r"(of_inputs_5d|lat_\w+_[01]|b5_P[ABC]|mp1_(proton|meson|em|other)_[mp]1)_v2\.table\.npz")
TRUTHS = E + "copyhome-20261222/files.tsv"
SCRATCH = "/pscratch/sd/j/josephrb/"
PER_FILE, N_STAT = 50, 2000


def stop(msg: str):
    raise SystemExit(f"mk_list: {msg}")


def show(repo: Path, rev: str, path: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True, check=True, text=True).stdout


def event_tables(repo: Path, rev: str) -> dict:
    """{file name without .table.npz: (path, sha256)}, 22 of them."""
    out = {}
    for record, number in TABLES.items():
        here = {}
        for digest, path in re.findall(rf"^([0-9a-f]{{64}})  ({SCRATCH}\S+/table/\S+\.table\.npz)$", show(repo, rev, record), re.M):
            name = path.rsplit("/", 1)[1]
            if WANTED.fullmatch(name) and here.setdefault(name.removesuffix(".table.npz"), (path, digest)) != (path, digest):
                stop(f"{record} has two entries for {name}")
        if len(here) != number or set(here) & set(out):
            stop(f"{record}: {len(here)} tables, not {number}, or one that another record has too")
        out.update(here)
    return out


def truths(repo: Path, rev: str) -> dict:
    got = {}
    for line in show(repo, rev, TRUTHS).splitlines():
        m = re.fullmatch(r"ptruth\t([0-9a-f]{64})\t\d+\t(\S+/truth_(P[ABC])\.npz)", line)
        if m:
            got[m[3]] = (SCRATCH + m[2], m[1])
    if set(got) != {"PA", "PB", "PC"}:
        stop(f"the truths of the run periods: {sorted(got)}")
    return got


def package_name(unfolding: str) -> str:
    """The name in the package. The seed of the training goes with the number of the resampling, so it has to be b + 100."""
    if unfolding == "data_b-_j-":
        return "central"
    if m := re.fullmatch(r"data_b(\d+)_j(\d+)", unfolding):
        if int(m[2]) != int(m[1]) + 100:
            stop(f"{unfolding}: an unexpected pair of numbers")
        return f"stat_{int(m[1])}"
    if m := re.fullmatch(r"(lat_\w+_[01])_b-_j-", unfolding):
        return m[1]
    if m := re.fullmatch(r"5b_(P[ABC])_b-_j-", unfolding):
        return f"period_{m[1]}"
    if m := re.fullmatch(r"mp1s1_((?:proton|meson|em|other)_[mp]1)_b-_j-", unfolding):
        return m[1]
    if m := re.fullmatch(r"ms139_(tune_v1|genie_mec|nuwro|gibuu)|S1_(\w+_\d+)", unfolding):
        return m[1] or m[2]
    stop(f"{unfolding}: no rule for its name")


def file_of(name: str, groups: dict) -> str:
    if name.startswith("stat_"):
        return f"statistics-{(int(name[5:]) - 1) // PER_FILE + 1:02d}.h5"
    if name.startswith(("lat_", "period_", "truth_")) or name in sum(groups["response"].values(), []):
        return "own-tables.h5"
    if name.startswith("Flux_"):
        return f"flux-{int(name[5:]) // PER_FILE + 1}.h5"
    if name == "central":
        return "central.h5"
    if name in (groups["shape_reference"], *groups["starting_shape"]):
        return "starting-shapes.h5"
    many = sum(groups["interaction"].values(), []) + sum(groups["detector"].values(), [])
    return f"interaction-detector-{many.index(name) // PER_FILE + 1}.h5"


def everything(groups: dict) -> list[str]:
    """All names that newbins.py needs, in the package's order."""
    many = [n for g in ("flux", "interaction", "detector", "shifted_kinematics", "response") for v in groups[g].values() for n in v]
    return ["central", *groups["statistics"], *many, groups["shape_reference"], *groups["starting_shape"], *(f"{a}_{p}" for p in ("PA", "PB", "PC") for a in ("truth", "period"))]


def table(files: Path, digest: str) -> list[dict]:
    raw = files.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop(f"{files}: another checksum")
    return list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))


def make(repo: Path, rev: str, files: Path, digest: str, new: Path, digest_new: str, constants: Path, remote: str) -> list[dict]:
    given = table(files, digest)
    later = {r["run"]: r for r in table(new, digest_new) if r["class"] != "old-weights"}       # without the control run
    groups = json.loads((constants / "constants.json").read_text())["groups"]
    tables, truth = event_tables(repo, rev), truths(repo, rev)
    results = {r["unfolding"]: r for r in given if r["kind"] == "result"}
    central = tables["of_inputs_5d_v2"]
    rows, waiting = {}, []
    for r in (r for r in given if r["kind"] == "weights"):
        name = package_name(r["unfolding"])
        if name in rows:
            stop(f"{name} stands there twice")
        if r["path"] == "-":
            waiting.append(name)
            if r["unfolding"] not in later:
                stop(f"{name} has no path in either list")
            x = later.pop(r["unfolding"])
            r = {**r, "path": x["weights_path"], "sha256": x["weights_sha256"]}
            results[r["unfolding"]] = {"path": f"{x['archive_path']}!{x['member']}", "sha256": x["member_sha256"]}
        source = Path(r["event_table"]).stem                    # the unfolding's input; its event table has the same name
        path, digest_t = tables[source]
        rows[name] = {"name": name, "file": file_of(name, groups), "kind": "w", "path": r["path"], "sha256": r["sha256"],
                      "table": "central" if source == "of_inputs_5d_v2" else path, "table_sha256": digest_t,
                      "product": results[r["unfolding"]]["path"], "product_sha256": results[r["unfolding"]]["sha256"], "scale": "-", "scale_sha256": "-"}
        if m := re.fullmatch(r"lat_Muon_Energy_MINOS_([01])", name):
            rows[name] |= {"scale": f"{remote}/minos-{m[1]}.npy", "scale_sha256": sha(constants / f"minos-{m[1]}.npy")}
    for p, (path, digest_p) in truth.items():
        t = tables[f"b5_{p}_v2"]
        rows[f"truth_{p}"] = {"name": f"truth_{p}", "file": "own-tables.h5", "kind": "truth", "path": t[0], "sha256": t[1], "table": t[0],
                              "table_sha256": t[1], "product": path, "product_sha256": digest_p, "scale": "-", "scale_sha256": "-"}
    order = everything(groups)
    if sorted(rows) != sorted(order) or later:
        stop(f"not the unfoldings of the covariance: {sorted(set(order) ^ set(rows))[:5]}, left in the new list: {sorted(later)[:5]}")
    if any(r["table_sha256"] != central[1] for r in rows.values() if r["table"] == "central"):
        stop("two central tables")
    print(f"{len(waiting)} unfoldings from {new.name}")
    return [rows[n] for n in order]


if __name__ == "__main__":
    if len(sys.argv) != 10:
        stop("see the first lines of this file for the call")
    a = sys.argv
    rows = make(Path(a[1]), a[2], Path(a[3]), a[4], Path(a[5]), a[6], Path(a[7]), a[8].rstrip("/"))
    with open(a[9], "x", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    central = event_tables(Path(a[1]), a[2])["of_inputs_5d_v2"]
    with open(Path(a[9]).with_name("central-table.txt"), "x") as f:
        f.write(f"{central[1]}  {central[0]}\n")
    print(f"{len(rows)} columns in {len({r['file'] for r in rows})} files; central table {rows[0]['table_sha256']}")
