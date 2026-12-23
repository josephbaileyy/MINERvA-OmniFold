#!/usr/bin/env python3
"""The generator comparisons ``ch``, ``defs`` and ``native`` of fd_gencmp.py at DEF 139 (v2). fd_gencmp.py itself runs unchanged.

    fd_gencmp139.py refs --carbon <gencmp139 PW dir> --hydrogen <gencmpH139 PW dir> --job-log <the hydrogen job's log> --out DIR
                         [--native <gencmpN139 PW dir> --native-log <the native job's log>]
    fd_gencmp139.py ch|defs|native --refs DIR/refs.json --result R.npz <sha256> [--g-reported J <sha256> --g-nopl J <sha256> --defs J <sha256>] --out FILE

``refs`` only gathers arrays. It checks every array against the digest its own job recorded, writes the four files that
fd_gencmp.py reads (the same keys as the 135 ones, on the fine grid) and one directory holding both jobs' variants, and
records what the hydrogen job could NOT compare at 135. It integrates over no cell and reads no measured value.

``native`` (gnat) also needs refs made with --native: the native NuWro-on-CH variants join the others in the one directory.

``ch``, ``defs`` and ``native`` need v2's result, which only the assembly makes: R.npz with ``f`` (16), ``reported`` and ``nopl`` (16 x 16;
C_total + C_resp with and without C_PL,5D). ``ch`` also needs v2's Stage G readouts and defs.json, for fd_gencmp.py's control A0. They
compare v2's sixteen cells with generators, so they run only after the projection declaration is bound and the director has given
the go-ahead for the first number.

A0 at 139: Stage G takes NuWro and GiBUU on carbon in the ANALYSIS definitions, and ``ch`` has them in the generators' own. defs.json has
both. So its analysis chi2 must be Stage G's, to fd_gencmp.py's own tolerance: that is the independent check. A0 then compares ``ch``
with its generator chi2, which is almost an identity. The order is ``defs``, Stage G with and without C_PL,5D, ``ch``.

Not here: ``overlap`` (gover) is a projected value.

At 139 two of fd_gencmp.py's controls are weaker than at 135, and every readout says so (``at_139``): A1 rests on the carbon
rebuild's own bit-for-bit B0 against order 3's products, and defs' B0 compares the hydrogen arrays with a file made from them.
MEASURES: arithmetic on the declared inputs. CANNOT AUTHORIZE: any reading of the numbers, a claim or paper text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))
import fd_gencmp as G  # noqa: E402

LABEL = "PRELIMINARY (not released): a DEF 139 value, an input to version 2"
CARBON, HYDROGEN = ("genie_cv", "genie_mec", "nuwro_C12", "gibuu_C12"), ("nuwro_H", "gibuu_H")
NATIVE = ("nuwro_CHnative",)
AT_139_NATIVE = ("no earlier native NuWro-on-CH product at 139 exists: the 139 arrays rest on the job's checks at 135 (every flat file and "
                 "every variant bit for bit) and on the driver's own event-alignment test")
AT_139_A0 = ("Stage G has NuWro and GiBUU on carbon in the analysis definitions, and ch in the generators' own. The independent check is that defs.json's "
             "chi2 in the analysis definitions are Stage G's to 1e-9. ch's own chi2 are then compared with defs.json's in the generators' definitions, "
             "not with a Stage G readout; both come from the same arrays through the same functions, so that is almost an identity")
FILES = ("NUWRO_NPZ", "GIBUU_NPZ", "GIBUU_ALT_NPZ", "GENIE_H_NPZ")
AT_139 = {"A1": "not rerun: it is the carbon rebuild's B0, bit for bit against order 3's 139 products",
          "defs B0 on CH": "an identity at 139: the reference CH arrays are made from the same rebuilt arrays",
          "labels": "the findings quoted in the generators' labels were made at 135. Two never read E_avail and the 139 job read the same "
                    "event files, so they hold at 139: GiBUU's failed sampling closure (it tests neutrino energies) and its 46% DIS share "
                    "(706,827 of 1,529,523 events). Two were redone at 139 by fd_gencmp139_recheck.py, on the 135 analysis's cells: GENIE "
                    "hydrogen has 21 cells above 1/3, worst 1.41; GiBUU's bias check gives at most 5.1e-4, a 139 shift over the 135 "
                    "sigma_c. NuWro's four rerun hydrogen chunks and flagged supplement describe the event files, which are the same "
                    "ones at 139"}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stop(msg):
    raise G.Stop("139", msg)


def caveats(log: str) -> list[str]:
    """What the hydrogen job did not check at 135, from its own log. A log without the lines that say so is refused."""
    gen = re.findall(r"^GEN 135 OK; variants equal to the 135 rebuild's: (\d+) of 16; NOT COMPARED \(gone\): (\[.*\])$", log, re.M)
    genie = re.findall(r"^GENIE 135 (OK|NOT DONE)\b.*$", log, re.M)
    need = ("GEN 139 OK", "ALT 135 OK", "ALT 139 OK", "GENIE 139 OK")
    miss = [w for w in need if not re.search(rf"^{w}\b", log, re.M)]
    if len(gen) != 1 or len(genie) != 1 or miss:
        stop(f"the job log does not show every step's result (gen 135: {len(gen)}, genie 135: {len(genie)}, missing: {miss})")
    out = []
    if gen[0][0] != "16":
        out.append(f"135 check: {gen[0][0]} of 16 hydrogen variants compared with the 135 rebuild; NOT COMPARED: {gen[0][1]}")
    if genie[0] != "OK":
        out.append("135 check: GENIE hydrogen NOT DONE; its 139 array rests on reproducing order 3's 139 product alone")
    return out


def native_checks(log: str) -> None:
    """The native job stops at its first failure, so its log must show every step, 135 first."""
    want = (r"FLATS 135 OK 138 files, 135 bit for bit", r"GEN 135 OK: all 8 variants equal the 135 rebuild's bit for bit", r"FLATS 139 OK 138 files; .*",
            r"GEN 139 OK", r"GENCMPN139 rc=0 .*")
    miss = [w for w in want if len(re.findall(rf"^{w}$", log, re.M)) != 1]
    if miss:
        stop(f"the native job's log does not show: {miss}")


def rebuild(pw: Path, rel: str, samples) -> tuple[dict, dict, dict]:
    """One job's rebuild.json, the digests its out.sha256 lists, and its samples' status, each checked."""
    listed = {p.removeprefix("out/"): s for s, p in (ln.split("  ", 1) for ln in (pw / "out.sha256").read_text().splitlines())}
    if listed.get(rel) != sha(pw / "out" / rel):
        stop(f"{pw}: {rel} is not the one its job hashed")
    rb = json.loads((pw / "out" / rel).read_text())
    status = {s: rb["status"].get(s) for s in samples}
    bad = [s for s, v in status.items() if not v or v.get("B0") is not True or v.get("complete") is not True]
    if bad:
        stop(f"not complete in their rebuild: {bad}")
    return rb, listed, status


def carbon_job(pw: Path) -> tuple[dict, dict, dict]:
    """The carbon job's record and status, and order 3's two products at the digests that job read (what its B0 compared with)."""
    rb, _, status = rebuild(pw, "rebuild.json", CARBON)
    read = {r["path"]: r["sha256"] for r in rb["inputs_read"]}
    frozen = {}
    for k, s in (("FROZEN_NUWRO", "nuwro_C12"), ("FROZEN_GIBUU", "gibuu_C12")):
        b = rb["B0"][s]
        if not (b.get("xsec_bitwise") is True and b.get("sumw2_bitwise") is True):
            stop(f"{s}: its B0 is not bit for bit against order 3's product")
        frozen[k] = {"path": b["target"]["path"], "sha256": read[b["target"]["path"]]}
    return rb, status, frozen


def outputs(rb: dict, src: Path, samples) -> list[str]:
    """The samples' variant names, each file checked against the digest its job recorded."""
    names = [n for n in rb["outputs"] if n.startswith(tuple(f"{s}_" for s in samples))]
    for n in names:
        if sha(src / f"{n}.npz") != rb["outputs"][n]["sha256"]:
            stop(f"{n}.npz is not the file its job recorded")
    return names


