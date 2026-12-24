"""V2-COVCMP's 2D half (DECLARATION.md sha256 18dce403..., bound at 234dada4): per bin and tune, the separate 2D result's
bias, its standard error and the spread, from its existing 300 pseudo-experiments per tune. Nothing else is written.

    python3 -I -B covcmp_2d.py --repo CLONE --truth-dir DIR --out NEWDIR

INPUTS, each checked against its sha256 before it is opened:
* committed (read from CLONE's files):
  capture_<T>.json, the record that E is valid (status OK, the regraded score equal to the committed one), and of which
  null, score and E belong together;
  E_<T>.npz, the 300 x 205 errors AFTER the two scoring steps;
  blocks_<T>.npz, for the lateral endpoints and the 205 reported bins;
  pseudo_a.json, for each pseudo-experiment's recorded signs and normalization draw;
  null_<T>.json and score_<T>.json, for the class verdict;
* on this machine: truth_<T>.npz, each pseudo-experiment's own truth. Its sha256 is the one null_<T>.json records.

METHOD. The stored unfolded values stay at NERSC and are not needed. The committed scorer (cov2d_score.surrogate) made
    x_after = (x + lat) (1 + 0.014 z),   E = x_after - T,   lat = sum_b s_b Delta_b / 2,
from recorded draws, so x_after = E + T and x = x_after / (1 + 0.014 z) - lat. The recovered x is put back through the
committed scorer, which must return E to 1e-12 of the truth in every bin of every pseudo-experiment. That checks only
that the two steps are undone as the scorer applies them. It cannot see a wrong truth, draw or lateral block, because
the same ones are used both ways.

WHAT TIES THE INPUTS TOGETHER is the committed records (``linked``): the capture record names the sha256 of E, of the
score and of the null record; the null record names those of the blocks, of pseudo_a.json and of the truth file.

THE SCORER is pinned to main's files. AR23's errors were made with an earlier cov2d_score.py (f5dbe22e, commit
ac25b665). ``lateral_deltas``, ``surrogate``, ``errors``, NORM, the band list and the seeds are the same text there, at
G18's commit b1d56e4f and on main.
Bias uses x (before the steps), spread uses x_after.

The standard output and record.json hold no bias, error or spread. They are only in bins_<T>.tsv, which goes to the
director first.

MEASURES: the three named outputs. CANNOT AUTHORIZE: a comparison, a covered count, a sentence, or any run at NERSC.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import covcmp_stats as st  # noqa: E402
from covcmp_stats import Refusal  # noqa: E402

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
PINS = {
    "G18": {"capture": (f"{FD}/tier2-20261110/t2a/G18/capture_G18.json",
                        "3e954247c48115c953c6aa62bb33f47cbaca2193bf75ca3169e022fc40bc1da4"),
            "E": (f"{FD}/tier2-20261110/t2a/G18/E_G18.npz",
                  "846b9d852218b531d605bd955ca9a9037d187e74723077bdfff4557efafc3ba6"),
            "blocks": (f"{FD}/receipts-cov2d/readout/G18/blocks_G18.npz",
                       "7eb657b82ae953bdf0584eda27264c52a64bcb48baea52dfc194f5efe440ea3d"),
            "null": (f"{FD}/receipts-cov2d/readout/G18/null_G18.json",
                     "6bd5259d61b062af7b3a8b09af78fc544e3eba48e35a062a28fdcd923b90f6e0"),
            "score": (f"{FD}/receipts-cov2d/readout/G18/score_G18.json",
                      "849766942b3ecd9e6e72fd5db9d1a59815796b3f917875f8d0122b0c639088ec"),
            "pseudo": (f"{FD}/receipts-cov2d/pseudo/G18/pseudo_a.json",
                       "163cf1aaac8b60b6c028c2e6f5fdbb97533f8f6af8d917f2cc0043ded630f416")},
    "AR23": {"capture": (f"{FD}/tier2-20261110/t2a/AR23/capture_AR23.json",
                         "e30f6b9301a3a7db94953e1a8e2a5b767483e80b4f8cca637caf5c3381e0600c"),
             "E": (f"{FD}/tier2-20261110/t2a/AR23/E_AR23.npz",
                   "ccda9c50c6bb1cbbdd2206c8954652f4f77c6cf2b4451e8488601e9896b0a85e"),
             "blocks": (f"{FD}/receipts-cov2d/readout/AR23/blocks_AR23.npz",
                        "abaebaeae6c9cb075dcb974a420dbf148809d01b2cabc8deda31f318bf6715ee"),
             "null": (f"{FD}/receipts-cov2d/readout/AR23/null_AR23.json",
                      "80274e52c23365e5c6f84fad977576e54507bf186e1d04a8da8d596a75b0ac76"),
             "score": (f"{FD}/receipts-cov2d/readout/AR23/score_AR23.json",
                       "fe5263e904f65892ce26b75fb279441230713c38675c2a3615c59d561c4f5ce1"),
             "pseudo": (f"{FD}/receipts-cov2d/pseudo/AR23/pseudo_a.json",
                        "bdb7a57d900ab62ee15cfeb6183a5529e04c3b6cfc6e3836c699cafd76595994")},
}
SCORER = {"2d-unfolding/cov2d/cov2d.py": "76cbceba395bc6bbf8fc5cce9cf44fc0f21354dff8591cbdee578e0fddcaf8ed",
          "2d-unfolding/cov2d/cov2d_score.py": "6616e14ef32699ac38297382372cb697185212449963b96aed4f40be0b21fe8c"}
N_TOYS, N_BINS, GRID = 300, 205, (14, 16)
TOL = 1e-12


def read_pinned(path: Path, want: str) -> bytes:
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != want:
        raise Refusal(f"{path.name} is sha256 {got[:16]}..., not {want[:16]}...")
    return raw


def npz(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def class_verdict(null: dict, score: dict, truth: str) -> None:
    """The class check: the null record passed, and the grade was made with no control failed and no stop. The grade
    itself (covers or under-covers) is a result, not a validity verdict, and is not used."""
    if null.get("truth") != truth or score.get("truth") != truth:
        raise Refusal(f"a record is not {truth}'s")
    if null.get("verdict") != "PASS":
        raise Refusal("the null record's verdict is not PASS")
    if score.get("verdict") not in ("COVERS", "UNDER-COVERS") or score.get("controls_failed") or score.get("stop"):
        raise Refusal("the grade's record shows a failed control or a stop")


def linked(truth: str, raw: dict, capture: dict, null: dict) -> None:
    """The committed records name each other's inputs: every sha256 below is of the bytes in hand."""
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
    if capture.get("truth") != truth or capture.get("status") != "OK" or capture.get("A0", {}).get("equal") is not True:
        raise Refusal(f"the capture record is not {truth}'s with status OK and an equal score")
    for name, got, want in (("E", sha["E"], capture.get("e_npz_sha256")),
                            ("score", sha["score"], capture.get("ref_score_sha256")),
                            ("null record", sha["null"], capture.get("null_digest")),
                            ("blocks", sha["blocks"], null.get("blocks_npz_sha256")),
                            ("pseudo_a.json", sha["pseudo"], null["inventory"]["pseudo_a_json"]["sha256"])):
        if got != want:
            raise Refusal(f"the committed records do not name this {name}")


