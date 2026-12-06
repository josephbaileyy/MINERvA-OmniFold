#!/usr/bin/env python3
"""Mutant receipt for recompute.py: each mutant is one textual change to a COPY in a temporary directory (never the
live tree); test_recompute.py runs against it with RECOMPUTE_PATH. The unmutated copy runs first and must pass.

Run: python3 -I mutants_recompute.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "recompute.py").read_text()
MUTANTS = [
    ("allow-list-adds-xsec", 'ALLOWED = ("xtrue_flat", "meta")', 'ALLOWED = ("xtrue_flat", "meta", "xsec_flat")'),
    ("pin-check-gone", "        if h.hexdigest() != pin:\n", "        if False:\n"),
    ("regular-file-gone", "    if not stat.S_ISREG(st0.st_mode):\n", "    if False:\n"),
    ("strict-nlink-gone", "    if strict and st0.st_nlink != 1:\n", "    if False:\n"),
    ("strict-needs-noatime-gone", "    if strict and not O_NOATIME:\n", "    if False:\n"),
    ("strict-fallback-allowed", "        if strict:\n            raise Refusal(\"strict-A: O_NOATIME refused\") from None\n", ""),
    ("strict-atime-gone", "    if strict and st1.st_atime_ns != st0.st_atime_ns:\n", "    if False:\n"),
    ("fstat-identity-gone", "        if _identity(os.fstat(fd)) != _identity(st0):\n", "        if False:\n"),
    ("identity-after-gone", "    if _identity(st1) != _identity(st0):\n", "    if False:\n"),
    ("missing-member-ok", "                if name not in zf.namelist():\n", "                if False:\n"),
    ("code-none-ok", "    if not isinstance(code, dict) or not code:\n", "    if False:\n"),
    ("code-unknown-file-ok", "        if known is None:\n", "        if False:\n"),
    ("code-unresolved-ok", "        if digest not in known:\n", "        if False:\n"),
    ("code-refused-ok", "        if digest in replay[\"code_refused\"].get(name, []):\n", "        if False:\n"),
    ("meta-npz-gone", "    if meta.get(\"input_npz_sha256\") != replay[\"input_npz_sha256\"]:\n", "    if False:\n"),
    ("pvl-checks-gone", "        if meta.get(\"closure\") is not True or meta.get(\"ratio_sha256\") != e[\"ratio_sha256\"]:\n", "        if False:\n"),
    ("split-key-gone", "    if not isinstance(seed, int) or not isinstance(sk, int) or sk != split_key_for(seed):\n", "    if False:\n"),
    ("s5n-fields-gone", "            if meta.get(k) != e[k]:\n", "            if False:\n"),
    ("hyp-sha-gone", "        if (meta.get(\"hypothesis\") or {}).get(\"sha256\") != e[\"hypothesis_sha256\"]:\n", "        if False:\n"),
    ("alt-nuisance-gone", "        if meta.get(\"alternative\") is not None or meta.get(\"nuisance_draw\") is not None:\n", "        if False:\n"),
    ("seed-block-gone", "    if not lo <= seed <= hi:\n", "    if False:\n"),
    ("file-seed-tie-gone", "    if file_seed is None or seed != file_seed:\n", "    if False:\n"),
    ("non-py-not-skipped", "        if not name.endswith(\".py\"):\n            continue\n", ""),
    ("digest-format-gone", "        if not (isinstance(digest, str) and len(digest) == 64 and all(c in \"0123456789abcdef\" for c in digest)):\n", "        if False:\n"),
    ("required-digests-gone", "    if missing:\n", "    if False:\n"),
    ("read-shape-gone", "    if x.shape != (N_FINE,):", "    if False:"),
    ("read-finite-gone", "    if not np.all(np.isfinite(x)):\n", "    if False:\n"),
    ("paired-shape-gone", "    if xtrue.shape != (N_FINE,) or again.shape != (N_FINE,):", "    if False:"),
    ("paired-finite-gone", "    if not (np.all(np.isfinite(xtrue)) and np.all(np.isfinite(again))):\n", "    if False:\n"),
    ("inputs-pin-gone", "    if h.hexdigest() != pin:\n        raise Refusal(f\"{npz}", "    if False:\n        raise Refusal(f\"{npz}"),
    ("canary-any-to-all", "    return any(v != \"PASS\" for v in results.values())", "    return all(v != \"PASS\" for v in results.values())"),
    ("ratio-digest-gone", "    if hashlib.sha256(raw).hexdigest() != want:\n", "    if False:\n"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, RECOMPUTE_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_recompute.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        copy = Path(t) / "recompute.py"
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print(f"BASELINE rc={rc} failed={failed}")
        if rc != 0:
            print("BASELINE FAILED: no mutant verdict is valid")
            return 4
        killed = 0
        for name, old, new in MUTANTS:
            if SRC.count(old) != 1:
                print(f"{name}: INVALID (anchor found {SRC.count(old)} times)")
                return 5
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print(f"{name}: {'KILLED' if rc else 'SURVIVED'} rc={rc} by={failed}")
        print(f"TALLY killed={killed} survived={len(MUTANTS) - killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
