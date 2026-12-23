#!/usr/bin/env python3
"""Version 2's steps after the assembly, in their real order, on made-up inputs. No version 2 value exists here or is read.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE; then, from DIR/repo:   rehearse.py --home V1HOME --central NPZ

The world is version 1's, twice as large: f and every flux universe times 2, every covariance times 4, the C_model record's x times 2,
and MINERvA Tune v1's truth times 2. Factors of 2 are exact, so every cross section must come out as version 1's times 2, every covariance times
4, and every relative number, chi2 and p as version 1's own. ``compare`` asks that of every number in the .json, .csv and .npz files (FACTORS says
which is which), but for those about a made-up generator and those in EXPLAINED; it counts both. No number and no file of version 1's may be
missing, but for GONE and ABSENT. The four other generators are made up from Tune v1's truth with random factors, and laid out as the three NERSC
jobs' folders: what version 2's programs make of those is tested only by their own tests.

Nothing is replayed or handed in, and it goes as the real run will: in a closed folder, each step the real program, started by v2_closed.py, on
the files that the steps before it wrote, v2_place.py put in place and v2_closed.py committed. After each one the profile is made again
(v2_profile.py, v2_period_labels.py, fill) and committed.

V1HOME holds version 1's files that aren't in the repository: s1-20261024/, cresp-20261026/, s5p-20260926/; NPZ is its central (sha256 checked).
Three things are edited and committed in the clone first: the committed C_model record at 139, and the digest of the tune file in two programs.
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[4]
ND = R / "nd-unfolding"
sys.path[:0] = [str(ND / "tests"), str(ND)]
import fd_chain_profile as P  # noqa: E402
import s1_assemble as sa  # noqa: E402
import v2_closed as C  # noqa: E402
import v2_profile as M  # noqa: E402

V1, FD = R / M.V1, R / M.V2 / "fd"
HOME = {"s1": ("s1-20261024/s1_assembly.npz", "db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4"),
        "cresp": ("cresp-20261026/out/cresp.npz", "4d8b579732b79cbbb8e6c9a4f6335c4bda4eae6dd4194241a0d8cd6e7ea8a20a"),
        "tune": ("s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz", "bf7bd27873427d4b1ff9864403b895529931f113440acec3daa28479f958466c"),
        "central": (None, "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c")}
# by how much each number differs from version 1's, by its path; a table's row holds the path of the number it is about. Everything else: 1
FACTORS = {4: r"^/covariance\[|^/matrices/(Delta)?C_\w+\[|/V_g_cm4_per_nucleon2\[|^/eigen/C_\w+/(min|max)$|/absolute/(.+/lambda|eigen/lambda[\[/]\w+\]?|stability/ridge)$"
              r"|^\S+\.csv/(covariance|fd_data_product_(cpl_|vf_)?(Delta)?C_\w+)\[|^\S+\.npz/(Delta)?C_\w+\[",
           2: r"/(f|g|f_minus_g|g_cm2_per_nucleon)[\[/]\d+\]?$|^/sigma\[|^/quadrants/Q./(S16|sigma16_\w+)$|/absolute/(.+/(sigma|projection)|eigen/sigma[\[/]\w+\]?)$"
              r"|^\S+\.csv/\w*cells\[\w+\]\[(f|f_cm2_per_nucleon|sigma_cm2_per_nucleon)\]$|^\S+\.npz/f\["}
# what needn't be version 1's: {a pattern of the path: why}
EXPLAINED = {r"/pdf_bytes$|/ylim\[": "a figure's size and its axes' limits, which follow the generators",
             r"/keys_searched/": "how many keys the assembly's records have: a 139 one has one more",
             r"^fd/gencmp/readout/native|^fd/with-vf/p2/gnat": "the file is about NuWro alone",
             r"^fd/with-vf/table/.*/(leaf_counts|counts?)": "how many rows a table has",
             r"^cr139.json/quadrants/Q./2D/d": "the difference from version 1's 2D result, which isn't doubled here"}
ROUNDING = r"/stability/rel_|/achieved_max$"                  # a rounding error, recorded as such: it needn't be version 1's, but it must be below 1e-6
# version 1's numbers that version 2 doesn't have
GONE = {r"^fd/with-(cpl|vf)/table/\w+\.json/\w+/(truths|triggers|f0_sigma|f0b?|f1)[/\[]": "the F0, F0b and F1 grades, which version 2 doesn't make",
        r"^fd/with-(cpl|vf)/table/\w+\.json/(leaf_counts|unpaired_without_leaves)/f[01]": "how many of them there were",
        r"^cr139.json/(total_[23]d|diagnostic_\w+|vf_patch/|quadrants/Q./3D/|(quadrants/Q./)?unreported_|quadrants/Q./2D/(bound|\w*rho_star|z_|printed_only))": "v2_cr.py's own layout: differences only"}
# version 1's files that version 2 doesn't have, in the folders below
WHERE = ("fd/readout/", "fd/data-product/", "fd/deposit-candidate/", "fd/figures/", "fd/with-cpl/", "fd/with-vf/", "fd/gencmp/readout/", "fd/gencmp-e/rerun1/chain/chdefs/")
ABSENT = {r"/fd_f(0b?|1)_readout\.json$": "the F0, F0b and F1 grades, which version 2 doesn't make",
          r"^fd/readout/(fd_ct_(5b_control|5b_precheck|chi2|mismatch|period|recoil)|fd_gibuu_enu_aggregate)\.json$": "studies of version 1 that no chain step makes",
          r"/fd_g_followup_readout/(data_b\d+_j\d+\.npz|README\.md)$": "copies of replica files, not results",
          r"^fd/gencmp/readout/(a1|overlap|rebuild_[bd])\.json$": "made on the way, by programs that version 2 replaces with fd_gencmp139.py refs",
          r"^fd/gencmp-e/rerun1/chain/chdefs/with/figures-a2/control_d\.json$": "a control of version 1's second figure run",
          r"^fd/gencmp-e/rerun1/chain/chdefs/(with|nopl)/figures/fd_g_fig_(modes|ratio|sens)\.(pdf|json)$": "version 1's first run of the CH figures; the second is figures-a2, which version 2 has",
          r"^fd/with-vf/p2/(cr|e2|eav|gover|prr|rsn|rsnregrade|vatlas|xk|xk-receipt)\.vf\.json$|^fd/with-vf/p2/e2sens\.vf\.txt$": "left out of version 2 by the profile's omit list; v2_cr.py makes cr",
          r"^fd/deposit-candidate/README\.md$|^fd/with-cpl/deposit-candidate/(SUPPLEMENT-COVARIANCES\.md|supplement-covariances\.json|covariance-(C_PL5D|reported|without-C_PL5D)\.csv)$":
          "NO VERSION 2 STEP MAKES THESE YET (fd_supplement_covariances.py and a text): a release needs them"}
rng = np.random.default_rng(20261222)


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def arrays(p) -> dict:
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def dump(p: Path, d: dict) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=1) + "\n")
    return p


def commit(what: str, *paths) -> None:
    C.git(R, "add", "-A", "--sparse", "--", *map(str, paths))
    C.git(R, "commit", "-q", "-m", f"rehearsal: {what}")


# ---------------------------------------------------------------- the made-up world

def world(home: Path, central: Path, w: Path) -> dict:
    """Every given file. Returns their paths."""
    src = {k: home / p if p else central for k, (p, _) in HOME.items()}
    for k, (_, want) in HOME.items():
        if sha(src[k]) != want:
            raise SystemExit(f"STOP {src[k]} isn't version 1's file")
    g = w / "given"
    (g / "flux").mkdir(parents=True)

    s1j = json.loads((V1 / "s1/readout/s1_assembly.json").read_bytes())
    meta = {**s1j["meta"], "definition": "139", "inputs_sha256": dict(s1j["meta"]["inputs_sha256"])}
    for i in range(100):
        n = f"S1_Flux_{i}.npz"
        z = arrays(V1 / "s1/readout/s1_assembly" / n)
        np.savez_compressed(g / "flux" / n, **{**z, "xsec_flat": 2 * z["xsec_flat"]})
        meta["inputs_sha256"][n] = sha(g / "flux" / n)
    cm_path = R / M.CMODEL
    cm = json.loads((ND / "pv-ladder/readouts/cmodel_5d.json").read_bytes())
    dump(cm_path, {**cm, "x": [2 * v for v in cm["x"]]})
    meta["inputs_sha256"]["cmodel"] = sha(cm_path)
    z = arrays(src["s1"])
    z = {k: 2 * v if k == "f" else 4 * v if k.startswith("C_") and k != "C_model_frac" else v for k, v in z.items()}
    np.savez_compressed(g / "s1_assembly.npz", **{**z, "meta": np.array(json.dumps(meta))})
    blocks = {b: z["C_" + b.replace(":", "_")] for b in meta["blocks"]}
    dump(g / "flux/s1_assembly.json", {"schema": "s1-readout/1", "assembly_sha256": sha(g / "s1_assembly.npz"), "meta": meta,
                                       **sa.summary(z["f"], blocks, z["C_e"], z["C_model_abs"], z["C_total"])})
    s1 = sha(g / "s1_assembly.npz")

    c = arrays(src["cresp"])
    cj = json.loads((R / M.CRESP / "cresp.json").read_bytes())
    cmeta = {**cj["meta"], "inputs_sha256": {**cj["meta"]["inputs_sha256"], "s1_assembly": s1}}
    np.savez_compressed(g / "cresp.npz", **{k: np.array(json.dumps(cmeta)) if k == "meta" else 4 * v for k, v in c.items()})
    eig = {k: {**e, "min": 4 * e["min"], "max": 4 * e["max"]} for k, e in cj["eigen"].items()}
    dump(g / "cresp.json", {**cj, "assembly_sha256": sha(g / "cresp.npz"), "meta": cmeta, "eigen": eig})
    (g / "CRESP-TABLE.md").write_text((R / M.CRESP / "CRESP-REPORT.md").read_text() + "\nRehearsal: made up.\n")

    ro = V1 / "fd/readout"
    per = json.loads((ro / "fd_ct_5b_periods.json").read_bytes())
    new = {"s1_npz": s1, "cresp": sha(g / "cresp.npz")}
    dump(g / "periods.json", {**per, "inputs_sha256": {**per["inputs_sha256"], **new}})
    au = json.loads((ro / "fd_ct_5b_audit.json").read_bytes())
    dump(g / "audit.json", {**au, "definition": "139", "code_sha256": {**au["code_sha256"], "v2_period_audit.py": sha(ND / "v2_period_audit.py")},
                            "inputs_sha256": {**au["inputs_sha256"], **new, "readout_5b": sha(g / "periods.json"), "cmodel_json": sha(cm_path)}})
    t = arrays(src["central"])
    np.savez(g / "central.npz", **{**t, "xsec_flat": 2 * t["xsec_flat"]})
    t = arrays(src["tune"])
    np.savez(g / "truth_ALL.npz", **{**t, "xsec_flat": 2 * t["xsec_flat"], "sumw2_flat": 4 * t["sumw2_flat"]})
    old, now = M.TUNE["sha256"], sha(g / "truth_ALL.npz")
    for f in ("fd_g_predictions139.py", "v2_profile.py"):
        s = (ND / f).read_text()
        if s.count(old) != 1:
            raise SystemExit(f"STOP {f} doesn't hold the tune file's digest once")
        (ND / f).write_text(s.replace(old, now))
    commit("the C_model record and the tune's digest of this world", cm_path, ND)
    jobs(w, 2 * t["xsec_flat"], 4 * t["sumw2_flat"])
    return {k: g / f for k, f in (("assembly", "s1_assembly.npz"), ("assembly-readout", "flux/s1_assembly.json"), ("cresp", "cresp.npz"),
                                  ("cresp-readout", "cresp.json"), ("cresp-table", "CRESP-TABLE.md"), ("periods", "periods.json"), ("audit", "audit.json"))}


def jobs(w: Path, x, v) -> None:
    """The three rebuild jobs' folders, as tests/test_fd_gencmp139.py lays them out, on arrays near the tune's."""
    import fd_gencmp139 as W
    import fd_gencmp_kin as K
    import test_fd_gencmp139 as T

    class Near:
        def uniform(self, lo, hi, n):
            like = x if lo > 1e-50 else v                    # the test asks for cross sections near 1e-42 and variances near 1e-90
            return like * rng.uniform(0.8, 1.2) * rng.uniform(0.95, 1.05, n) * (0.01 if lo in (1e-44, 1e-92) else 1)
    T.RNG = Near()
    me = type("Jobs", (), {"d": w / "jobs", "relist": staticmethod(T.Refs.relist)})()
    c, h = T.Refs.jobs(me)
    for pw, samples in ((c / "out", W.CARBON), (h / "out/h139", W.HYDROGEN)):
        rb = json.loads((pw / "rebuild.json").read_text())
        for s in samples:
            for i, seed in enumerate(K.SEEDS):               # five different seeds
                p = pw / f"{s}_ana_s{seed}.npz"
                a = arrays(p)
                np.savez(p, **{**a, "xsec_flat": a["xsec_flat"] * (1 + 0.001 * i)})
                rb["outputs"][f"{s}_ana_s{seed}"]["sha256"] = W.sha(p)
        (pw / "rebuild.json").write_text(json.dumps(rb))
        T.Refs.relist(pw.parent if pw.name == "out" else pw.parents[1])


# ---------------------------------------------------------------- the steps

class Steps:
    def __init__(self, w: Path, given: dict):
        self.w, self.given, self.s = w, given, w / "scratch"

    def prog(self, name: str, *argv, out: Path | None = None) -> None:
        """One program, as in the real run: v2_closed.py starts it, and only its exit code reaches the screen."""
        if C.run(Path(name).stem, [str(ND / name), *map(str, argv)], out, R):
            raise SystemExit("REHEARSAL FAIL: that step stopped; its output is in the closed folder")

    def profile(self) -> tuple[Path, str]:
        a, b, p = self.w / "runs/p0.json", self.w / "runs/p1.json", ND / "profiles/v2.json"
        for x in (a, b, self.w / "runs/v2.json"):
            x.unlink(missing_ok=True)
        self.prog("v2_profile.py", "--scratch", self.s, out=a)
        au = FD / "readout/fd_ct_5b_audit.json"
        self.prog("v2_period_labels.py", "--audit", au, sha(au), "--profile", a, "--out", b)
        self.prog("fd_chain_profile.py", "fill", "--profile", b, out=self.w / "runs/v2.json")
        shutil.copyfile(self.w / "runs/v2.json", p)
        left = p.read_text().count('"$later"')
        C.commit("the profile", R)
        print(f"     profile {sha(p)[:12]}, {left} digests still to come", flush=True)
        return p, sha(p)

    def place(self, kind: str, name: str, path: Path, *more) -> None:
        self.prog("v2_place.py", kind, name, path, *more, "--scratch", self.s)
        C.commit(f"{name} in its place", R)

    def drive(self, step: str, *argv) -> Path:
        p, h = self.profile()
        d = self.w / "runs" / step
        flag = "--out-dir" if step in ("cpl-block", "vf-block", "p2") else "--run-dir"
        self.prog("fd_chain_profile.py", "run", "--profile", p, "--profile-sha256", h, step, "--", *argv, flag, d)
        return d

    def all(self) -> None:
        g, w, s, o = self.given, self.w, self.s, self.w / "runs"
        print("1, 2. the given files")
        for name, p in g.items():
            self.place("file", name, p, sha(p))
        self.place("folder", "flux", w / "given/flux", sha(g["assembly-readout"]))

        print("4. the run-period block alone, R.npz, the generator comparisons that need no Stage G, the predictions")
        ro = FD / "readout"
        d = self.drive("cpl-block", "--audit-json", ro / "fd_ct_5b_audit.json", "--periods-json", ro / "fd_ct_5b_periods.json",
                       "--s1-npz", s / "s1/s1_assembly.npz", "--cresp-npz", s / "cresp/cresp.npz")
        res, block = o / "R.npz", (d / "cpl_block.npz", sha(d / "cpl_block.npz"))
        self.prog("v2_result.py", "--block", *block, "--block-json", d / "cpl_block.json", sha(d / "cpl_block.json"), "--run-record",
                  d / "PROFILE.json", sha(d / "PROFILE.json"), "--cresp", s / "cresp/cresp.npz", sha(s / "cresp/cresp.npz"), "--out", res)
        j, G = w / "jobs", "fd_gencmp139.py"
        self.prog(G, "refs", "--carbon", j / "gencmp139", "--hydrogen", j / "gencmpH139", "--job-log", j / "job.log", "--native", j / "gencmpN139",
                  "--native-log", j / "native.log", "--out", o / "refs")
        refs = o / "refs/refs.json"
        for c in ("defs", "native"):
            self.prog(G, c, "--refs", refs, "--result", res, sha(res), "--out", o / f"{c}.json")
            self.place("file", c, o / f"{c}.json", sha(o / f"{c}.json"))
        self.prog("fd_g_predictions139.py", "--refs", refs, "--carbon", j / "gencmp139", "--hydrogen", j / "gencmpH139", "--defs", o / "defs.json",
                  sha(o / "defs.json"), "--result", res, sha(res), "--tune", w / "given/truth_ALL.npz", "--out", o / "pred")
        for name, d in (("fig10", "fig10"), ("ch-set", "ch")):
            self.place("folder", name, o / "pred" / d, sha(o / "pred" / d / "SHA256SUMS"))

        print("5. first-without, cpl-chain")
        self.place("run", "first-without", self.drive("first-without", "--scratch", s))
        self.place("run", "cpl-chain", self.drive("cpl-chain", "--scratch", s), "--block", *block, "--result", res, sha(res))

        print("6. ch")
        g1, g2 = FD / "with-cpl/readout/fd_g_readout.json", ro / "fd_g_readout.json"
        self.prog(G, "ch", "--refs", refs, "--result", res, sha(res), "--g-reported", g1, sha(g1), "--g-nopl", g2, sha(g2), "--defs", o / "defs.json", sha(o / "defs.json"),
                  "--out", o / "ch.json")
        self.place("file", "ch", o / "ch.json", sha(o / "ch.json"))

        print("7. V_F")
        dp = FD / "with-cpl/data-product/fd_data_product_cpl.json"
        self.prog("v2_vf_inputs.py", "--product", dp, sha(dp), "--s1", s / "s1/s1_assembly.npz", sha(s / "s1/s1_assembly.npz"), "--out", o / "vf-inputs")
        self.place("folder", "vf-inputs", o / "vf-inputs", sha(o / "vf-inputs/vf_inputs.json"))
        self.place("run", "vf-block", self.drive("vf-block", "--repo", R))
        self.place("run", "first-ch", self.drive("first-ch", "--run-e", s / "run-e"))
        self.place("run", "vf-chain", self.drive("vf-chain", "--scratch", s, "--run-e", s / "run-e"))
        self.place("run", "p2", self.drive("p2", "--only", "gdefs", "gnat", "gch"))
        self.profile()
        self.prog("v2_place.py", "committed")
        last, cen = FD / "with-vf/data-product/fd_data_product_vf.json", w / "given/central.npz"
        self.prog("v2_cr.py", "--product", last, sha(last), "--central", cen, sha(cen), "--tune", w / "given/truth_ALL.npz", "--out", o / "cr139.json")


# ---------------------------------------------------------------- against version 1

OTHER, TUNE = re.compile(r"genie|nuwro|gibuu", re.I), re.compile(r"mnv(gen)?tune", re.I)


def numbers(x, at="", gen=False, plain=False):
    """(where, value, whether it is about a made-up generator: its path says so, or a short text in the record that holds it). ``plain``: every
    place of a list by its index, with slashes only, as the C_PL and V_F tables write a path."""
    if isinstance(x, dict):
        gen = gen or any(isinstance(v, str) and len(v) < 80 and OTHER.search(v) for v in x.values())
        for k, v in x.items():
            yield from numbers(v, f"{at}/{k}", gen or bool(OTHER.search(k)), plain)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            k = v.get("name") if isinstance(v, dict) else v[0] if isinstance(v, list) and v else None
            k = k if isinstance(k, str) else i               # a table's row by its first entry, the path of the number it is about
            for n, x, g in numbers(v, f"{at}/{i}" if plain else f"{at}[{k}]", gen or isinstance(k, str) and bool(OTHER.search(k)), plain):
                yield n, x, g and not (isinstance(k, str) and TUNE.search(k) and not OTHER.search(k))        # the tune's own rows, whatever they mention
    elif isinstance(x, (int, float)) and not isinstance(x, bool):
        yield at, float(x), gen


def about(j, files: dict) -> set:
    """The rows of the C_PL table that are about a made-up generator. They name a number by its place in a readout ("/predictions/0/..."), so the
    readout itself says whose it is: the two whose sha256 the table gives, with and without the block. They share the place but for one key."""
    out = set()
    if not isinstance(j, dict) or j.get("schema") != "fd-cpl-table/1":
        return out
    for name, rows in j["leaves"].items():
        two = [json.loads(files[j["inputs_sha256"][f"{name}_{w}"]].read_bytes()) for w in ("with", "without")]
        src = {k for x in two for k, _, g in numbers(x, plain=True) if g}
        out |= {f"/leaves/{name}[{r[0]}]" for r in rows if r[0] in src}
    return out


def once(pairs: list) -> dict:
    d = dict(pairs)
    if len(d) != len(pairs):
        raise SystemExit("STOP a .json file has a key twice")
    return d


def values(p: Path, rel: str) -> dict:
    """{where: (value, whether it is about a made-up generator)} of one file. In a .csv file a text is a value too."""
    if p.suffix == ".json":
        got = [(k, (v, g)) for k, v, g in numbers(json.loads(p.read_bytes(), object_pairs_hook=once))]
    elif p.suffix == ".csv":
        head, *rows = csv.reader(p.read_text().splitlines())
        got = [(f"{p.name}/{p.stem}[{r[0]}][{h}]", (v, False)) for r in rows for h, v in zip(head, r, strict=True)]
        got = [(k, (float(v) if re.fullmatch(r"[-+]?[\d.]+(e[-+]?\d+)?", v, re.I) else v, g)) for k, (v, g) in got]
    else:
        got = [(f"{p.name}/{k}[{i}]", (float(v), False)) for k, a in arrays(p).items() if a.dtype.kind in "fiu" for i, v in enumerate(a.ravel())]
    if len(dict(got)) != len(got):
        raise SystemExit(f"STOP two numbers of {rel} have the same place")
    return dict(got)


def factor(k: str) -> int:
    row = re.fullmatch(r"/leaves/\w+\[(/.+)\]\[\d+\]", k)
    return next((t for t, e in FACTORS.items() if re.search(e, row[1] if row else k)), 1)


def compare(cr: Path) -> bool:
    """Every number at the place where version 1 has it, to 1e-9. Prints how many matched with each factor, and how many weren't asked."""
    v2, n, bad = R / M.V2, dict.fromkeys(("4", "2", "1", "zero", "made up", "explained", "rounding"), 0), []
    kinds = (".json", ".csv", ".npz")
    here = {str(p.relative_to(v2)): p for p in sorted(v2.rglob("*")) if p.is_file()}
    files = {sha(p): p for p in here.values() if p.suffix == ".json"}
    pairs = [(p, V1 / rel, rel) for rel, p in here.items() if p.suffix in kinds and p.name != "chain.json" and "/s1_assembly/" not in rel and (V1 / rel).is_file()]
    for p, q, rel in [*pairs, (cr, V1 / "fd/with-vf/p2/cr.vf.json", "cr139.json")]:
        a, b, was = values(p, rel), values(q, rel), dict(n)
        rows = about(json.loads(p.read_bytes()), files) if p.suffix == ".json" else set()
        for k in sorted(a.keys() & b.keys()):
            (x, g), (y, h), t = a[k], b[k], factor(k)
            if isinstance(x, str) or isinstance(y, str):
                kind = "1" if x == y else None
            elif x == y == 0:
                kind = "zero"
            elif y and abs(x / y / t - 1) < 1e-9:
                kind = str(t)
            elif re.search(ROUNDING, k):
                kind = "rounding" if abs(x) < 1e-6 else None
            else:
                kind = "made up" if g or h or k.rsplit("[", 1)[0] in rows else "explained" if any(re.search(e, rel + k) for e in EXPLAINED) else None
            if kind:
                n[kind] += 1
            else:
                bad.append(f"{rel} {k}: {x!r}, version 1 {y!r}, factor {t}")
        lost = [k for k in b.keys() - a.keys() if not any(re.search(e, rel + k) for e in GONE)]
        bad += [f"{rel} {k}: version 1's number isn't there" for k in sorted(lost)]
        print(f"  {rel}: " + ", ".join(f"{v - was[k]} {k}" for k, v in n.items() if v > was[k]) + f"; {len(a.keys() - b.keys())} new, {len(b.keys() - a.keys())} gone")
    old = {str(p.relative_to(V1)) for w in WHERE for p in (V1 / w).rglob("*") if p.is_file() or p.is_symlink()}
    for why, e in ((why, e) for e, why in ABSENT.items()):
        gone = {x for x in old - here.keys() if re.search(e, x)}
        print(f"  {len(gone)} files of version 1's aren't there: {why}")
        old -= gone
    bad += [f"{x}: version 1's file isn't there" for x in sorted(old - here.keys())]
    new = [x for x in here if not (V1 / x).is_file() and not x.startswith("fd/receipts-v2/")]
    print(f"  {len(new)} files have no counterpart in version 1's folder: {', '.join(new)}")
    asked, free = n["4"] + n["2"] + n["1"], n["made up"] + n["explained"] + n["rounding"]
    print(f"COMPARE {asked} numbers are version 1's times their factor ({n['4']} times 4, {n['2']} times 2, {n['1']} times 1), {n['zero']} are zero in both; {free} weren't asked "
          f"({n['made up']} of made-up generators, {n['explained']} explained, {n['rounding']} rounding errors below 1e-6); {len(bad)} are neither, or missing")
    for x in bad[:60]:
        print("  " + x[:260])
    return not bad and asked > 40000 and min(n["4"], n["2"]) > 1500


