#!/usr/bin/env python3
"""Run the small simulated case with the programs of an exported folder and compare it with the stored numbers.

    python3 run_case.py --root FOLDER --out NEW_DIR [--only NAME[,NAME...]] [--write-expected]

FOLDER is what export.py wrote. Nothing else of the repository is used: every file a program opens is recorded, and one
that is neither in FOLDER, nor in NEW_DIR, nor part of Python and its packages makes the check fail. One process at a time,
one thread. The last line is PASS (exit 0) or FAIL (exit 1).

Cases, one for each kind of run. Five variables: central, replica (one bootstrap replica), seed_replica (the same replica with
another random seed of the trees), varied (one set of event weights), flux (a variation of the neutrino flux), shifted (one
detector variation), response (one member of the response term), period (one run period), start (another starting shape).
Two variables, from a table that holds only pT and p_parallel: two_central, two_replica, two_shifted; two_varied must be refused
(see README.md). Two variables through few_vars/fv_member.py, as in the unbinned two-variable result: muon_*, one for each kind of
run. They read the five-variable table and the weight of every event from wrapped_central, so central runs before them.
With --unfold the programs are those of unfold/, one folder; the covariance isn't there yet.
covariance: the assembly of the covariance on made-up results. covariance_own: the same with the missed events' own weights.
wrapped_*: the same runs through ensemble/ensemble_data.py, which also stores the weight of every event.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXPECTED = HERE / "expected.json"
RELATIVE_LIMIT = 1e-9        # same program, same packages: the numbers repeat; the limit only allows another processor's rounding
WRITERS = {"s5p_numerics": "nd-unfolding/s5p_numerics.py", "s5p_universe": "nd-unfolding/s5p_universe.py",
           "pvl_unfold": "nd-unfolding/pv-ladder/pvl_unfold.py"}
# A bootstrap replica must run inside s5c_unfold.completeness_forwarding() (KNOWN_ISSUES 113). In production
# ensemble/fixval/ens_data_fix.py does this; it accepts only the real stored files, so the small case does it here.
REPLICA = ("import sys\nsys.path.insert(0, sys.argv[1])\nimport s5c_unfold, s5p_numerics\n"
           "with s5c_unfold.completeness_forwarding():\n    sys.exit(s5p_numerics.main(sys.argv[2:]))\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def starts():
    """The programs that are started by themselves (START in FILES.tsv)."""
    rows = [x.split("\t") for x in (HERE.parent / "FILES.tsv").read_text().splitlines() if x and not x.startswith("#")]
    return [r[0] for r in rows if r[1].startswith("START") and r[0].endswith(".py")]


def cases(inputs):
    def files(events, background):
        return ["--npz", inputs / events, "--bkg", inputs / background, "--expect-npz-sha256", sha(inputs / events),
                "--expect-bkg-sha256", sha(inputs / background), "--iters", "5", "--threads", "1"]

    def base(events, background):
        return [*files(events, background), "--config", "R"]

    data, first, shift = ["--construction", "data"], "--pairs=-:-", "lat_Muon_Energy_MINOS_0"
    out = {}
    for two, events, background, bank in (("", "central.npz", "background.npz", "bank"), ("two_", "two.npz", "two_background.npz", "two_bank")):
        out[two + "central"] = ("s5p_numerics", [*base(events, background), *data, first, "--tag", "data"], "data_b-_j-.npz")
        out[two + "replica"] = ("s5p_numerics", [*base(events, background), *data, "--pairs=1:101", "--tag", "data"], "data_b1_j101.npz")
        out[two + "varied"] = ("s5p_universe", [*base(events, background), "--bank", inputs / bank, "--universes", "2p2h:0", "--tag", "S1"], "S1_2p2h_0.npz")
        out[two + "shifted"] = ("s5p_numerics", [*base(two + "shifted.npz", two + "shifted_background.npz"), *data, first, "--tag", shift], f"{shift}_b-_j-.npz")
    five = base("central.npz", "background.npz")
    out["seed_replica"] = ("s5p_numerics", [*five, *data, "--pairs=1:101", "--estimator-seed", "45", "--tag", "S1seed45"], "S1seed45_b1_j101.npz")
    out["flux"] = ("s5p_universe", [*five, "--bank", inputs / "bank", "--universes", "Flux:0", "--flux-universe-file", inputs / "flux.npz", "--tag", "S1"],
                   "S1_Flux_0.npz")
    for name, tag in (("response", "mp1s1_em_m1"), ("period", "5b_PA")):
        out[name] = ("s5p_numerics", [*base(f"{name}.npz", f"{name}_background.npz"), *data, first, "--tag", tag], f"{tag}_b-_j-.npz")
    start = inputs / "start.json"
    out["start"] = ("pvl_unfold", [*files("central.npz", "background.npz"), "--rung", "L-5D-PV", "--arm", "e", "--features", "all", "--ratio", start,
                                   "--expect-ratio-sha256", sha(start)], "start.npz")
    for name in ("central", "replica", "seed_replica", "varied", "flux", "start"):
        out[f"muon_{name}"] = out[name]
    out["muon_shifted"] = out["two_shifted"]
    out["muon_period"] = ("s5p_numerics", [*base("two_period.npz", "two_period_background.npz"), *data, first, "--tag", "5b_PA"], "5b_PA_b-_j-.npz")
    return out


class Case:
    def __init__(self, root, out, unfold=False):
        (out / "tmp").mkdir()
        self.root, self.out, self.log, self.unfold = root, out, out / "opened.txt", unfold
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(out), "TMPDIR": str(out / "tmp"), "OMP_NUM_THREADS": "1", "OMP_THREAD_LIMIT": "1", "OPENBLAS_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1", "PYTHONWARNINGS": "ignore",
                    "PYTHONPATH": os.pathsep.join(map(str, (HERE / "watch", HERE / "no_root")))}

    def run(self, name, *arguments, log=None):
        r = subprocess.run([sys.executable, *map(str, arguments)], env={**self.env, "MINIMAL_SET_LOG": str(log or self.log)}, cwd=self.out, capture_output=True, text=True)
        (self.out / f"{name}.log").write_text(r.stdout + r.stderr)
        return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]

    def program(self, path):
        return self.root / "unfold" / Path(path).name if self.unfold else self.root / path

    def loads(self, program):
        """The program with all its imports, without running a command."""
        path = self.program(program)
        code, last = self.run("load-" + path.stem, "-c", f"import runpy, sys\nsys.path.insert(0, {str(path.parent)!r})\nrunpy.run_path({str(path)!r}, run_name='loaded')",
                              log=self.out / "opened-loading.txt")
        return f"exit {code}: {last[0][:300]}" if code else ""

    def bare(self, name, writer, arguments, product):
        target = self.out / name
        target.mkdir()
        folder = self.root / ("unfold" if self.unfold else "nd-unfolding")
        program = ["-c", REPLICA, folder] if name.endswith("replica") else [self.program(WRITERS[writer])]
        if name.startswith("muon_"):
            program = [self.program("nd-unfolding/few_vars/fv_member.py"), "run", "--variables", "pt,pz", "--writer", writer,
                       "--record", self.out / f"{name}.json", *self.rows(name), "--"]
        code, last = self.run(name, *program, *arguments, "--out", target / product if writer == "pvl_unfold" else target)
        if code or not (target / product).is_file():
            return None, f"exit {code}: {last[0][:300]}"
        with np.load(target / product, allow_pickle=False) as z:
            return z["xsec_flat"].astype(float), ""

    def rows(self, name):
        """Which events the table must hold: those of the central five-variable weights, or a stated number for another table."""
        if name in ("muon_shifted", "muon_period"):
            return ["--rows", len(np.load(self.out / "inputs" / ("two_shifted.npz" if name == "muon_shifted" else "two_period.npz"))["MCgen"])]
        stored = self.out / "wrapped_central/product/ensemble-columns/data_b-_j-.w.npz"
        return ["--released", stored, "--expect-released-sha256", sha(stored)]

    def wrapped(self, name, writer, arguments, product, inputs):
        """The same run through ensemble_data.py: it repeats the stored result bit for bit and stores every event's weight."""
        ensemble, reference = self.program("nd-unfolding/ensemble/ensemble_data.py"), self.out / name / product
        kind = {"central": "central (CV) result", "varied": "universes", "shifted": "laterals"}[name]
        stem = self.out / f"wrapped_{name}"
        Path(f"{stem}-arguments.json").write_text(json.dumps([*map(str, arguments), "--out", str(self.out / "unused")]))
        roster = Path(f"{stem}-roster.tsv")
        roster.write_text(f"ensemble\tcontent\tfile_name\tsha256\n{kind}\tfine-grid unfold\t{product}\t{sha(reference)}\n")
        common = ["--writer", writer, "--argv-json", f"{stem}-arguments.json", "--table", f"{stem}-table.npz", "--out-root", self.out,
                  "--definition", "139", "--input-root", inputs]
        code, last = self.run(f"wrapped_{name}-table", ensemble, *common, "--make-table")
        if code:
            return f"table: exit {code}: {last[0][:300]}"
        extra = []
        if writer == "s5p_universe":
            Path(f"{stem}-pins.json").write_text(json.dumps({str(inputs / "bank/cv.npz"): sha(inputs / "bank/cv.npz")}))
            extra = ["--read-pins", f"{stem}-pins.json"]
        # float64: with 20,000 events the check's fixed limit of 1e-9 is below single-precision rounding
        code, last = self.run(f"wrapped_{name}", ensemble, *common, "--reference", reference, "--expect-reference-sha256", sha(reference),
                              "--roster", roster, "--expect-roster-sha256", sha(roster), "--out", stem, "--dtype", "float64", *extra)
        return f"exit {code}: {last[0][:300]}" if code else ""


