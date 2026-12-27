"""The remaining steps, once: their order and their command lines. ``run_added.py`` (the real run) and ``rehearse_added.py`` (made-up files) both call these
functions, so the rehearsal runs what the real run will. Each step is a committed program of the closed clone, started by v2_closed.py: its own words go to
D/out, and the screen gets its name, exit code, time and hashes. A step that doesn't end with 0 stops everything."""
import hashlib
import json
import os
import sys
from pathlib import Path


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Steps:
    def __init__(self, d: Path):
        self.d = d.resolve()
        self.repo, self.r = self.d / "repo", self.d / "runs"
        sys.path.insert(0, str(self.repo / "nd-unfolding"))
        import v2_closed
        self.C = v2_closed
        self.v2 = self.repo / v2_closed.V2 / "projection"
        self.C.closed(self.repo)

    def step(self, name: str, program: str, *argv) -> None:
        rc = self.C.run(name, [str(self.repo / "nd-unfolding" / program), *map(str, argv)], None, self.repo)
        if rc:
            raise SystemExit(f"STOP {name} ended with {rc}. Nothing after it ran. Its output is in the closed folder and stays unread")

    def show(self, *paths) -> None:
        for p in paths:
            print(f"     {sha(p)}  {p}", flush=True)

    def commit(self, what: str) -> None:
        self.C.commit(what, self.repo)

    # -------- part 1: the assembly in version 1's layout, and C_resp
    def convert(self, npz: Path, npz_sha: str, readout: Path, readout_sha: str, inputs: Path) -> Path:
        s1 = self.r / "s1_assembly.npz"
        self.step("convert", "v2_to_s1_layout.py", "convert", "--assembly", npz, "--assembly-sha256", npz_sha, "--readout", readout, "--readout-sha256", readout_sha,
                  "--inputs", inputs, "--definition-label", "139", "--definition", self.repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json", "--out", s1)
        self.show(s1, s1.with_suffix(".json"))
        return s1

    def cresp(self, inputs: Path) -> Path:
        out = self.r / "cresp"
        self.step("cresp", "v2_cresp.py", "--inputs", inputs, "--expect-inputs-sha256", sha(inputs), "--out-dir", out)
        self.show(inputs, *sorted(out.iterdir()))
        return out

    # -------- part 2: the run-period block (after 5A)
    def periods(self, inputs: Path) -> Path:
        out = self.r / "run-periods.json"
        self.step("run-periods", "v2_run_periods.py", "--inputs", inputs, "--expect-inputs-sha256", sha(inputs), "--out", out)
        self.show(inputs, out)
        return out

    # -------- part 3: the projection (after V_F and the director's line)
    def place(self, rel: str, raw: bytes, what: str) -> Path:
        """One given file into the clone, committed there."""
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "xb") as fh:
            fh.write(raw)
        self.C.git(self.repo, "add", "--sparse", "--", rel)
        self.C.git(self.repo, "-c", "core.quotepath=off", "commit", "-q", "-m", f"[v2 closed run] {what}\n\n{self.C.TRAILERS}")
        return p

    def projection(self, inputs: Path, checked: bool = True) -> None:
        """``inputs`` is measure's inputs file, already in the clone's version 2 folder. Without ``checked`` its checker stays out (missed-weights-20261226/covariance)."""
        v, s = self.v2, sha(inputs)
        self.commit("inputs of the projection")
        self.step("measure", "v2_projection.py", "measure", "--inputs", inputs, "--expect-inputs-sha256", s, "--out", v / "projection")
        self.commit("controls of the projection")
        if checked:
            self.step("check", "v2_projection_check_read.py", "measure", "--inputs", inputs, "--expect-inputs-sha256", s, "--theirs", v / "projection", "--out", v / "check")
        self.step("compare", "v2_projection_compare.py", "--projection", v / "projection", "--expect-controls-sha256", sha(v / "projection/controls.json"), "--out", v / "comparison")
        if checked:
            self.step("check-compare", "v2_projection_check_read.py", "compare", "--check", v / "check", "--expect-check-sha256", sha(v / "check/check.json"),
                      "--theirs", v / "comparison", "--out", v / "check-comparison.json")
        four = v / "comparison/four-results.json"
        self.step("figure", "v2_projection_figure.py", "--four-results", four, "--expect-sha256", sha(four), "--out", self.r / "figure")   # not in the clone: git ignores a .png
        self.commit("the projection")
        self.show(inputs, *sorted(p for x in ("projection", *(["check"] if checked else []), "comparison") for p in (v / x).iterdir()), *([v / "check-comparison.json"] if checked else []), *sorted((self.r / "figure").iterdir()))
