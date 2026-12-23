#!/usr/bin/env python3
"""The 17 input files of the local version 1 proof: where each comes from, and the committed version 1 record of its sha256.
argv: check LAYOUT OUT_TSV              count what is here; copy nothing
      copy LAYOUT OUT_TSV SCRATCH       only when all 17 are here: copy each into SCRATCH, laid out as version 1's own folder
Every sha256 is read from the committed record at version 1's commit, not from this file. The flux-constraint file comes
from git at a pinned commit (cov2d's agreement). A source under a folder other than the two named here is refused."""
import hashlib, json, os, re, subprocess, sys
from pathlib import Path

V1 = "c0fa0d01"
HOME = Path("/home/agent/ibu-chi-data/copyhome")
RUN5A = HOME / "run5a-20261222T095516Z/unpacked"
MISSING = Path("/home/agent/v1proof-local-20261222/fetched")          # where the eight files go once they're found
FD5 = "docs/orchestration/state/measurement-paper/5d-community-20261024"
RUNE, E = FD5 + "/fd/gencmp-e/rerun1", "gencmp-e-20261101/rerun1"
ARCH = "docs/orchestration/state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt"
CONS = "MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"
CONS_AT = ("246e9006d176e5898475cbc270fc50df61ed197d", "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/"
           "session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt")
S1, CR, TUNE = RUN5A / "s1-20261024/s1_assembly.npz", RUN5A / "cresp-20261026/out/cresp.npz", RUN5A / "s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"
INP, SUMS = FD5 + "/fd/gencmp-e/INPUTS.sha256", RUNE + "/pred/SHA256SUMS"
FULL = ("genie_cv_xsec5d_full", "genie_mec_xsec5d_full", "gibuu_cv_xsec5d_fluxfix", "nuwro_cv_xsec5d_full")
CH = ("genie_cv_ch_ana", "genie_mec_ch_ana", "gibuu_ch_ana", "nuwro_ch_ana")
STAGE = RUNE + "/inputs/STAGE.json"
# row in files-opened-v1proof.tsv: (place under the scratch root, source, the record, its name in the record)
FILES = {
    23: ("cresp-20261026/out/cresp.npz", CR, STAGE, None), 67: (E + "/inputs/cresp-20261026/out/cresp.npz", CR, STAGE, None),
    78: ("s1-20261024/s1_assembly.npz", S1, STAGE, None), 68: (E + "/inputs/s1-20261024/s1_assembly.npz", S1, STAGE, None),
    66: (E + "/inputs/" + CONS, CONS_AT, STAGE, None),
    69: (E + "/pred/SHA256SUMS", "layout:" + SUMS, RUNE + "/chain/chain.json", "s5p_sums"),
    75: (E + "/pred/predictions.json", "layout:" + RUNE + "/pred/predictions.json", "itself", None),
    70: (E + "/pred/gen5d/mnvtune_v1_xsec5d.npz", TUNE, SUMS, "gen5d/mnvtune_v1_xsec5d.npz"),
    199: ("s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz", TUNE, ARCH, "gen5d/mnvtune_v1_xsec5d.npz"),
    **{71 + i: (f"{E}/pred/gencmp_e/{n}.npz", MISSING / f"{n}.npz", SUMS, f"gencmp_e/{n}.npz") for i, n in enumerate(CH)},
    **{200 + i: (f"s5p-20260926/gen5d_fluxfix/{n}.npz", MISSING / f"{n}.npz", ARCH, f"gen5d_fluxfix/{n}.npz") for i, n in enumerate(FULL)},
}
sha = lambda b: hashlib.sha256(b).hexdigest()


def git(lay, spec):
    return subprocess.run(["git", "-C", lay, "show", spec], capture_output=True, check=True).stdout


def record(lay, place, rec, name):
    """The sha256 that version 1's commit records for this file."""
    if rec == "itself":
        return sha(git(lay, f"{V1}:{RUNE}/pred/predictions.json"))
    raw = git(lay, f"{V1}:{rec}").decode()
    if rec == STAGE:
        got = {json.loads(raw)["copied"][place.removeprefix(E + "/inputs/")]["sha256"]}
    elif rec.endswith("chain.json"):
        got = set(re.findall(rf'"{name}": "([0-9a-f]{{64}})"', raw)) - {None}
        got = {h for h in got if h == sha(git(lay, f"{V1}:{SUMS}"))}            # one recorded digest of the manifest version 1 used
    else:
        got = {ln.split("  ", 1)[0] for ln in raw.splitlines() if ln.split("  ", 1)[-1].removeprefix("./") == name}
    if len(got) != 1:
        raise SystemExit(f"STOP {place}: {rec} holds {len(got)} records of it")
    return got.pop()


def data(lay, src):
    if isinstance(src, tuple):
        return git(lay, ":".join(src))
    if isinstance(src, str):
        return git(lay, f"{V1}:{src.removeprefix('layout:')}")
    if src.resolve() != src or not (src.is_relative_to(RUN5A) or src.is_relative_to(MISSING)):
        raise SystemExit(f"STOP {src}: not a source this script knows")
    return src.read_bytes() if src.is_file() else None


def main():
    mode, lay, out, *rest = sys.argv[1:]
    listed = {int(r[0]): r for r in (ln.rstrip("\n").split("\t") for ln in open(
        "/home/agent/director-tools/hub/infra247-chain-nersc-20261222/files-opened/files-opened-v1proof.tsv").readlines()[1:])}
    need = {k for k, r in listed.items() if not set(r[2].split(", ")) <= {"f0", "f0b", "f1"}}
    if need != set(FILES):
        raise SystemExit(f"STOP the opened-files list names other rows: {sorted(need ^ set(FILES))}")
    rows, bad, blobs = [], [], {}
    for k, (place, src, rec, name) in sorted(FILES.items()):
        want, b = record(lay, place, rec, name), data(lay, src)
        if "/pscratch/sd/j/josephrb/" + place != listed[k][1] or listed[k][3] != want:
            raise SystemExit(f"STOP row {k}: the list and the record differ")
        state = "missing" if b is None else "ok" if sha(b) == want else "DIFFERENT"
        if state != "ok":
            bad.append(k)
        blobs[place] = b
        rows.append([str(k), place, want, state, str(len(b or b"")), "the committed file itself" if rec == "itself" else rec,
                     f"git {src[0][:8]}:{src[1]}" if isinstance(src, tuple) else str(src).replace("layout:", f"git {V1}:")])
    text = "row\tplace\tsha256\tstate\tbytes\trecord_at_c0fa0d01\tsource\n" + "".join("\t".join(r) + "\n" for r in rows)
    Path(out).write_text(text)
    print(f"{len(rows) - len(bad)} of {len(rows)} files are here and match their record; not here or different: rows {bad}")
    if mode == "copy":
        if bad:
            raise SystemExit("STOP: nothing was copied")
        root = Path(rest[0])
        root.mkdir(mode=0o700)
        for place, b in blobs.items():
            q = root / place
            q.parent.mkdir(parents=True, exist_ok=True)
            with open(q, "xb") as fh:
                fh.write(b)
            os.chmod(q, 0o400)
            if sha(q.read_bytes()) != sha(b):
                raise SystemExit(f"STOP {q}: the copy differs")
        print(f"copied {len(blobs)} files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
