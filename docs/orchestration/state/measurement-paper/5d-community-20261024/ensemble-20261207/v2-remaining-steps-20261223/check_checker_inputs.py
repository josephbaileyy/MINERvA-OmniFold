"""Does the projection's independent checker accept the real files' form? Every member is read with the checker's own function, which holds its
union histogram to its fine one, and is then dropped. Nothing is projected and no value is printed.   check_checker_inputs.py REPO ASSEMBLY_INPUTS"""
import collections
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(REPO / "nd-unfolding"), str(Path(__file__).resolve().parent)]
import mk_added_inputs as mk  # noqa: E402
import v2_projection_check_read as cr  # noqa: E402

at, a = Path(sys.argv[2]).parent, json.loads(Path(sys.argv[2]).read_text())
files, says = cr.Files(), cr.expected()


def step(what, f):
    try:
        print(f"{what}: {f()}", flush=True)
    except (SystemExit, Exception) as e:                        # kind and first words only
        print(f"{what}: REFUSED, {type(e).__name__}, {' '.join(str(e).split()[:22])!r}", flush=True)


kinds = {}
for name, c in a["classes"].items():
    kinds[name] = collections.Counter(json.loads((at / m["report"]["path"]).read_text()).get("schema") if isinstance(m["report"], dict) else "no report" for m in c["manifests"])
print("report kinds:", {k: dict(v) for k, v in kinds.items()}, "| keys of the first stat manifest:", sorted(a["classes"]["stat"]["manifests"][0]))
step("the five classes", lambda: {k: len(v) for k, v in cr.assembly_classes(files, a, at).items()})


def read_all():
    n, bad = 0, collections.Counter()
    for name, c in a["classes"].items():
        for m in c["manifests"]:
            for stem, r in cr.manifest(files.pin(at, m), at / m["root"], name).items():
                try:
                    cr.member(files, r, stem, says[name][stem])
                    n += 1
                except (SystemExit, Exception) as e:
                    bad[name, " ".join(str(e).split(":", 1)[-1].split()[:12])] += 1
    return f"{n} members accepted, refused: {dict(bad)}"


step("members of the five classes", read_all)
plain = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": cr.STAT_SEED, "bootstrap_seed": None, "jitter_seed": None}


def few(rows, want, header):
    for s in want:
        cr.member(files, rows[s], s, header)
    return f"{len(want)} members accepted"


V = cr.V
step("C_resp", lambda: few(cr.manifest(cr.printed_manifest((REPO / mk.RECORD).read_bytes()), mk.CRESP_ROOT, "C_resp"),
                           [f"mp1s1_{s}_{e}_b-_j-" for s in V.SPECIES for e in ("m1", "p1")], plain))
t, f, m, v, root = mk.PARTS["centrals"]
step("period centrals", lambda: few(cr.manifest((REPO / mk.R / f / "class-manifest.tsv").read_bytes(), Path(root), "periods"), [f"5b_{x}_b-_j-" for x in V.PERIODS], plain))
step("model pins", lambda: f"{len(cr.model_pins(files))} models")
step("H2 map", lambda: f"{len(cr.cells16(files.pin(at, a['h2_definition']), a['h2_definition']['fine_map_sha256']))} cells")
