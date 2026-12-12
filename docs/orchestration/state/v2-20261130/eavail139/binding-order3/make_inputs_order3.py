"""Write ``inputs.json`` and the three stage lists for order 3, from committed records only; no digest is typed here.

The director (2026-12-12): order 3's inputs are STAGED. A stage connect fetches the A9 HPSS tar into a new job
root, checks it, extracts only the named members into ``<root>/staged/``, and copies in the eight validation
references, which the tar does not hold. The job then reads only those staged copies, its own deploy clone, A1 in
place and one CVMFS file. Every entry therefore names where the job reads it (``at``, relative to the job root,
or an absolute path for ``in-place``) as well as its original path.

Sources:
* the A9 HPSS receipt ``../scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt``:
  * its ``===== pinned.sha256`` section, 353 files with paths relative to ``/pscratch/sd/j/josephrb``, which are
    also the tar's member names;
  * its first line, for the archive's HPSS path;
  * its ``===== stream.sha256`` section, for the archive's own digest;
* ``state/s5p/gen5d/gen5d-build.json``, for the eight validation references gen_to_xsec5d.py reads (lines 486-489).
  The two relocation staging manifests (``reproduction/s5p/reports/reloc-*/staging-manifest.json``) give fallback
  copies, which are used only when their recorded digest is the same;
* ``state/s5p/gen5d/gen5d-fluxfix.json``, for the GiBUU jobcard and the CVMFS GiBUU flux;
* A1, the binding-1 run-2 omnifile. Its digest is the one value the binding-U1 configs all carry.
Where two sources hold the same path, they must agree, or the generator refuses. The two files the job reads from
its deploy clone (the jobcard and setup_nuwro.sh) must also hash, in this checkout, to their recorded digests.

    python3 -I -B make_inputs_order3.py [--check]

It writes ``inputs.json``, ``stage-members.txt`` (the tar members to extract), ``stage-hpss.sha256`` (their
``sha256sum -c`` list, run from the job root) and ``stage-scratch.tsv`` (``sha256 at src [fallback ...]``).
"""
import argparse
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
P = "/pscratch/sd/j/josephrb"
G_REL = "MINERvA-OmniFold/3d-unfolding/genie"
S5P_REL = "s5p-20260926"
HPSS = HERE.parent / "scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt"
BUILD = REPO / "docs/orchestration/state/s5p/gen5d/gen5d-build.json"
FLUXFIX = REPO / "docs/orchestration/state/s5p/gen5d/gen5d-fluxfix.json"
RELOC = sorted(REPO.glob("reproduction/s5p/reports/reloc-*/staging-manifest.json"))
U1 = HERE.parent / "binding-u1"
A1 = f"{P}/eav139-b1-run2/out/of_inputs_5d_v2.npz"
OUTS = {"inputs.json": HERE / "inputs.json", "stage-members.txt": HERE / "stage-members.txt",
        "stage-hpss.sha256": HERE / "stage-hpss.sha256", "stage-scratch.tsv": HERE / "stage-scratch.tsv"}
HEX = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def section(text, name):
    try:
        return text.split(f"\n===== {name}\n", 1)[1].split("\n=====", 1)[0]
    except IndexError:
        raise Refused(f"{HPSS.name} has no {name} section")


def manifest():
    text = HPSS.read_text()
    out = {}
    for line in section(text, "pinned.sha256").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", line)
        if not m:
            raise Refused(f"pinned.sha256 line is not '<sha>  <path>': {line!r}")
        if m[2] in out:
            raise Refused(f"pinned.sha256 names {m[2]} twice")
        out[m[2]] = m[1]
    if len(out) != 353:
        raise Refused(f"pinned.sha256 holds {len(out)} files, not the receipt's 353")
    return out


def tar_record():
    text = HPSS.read_text()
    m = re.match(r"node \S+ \S+ lane \S+ target (/home/j/josephrb/\S+\.tar)\n", text)
    if not m:
        raise Refused(f"{HPSS.name}'s first line does not name the archive's HPSS target")
    stream = section(text, "stream.sha256").strip()
    back = section(text, "back.sha256").strip()
    if not HEX.fullmatch(stream) or stream != back:
        raise Refused(f"the archive's put and read-back digests are not one 64-hex value: {stream!r} {back!r}")
    if f"read-back stream equals the put stream: {stream}" not in text:
        raise Refused("the receipt does not state the read-back check for this digest")
    return {"hpss_path": m[1], "sha256": stream, "source": "hpss-20261206d stream.sha256 == back.sha256"}