def recover(E, T, toys: list, deltas, cs) -> tuple[np.ndarray, np.ndarray, float]:
    """(x before the two steps, x after them, the largest round-trip difference relative to the truth)."""
    x_after = E + T
    x = np.empty_like(E)
    worst = 0.0
    for k, n in enumerate(toys):
        scale = 1 + cs.c.NORM * float(n["norm_z"])
        lat = (np.asarray(n["lateral_signs"], np.float64)[:, None] * deltas).sum(axis=0) / 2
        x[k] = x_after[k] / scale - lat
        again, _ = cs.surrogate(x[k], n["lateral_signs"], n["norm_z"], deltas)
        worst = max(worst, float(np.max(np.abs(again - T[k] - E[k]) / T[k])))
    if not worst <= TOL:
        raise Refusal(f"the committed scorer does not return the committed errors: {worst:.3g} of the truth")
    return x, x_after, worst


def one_tune(truth: str, raw: dict, raw_truth, cs) -> tuple[dict, dict]:
    """(the three named outputs per bin, the record without any of them). ``raw_truth(sha)`` reads the truth file."""
    null, score, pseudo = (json.loads(raw[k]) for k in ("null", "score", "pseudo"))
    class_verdict(null, score, truth)
    linked(truth, raw, json.loads(raw["capture"]), null)
    e, B = npz(raw["E"]), npz(raw["blocks"])
    seeds = list(cs.c.TOY_SEEDS[truth])
    if [int(s) for s in e["seeds"]] != seeds or e["E"].shape != (N_TOYS, N_BINS):
        raise Refusal("E is not the declared 300 pseudo-experiments in seed order on 205 bins")
    toys = [n for n in pseudo["natures"] if n["role"] == "toy"]
    if [n["seed"] for n in toys] != seeds:
        raise Refusal("pseudo_a.json's pseudo-experiments are not the declared seeds in order")
    rep = np.asarray(B["rep"], bool).reshape(-1)
    if rep.size != GRID[0] * GRID[1] or rep.sum() != N_BINS:
        raise Refusal("the reported bins are not 205 of 14 x 16")
    want = null["inventory"]["truth_xsec_npz"]["sha256"]
    t = npz(raw_truth(want))
    tseeds = [int(s) for s in t["seeds"]]
    if tseeds != [n["seed"] for n in pseudo["natures"]]:
        raise Refusal("the truth file's rows are not pseudo_a.json's draws in order")
    if t["xsec"].shape != (N_TOYS + 1, *GRID):
        raise Refusal(f"the truth is {t['xsec'].shape}, not 301 x 14 x 16")
    xs = np.asarray(t["xsec"], np.float64).reshape(len(tseeds), -1)
    T = xs[[tseeds.index(s) for s in seeds]][:, rep]
    if not (T > 0).all():
        raise Refusal("a truth value in a reported bin is not positive")
    bands = {k[len("band__"):]: v for k, v in B.items() if k.startswith("band__")}
    deltas = cs.lateral_deltas(bands, B["minos_x"])
    x, x_after, worst = recover(np.asarray(e["E"], np.float64), T, toys, deltas, cs)
    b, se = st.bias(x, T)
    out = {"cell": np.flatnonzero(rep), "bias": b, "bias_se": se, "spread": st.spread(x_after, T)}
    return out, {"truth_sha256": want, "round_trip_max_rel": worst, "pseudo_experiments": len(toys), "bins": N_BINS}