def summary(value):
    return {"bins": int(value.size), "filled": int((value > 0).sum()), "sum": float(value.sum()), "every_40th": value[::40].tolist()}


def compare(name, value, stored):
    """One line and whether it is good. The stored numbers are every 40th bin of the grid, the sum and the count of filled bins."""
    if value.size != stored["bins"] or not np.isfinite(value).all():
        return False, f"{name}: {value.size} bins instead of {stored['bins']}, or a value that is no number"
    want, have = np.array(stored["every_40th"] + [stored["sum"]]), np.append(value[::40], value.sum())
    scale = np.where(want == 0, np.abs(want).max(), np.abs(want))
    apart = np.abs(have - want) / scale
    i = int(apart.argmax())
    where = "the sum" if i == len(want) - 1 else f"bin {40 * i}"
    good = bool(apart[i] <= RELATIVE_LIMIT) and int((value > 0).sum()) == stored["filled"]
    return good, f"{name}: largest relative difference {apart[i]:.2e} at {where}, {int((value > 0).sum())} filled bins"


def strangers(log, allowed):
    """Files that were opened, belong to nothing we declared, and are not part of Python or its packages."""
    python = {str(Path(p).resolve()) for p in (sys.prefix, sys.base_prefix)} | {"/usr", "/lib", "/lib64", "/etc", "/proc", "/sys", "/dev"}
    inside = [str(Path(p).resolve()) for p in allowed] + sorted(python)
    opened = {f for f in Path(log).read_text().splitlines() if Path(f).is_file()}      # not what was looked for and is not there
    return sorted(f for f in opened if not any(f == p or f.startswith(p.rstrip("/") + "/") for p in inside)), opened


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--unfold", action="store_true")
    ap.add_argument("--write-expected", action="store_true")
    a = ap.parse_args()
    root, out = a.root.resolve(), a.out.resolve()
    out.mkdir()
    case, inputs, bad, stored = Case(root, out, a.unfold), out / "inputs", [], {}
    expected = {} if a.write_expected else json.loads(EXPECTED.read_text())["cases"]
    if (code := subprocess.run([sys.executable, HERE / "make_inputs.py", inputs]).returncode):
        print(f"FAIL: the inputs were not made (exit {code})")
        return 1
    if not a.only:
        late = {k: case.loads(k) for k in starts() if not a.unfold or case.program(k).is_file()}
        for k, problem in late.items():
            if problem:
                print(f"{k} doesn't load: {problem}")
                bad.append(k)
        print(f"{sum(not v for v in late.values())} of {len(late)} programs load from the folder alone", flush=True)
        nd = root / "nd-unfolding"
        if not a.unfold:
            code, last = case.run("profile", nd / "fd_chain_profile.py", "check", "--profile", nd / "profiles/v2.json")
            print("version 2's profile: " + (f"exit {code}: {last[0][:300]}" if code else "every value is stated"), flush=True)
            if code:
                bad.append("profile")
    chosen, table = [n for n in a.only.split(",") if n], cases(inputs)
    if set(chosen) - set(table) - {"covariance"}:
        raise SystemExit(f"unknown case (covariance runs both of its parts): {sorted(set(chosen) - set(table) - {'covariance'})}")
    if any(n.startswith("muon_") for n in chosen) and "central" not in chosen:
        chosen.append("central")
    for name, (writer, arguments, product) in table.items():
        if chosen and name not in chosen:
            continue
        value, problem = case.bare(name, writer, arguments, product)
        if name == "two_varied":
            good = value is None and "sentinel rows, expected 2801" in problem
            print(f"{name}: " + ("refused, as README.md says" if good else f"NOT refused as expected: {problem}"), flush=True)
        elif value is None:
            good = False
            print(f"{name}: {problem}", flush=True)
        else:
            stored[name] = summary(value)
            good, line = (True, f"{name}: written") if a.write_expected else compare(name, value, expected[name])
            print(line, flush=True)
            if name in ("central", "varied", "shifted"):
                problem = case.wrapped(name, writer, arguments, product, inputs)
                print(f"wrapped_{name}: " + (problem or "the same numbers bit for bit, with every event's weight"), flush=True)
                good = good and not problem
        if not good:
            bad.append(name)
    if (not chosen and not a.unfold) or "covariance" in chosen:
        code, last = case.run("covariance", HERE / "covariance.py", root, out / "covariance")
        for name, key in (("covariance", "xsec_flat"), ("covariance_own", "own_flat")):
            good = code == 0
            if good:
                with np.load(out / "covariance/covariance.npz") as z:
                    value = z[key]
                stored[name] = summary(value)
                good, line = (True, f"{name}: written") if a.write_expected else compare(name, value, expected[name])
            else:
                line = f"{name}: exit {code}: {last[0][:300]}"
            print(line, flush=True)
            if not good:
                bad.append(name)
    foreign, opened = strangers(case.log, (root, out, HERE))
    if not a.only:
        foreign = sorted({*foreign, *strangers(out / "opened-loading.txt", (root, out, HERE))[0]})
    used = sorted(f[len(str(root)) + 1:] for f in opened if f.startswith(str(root) + "/"))
    (out / "used-files.txt").write_text("\n".join(used) + "\n")
    print(f"{len(used)} files of the folder were used by these runs, {len(foreign)} files from elsewhere", *foreign[:20], sep="\n  " if foreign else " ")
    if foreign:
        bad.append("files from elsewhere")
    if a.write_expected:
        if bad or chosen:
            print(f"FAIL: expected.json not written: {bad or 'only some cases ran'}")
            return 1
        import lightgbm
        EXPECTED.write_text(json.dumps({"made_with": {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": lightgbm.__version__},
                                        "inputs": "make_inputs.py", "cases": stored}, indent=1) + "\n")
    print("FAIL: " + ", ".join(bad) if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
