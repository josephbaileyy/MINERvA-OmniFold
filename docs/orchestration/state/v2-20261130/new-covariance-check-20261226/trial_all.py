"""Version 2's own members through the new program, with nothing left out: the response, the run periods, and every binning.

    python3 trial_all.py <nd-unfolding of a checkout with v2_newcov_check*.py> <folder with version 2's inputs.json.txt, projection.npz,
                         projection.json, controls.json>

The old members go in as if they were new, with no added events; version 2's results must then come back. In the four muon binnings
version 2 scaled the 34 blocks by f_B/g_B and the new rule does not, so they are scaled here before the comparison.
Prints names, counts, pass or FAIL, and differences over their limit; never a value. Of the closed folders it reads the FIVE files that
the director allowed on 2026-12-26, each at its sum. ens-build's closed folder also holds a checkout of the public repository: a file that a
list names there is taken from the public repository instead, at commit PUBLIC, and must have the list's sum. Before anything else is read,
every other closed path that the two lists of members name is printed with its sum, and if there is one the script stops.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, sys.argv[1])
import v2_newcov_check as N  # noqa: E402
import v2_newcov_check_read as Q  # noqa: E402
import v2_projection_check_read as P  # noqa: E402

V, R, need = N.V, N.R, N.need
INPUTS = "999441db8acc5aac75c6f8cdd77c572404b7ce6844c0043952a4d64258e1705d"
ASSEMBLY = "/home/agent/ens-build-data/v2-assembly/real-2/"
OPEN = {"b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5": ASSEMBLY + "inputs.json.txt"}
NPZ = "6a47fe0df2efba7bbb402601e718bccdb4cac2d4f43ec035bd76a7002d295c88"
CRESP, BLOCK = "aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0", "c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b"
PERIODS = "9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c"
FIVE = {"91ca6829dc60c70b7ea5d7b0a6eade40b4713886ee5b43398062446d5e6aa827": "/home/agent/ens-build-closed/runs/cresp-inputs.json.txt",
        "275baf45d122e34993d57f0a4b5701c9be551c153a319cb873f7e9a94ae636c3": "/home/agent/ens-build-closed/runs/periods-inputs.json.txt",
        BLOCK: "/home/agent/infra247-closed/runs/vf-block/vf_block.npz", CRESP: "/home/agent/ens-build-closed/runs/cresp/cresp.npz",
        PERIODS: "/home/agent/ens-build-closed/runs/run-periods.json"}
FIVE["d6eb6f8b2bc4339eb8b38052d9fba51be0af9ea701385190db983fd8cd5ca154"] = "/home/agent/infra247-closed/runs/5a.json"   # a sixth, named by the lists
NOT_OPENED = {("/home/agent/ens-build-closed/runs/s1_assembly.npz", "2f9486e5800c813074e34c4b33f51eb0afc17c8803f6affad08a0484e6fda609")}   # named, never read
CHECKOUT, PUBLIC = Path("/home/agent/ens-build-closed/repo"), "7c1dd188fea101d09ef671245968624e4eb35f55"
CLONE = "/tmp/claude-1000/s/213295055587/scratchpad/featc"            # a clone with the public repository's main


def closed(path) -> bool:
    return any("closed" in part for part in Path(path).parts)


class Files(Q.Files):
    """Pinned files; in a closed folder only the five, and a public file from the public repository."""

    def raw(self, path, sha):
        real = Path(self.places.get(sha, path)).resolve()
        if real.is_relative_to(CHECKOUT):
            name = f"{PUBLIC}:{real.relative_to(CHECKOUT)}"
            got = subprocess.run(["git", "-C", CLONE, "cat-file", "blob", name], capture_output=True)
            need(got.returncode == 0 and P.digest(got.stdout) == sha, f"the public repository has no {real.relative_to(CHECKOUT)} at the sum {sha}")
            self.seen[name] = sha
            return got.stdout
        need(not closed(real.parent) or FIVE.get(sha) == str(real), f"a closed file that was not allowed: {real} {sha}")
        return super().raw(path, sha)


def leads(x, at: Path) -> set[tuple[str, str]]:
    """(path, sum) of everything that a list names in a closed folder, without the five and the public checkout. It opens nothing."""
    if isinstance(x, list):
        return {p for y in x for p in leads(y, at)}
    if not isinstance(x, dict):
        return set()
    got = {p for y in x.values() for p in leads(y, at)}
    for k, v in x.items():
        if isinstance(v, str) and "\n" not in v and (k in ("path", "root") or v.startswith(("/", "../", "./"))):
            real, sha = Path(os.path.normpath(at / v)), x.get("sha256", f"no sum, its name is {k}")
            if closed(real) and not real.is_relative_to(CHECKOUT) and FIVE.get(sha) != str(real):
                got.add((str(real), str(sha)))
    return got


def look_ahead(files) -> None:
    more = sorted({q for s, p in FIVE.items() if p.endswith("-inputs.json.txt") for q in leads(P.parse(files.raw(p, s), Path(p).name), Path(p).parent)})
    for path, sha in more:
        print("closed, and named in a list:", path, sha, "(not opened)" if (path, sha) in NOT_OPENED else "")
    more = set(more) - NOT_OPENED
    need(not more, f"{len(more)} closed files or folders that were not allowed")


def square(x, at="") -> dict:
    """Every 16 x 16 matrix in a JSON document or an npz's arrays, by its name."""
    if isinstance(x, dict):
        return {k: v for n, y in x.items() for k, v in square(y, f"{at}/{n}").items()}
    if isinstance(x, (list, np.ndarray)) and len(np.shape(x)) and len(x) == 16:
        try:
            a = np.asarray(x, float)
        except (ValueError, TypeError):
            return {}
        return {at: a} if a.shape == (16, 16) else {}
    return {}