def records(path):
    recs = {}

    def walk(o):
        if isinstance(o, dict):
            p, s = o.get("path") or o.get("file"), o.get("sha256")
            if isinstance(p, str) and isinstance(s, str) and HEX.fullmatch(s):
                recs.setdefault(p, set()).add(s)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(path.read_text()))
    return recs


def one(recs, path, what):
    s = recs.get(path, set())
    if len(s) != 1:
        raise Refused(f"{what} gives {len(s)} digests for {path}, not one")
    return next(iter(s))


def a1_sha():
    hits, n = set(), 0

    def walk(o):
        nonlocal n
        if isinstance(o, dict):
            if o.get("path") == A1 and isinstance(o.get("sha256"), str):
                hits.add(o["sha256"])
                n += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for f in sorted(glob.glob(str(U1 / "config-*.json"))):
        walk(json.loads(Path(f).read_text()))
    if n == 0:
        raise Refused("no binding-U1 config records A1")
    if len(hits) != 1:
        raise Refused(f"the binding-U1 configs give {len(hits)} digests for A1, not one: {sorted(hits)}")
    return hits.pop()


def fallbacks(rel_analysis, want):
    """Scratch staging copies of an analysis-root file whose recorded digest is ``want``."""
    out = []
    for f in RELOC:
        d = json.loads(f.read_text())
        root = d["roots"].get("analysis")
        hits = [x for x in d["files"] if x["root"] == "analysis" and x["rel"] == rel_analysis]
        if root and len(hits) == 1 and hits[0]["sha256"] == want:
            out.append(f"{root}/{rel_analysis}")
    return out


