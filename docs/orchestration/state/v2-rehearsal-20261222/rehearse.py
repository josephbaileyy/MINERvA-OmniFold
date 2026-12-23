#!/usr/bin/env python3
"""Version 2's steps after the assembly, in their real order, on made-up inputs. No version 2 value exists here or is read.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE; then, from DIR/repo:   rehearse.py --home V1HOME --central NPZ

The world is version 1's, twice as large: f and every flux universe times 2, every covariance times 4, the C_model record's x times 2,
and MINERvA Tune v1's truth times 2. Factors of 2 are exact, so every relative number, and every chi2 of Tune v1, must come out as version
1's (``compare``: PASS only if every number that isn't about a made-up generator does, but for EXPLAINED, and none is missing but for GONE). The four other generators are made
up from Tune v1's truth with random factors, and laid out as the three NERSC jobs' folders.

Nothing is replayed or handed in, and it goes as the real run will: in a closed folder, each step the real program, started by v2_closed.py, on
the files that the steps before it wrote, v2_place.py put in place and v2_closed.py committed. After each one the profile is made again
(v2_profile.py, v2_period_labels.py, fill) and committed.

V1HOME holds version 1's files that aren't in the repository: s1-20261024/, cresp-20261026/, s5p-20260926/; NPZ is its central (sha256 checked).
Three things are edited and committed in the clone first: the committed C_model record at 139, and the digest of the tune file in two programs.
"""
import argparse
import hashlib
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
# what needn't be version 1's: {a pattern of the path: why}
EXPLAINED = {r"/pdf_bytes$|/ylim\[": "a figure's size and its axes' limits, which follow the generators",
             r"/stability/rel_|/achieved_max$": "a rounding error, recorded as such",
             r"/keys_searched/": "how many keys the assembly's records have: a 139 one has one more",
             r"^fd/gencmp/readout/native|^fd/with-vf/p2/gnat": "the file is about NuWro alone",
             r"^fd/with-vf/table/.*/(leaf_counts|counts?)": "how many rows a table has",
             r"^cr139.json/quadrants/Q./2D/d": "the difference from version 1's 2D result, which isn't doubled here"}
# version 1's numbers that version 2 doesn't have
GONE = {r"^fd/with-(cpl|vf)/table/\w+\.json/\w+/(truths|triggers|f0_sigma|f0b?|f1)[/\[]": "the F0, F0b and F1 grades, which version 2 doesn't make",
        r"^fd/with-(cpl|vf)/table/\w+\.json/(leaf_counts|unpaired_without_leaves)/f[01]": "how many of them there were",
        r"^cr139.json/": "v2_cr.py's own layout: differences only"}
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
        self.place("run", "cpl-chain", self.drive("cpl-chain", "--scratch", s), "--block", *block)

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

OTHER = re.compile(r"genie|nuwro|gibuu", re.I)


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
            yield from numbers(v, f"{at}/{i}" if plain else f"{at}[{k}]", gen or isinstance(k, str) and bool(OTHER.search(k)), plain)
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


def compare(cr: Path) -> bool:
    """Each number of a .json file that version 1 has at the same place: version 1's times 1, 2, 4 (or 1/2, 1/4), to 1e-9, or about a
    made-up generator, or in EXPLAINED. Anything else fails, and so does a missing number, but
    for GONE."""
    bad, total = [], 0
    files = {sha(p): p for p in (R / M.V2).rglob("*.json")}
    pairs = [(p, V1 / p.relative_to(R / M.V2), str(p.relative_to(R / M.V2))) for p in sorted((R / M.V2).rglob("*.json"))]
    for p, q, rel in [*pairs, (cr, V1 / "fd/with-vf/p2/cr.vf.json", "cr139.json")]:
        if not q.is_file() or p.name == "chain.json":
            continue
        a, b = ({k: (v, g) for k, v, g in numbers(json.loads(x.read_bytes()))} for x in (p, q))
        same = off = gen = why = 0
        rows = about(json.loads(p.read_bytes()), files)
        for k in sorted(a.keys() & b.keys()):
            (x, g), (y, h) = a[k], b[k]
            if x == y or y and any(abs(x / y / t - 1) < 1e-9 for t in (1, 2, 4, 0.5, 0.25)):
                same += 1
            elif g or h or k.rsplit("[", 1)[0] in rows:
                gen += 1
            elif any(re.search(e, rel + k) for e in EXPLAINED):
                why += 1
            else:
                off += 1
                bad.append(f"{rel} {k}: {x!r}, version 1 {y!r}")
        lost = [k for k in b.keys() - a.keys() if not any(re.search(e, rel + k) for e in GONE)]
        bad += [f"{rel} {k}: version 1's number isn't there" for k in sorted(lost)]
        total += same
        print(f"  {rel}: {same} as version 1's, {gen} of a made-up generator, {why} explained, {off} neither; {len(a.keys() - b.keys())} new, {len(b.keys() - a.keys())} gone")
    print(f"COMPARE {total} numbers are version 1's; {len(bad)} are neither, or missing")
    for x in bad[:40]:
        print("  " + x[:220])
    return not bad and total > 50000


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
    print("REHEARSAL " + ("PASS" if ok else "FAIL: every step ran, but the comparison with version 1 failed"), flush=True)
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
