#!/usr/bin/env python3
"""Version 2's covariance from the members to the final tables, in one closed folder. It prints names, exit codes, times and sha256, and no value.

    run_cov.py --folder NEW --members new --own OWN.json --go PATH_ON_MAIN      # the missed events' own weights (RULES.md, section 4)
    run_cov.py --folder NEW --members old                                      # the control: version 2's own members must give version 2's numbers again

NEW is a new folder directly below /home/agent: the assembly's inputs file names its files from three folders below /home/agent, and its copy lies in
NEW/repo/docs. OWN.json is the block ``own_weights`` of nd-unfolding/v2_own_weights.py. The programs come from HEAD of this checkout, which must be clean,
and for ``new`` it must be the newest main.

The steps are version 2's own, in its order: the assembler, the converter, C_resp, real_run.py's stages, the run periods, and the projection with its
comparisons and figure (added_steps.py). C_resp and C_PL,5D are made again, because their records name the assembly, and must come out bit for bit as before.
``new`` ends with the comparison with the covariance before it (RULES.md, section 5). It leaves out the projection's checker, which doesn't know the muon
bins' own values: there limitation-resolver's second calculation takes its place. ``old`` runs the checker too and ends with check_old.py.

The file at PATH_ON_MAIN holds two lines of the director: "V2-PROJ FIRST NUMBER GO" alone, and one with these words and three sha256: real_run.py's,
real-inputs.json's and OWN.json's, which names the new members. A step that doesn't end with 0 stops everything. Nothing is repaired or run again in the same folder."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
LAST = HERE.parents[1] / "v2-remaining-steps-20261223"
sys.path.insert(0, str(LAST))
from added_steps import Steps, sha  # noqa: E402

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
RR = "docs/orchestration/state/v2-rehearsal-20261222/"
WAS = "docs/orchestration/state/v2-5d-20261222/"
A = Path("/home/agent/ens-build-data/v2-assembly/real-2")       # version 2's assembly, accepted on 23 December 2026
OLD = {A / "assembly.npz": "6a47fe0df2efba7bbb402601e718bccdb4cac2d4f43ec035bd76a7002d295c88",
       A / "inputs.json.txt": "b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5",
       Path("/home/agent/ens-build-closed/runs/cresp/cresp.npz"): "aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0"}
V1 = Path("/home/agent/ibu-chi-data/copyhome/v1replay-20261222T121940Z/unpacked/evw5d-20261125-r2/evw5d")       # version 1's files for the replay
WORDS = "V2-PROJ FIRST NUMBER GO"
ONE = {k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")} | {"OPENBLAS_CORETYPE": "Zen", "PYTHONDONTWRITEBYTECODE": "1"}


def git(*a) -> str:
    r = subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"STOP git {a[0]}: {r.stderr.strip()[-200:]}")
    return r.stdout.strip()


def maker(name: str, *argv) -> None:
    """One of the programs that write an inputs file. It hashes files and computes nothing."""
    r = subprocess.run([sys.executable, "-I", "-B", str(LAST / name), *map(str, argv)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"STOP {name}: {(r.stderr or r.stdout).strip()[-300:]}")


class Cov(Steps):
    def stage(self, name: str, *late, go: Path | None = None) -> None:
        """One stage of real_run.py, in the closed clone. What it prints is made for the screen."""
        argv = [sys.executable, "-B", str(self.repo / RR / "real_run.py"), name, "--inputs", str(self.repo / RR / "real-inputs.json")]
        for n, p in late:
            argv += ["--set", n, str(p), sha(p)]
        r = subprocess.run(argv + (["--go", str(go)] if go else []), cwd=self.repo)
        if r.returncode:
            raise SystemExit(f"STOP real_run {name} ended with {r.returncode}. Nothing after it ran")

    def all(self, own: dict | None, go: bytes) -> None:
        r, was = self.r, self.repo / WAS
        line = self.place(str((self.v2 / "GO.md").relative_to(self.repo)), go, "the director's lines")
        d = json.loads((A / "inputs.json.txt").read_bytes())
        if own:
            d["classes"]["universe"]["own_weights"] = own
        inp = self.place("docs/v2-own-weights-assembly-inputs.json.txt", (json.dumps(d, indent=1) + "\n").encode() if own else (A / "inputs.json.txt").read_bytes(), "inputs file of the assembly")

        npz = r / "assembly.npz"
        self.step("assemble", "v2_s1_assemble.py", "--inputs", inp, "--expect-inputs-sha256", sha(inp), "--out", npz)
        self.show(inp, npz, npz.with_suffix(".json"))
        s1 = self.convert(npz, sha(npz), npz.with_suffix(".json"), sha(npz.with_suffix(".json")), inp)
        maker("mk_added_inputs.py", "cresp", "--repo", self.repo, "--out", r / "cresp-inputs.json.txt", "--assembly", s1, sha(s1), "--source-assembly-sha256", sha(npz))
        c = self.cresp(r / "cresp-inputs.json.txt")
        self.stage("take", ("assembly", npz), ("assembly-readout", npz.with_suffix(".json")), ("assembly-inputs", inp), ("converted", s1))
        self.stage("5a", ("cresp", c / "cresp.npz"), ("cresp-readout", c / "cresp.json"), ("cresp-table", c / "CRESP-TABLE.md"))
        maker("mk_added_inputs.py", "periods", "--repo", self.repo, "--out", r / "periods-inputs.json.txt", "--assembly", s1, sha(s1), "--source-assembly-sha256", sha(npz),
              "--cresp", c / "cresp.npz", sha(c / "cresp.npz"), "--readout-5a", r / "5a.json", sha(r / "5a.json"))
        per = self.periods(r / "periods-inputs.json.txt")
        self.step("stay", "v2_own_compare.py", "stay", "--cresp", list(OLD)[2], c / "cresp.npz", "--periods", was / "fd/readout/fd_ct_5b_periods.json", per)
        self.stage("audit", ("periods", per), ("periods-inputs", r / "periods-inputs.json.txt"))
        self.stage("numbers", go=line)

        self.step("replay", "v2_projection.py", "replay", "--files", V1, "--out", r / "replay")
        rep = self.place(str((self.v2 / "replay.json.txt").relative_to(self.repo)), (r / "replay/replay.json").read_bytes(), "the replay of version 1")
        block = r / "vf-block/vf_block.npz"
        maker("mk_projection_inputs.py", "--repo", self.repo, "--out", self.v2 / "inputs.json.txt", "--go", line, "--replay", rep, "--assembly-inputs", inp,
              "--assembly", npz, sha(npz), "--cresp-inputs", r / "cresp-inputs.json.txt", "--cresp", c, "--periods-inputs", r / "periods-inputs.json.txt",
              "--periods-readout", per, sha(per), "--inflation", block, sha(block))
        self.projection(self.v2 / "inputs.json.txt", checked=own is None)
        if own:
            self.step("compare-with-before", "v2_own_compare.py", "compare", "--assembly", A / "assembly.npz", npz, "--block", was / "fd/with-vf/block/vf_block.npz", block,
                      "--projection", was / "projection/projection", self.v2 / "projection", "--out", self.v2 / "new-beside-old")
            self.commit("the comparison with the covariance before")
            self.show(*sorted((self.v2 / "new-beside-old").iterdir()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--folder", type=Path, required=True)
    ap.add_argument("--members", choices=("new", "old"), required=True)
    ap.add_argument("--own", type=Path)
    ap.add_argument("--go")
    a = ap.parse_args()
    os.umask(0o077)
    new = a.members == "new"
    if any(os.environ.get(k) != v for k, v in ONE.items()):
        raise SystemExit("STOP: set " + " ".join(f"{k}={v}" for k, v in ONE.items()))
    if a.folder.parent != Path("/home/agent") or os.path.lexists(a.folder):
        raise SystemExit("STOP: --folder is a new folder directly below /home/agent")
    if new != (a.own is not None) or new != (a.go is not None):
        raise SystemExit("STOP: --own and --go belong to --members new, and it needs both")
    for f, want in OLD.items():
        if sha(f) != want:
            raise SystemExit(f"STOP: {f} is not the accepted one")
    if git("status", "--porcelain"):
        raise SystemExit("STOP: this checkout isn't clean")
    head = git("rev-parse", "HEAD")
    if new:
        git("fetch", "-q", "origin", "main")
        if head != git("rev-parse", "FETCH_HEAD"):
            raise SystemExit("STOP: this checkout isn't the newest main")
        go = subprocess.run(["git", "-C", str(REPO), "show", f"{head}:{a.go}"], capture_output=True, check=True).stdout
        lines = [x.strip() for x in go.decode().splitlines()]
        if WORDS not in lines:
            raise SystemExit(f"STOP: {a.go} on main has no line {WORDS}")
        own = a.own.read_bytes()
        named = (WORDS, sha(REPO / RR / "real_run.py"), sha(REPO / RR / "real-inputs.json"), hashlib.sha256(own).hexdigest())
        if sum(all(x in ln for x in named) for ln in lines) != 1:
            raise SystemExit(f"STOP: {a.go} on main must have one line with {WORDS} and the sha256 of real_run.py, real-inputs.json and {a.own.name}")
    else:
        go = f"The control on version 2's own members. It makes no new number.\n\n{WORDS}\n\ncontrol: {WORDS} {sha(REPO / RR / 'real_run.py')} {sha(REPO / RR / 'real-inputs.json')}\n".encode()
    r = subprocess.run([sys.executable, "-I", "-B", str(REPO / "nd-unfolding/v2_closed.py"), "make", str(a.folder), head, "--source", str(REPO), "--sparse", str(HERE / "sparse.txt")])
    if r.returncode:
        raise SystemExit("STOP v2_closed make")
    st = Cov(a.folder)
    st.all(json.loads(own) if new else None, go)
    if not new:
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_old.py"), str(st.repo / WAS), str(st.v2.parent)])
        if r.returncode:
            raise SystemExit("STOP check_old: the control doesn't give version 2's numbers")
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