def control(cr: Path) -> bool:
    """The comparison must fail for each of five files made wrong. Each is put back."""
    vf, dp, g = "fd/with-vf/", "fd/with-vf/data-product/fd_data_product_vf.json", "fd/with-vf/readout/vf-with-E/fd_g_readout.json"

    def times(*at, by):
        def f(raw):
            d = x = json.loads(raw)
            for k in at[:-1]:
                x = next(y for y in x if y["name"] == k[1]) if isinstance(k, tuple) else x[k]
            x[at[-1]] *= by
            return json.dumps(d).encode()
        return f
    total, fine = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", True
    for what, rel, f in (("a cross section times 2 again", dp, times("f", 3, by=2)), ("a variance times 2, not 4", dp, times("matrices", total, 0, 0, by=0.5)),
                         ("a chi2 of the tune 1% off", g, times("predictions", ("name", "mnvtune_v1"), "total", "chi2", by=1.01)),
                         ("a cell of a .csv file", vf + "deposit-candidate/covariance.csv", lambda raw: raw.rstrip() + b"1\n"), ("a file away", vf + "p2/gch.vf.json", None)):
        p = R / M.V2 / rel
        raw = p.read_bytes()
        try:
            p.write_bytes(f(raw)) if f else p.unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                seen = not compare(cr)
        finally:
            p.write_bytes(raw)
        print(f"  {'noticed' if seen else 'NOT NOTICED'}: {what}")
        fine = fine and seen
    return fine


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--central", type=Path, required=True)
    a = ap.parse_args()
    w = C.closed(R)
    if (R / M.V2).exists() or (w / "given").exists():
        raise SystemExit("STOP this needs a new closed folder (v2_closed.py make), without version 2's files")
    os.umask(0o077)
    print(f"base commit {C.git(R, 'rev-parse', 'HEAD').strip()}", flush=True)
    st = Steps(w, world(a.home.resolve(), a.central.resolve(), w))
    st.all()
    C.closed(R)
    ok = compare(w / "runs/cr139.json")
    print("CONTROL of the comparison")
    ok = control(w / "runs/cr139.json") and ok
    print("REHEARSAL " + ("PASS" if ok else "FAIL: every step ran, but the comparison with version 1 failed"), flush=True)
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
