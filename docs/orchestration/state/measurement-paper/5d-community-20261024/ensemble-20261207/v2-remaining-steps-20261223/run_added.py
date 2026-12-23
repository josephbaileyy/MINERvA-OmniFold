#!/usr/bin/env python3
"""The remaining version 2 steps on the REAL files, in three parts, each after the director's GO. It prints names, exit codes, times and sha256, and no value.

    run_added.py cresp                                               # makes the closed folder; the converter; C_resp
    run_added.py periods --readout-5a FILE SHA                       # after infra-247's 5A on part 1's C_resp
    run_added.py projection --inflation NPZ SHA --go PATH_ON_MAIN    # after V_F, and after the line "V2-PROJ FIRST NUMBER GO" is on main

The closed folder is /home/agent/ens-build-closed: the assembly's inputs file names its files from three folders below /home/agent, and so does its committed copy
in repo/docs. The replay's record comes from main. Start it with OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1 and OPENBLAS_CORETYPE=Zen."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from added_steps import Steps, sha  # noqa: E402

D, W = Path("/home/agent/ens-build-closed"), Path("/home/agent/ens-build-wt/v2-projection-20261222")
A = Path("/home/agent/ens-build-data/v2-assembly/real-2")
NPZ, JS, INP = ("6a47fe0df2efba7bbb402601e718bccdb4cac2d4f43ec035bd76a7002d295c88", "42e1e9d44edf9f40df238252a0f5a726484a108a2dd0bda538acf2da945c5609",
                "b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5")
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
ONE = {k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")} | {"OPENBLAS_CORETYPE": "Zen"}


def sub(*argv) -> str:
    r = subprocess.run([str(a) for a in argv], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"STOP {Path(str(argv[3] if len(argv) > 3 else argv[0])).name}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def maker(name: str, *argv) -> None:
    """One of the makers of an inputs file. It hashes files and computes nothing."""
    sub(sys.executable, "-I", "-B", HERE / name, *argv)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    s = ap.add_subparsers(dest="part", required=True)
    s.add_parser("cresp", allow_abbrev=False)
    s.add_parser("periods", allow_abbrev=False).add_argument("--readout-5a", nargs=2, required=True)
    p = s.add_parser("projection", allow_abbrev=False)
    p.add_argument("--inflation", nargs=2, required=True)
    p.add_argument("--go", required=True)
    a = ap.parse_args()
    os.umask(0o077)
    if any(os.environ.get(k) != v for k, v in ONE.items()):
        raise SystemExit("STOP: set " + " ".join(f"{k}={v}" for k, v in ONE.items()))
    for f, want in ((A / "assembly.npz", NPZ), (A / "assembly.json", JS), (A / "inputs.json.txt", INP)):
        if sha(f) != want:
            raise SystemExit(f"STOP: {f} is not the accepted one")
    sub("git", "-C", W, "fetch", "-q", "origin", "main")
    main_now = sub("git", "-C", W, "rev-parse", "origin/main")

    if a.part == "cresp":
        if sub("git", "-C", W, "status", "--porcelain") or sub("git", "-C", W, "rev-parse", "HEAD") != main_now:
            raise SystemExit("STOP: the worktree isn't clean at the newest main")
        print(sub(sys.executable, "-I", "-B", W / "nd-unfolding/v2_closed.py", "make", D, main_now, "--source", W, "--sparse", HERE / "sparse.txt"))
        st = Steps(D)
        s1 = st.convert(A / "assembly.npz", NPZ, A / "assembly.json", JS, A / "inputs.json.txt")
        maker("mk_added_inputs.py", "cresp", "--repo", st.repo, "--out", st.r / "cresp-inputs.json.txt", "--assembly", s1, sha(s1), "--source-assembly-sha256", NPZ)
        st.cresp(st.r / "cresp-inputs.json.txt")
        print("PART 1 DONE: next is 5A (infra-247), with this converted assembly and this C_resp")
        return 0

    st = Steps(D)
    s1, cresp = st.r / "s1_assembly.npz", st.r / "cresp/cresp.npz"
    if a.part == "periods":
        maker("mk_added_inputs.py", "periods", "--repo", st.repo, "--out", st.r / "periods-inputs.json.txt", "--assembly", s1, sha(s1), "--source-assembly-sha256", NPZ,
              "--cresp", cresp, sha(cresp), "--readout-5a", *a.readout_5a)
        st.periods(st.r / "periods-inputs.json.txt")
        print("PART 2 DONE: next are the audit, the C_PL block and V_F (infra-247)")
        return 0

    raw = subprocess.run(["git", "-C", str(W), "show", f"{main_now}:{a.go}"], capture_output=True, check=True).stdout
    if "V2-PROJ FIRST NUMBER GO" not in [x.strip() for x in raw.decode().splitlines()]:
        raise SystemExit(f"STOP: {a.go} on main has no line V2-PROJ FIRST NUMBER GO")
    replay = subprocess.run(["git", "-C", str(W), "show", f"{main_now}:{E}v2-projection-20261222/run-139-2/replay.json.txt"], capture_output=True, check=True).stdout
    v = str(st.v2.relative_to(st.repo))
    go = st.place(f"{v}/GO.md", raw, "the line of the director, from main")
    rep = st.place(f"{v}/replay.json.txt", replay, "the replay record, from main")
    inp = st.place("docs/v2-assembly-inputs.json.txt", (A / "inputs.json.txt").read_bytes(), "inputs file of the assembly")
    out = st.v2 / "inputs.json.txt"
    per = st.r / "run-periods.json"
    maker("mk_projection_inputs.py", "--repo", st.repo, "--out", out, "--go", go, "--replay", rep, "--assembly-inputs", inp, "--assembly", A / "assembly.npz", NPZ,
          "--cresp-inputs", st.r / "cresp-inputs.json.txt", "--cresp", st.r / "cresp", "--periods-inputs", st.r / "periods-inputs.json.txt", "--periods-readout", per, sha(per),
          "--inflation", *a.inflation)
    st.projection(out)
    print("PART 3 DONE. Before the figure is used, someone looks at it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
