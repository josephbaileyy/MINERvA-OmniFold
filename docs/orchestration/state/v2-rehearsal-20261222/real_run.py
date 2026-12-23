#!/usr/bin/env python3
"""The commands of version 2's real run, in order. It stops at the first one that fails. The rehearsals beside it run these same lines.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE; then, from DIR/repo, one stage after the other:

    real_run.py take     --inputs I.json --set assembly PATH SHA --set assembly-readout PATH SHA --set assembly-inputs PATH SHA --set converted PATH SHA
    real_run.py 5a       --inputs I.json --set cresp PATH SHA --set cresp-readout PATH SHA --set cresp-table PATH SHA
    real_run.py audit    --inputs I.json --set periods PATH SHA --set periods-inputs PATH SHA
    real_run.py numbers  --inputs I.json --go FILE

ens-build makes what comes in from outside: the assembly and its conversion to version 1's layout before ``take``, C_resp before ``5a``, and the
run-period block, 5B, before ``audit`` (it needs 5A's readout). ``converted`` is the .npz, with its .json beside it. ``--set`` gives a file that didn't
exist when I.json was written; it is kept in DIR/out/given.json, and no name can be given twice. I.json (``real-inputs.json`` here) pins the rest.
Every file is hashed before a stage uses it.

``numbers`` makes the first numbers. FILE must hold one line with GO's words below, this program's sha256 and I.json's: the director's own line.
Each stage runs once: there is no way to go on in the middle. After a failure nothing here is repaired or run again without the director; a new
attempt is a new closed folder. Each program's own words stay in DIR/out, so the screen shows no value (see v2_closed.py). The audit's stop
condition also stops. Run it with OPENBLAS_CORETYPE=Zen and one thread; v2_run_zen.py checks that for every program.
"""
import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[4]
ND = R / "nd-unfolding"
sys.path[:0] = [str(ND)]
import v2_closed as C  # noqa: E402
import v2_period_audit as PA  # noqa: E402
import v2_profile as M  # noqa: E402

FD, RUN = R / M.V2 / "fd", R / M.V2 / "run-inputs"
GO = "V2-PROJ FIRST NUMBER GO"
DEFINITION = ND / "pv-ladder/readouts/h2_definition.json"
PER = ("PA", "PB", "PC")
S2D = "docs/orchestration/state/2d-closeout/"
HERE = {"playlist_json": S2D + "playlist-term/outputs/playlist_term.json", "analysis_2d": S2D + "period-unfold-20261014/outputs/analysis.json"}     # at the audit's own digests
FILES = ("central", "tune", "playlist_npz", *(f"truth_{P}" for P in PER), "job-log", "native-log")
FOLDERS = ("carbon", "hydrogen", "native")                     # each with its job's list, out.sha256, which fd_gencmp139.py checks file by file
LATE = {"take": ("assembly", "assembly-readout", "assembly-inputs", "converted"), "5a": ("cresp", "cresp-readout", "cresp-table"),
        "audit": ("periods", "periods-inputs"), "numbers": ()}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stop(why: str):
    raise SystemExit(f"STOP real_run: {why}")


def pin(p) -> dict:
    return {"path": str(p), "sha256": sha(p)}


def dump(p: Path, d: dict) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "x") as fh:
        fh.write(json.dumps(d, indent=1) + "\n")
    return p


# ---------------------------------------------------------------- the steps

class Steps:
    def __init__(self, w: Path, given: dict, src: dict):
        """``given``: the seven files that v2_place.py puts in place first. ``src``: what is read where it is."""
        self.w, self.given, self.src, self.s = w, given, src, w / "scratch"

    def prog(self, name: str, *argv, out: Path | None = None) -> None:
        """One program, as in the real run: v2_closed.py starts it, and only its exit code reaches the screen."""
        if C.run(Path(name).stem, [str(ND / name), *map(str, argv)], out, R):
            raise SystemExit("STOP that step stopped; what it said is in the closed folder")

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
        g, s, o, x = self.given, self.s, self.w / "runs", self.src
        print("1, 2. the given files")
        for name, p in g.items():
            self.place("file", name, p, sha(p))
        self.place("folder", "flux", x["flux"], sha(g["assembly-readout"]))

        print("4. the run-period block alone, R.npz, the generator comparisons that need no Stage G, the predictions")
        ro = FD / "readout"
        d = self.drive("cpl-block", "--audit-json", ro / "fd_ct_5b_audit.json", "--periods-json", ro / "fd_ct_5b_periods.json",
                       "--s1-npz", s / "s1/s1_assembly.npz", "--cresp-npz", s / "cresp/cresp.npz")
        res, block = o / "R.npz", (d / "cpl_block.npz", sha(d / "cpl_block.npz"))
        self.prog("v2_result.py", "--block", *block, "--block-json", d / "cpl_block.json", sha(d / "cpl_block.json"), "--run-record",
                  d / "PROFILE.json", sha(d / "PROFILE.json"), "--cresp", s / "cresp/cresp.npz", sha(s / "cresp/cresp.npz"), "--out", res)
        G = "fd_gencmp139.py"
        self.prog(G, "refs", "--carbon", x["carbon"], "--hydrogen", x["hydrogen"], "--job-log", x["job-log"], "--native", x["native"],
                  "--native-log", x["native-log"], "--out", o / "refs")
        refs = o / "refs/refs.json"
        for c in ("defs", "native"):
            self.prog(G, c, "--refs", refs, "--result", res, sha(res), "--out", o / f"{c}.json")
            self.place("file", c, o / f"{c}.json", sha(o / f"{c}.json"))
        self.prog("fd_g_predictions139.py", "--refs", refs, "--carbon", x["carbon"], "--hydrogen", x["hydrogen"], "--defs", o / "defs.json",
                  sha(o / "defs.json"), "--result", res, sha(res), "--tune", x["tune"], "--out", o / "pred")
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
        last, cen = FD / "with-vf/data-product/fd_data_product_vf.json", x["central"]
        self.prog("v2_cr.py", "--product", last, sha(last), "--central", cen, sha(cen), "--tune", x["tune"], "--out", o / "cr139.json")

