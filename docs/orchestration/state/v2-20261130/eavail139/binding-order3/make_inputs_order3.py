"""Write ``inputs.json`` for the order 3 job from committed records only; no digest is typed here.

Sources:
* the A9 HPSS receipt's per-file manifest, the ``===== pinned.sha256`` section of
  ``../scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt``. It holds 353 files, paths relative to
  ``/pscratch/sd/j/josephrb``, stat'ed and hashed 2026-12-06. It is the source for every raw input, the frozen
  supplement inputs, phi_t, the two C-NULL references and the C-FROZEN set;
* ``state/s5p/gen5d/gen5d-fluxfix.json`` for the GiBUU jobcard, which is not in the manifest. Every path that both
  sources hold must carry the same digest, or the generator refuses;
* A1, the binding-1 run-2 omnifile. Its digest is the one value the binding-U1 configs all carry
  (``../binding-u1/config-*.json``), and the generator refuses unless they agree.

    python3 -I -B make_inputs_order3.py [--check]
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
FLUXFIX = REPO / "docs/orchestration/state/s5p/gen5d/gen5d-fluxfix.json"
U1 = HERE.parent / "binding-u1"
A1 = f"{P}/eav139-b1-run2/out/of_inputs_5d_v2.npz"
OUT = HERE / "inputs.json"


class Refused(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def manifest():
    text = HPSS.read_text()
    try:
        sec = text.split("\n===== pinned.sha256\n", 1)[1].split("\n=====", 1)[0]
    except IndexError:
        raise Refused(f"{HPSS.name} has no pinned.sha256 section")
    out = {}
    for line in sec.splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", line)
        if not m:
            raise Refused(f"pinned.sha256 line is not '<sha>  <path>': {line!r}")
        if m[2] in out:
            raise Refused(f"pinned.sha256 names {m[2]} twice")
        out[m[2]] = m[1]
    if len(out) != 353:
        raise Refused(f"pinned.sha256 holds {len(out)} files, not the receipt's 353")
    return out


def fluxfix_records():
    recs = {}

    def walk(o):
        if isinstance(o, dict):
            p, s = o.get("path") or o.get("file"), o.get("sha256")
            if isinstance(p, str) and isinstance(s, str) and re.fullmatch(r"[0-9a-f]{64}", s):
                recs.setdefault(p, set()).add(s)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(FLUXFIX.read_text()))
    return recs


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


def build():
    man = manifest()
    ff = fluxfix_records()
    for rel, s in man.items():
        other = ff.get(f"{P}/{rel}")
        if other and other != {s}:
            raise Refused(f"{rel}: the HPSS manifest says {s}, gen5d-fluxfix.json says {sorted(other)}")

    def pick(rel, role):
        if rel not in man:
            raise Refused(f"{rel} is not in the HPSS manifest")
        return {"role": role, "path": f"{P}/{rel}", "sha256": man[rel], "source": "hpss-20261206d pinned.sha256"}

    inputs = [pick(f"{G_REL}/genie_mefhc_cv_ALL.gst.root", "GENIE CV gst"),
              pick(f"{G_REL}/genie_mefhc_mec_ALL.gst.root", "GENIE MEC gst"),
              pick(f"{G_REL}/xsec_graphs.root", "GENIE sigma graphs"),
              pick(f"{G_REL}/flux_mefhc_numu.root", "GENIE flux"),
              pick(f"{G_REL}/flux_mefhc_numu_nuwro.root", "NuWro flux")]
    inputs += [pick(f"{G_REL}/work_nuwro_p{i}/nuwro_p{i}.root", f"NuWro raw p{i}") for i in range(1, 9)]
    gib = sorted((r for r in man if re.fullmatch(rf"{G_REL}/work_gibuu_arr/task\d+/FinalEvents\.dat", r)),
                 key=lambda r: int(re.search(r"task(\d+)/", r)[1]))
    if [int(re.search(r"task(\d+)/", r)[1]) for r in gib] != list(range(1, 81)):
        raise Refused(f"the GiBUU FinalEvents files are not task1..task80: {len(gib)} found")
    inputs += [pick(r, f"GiBUU FinalEvents {r.split('/')[-2]}") for r in gib]
    sup = f"{S5P_REL}/gen5d_fluxfix"
    inputs += [pick(f"{sup}/supp/nuwro/nuwro_supp.root", "NuWro supplement raw"),
               pick(f"{sup}/supp/genie_cv/genie_supp_cv.gst.root", "GENIE CV supplement gst"),
               pick(f"{sup}/supp/genie_mec/genie_supp_mec.gst.root", "GENIE MEC supplement gst"),
               pick(f"{sup}/supp/flux_phi_t_50_100.root", "supplement flux"),
               pick(f"{sup}/supp/xsec_graphs_regen_e50.root", "sigma graphs to 50 GeV"),
               pick(f"{sup}/supp/xsec_graphs_regen_e100.root", "sigma graphs to 100 GeV"),
               pick(f"{sup}/phi_t.npz", "phi_t (recorded; copied, never rebuilt)"),
               pick(f"{sup}/phi_t.json", "phi_t record (copied)")]
    jc = f"{P}/{G_REL}/work_gibuu/gibuu_mefhc_numu.job"
    if len(ff.get(jc, ())) != 1:
        raise Refused(f"gen5d-fluxfix.json does not give one digest for {jc}")
    inputs.append({"role": "GiBUU jobcard", "path": jc, "sha256": next(iter(ff[jc])), "source": "gen5d-fluxfix.json"})
    inputs.append({"role": "A1 (Tune v1 input)", "path": A1, "sha256": a1_sha(), "source": "binding-u1 configs"})
    cnull = {"p1": pick(f"{S5P_REL}/gen5d/nuwro_flat5d/nuwro_flat5d_p1.root", "C-NULL reference p1"),
             "supp": pick(f"{sup}/supp/nuwro/nuwro_supp_flat5d.root", "C-NULL reference supplement")}
    frozen = sorted(r for r in man if re.match(rf"{S5P_REL}/gen5d(_fluxfix)?/", r)
                    and "/code/" not in r and "__pycache__" not in r)
    paths = [x["path"] for x in inputs]
    if len(set(paths)) != len(paths):
        raise Refused("an input is listed twice")
    doc = {"schema": "eav139-order3-inputs/1",
           "note": f"GENERATED by {HERE.relative_to(REPO).as_posix()}/make_inputs_order3.py from committed records; "
                   "every digest is copied from its named source.",
           "sources": {"hpss_manifest": {"path": HPSS.relative_to(REPO).as_posix(), "sha256": sha(HPSS.read_bytes())},
                       "gen5d_fluxfix": {"path": FLUXFIX.relative_to(REPO).as_posix(), "sha256": sha(FLUXFIX.read_bytes())}},
           "inputs": inputs, "cnull": cnull,
           "frozen": [{"path": f"{P}/{r}", "sha256": man[r]} for r in frozen]}
    return (json.dumps(doc, indent=1, sort_keys=False) + "\n").encode()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    b = build()
    if a.check:
        ok = OUT.exists() and OUT.read_bytes() == b
        print("inputs: " + ("OK" if ok else "DRIFT"))
        return 0 if ok else 1
    OUT.write_bytes(b)
    print(f"{sha(b)}  {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