def cmd_refs(a) -> int:
    log = a.job_log.read_bytes()
    notes = caveats(log.decode())
    c, h = a.carbon / "out", a.hydrogen / "out"
    rc, status, frozen = carbon_job(a.carbon)
    rh, listed, hyd = rebuild(a.hydrogen, "h139/rebuild.json", HYDROGEN)
    status, jobs = {**status, **hyd}, [(rc, c, CARBON), (rh, h / "h139", HYDROGEN)]
    merged, at = {"carbon": sha(c / "rebuild.json"), "hydrogen": sha(h / "h139/rebuild.json")}, dict(AT_139)
    native = {}
    if a.native:
        nlog = a.native_log.read_bytes()
        native_checks(nlog.decode())
        rn, _, nat = rebuild(a.native, "n139/rebuild.json", NATIVE)
        status.update(nat)
        jobs.append((rn, a.native / "out/n139", NATIVE))
        merged["native"], at["native"] = sha(a.native / "out/n139/rebuild.json"), AT_139_NATIVE
        native = {"native_job_log": {"path": str(a.native_log.resolve()), "sha256": hashlib.sha256(nlog).hexdigest()}}
    a.out.mkdir(parents=True)
    d = a.out / "rebuilt"
    d.mkdir()
    for rb, src, samples in jobs:
        for name in outputs(rb, src, samples):
            shutil.copyfile(src / f"{name}.npz", d / f"{name}.npz")
    (d / "rebuild.json").write_text(json.dumps({"schema": "fd-gencmp139-merged/1", "status": status, "from": merged}, indent=1) + "\n")

    def load(p, want=None):
        if want is not None and sha(p) != want:
            stop(f"{p} is not the file its job hashed")
        with np.load(p, allow_pickle=False) as z:
            return {k: np.asarray(z[k]) for k in z.files if k != "meta_json"}

    def fine(carbon, hyd):
        x, v = G.combine(carbon["xsec_flat"], carbon["sumw2_flat"], hyd["xsec_flat"], hyd["sumw2_flat"])
        return {"xsec_C12_frozen": carbon["xsec_flat"], "sumw2_C12_frozen": carbon["sumw2_flat"], "nevt_C12_frozen": carbon["nevt_flat"],
                "xsec_H": hyd["xsec_flat"], "sumw2_H": hyd["sumw2_flat"], "nevt_H": hyd["nevt_flat"],
                "xsec_CH": x, "sumw2_CH": v, "nevt_CH": carbon["nevt_flat"] + hyd["nevt_flat"]}
    gen = {s: load(d / f"{s}_gen.npz") for s in ("nuwro_C12", "gibuu_C12", "nuwro_H", "gibuu_H")}
    alt = load(h / "gibuu_H_alt_139.npz", listed.get("gibuu_H_alt_139.npz", "-"))
    genie = load(h / "genie139/mp3a_fine_genie_cv.npz", listed.get("genie139/mp3a_fine_genie_cv.npz", "-"))
    arrays = {"NUWRO_NPZ": fine(gen["nuwro_C12"], gen["nuwro_H"]), "GIBUU_NPZ": fine(gen["gibuu_C12"], gen["gibuu_H"]),
              "GIBUU_ALT_NPZ": fine(gen["gibuu_C12"], alt), "GENIE_H_NPZ": genie}
    refs = {}
    for k, z in arrays.items():
        p = a.out / f"{k[:-4].lower()}_139.npz"
        np.savez_compressed(p, **z)
        refs[k] = {"path": str(p.resolve()), "sha256": sha(p)}
    a1 = {"schema": "fd-gencmp-a1/1", "pass": True, "basis": AT_139["A1"],
          "inputs": {r["path"]: {"sha256": r["sha256"]} for r in (refs["NUWRO_NPZ"], refs["GIBUU_NPZ"], *frozen.values())}}
    (a.out / "a1.json").write_text(json.dumps(a1, indent=1) + "\n")
    out = {"schema": "fd-gencmp139-refs/1", "def": "139", "label": LABEL, "files": refs, "frozen": frozen, "a1": str((a.out / "a1.json").resolve()),
           "rebuilt": str(d.resolve()), "caveats": notes, "at_139": at,
           "job_log": {"path": str(a.job_log.resolve()), "sha256": hashlib.sha256(log).hexdigest()}, **native}
    (a.out / "refs.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"REFS OK {len(list(d.glob('*.npz')))} variants, {len(refs)} files; caveats: {notes or 'none'}", flush=True)
    return 0


def v2_result(path, want) -> dict:
    """f and the two matrices of the assembled v2 result, in place of fd_gencmp.result()'s 135 block."""
    if sha(path) != want:
        stop(f"{path} is not the pinned result")
    with np.load(path, allow_pickle=False) as z:
        if set(z.files) != {"f", "reported", "nopl"}:
            stop(f"the result holds {sorted(z.files)}, not f, reported, nopl")
        R = {k: np.asarray(z[k], float) for k in z.files}
    n = G.N_CELLS
    if R["f"].shape != (n,) or not all(np.isfinite(v).all() for v in R.values()) or not np.all(R["f"] > 0):
        stop("f is not sixteen finite positive values, or a matrix is not finite")
    for k in ("reported", "nopl"):
        m = R[k]
        if m.shape != (n, n) or not np.allclose(m, m.T, rtol=0, atol=1e-12 * np.abs(np.diag(m)).max()) or np.linalg.eigvalsh(m)[0] <= 0:
            stop(f"{k} is not a symmetric positive definite 16 x 16 matrix")
    if np.linalg.eigvalsh(R["reported"] - R["nopl"])[0] < -1e-9 * np.abs(np.diag(R["reported"])).max():
        stop("reported minus nopl (C_PL,5D) is not positive semidefinite")
    return R


def through_defs(refs_sha: str, result_sha: str, defs) -> type:
    """fd_gencmp's reader, which gives A0 defs.json's generator-definition chi2 after checking that its analysis ones are Stage G's."""
    if sha(defs[0]) != defs[1]:
        stop(f"{defs[0]} is not the pinned file")
    d = json.loads(Path(defs[0]).read_bytes())
    if (d.get("schema"), d.get("def"), d.get("refs_sha256"), d.get("result", {}).get("sha256")) != ("fd-gencmp-defs/1", "139", refs_sha, result_sha):
        stop("defs.json isn't at 139, or was made with other references or another result")
    if not all("carbon" in d["generators"].get(n, {}) for n in ("nuwro", "gibuu")):
        stop("defs.json has no carbon row for NuWro or GiBUU")

    class Inputs(G.Inputs):
        def json(self, path):
            r = super().json(path)
            key = {G.READOUT_REPORTED: "reported", G.READOUT_NOPL: "without_C_PL5D"}.get(path)
            if key is None:
                return r
            theirs = {p["name"]: p for p in r["predictions"]}
            for n in ("nuwro", "gibuu"):
                c = d["generators"][n]["carbon"]
                for part in ("total", "shape_only"):
                    a, b = c["analysis_definitions"]["chi2"][key][part]["chi2"], theirs[n][part]["chi2"]
                    G.report("A0", f"{n} carbon {key} {part} chi2 in the analysis definitions, from defs.json, is Stage G's to {G.TOL_A0}",
                             abs(a / b - 1) <= G.TOL_A0, f"{a!r} vs {b!r}")
            return {**r, "predictions": [{"name": n, **d["generators"][n]["carbon"]["generator_definitions"]["chi2"][key]} for n in ("nuwro", "gibuu")]}
    return Inputs


def bind(refs: dict, refs_sha: str, result, g=None, defs=None) -> None:
    """Point fd_gencmp's constants, pins, result and writer at these references. For one process, one command."""
    pins = {}
    for k in FILES:
        setattr(G, k, Path(refs["files"][k]["path"]))
        pins[refs["files"][k]["path"]] = refs["files"][k]["sha256"]
    for k in ("FROZEN_NUWRO", "FROZEN_GIBUU"):
        setattr(G, k, refs["frozen"][k]["path"])
        pins[refs["frozen"][k]["path"]] = refs["frozen"][k]["sha256"]
    for k, (p, s) in (g or {}).items():
        setattr(G, k, Path(p).resolve())
        pins[str(Path(p).resolve())] = s
    R = v2_result(*result)
    G.load_pins = lambda *_: dict(pins)
    G.result = lambda inp: R
    at = dict(refs["at_139"])
    if defs:
        G.Inputs, at["A0"] = through_defs(refs_sha, result[1], defs), AT_139_A0
    write = G.write

    def labelled(out, readout):
        write(out, {**readout, "def": refs["def"], "label": refs["label"], "caveats": refs["caveats"], "at_139": at, "refs_sha256": refs_sha, **({"defs_sha256": defs[1]} if defs else {}),
                    "result": {"path": str(result[0]), "sha256": result[1]}, "wrapper_sha256": sha(__file__)})
    G.write = labelled


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("refs")
    for k in ("carbon", "hydrogen", "job-log", "out"):
        s.add_argument(f"--{k}", type=Path, required=True)
    for k in ("native", "native-log"):
        s.add_argument(f"--{k}", type=Path)
    for c in ("ch", "defs", "native"):
        s = sub.add_parser(c)
        s.add_argument("--refs", type=Path, required=True)
        s.add_argument("--result", nargs=2, required=True, metavar=("NPZ", "SHA256"))
        s.add_argument("--out", type=Path, required=True)
        if c == "ch":
            s.add_argument("--g-reported", nargs=2, required=True, metavar=("JSON", "SHA256"))
            s.add_argument("--g-nopl", nargs=2, required=True, metavar=("JSON", "SHA256"))
            s.add_argument("--defs", nargs=2, metavar=("JSON", "SHA256"), help="needed at 139")
    a = p.parse_args(argv)
    if a.cmd == "refs":
        if (a.native is None) != (a.native_log is None):
            p.error("--native and --native-log go together")
        return cmd_refs(a)
    raw = a.refs.read_bytes()
    refs, refs_sha = json.loads(raw), hashlib.sha256(raw).hexdigest()
    if a.cmd == "ch":
        if (refs["def"] == "139") != (a.defs is not None):
            stop("ch at 139 needs --defs, and only at 139")
        bind(refs, refs_sha, a.result, {"READOUT_REPORTED": a.g_reported, "READOUT_NOPL": a.g_nopl}, a.defs)
        return G.main(["ch", "--a1-json", refs["a1"], "--out", str(a.out)])
    if a.cmd == "native" and "native_job_log" not in refs:
        stop("these refs were made without --native")
    bind(refs, refs_sha, a.result)
    return G.main([a.cmd, "--rebuild-dir", refs["rebuilt"], "--out", str(a.out)])


if __name__ == "__main__":
    raise SystemExit(main())
