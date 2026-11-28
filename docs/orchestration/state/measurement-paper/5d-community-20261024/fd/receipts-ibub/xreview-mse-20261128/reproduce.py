#!/usr/bin/env python3
"""Re-derive mse_ibub.json from the committed IBUB readout and check it, failing closed.

    python3 -I reproduce.py

1. Each input's sha256 must equal its pin (the IBUB readout README's values).
2. mse_ibub.py and mse_ibub.json must equal their pins.
3. mse_ibub.py is run on copies of the four inputs in a fresh temp dir, BLAS threads 1; its stdout must equal
   mse_ibub.json byte for byte.
4. The control: at each tune and K, the median |bias| of both methods and the count of cells where IBU's |bias| is
   smaller must equal the readout's own summary (ibub_<T>.json readings.K<k>.summary) to 1e-12 relative.
Prints REPRODUCE OK, or exits non-zero naming the first failure.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
READOUT = HERE.parent / "connect" / "readout-20261125"
PINS = {
    "G18/ibub_G18_errors.npz": "ea95ec81a8633c61d1cf64493e865a7bba4b0f262280317ec3b369d4f82ff078",
    "G18/ibub_G18.json": "dd5c718bcff4c57d5254780e9c520e051e6e89a1aa4b5e279899beb0e253ca39",
    "AR23/ibub_AR23_errors.npz": "f5fabeac61f54d821d0e0db14711b471349daee1f0fde9ea73430df5c2470a98",
    "AR23/ibub_AR23.json": "13320b21534a7ce46696b0ec8134af61924e8e0ff746b1b4bf8d1d910b9915b8",
}
OWN = {
    "mse_ibub.py": "2234cdc1777d6044e32db0ad9eb2fd02ea8071d73426dcf22835b1d4acc69312",
    "mse_ibub.json": "00fc379c271685a63fce14f62a41dd12abb2964a04252a9fcf10480c3b02599b",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fail(why: str) -> None:
    sys.exit(f"REPRODUCE FAIL: {why}")


def main() -> None:
    for rel, want in PINS.items():
        if sha(READOUT / rel) != want:
            fail(f"input {rel} is off its pin")
    for rel, want in OWN.items():
        if sha(HERE / rel) != want:
            fail(f"{rel} is off its pin")
    with tempfile.TemporaryDirectory() as tmp:
        for rel in PINS:
            shutil.copyfile(READOUT / rel, Path(tmp) / Path(rel).name)
        env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        r = subprocess.run([sys.executable, "-I", str(HERE / "mse_ibub.py"), tmp], capture_output=True, env=env)
        if r.returncode != 0:
            fail(f"mse_ibub.py rc={r.returncode}: {r.stderr.decode()[-500:]}")
        if r.stdout != (HERE / "mse_ibub.json").read_bytes():
            fail("the re-run's output differs from mse_ibub.json")
    rec = json.loads((HERE / "mse_ibub.json").read_text())
    n = 0
    for t in ("G18", "AR23"):
        for K, pair in rec[t]["control_vs_readout"].items():
            for q, (mine, theirs) in pair.items():
                if abs(mine - theirs) > 1e-12 * max(abs(theirs), 1.0):
                    fail(f"control {t} {K} {q}: {mine} != {theirs}")
                n += 1
    print(f"REPRODUCE OK: 4 inputs and 2 own files on their pins; byte-identical re-run; {n} control pairs equal")


if __name__ == "__main__":
    main()
