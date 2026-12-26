#!/usr/bin/env python3
"""Write this package's generated files, or check them (proton-next-20261224).

    python3 -B mk_pnext.py            writes INPUTS-PNEXT.sha256, submit_remote.sh and connect_pnext.sh
    python3 -B mk_pnext.py --check    compares them; exit 1 on any difference

As w-launch-20261224: gencmp139's submit_head.sh and submit_tail.sh round the sent files, and gencmp139's launcher, with the names changed.
The queue (debug), the time limit (30 minutes) and the price (0.5 node-hours) are gencmp139's own. The sent files are job.sh, the two
programs, the second run's g0_produce.py, playlist 1B's two file lists, and what the fit reads under carried/ (CARRIED).
RULE.md is the bound rule; with another one nothing is written.
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
OLD = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmp139-20261222"
G0 = HERE.parent / "proton-mult-g0-20261220"
MANIFESTS = REPO / "2d-unfolding/playlist_manifests"
SELSET = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root"
# the second run's sums of what is carried from it (its login_g0.sh, on main)
RAN = {"g0_produce.py": "27360e7d60fb88f89ca2b3605ffe01cac614e0cbe9ac60eb2534629bff6a8c47",
       "manifests/1B_MC.txt": "89328d4fafe4d59818cbd0ea5c30427fe3221b800a057d100ed79866fb8a5bad",
       "manifests/1B_Data.txt": "91fa4a24774bfa800cd021dd712e61c777f600a7fa0c77ef1f54dad289764b1e"}
RULE = "e92b355d1b626ca1a2b3397a00c80eed97790a3f2851f170101437a63c692622"           # RULE.md, bound by the director on 24 December 2026
# {name under carried/: (repository path, sha256)}: the bins and uncertainties (RULE.md, section 9), and what pn_fit.py imports
CARRIED = {
    "bins.tsv": (HERE.relative_to(REPO).as_posix() + "/bins.tsv", "a44b2fcfbdca3ad9f6f0228cb23c63e29d549f5c490d0a1df6945bb36d9e2f45"),
    "omnifold_nn_core.py": ("nd-unfolding/omnifold_nn_core.py", "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582"),
    "s5c_unfold.py": ("nd-unfolding/s5c_unfold.py", "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de"),
    "s5p_stage1_inspect.py": ("nd-unfolding/s5p_stage1_inspect.py", "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71"),
    "xsec_nd.py": ("nd-unfolding/xsec_nd.py", "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5"),
}

spec = importlib.util.spec_from_file_location("mk_gencmp139", OLD / "mk_gencmp139.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
sha = M.sha


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"edit not unique ({b.count(old)}): {old[:70]!r}")
    return b.replace(old, new)


def selset_sha():
    """the one place that holds it is the reading program"""
    line, = [x for x in (HERE / "pn_read.py").read_text().splitlines() if x.startswith("SELSET_SHA = ")]
    return line.split('"')[1]


def sent(fit):
    out = {f: (HERE / f).read_bytes() for f in ("job.sh", "pn_read.py")}
    out["pn_fit.py"] = fit
    out["g0_produce.py"] = (G0 / "g0_produce.py").read_bytes()
    for f in ("1B_MC.txt", "1B_Data.txt"):
        out[f"manifests/{f}"] = (MANIFESTS / f).read_bytes()
    want = dict(RAN)
    for name, (path, s) in CARRIED.items():
        out[f"carried/{name}"], want[f"carried/{name}"] = (REPO / path).read_bytes(), s
    for f, s in want.items():
        if sha(out[f]) != s:
            raise SystemExit(f"{f} is not the pinned file")
    return out


def submit(inputs, files):
    head = (OLD / "submit_head.sh").read_bytes().replace(b"gencmp139", b"pnext")
    head = once(head, b"Table IV's generator rebuild at DEF 139", b"The small proton run")
    head = once(head, b"(pnext-20261222)", b"(proton-next-20261224)")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: one file with a row per event, and the logs")
    out = [head]
    for name, raw in {"INPUTS-PNEXT.sha256": inputs, **files}.items():
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = once((OLD / "submit_tail.sh").read_bytes(), b"INPUTS-139.sha256", b"INPUTS-PNEXT.sha256")
    tail = once(tail, b"@NPINS@", str(len(inputs.splitlines())).encode())
    # as the W package: one line in sacct's form, job|name|state, which cov2d's register step reads
    tail = once(tail, b'echo "SUBMITTED job=', b'st=UNKNOWN; [[ $kv =~ \\ JobState=([A-Z_]+)\\  ]] && st=${BASH_REMATCH[1]}\necho "$JOB|$J|$st"\necho "SUBMITTED job=')
    return b"".join(out) + tail


def build(fit):
    """{file name: bytes} of the generated files"""
    inputs = f"{selset_sha()}  {SELSET}\n".encode()
    sub = submit(inputs, sent(fit))
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))
    con = once(con, b"/Users/josephbailey/ibu-chi-data/gencmp139", b"/Users/josephbailey/fs4-readout-data/pnext")
    con = once(con, b"(gencmp139-20261222)", b"(proton-next-20261224)").replace(b"gencmp139", b"pnext")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"The small proton run")
    return {"INPUTS-PNEXT.sha256": inputs, "submit_remote.sh": sub, "connect_pnext.sh": con}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_pnext.py [--check]")
    if sha((HERE / "RULE.md").read_bytes()) != RULE:
        raise SystemExit("RULE.md isn't the bound rule: nothing is written")
    fit = HERE / "pn_fit.py"
    rc = 0
    for name, body in build(fit.read_bytes()).items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
