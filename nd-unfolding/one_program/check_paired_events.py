#!/usr/bin/env python3
"""paired_replica.py on version 2's own event file and background file: does every event that both results use have the same weight in both?

    check_paired_events.py EVENTS.npz SHA256 BACKGROUND.npz SHA256 [REPLICA ...]        (default: replicas 1, 2, 300 and 2000)
    check_paired_events.py EVENTS.npz SHA256 - - [REPLICA ...]                          without the background: it has no copy at home

It reads these two files, opened with O_NOATIME, and nothing else. For each replica it makes both results' inputs to the unfolding as the jobs do: the
five-variable one with version 2's own functions (s5p_numerics.jittered, s5n_pseudo.build_data and bootstrap_replica), the one in pT and p-parallel with
chosen_variables.select_variables and paired_replica.replica. An event's name is its row in the file, found here by a range check of its own; its pT and
p-parallel must agree in both results before its weight is compared.

It prints how many events were compared and how many differ, how many only the smaller result uses, and how many would differ with the same seed alone.
No weight, coordinate or cross section is printed, also not in an error: only the error's kind. Exit 0: no event differs."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import paired_replica  # noqa: E402
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402
from chosen_variables import MUON, select_variables  # noqa: E402

REPLICAS = (1, 2, 300, 2000)


def opened(path, expected):
    f = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb")
    h = hashlib.sha256()
    for block in iter(lambda: f.read(1 << 24), b""):
        h.update(block)
    if h.hexdigest() != expected:
        raise SystemExit("STOP: a file is not the expected one")
    f.seek(0)
    return f


def rows_in(x, edges):
    """The rows of ``x`` inside the range of ``edges``, one variable after the other."""
    left = np.arange(len(x))
    for k, e in enumerate(edges):
        v = x[left, k]
        left = left[np.logical_and(v >= e[0], v < e[-1])]
    return left


def compare(b, inputs, bkg, columns=(0, 1)):
    ji, jb = s5p_numerics.jittered(inputs, bkg, b + 100)
    five = s5n_pseudo.bootstrap_replica(s5n_pseudo.build_data(ji, jb), b)
    small = s5n_pseudo.build_data(*select_variables(ji, jb, MUON))
    alone, (two, facts) = s5n_pseudo.bootstrap_replica(small, b), paired_replica.replica(small, b, paired_replica.used_rows(ji, jb, columns))
    out = {"replica": b}
    for name, x, coords, weight in (("data", ji["measured"], "obs", "obs_counts"), ("background", jb["bkg_reco"], "tmpl", "tmpl_w")):
        i5, i2 = rows_in(x, ji["edges"]), rows_in(x[:, list(columns)], [ji["edges"][c] for c in columns])
        if (len(i5), len(i2)) != (len(five[weight]), len(two[weight])):
            raise ValueError("a result has other rows")
        at = np.searchsorted(i2, i5)
        if not np.array_equal(i2[at], i5) or not np.array_equal(five[coords][:, list(columns)], x[i5][:, list(columns)]) or not np.array_equal(two[coords], x[i2][:, list(columns)]):
            raise ValueError("an event has other coordinates")
        out[name] = {"compared": len(i5), "different": int(np.count_nonzero(five[weight] != two[weight][at])), "only_in_two_variables": len(i2) - len(i5),
                     "different_with_the_seed_alone": int(np.count_nonzero(five[weight] != alone[weight][at]))}
        if out[name]["only_in_two_variables"] != facts["rows"][name]["only_fewer_variables"]:
            raise ValueError("the record has another number of events")
    extra = np.asarray(inputs["pass_truth"], bool) & np.any(np.asarray(inputs["MCgen"]) < -9000, axis=1)
    differ = np.logical_or(*(five[k] != two[k] for k in ("w_truth", "w_reco")))
    out["simulation"] = {"compared": len(differ), "different": int(differ.sum()), "without_true_q3_or_W": int(extra.sum()), "of_these_different": int(differ[extra].sum())}
    return out


def main(argv):
    if len(argv) < 4:
        raise SystemExit("STOP: usage")
    with opened(argv[0], argv[1]) as events:
        inputs = s5c_unfold.load_inputs(events)
    if argv[2:4] == ["-", "-"]:
        bkg = {"bkg_reco": np.zeros((0, 5), np.float32), "bkg_w": np.zeros(0), "bkg_nd": np.zeros(0)}
        return verdict(argv[4:], inputs, bkg)
    with opened(argv[2], argv[3]) as background, np.load(background, allow_pickle=True) as z:
        bkg = {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")}
        if json.loads(str(z["meta"]))["npz_sha256"] != argv[1]:
            raise SystemExit("STOP: the background file belongs to another event file")
    return verdict(argv[4:], inputs, bkg)


def verdict(replicas, inputs, bkg):
    ok = True
    for b in [int(x) for x in replicas] or REPLICAS:
        r = compare(b, inputs, bkg)
        ok = ok and not any(r[k]["different"] for k in ("data", "background", "simulation"))
        print(json.dumps(r), flush=True)
    print("SAME WEIGHTS" if ok else "DIFFERENT WEIGHTS")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except Exception as exc:  # noqa: BLE001 - its text could hold values
        code = 2
        print(f"STOP: {type(exc).__name__}")
    sys.exit(code)