# ---------------------------------------------------------------- the stages

class Run:
    def __init__(self, w: Path, inputs: Path, late: list, stage: str):
        self.w, self.g, self.o, self.inputs = w, w / "given", w / "runs", inputs
        d = json.loads(inputs.read_bytes())
        if set(d) != {"files", "folders", "unfolds_2d"} or set(d["files"]) != set(FILES) or set(d["folders"]) != set(FOLDERS):
            stop(f"{inputs} doesn't pin exactly what the run reads")
        self.unfolds_2d = d["unfolds_2d"]
        self.pins = {k: (Path(v["path"]), v["sha256"]) for k, v in d["files"].items()} | {k: (R / p, PA.FIXED[k]) for k, p in HERE.items()}
        self.folders = {k: (Path(v["path"]), v["sha256"]) for k, v in d["folders"].items()}
        self.kept = w / "out/given.json"
        self.known = known = json.loads(self.kept.read_bytes()) if self.kept.exists() else {"inputs": sha(inputs)}
        if known["inputs"] != sha(inputs):
            stop("an earlier stage had another inputs file")
        if sorted(n for n, _, _ in late) != sorted(LATE[stage]):
            stop(f"{stage} takes --set for {', '.join(LATE[stage]) or 'nothing'}, each once")
        known |= {n: [str(Path(p).resolve()), h] for n, p, h in late}
        self.pins |= {n: (Path(v[0]), v[1]) for n, v in known.items() if n != "inputs"}
        for n, (p, h) in {**self.pins, **{k: (p / "out.sha256", h) for k, (p, h) in self.folders.items()}}.items():
            if not p.is_file() or sha(p) != h:
                stop(f"{n}: {p} isn't there, or isn't {h[:12]}")
        self.steps = Steps(w, {"assembly": self.pins["converted"][0], "assembly-readout": self.g / "flux/s1_assembly.json", **{
            n: self.pins[n][0] for n in ("cresp", "cresp-readout", "cresp-table", "periods") if n in self.pins}, "audit": self.o / "audit.json"}, {
            "flux": self.g / "flux", "tune": self.path("tune"), "central": self.path("central"), "job-log": self.path("job-log"), "native-log": self.path("native-log"),
            **{k: p for k, (p, _) in self.folders.items()}})

    def path(self, n: str) -> Path:
        return self.pins[n][0]

    def pin(self, n: str) -> dict:
        return {"path": str(self.pins[n][0]), "sha256": self.pins[n][1]}

    def same(self, a: Path, b: str) -> None:
        """One program of the run on an inputs file that was committed first; then its readout is committed too."""
        self.keep(a, a.name)
        out = self.o / f"{b}.json"
        self.steps.prog({"5a": "v2_period_offsets.py", "audit": "v2_period_audit.py"}[b], "--inputs", a, "--expect-inputs-sha256", sha(a), "--out", out)
        self.keep(out, f"{b}.json")
        print(f"{b}: {out} {sha(out)}", flush=True)

    def keep(self, p: Path, name: str) -> None:
        RUN.mkdir(parents=True, exist_ok=True)
        with open(RUN / name, "xb") as fh:
            fh.write(p.read_bytes())
        C.commit(f"{name} of the run", R)

    def take(self) -> None:
        self.g.mkdir()
        self.keep(self.inputs, "real-inputs.json")
        (a, ha), (r, hr), (i, hi), (new, _) = (self.pins[n] for n in LATE["take"])
        d = json.loads(i.read_bytes())
        if (d["definition"], json.loads(r.read_bytes())["meta"]["inputs_file_sha256"]) != ("139", hi):
            stop("the assembly's readout doesn't name this inputs file, or it isn't at 139")
        self.steps.prog("v2_to_s1_layout.py", "check", "--assembly", a, "--assembly-sha256", ha, "--readout", r, "--readout-sha256", hr, "--inputs", i,
                        "--definition-label", "139", "--definition", DEFINITION, "--out", new)
        # the flux bootstrap reads the 100 flux universes' fine-grid files beside the readout, at the digests that this gives them
        flux = self.g / "flux"
        flux.mkdir()
        shutil.copyfile(new.with_suffix(".json"), flux / "s1_assembly.json")
        want = json.loads((flux / "s1_assembly.json").read_bytes())["meta"]["inputs_sha256"]
        left = {f"S1_Flux_{u}.npz" for u in range(100)}
        for m in d["classes"]["universe"]["manifests"]:
            rows = [ln for ln in (i.parent / m["path"]).read_text().splitlines() if not ln.startswith("#")]
            for row in csv.DictReader(rows, delimiter="\t"):
                if row["member"] in left:
                    shutil.copyfile(i.parent / m["root"] / row["product"], flux / row["member"])
                    if not sha(flux / row["member"]) == row["product_sha256"] == want[row["member"]]:
                        stop(f"{row['member']} isn't the assembly's")
                    left.remove(row["member"])
        if left:
            stop(f"{len(left)} flux universes aren't in the assembly's manifests")

    def about(self) -> dict:
        """What 5A's inputs file and the audit's have in common."""
        d = json.loads(self.path("assembly-inputs").read_bytes())
        return {"definition": "139", "source_assembly_sha256": self.pins["assembly"][1], "central_made_from": {k: d[k] for k in ("input_npz_sha256", "bkg_dump_sha256")},
                "h2_definition": pin(DEFINITION), "assembly": self.pin("converted"),
                **{k: self.pin(k) for k in ("cresp", "central", "playlist_npz", "playlist_json")}}

    def offsets(self) -> None:
        self.same(dump(self.g / "5a-inputs.json", {"schema": "v2-period-offsets-inputs/1", **self.about(), "prior": self.pin("tune")}), "5a")

    def audit(self) -> None:
        q = self.path("periods-inputs")
        parts = json.loads(q.read_bytes())["parts"]
        if json.loads(self.path("periods").read_bytes())["inputs_sha256"]["inputs_file"] != sha(q):
            stop("the 5B readout doesn't name this inputs file")
        self.same(dump(self.g / "audit-inputs.json", {
            "schema": "v2-period-audit-inputs/1", **self.about(), "readout_5a": pin(self.o / "5a.json"), "readout_5b": self.pin("periods"),
            "cmodel_json": pin(R / M.CMODEL), "analysis_2d": self.pin("analysis_2d"), "unfolds_2d": self.unfolds_2d, "truths": {P: self.pin(f"truth_{P}") for P in PER},
            "manifests": {k: {"path": str(q.parent / p["manifest"]["path"]), "sha256": p["manifest"]["sha256"], "root": str(q.parent / p["root"])} for k, p in parts.items()}}), "audit")
        if json.loads((self.o / "audit.json").read_bytes())["stop_condition"]["stop"] is not False:
            stop("the audit's stop condition fired: the output goes to the director, and the inputs stay as they are")

    def allowed(self, go: Path) -> None:
        line = [ln for ln in go.read_text().splitlines() if all(x in ln for x in (GO, sha(__file__), sha(self.inputs)))]
        if len(line) != 1:
            stop(f"{len(line)} lines of {go} hold {GO!r}, this program's sha256 and the inputs file's; it must be one")
        C.row(self.w, "", "GO", line[0].replace("\t", " "))

    def numbers(self) -> None:
        self.steps.all()
        C.closed(R)
        print("DONE: every step ran, and everything is committed in the closed folder", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("stage", choices=LATE)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--set", nargs=3, action="append", default=[], metavar=("NAME", "PATH", "SHA256"))
    ap.add_argument("--go", type=Path)
    a = ap.parse_args(argv)
    os.umask(0o077)
    w = C.closed(R)
    if (a.stage == "numbers") != (a.go is not None):
        stop("--go is for numbers, and numbers needs it")
    print(f"{a.stage}: commit {C.git(R, 'rev-parse', 'HEAD').strip() if a.stage == 'take' else 'in steps.tsv'}, this program {sha(__file__)}, inputs {sha(a.inputs)}", flush=True)
    for x in list(LATE)[:list(LATE).index(a.stage)]:
        if not (w / f"out/{x}.done").exists():
            stop(f"{x} hasn't ended")
    if (w / f"out/{a.stage}.started").exists():
        stop(f"{a.stage} was started before")
    r = Run(w, a.inputs.resolve(), a.set, a.stage)              # a wrong sha256 or a missing GO stops here, before the stage counts as started
    if a.go:
        r.allowed(a.go)
    (w / f"out/{a.stage}.started").touch()
    r.kept.write_text(json.dumps(r.known, indent=1) + "\n")
    {"take": r.take, "5a": r.offsets, "audit": r.audit, "numbers": r.numbers}[a.stage]()
    (w / f"out/{a.stage}.done").touch()
    return 0


if __name__ == "__main__":
    sys.exit(main())