def check(z: dict, v2: dict, theirs: dict, stored: dict) -> dict[str, float]:
    """name -> worst difference over its limit."""
    new = {f"universe/{b}": np.array(z[f"universe/{b}"], float) for b in N.AGAIN} | {f"added/{b}": np.zeros((n, *V.SHAPE[:2])) for b, n in N.AGAIN.items()}
    c = N.sixteen(z, new)
    out = {f"cells/{k}": N.over_block(c[k], v2[k], v2["f"]) for k in c if k.startswith("C_") and k in v2}
    out["cells/f"] = float(np.max(np.abs(c["f"] - v2["f"]) / (N.LIMIT_BLOCK * v2["f"])))
    for k, places in stored.items():                                # C_resp and C_PL5D: which stored matrices are mine
        w = {n: N.over_block(c[k], a, v2["f"]) for n, a in places.items()}
        print(f"{k}: {len(w)} stored 16 x 16 matrices; equal within the limit:", [n for n in w if w[n] <= 1] or "NONE")
        out[f"cells/{k}"] = min(w.values(), default=float("inf"))
    c = N.taken_over(c, v2 | {k: c[k] for k in ("C_resp", "C_PL5D")})
    for k in ("C_e", "C_e_infl"):
        out[f"cells/{k}, against the inflation's file"] = N.over_matrix(c[k], z[k], c["C_rep"])
    out["cells/C_rep"] = N.over_matrix(c["C_rep"], theirs["C16_total"], c["C_rep"])

    b = N.projections(z, new, c["C_e"], c["C_e_infl"])
    lost = ~V.has_hadronic(z["event_xyz"])
    pt, pz, w = z["event_xyz"][:, 0], z["event_xyz"][:, 1], z["event_w"]
    factor = V.event_factor(pt, z["flux"], float(z["n_nucleons"]), float(z["data_pot"]))
    reported = np.arange(V.MUON[1])[None, :] >= np.asarray(z["first_reported_pz"])[:, None]
    for name in V.BINNINGS:
        k = R.OUT_NAME.get(name, name)
        f, g, C = (b[f"{k}/{s}"] for s in ("f", "g", "V"))
        again = sum(b[f"{k}/again/{u}"] for u in N.AGAIN)
        C = C - again + V.rescale(again, f / g)
        need(np.array_equal(b[f"{k}/cells"], theirs[f"{k}/cells"]), f"{k}: other bins")
        out |= {f"{k}/{s}": N.over_value(b[f"{k}/{s}"], theirs[f"{k}/{s}"]) for s in ("f", "g")}
        out[f"{k}/V"] = N.over_matrix(C, theirs[f"{k}/V"], theirs[f"{k}/V"])
        limit = N.LIMIT_MATRIX * np.sqrt(np.diag(theirs[f"{k}/V"]))
        for s in (s for s in b if s.startswith(f"{k}/sigma/")):
            x = b[s] * (f / g if s.endswith(("/flux", "/interaction")) else 1)
            out[s] = float(np.max(np.abs(x - theirs[s]) / limit))
        if name in V.MASKED:                                        # the union histogram and the events left out of it, to control 3's 1e-3
            part = V.f_events(name, reported, pt, pz, w, factor, keep=lost)
            part = part[V.project(V.union_map(name, reported), z["central"]) > 0]
            out[f"{k}/histogram plus events"] = float(np.max(np.abs((g + part) / f - 1)) / 1e-3)
    return out


def tell(out: dict[str, float], seconds: float) -> int:
    over = [k for k, v in out.items() if not v <= 1]
    for part in dict.fromkeys(k.split("/")[0] for k in out):
        mine = {k: v for k, v in out.items() if k.split("/")[0] == part}
        worst = max(mine, key=lambda k: mine[k] if np.isfinite(mine[k]) else np.inf)
        print(f"{part}: {len(mine)} compared, largest difference over its limit {mine[worst]:.2g} ({worst})")
    print(f"{len(out)} compared, {len(over)} over a limit: {'pass' if not over else 'FAIL'} | {seconds:.0f} s")
    for k in over:
        print("over:", k)
    return 3 if over else 0


def main() -> int:
    t0, folder, files = time.time(), Path(sys.argv[2]), Files(OPEN)
    try:
        look_ahead(files)
        z, counts = P.load(folder / "inputs.json.txt", INPUTS, files)
        v2 = files.npz(ASSEMBLY + "assembly.npz", NPZ)
        stored = {"C_resp": square(files.npz(FIVE[CRESP], CRESP)), "C_PL5D": square(P.parse(files.raw(FIVE[PERIODS], PERIODS), "run-periods.json"))}
        stored["C_PL5D"] = {k: a * np.outer(v2["f"], v2["f"]) if k.endswith("_rel") else a for k, a in stored["C_PL5D"].items()}    # a fraction of f
        print("read:", json.dumps({k: v for k, v in counts.items() if isinstance(v, int)}))
        return tell(check(z, v2, P.theirs(folder, INPUTS), stored), time.time() - t0)
    except V.Stop as e:
        print(f"STOP: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