def table(out: dict) -> str:
    rows = ["cell\tpt_row\tpz_col\tbias\tbias_se\tspread"]
    for i, cell in enumerate(out["cell"]):
        r, q = divmod(int(cell), GRID[1])
        rows.append(f"{int(cell)}\t{r}\t{q}\t" + "\t".join(repr(float(out[k][i])) for k in ("bias", "bias_se", "spread")))
    return "\n".join(rows) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for a in ("--repo", "--truth-dir", "--out"):
        ap.add_argument(a, required=True, type=Path)
    a = ap.parse_args(argv)
    for k, want in SCORER.items():           # before it is imported
        read_pinned(a.repo / k, want)
    sys.path.insert(0, str(a.repo / "2d-unfolding/cov2d"))
    import cov2d_score as cs
    if not Path(cs.__file__).resolve().is_relative_to(a.repo.resolve()):
        raise Refusal("the scorer was imported from outside --repo")
    if a.out.exists():
        raise Refusal("--out exists")
    rec = {"declaration_sha256": "18dce403153c277ae6c4a68be0b5dd8fd7c22cef8d8e75e817fcf950fd15acef", "tunes": {},
           "code": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), Path(st.__file__))},
           "scorer": SCORER}
    tables = {}
    for truth, pins in PINS.items():         # every committed input of both tunes is checked before a truth is opened
        rec["tunes"][truth] = {"inputs": {k: v[1] for k, v in pins.items()}}
    raws = {truth: {k: read_pinned(a.repo / p, sha) for k, (p, sha) in pins.items()} for truth, pins in PINS.items()}
    for truth, raw in raws.items():
        out, r = one_tune(truth, raw, lambda want, t=truth: read_pinned(a.truth_dir / f"truth_{t}.npz", want), cs)
        tables[truth] = table(out)
        rec["tunes"][truth].update(r, table_sha256=hashlib.sha256(tables[truth].encode()).hexdigest())
    a.out.mkdir(mode=0o700)
    for truth, text in tables.items():       # nothing is written unless both tunes passed every check
        (a.out / f"bins_{truth}.tsv").write_text(text)
    (a.out / "record.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    for truth, r in rec["tunes"].items():
        print(f"{truth}: {r['pseudo_experiments']} pseudo-experiments, {r['bins']} bins, round trip "
              f"{r['round_trip_max_rel']:.2g}, table sha256 {r['table_sha256']}")
    print("RESULT: WRITTEN (values only in bins_*.tsv; director first)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print(f"REFUSED: {e}")
        sys.exit(3)
