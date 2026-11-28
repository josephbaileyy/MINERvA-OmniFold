# P2–P3: moving P0's deploy aside

`geanttw_remote.sh`'s deploy step clones the binding's M into `B/deploy` and refuses if that path exists
(`code/geanttw_remote.sh:38`, `:249`). `B/deploy` still holds P0 CHECK2's deploy at
`4e9708a820acfc151cbc4695244d9aa1de6fa8ad` (`../../receipts-p0/connects/check2-deploy.out:9`). The connect checks the
deploy's `geanttw_remote.sh` against M's (`code/geanttw_connect.sh:58-59`), so no P2–P3 step can run from P0's deploy.
`aside_p0_deploy.sh` makes room for the P2–P3 deploy, on the pattern of P0's `aside_first_check.sh`.

<!-- absence-ok: the script's own preconditions on B, which it checks before renaming; not a claim about any result -->
- **`aside_p0_deploy.sh M COV2D_ACK`:** one login-node connect, run from the Mac. It runs cov2d's fence (read with
  `git show M:`) and STOPs on any nonzero rc. Then, in one fresh ssh, it renames `B/deploy` to `B/deploy-4e9708a8`
  with `mv -n` and checks the result. It refuses and moves nothing unless `B/deploy` is a git checkout at P0 CHECK2's
  M, `B/deploy-4e9708a8` does not exist, and no P2–P3 output exists yet (`B/run/p2p3`, `B/run/p2`, `B/run/p3`,
  `B/p3`). A P2–P3 output there before any P2–P3 step would mean B is not in the state the package assumes, so the
  script refuses rather than moving it.
- **It leaves P0's state where P2–P3 reads it:** `B/run/p0` (the check, the dumps, P0's submissions.log),
  `B/run/gates`, `B/src`, `B/build-*` and `B/prefix-*`. P0's build is entirely under B (`code/geanttw_build.sh:130-181`),
  so the binary P2 runs (`B/prefix-pat/bin/runEventLoopOmniFold`) does not depend on the deploy.
- **`test_aside_p0_deploy.py`:** 19 pytest cases, run with `python3 -m pytest p2p3/aside/test_aside_p0_deploy.py`.

## Receipts

| file | bytes | sha256 |
|---|---|---|
| `aside_p0_deploy.sh` | 3568 | `88d956484a8ecad730d3896bd230d2e53a17c88a0f0a1b243c31dd24575c5a80` |
| `test_aside_p0_deploy.py` | 7615 | `f36142ff24af61ffe1e7b53e09663b19a59ffb62f8a6afd7d55a28a769d553ba` |

Mutation, with `mutation.py`'s own shell sites (`shell_sites`) and the test file run on each mutant after an unmutated
control (`python3 mut_aside.py code p2p3/aside`, from the package directory):

```
control SURVIVED
aside_p0_deploy.sh:30 bail->true KILLED
aside_p0_deploy.sh:31 bail->true KILLED
aside_p0_deploy.sh:32 bail->true KILLED
aside_p0_deploy.sh:34 bail->true KILLED
aside_p0_deploy.sh:35 stop->true KILLED
aside_p0_deploy.sh:37 stop->true KILLED
aside_p0_deploy.sh:41 stop->true KILLED
aside_p0_deploy.sh:41 -eq->-ne KILLED
aside_p0_deploy.sh:48 exit 9->true KILLED
aside_p0_deploy.sh:50 exit 9->true KILLED
aside_p0_deploy.sh:50 ==->!= KILLED
aside_p0_deploy.sh:51 exit 9->true KILLED
aside_p0_deploy.sh:53 exit 9->true KILLED
aside_p0_deploy.sh:55 exit 8->true KILLED
aside_p0_deploy.sh:56 exit 8->true KILLED
aside_p0_deploy.sh:59 stop->true KILLED
aside_p0_deploy.sh:59 -eq->-ne KILLED
mutants 17; killed 17
```

where `mut_aside.py` is:

```python
"""Mutate aside_p0_deploy.sh at mutation.py's own shell sites; run its tests on each mutant, after a control."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
code, aside = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(code))
import mutation as M
text = (aside / "aside_p0_deploy.sh").read_text()
sites = list(M.shell_sites(text))
def run(line, a, b, rep):
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "aside"
        shutil.copytree(aside, w, ignore=shutil.ignore_patterns("__pycache__"))
        if line:
            L = text.splitlines(keepends=True); L[line - 1] = L[line - 1][:a] + rep + L[line - 1][b:]
            (w / "aside_p0_deploy.sh").write_text("".join(L))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "test_aside_p0_deploy.py"],
                           cwd=w, capture_output=True, text=True, timeout=300)
        return "SURVIVED" if r.returncode == 0 else "KILLED"
c = run(0, 0, 0, "")
print("control", c)
assert c == "SURVIVED"
res = [(line, op, run(line, a, b, rep)) for line, a, b, rep, op in sites]
for line, op, v in res:
    print(f"aside_p0_deploy.sh:{line} {op} {v}")
print(f"mutants {len(res)}; killed {sum(v == 'KILLED' for *_, v in res)}")
```