def build():
    man = manifest()
    ff = records(FLUXFIX)
    for rel, s in man.items():
        other = ff.get(f"{P}/{rel}")
        if other and other != {s}:
            raise Refused(f"{rel}: the HPSS manifest says {s}, gen5d-fluxfix.json says {sorted(other)}")

    def hpss(rel, role):
        if rel not in man:
            raise Refused(f"{rel} is not in the HPSS manifest")
        return {"role": role, "path": f"{P}/{rel}", "sha256": man[rel], "source": "hpss-20261206d pinned.sha256",
                "stage": "hpss", "at": f"staged/{rel}"}

    def deploy(repo_rel, role, want, source):
        got = sha((REPO / repo_rel).read_bytes())
        if got != want:
            raise Refused(f"{repo_rel} hashes to {got} in this checkout, not the recorded {want}")
        return {"role": role, "path": f"{P}/MINERvA-OmniFold/{repo_rel}", "sha256": want, "source": source,
                "stage": "deploy", "at": f"deploy/{repo_rel}"}

    inputs = [hpss(f"{G_REL}/genie_mefhc_cv_ALL.gst.root", "GENIE CV gst"),
              hpss(f"{G_REL}/genie_mefhc_mec_ALL.gst.root", "GENIE MEC gst"),
              hpss(f"{G_REL}/xsec_graphs.root", "GENIE sigma graphs"),
              hpss(f"{G_REL}/flux_mefhc_numu.root", "GENIE flux"),
              hpss(f"{G_REL}/flux_mefhc_numu_nuwro.root", "NuWro flux")]
    inputs += [hpss(f"{G_REL}/work_nuwro_p{i}/nuwro_p{i}.root", f"NuWro raw p{i}") for i in range(1, 9)]
    inputs += [hpss(f"{G_REL}/work_nuwro_p{i}/nuwro_flat.root", f"NuWro parity reference p{i}") for i in range(1, 9)]
    gib = sorted((r for r in man if re.fullmatch(rf"{G_REL}/work_gibuu_arr/task\d+/FinalEvents\.dat", r)),
                 key=lambda r: int(re.search(r"task(\d+)/", r)[1]))
    if [int(re.search(r"task(\d+)/", r)[1]) for r in gib] != list(range(1, 81)):
        raise Refused(f"the GiBUU FinalEvents files are not task1..task80: {len(gib)} found")
    inputs += [hpss(r, f"GiBUU FinalEvents {r.split('/')[-2]}") for r in gib]
    sup = f"{S5P_REL}/gen5d_fluxfix"
    inputs += [hpss(f"{sup}/supp/nuwro/nuwro_supp.root", "NuWro supplement raw"),
               hpss(f"{sup}/supp/genie_cv/genie_supp_cv.gst.root", "GENIE CV supplement gst"),
               hpss(f"{sup}/supp/genie_mec/genie_supp_mec.gst.root", "GENIE MEC supplement gst"),
               hpss(f"{sup}/supp/flux_phi_t_50_100.root", "supplement flux"),
               hpss(f"{sup}/supp/xsec_graphs_regen_e50.root", "sigma graphs to 50 GeV"),
               hpss(f"{sup}/supp/xsec_graphs_regen_e100.root", "sigma graphs to 100 GeV"),
               hpss(f"{sup}/phi_t.npz", "phi_t (recorded; copied, never rebuilt)"),
               hpss(f"{sup}/phi_t.json", "phi_t record (copied)")]
    bld = records(BUILD)
    for ref in ("genie_cv_xsec3d.root", "genie_cv_xsec_eavailW.root", "genie_mec_cv_xsec3d.root",
                "genie_mec_xsec_eavailW.root", "nuwro_cv_xsec3d.root", "nuwro_cv_xsec_eavailW.root",
                "gibuu_cv_xsec3d.root", "gibuu_cv_xsec_eavailW.root"):
        rel = f"{G_REL}/{ref}"
        if rel in man:
            raise Refused(f"{rel} is in the HPSS manifest; stage it from the tar")
        want = one(bld, f"{P}/{rel}", "gen5d-build.json")
        inputs.append({"role": f"validation reference {ref}", "path": f"{P}/{rel}", "sha256": want,
                       "source": "gen5d-build.json", "stage": "scratch", "at": f"staged/{rel}",
                       "fallbacks": fallbacks(f"3d-unfolding/genie/{ref}", want)})
    jc = "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job"
    inputs.append(deploy(jc, "GiBUU jobcard", one(ff, f"{P}/MINERvA-OmniFold/{jc}", "gen5d-fluxfix.json"),
                         "gen5d-fluxfix.json"))
    inputs.append(deploy("3d-unfolding/genie/setup_nuwro.sh", "NuWro UPS setup",
                         man[f"{S5P_REL}/gen5d/code/setup_nuwro.sh"], "hpss-20261206d pinned.sha256 (gen5d/code copy)"))
    gf = ("/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU/buuinput2019/"
          "neutrino/MINERvA_MEflux.dat")
    inputs.append({"role": "GiBUU flux (CVMFS)", "path": gf, "sha256": one(ff, gf, "gen5d-fluxfix.json"),
                   "source": "gen5d-fluxfix.json", "stage": "in-place", "at": gf})
    inputs.append({"role": "A1 (Tune v1 input)", "path": A1, "sha256": a1_sha(), "source": "binding-u1 configs",
                   "stage": "in-place", "at": A1})
    cnull = {"p1": hpss(f"{S5P_REL}/gen5d/nuwro_flat5d/nuwro_flat5d_p1.root", "C-NULL reference p1"),
             "supp": hpss(f"{sup}/supp/nuwro/nuwro_supp_flat5d.root", "C-NULL reference supplement")}
    every = inputs + list(cnull.values())
    for key in ("path", "at"):
        vals = [x[key] for x in every]
        if len(set(vals)) != len(vals):
            raise Refused(f"two entries share one {key}")
    for x in every:
        if x["stage"] != "in-place" and (x["at"].startswith("/") or ".." in x["at"].split("/")):
            raise Refused(f"{x['at']} is not a plain relative path")
    doc = {"schema": "eav139-order3-inputs/2",
           "note": f"GENERATED by {HERE.relative_to(REPO).as_posix()}/make_inputs_order3.py from committed records; "
                   "every digest is copied from its named source. 'at' is where the job reads the file: relative "
                   "to the job root, or absolute for stage 'in-place'.",
           "sources": {k: {"path": v.relative_to(REPO).as_posix(), "sha256": sha(v.read_bytes())}
                       for k, v in (("hpss_receipt", HPSS), ("gen5d_build", BUILD), ("gen5d_fluxfix", FLUXFIX))},
           "tar": tar_record(), "inputs": inputs, "cnull": cnull}
    members = sorted(x["at"][len("staged/"):] for x in every if x["stage"] == "hpss")
    hpss_sums = sorted(f"{x['sha256']}  {x['at']}" for x in every if x["stage"] == "hpss")
    scratch = sorted("\t".join([x["sha256"], x["at"], x["path"], *x["fallbacks"]])
                     for x in inputs if x["stage"] == "scratch")
    return {"inputs.json": (json.dumps(doc, indent=1) + "\n").encode(),
            "stage-members.txt": ("\n".join(members) + "\n").encode(),
            "stage-hpss.sha256": ("\n".join(hpss_sums) + "\n").encode(),
            "stage-scratch.tsv": ("\n".join(scratch) + "\n").encode()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        out = build()
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2
    if a.check:
        bad = [n for n, b in out.items() if not OUTS[n].exists() or OUTS[n].read_bytes() != b]
        print("inputs: " + ("OK" if not bad else "DRIFT " + " ".join(bad)))
        return 0 if not bad else 1
    for n, b in out.items():
        OUTS[n].write_bytes(b)
        print(f"{sha(b)}  {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
