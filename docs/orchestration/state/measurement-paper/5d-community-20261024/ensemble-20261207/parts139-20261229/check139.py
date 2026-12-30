#!/usr/bin/env python3
"""Check parts139's products and list their digests: check139.py <PW>. Run by job.sh after the last step.

The expected file names come from tasks-139.tsv, never from a listing. For each one: it opens; its cross section, and a closure
product's true cross section, have the shape of v2's central and only finite values; its record names the two pinned inputs, the estimator settings, the pseudo-experiment, its own
resampling or rounding seed, the streams that were varied, and the pinned code. Only the shape of v2's central is used. It prints names, sizes, digests and verdicts, no cross section
and no bias. The control compares four products of resampling 819001 as bytes: with all three streams varied, this job's result must be boot139's stored one; with a part of them, another one.
Exit 0 only if every product and the control pass and v2's central is still the pinned file.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def opt(args, name):
    """The value of ``--name value`` or ``--name=value`` in a task line, or None."""
    for i, a in enumerate(args):
        if a == name:
            return args[i + 1]
        if a.startswith(name + "="):
            return a[len(name) + 1:]
    return None


def expected(tasks):
    """[(file, what its record must say)], one per product, as the two drivers name them."""
    out = []
    for line in tasks.splitlines():
        name, entry, *a = line.split("\t")
        want = {"input_npz_sha256": opt(a, "--expect-npz-sha256"), "bkg_dump_sha256": opt(a, "--expect-bkg-sha256"),
                "estimator_seed": 42, "threads": 32, "iters": 5}
        d = Path(opt(a, "--out"))
        if a[0] == "--rounding":
            for pair in opt(a, "--pairs").split(","):
                b, j = (None if x == "-" else int(x) for x in pair.split(":"))
                f = f"{opt(a, '--tag')}_b{'-' if b is None else b}_j{'-' if j is None else j}.npz"
                out.append((name, d / f, dict(want, schema="s5p-numerics/1", config="R", capacity=None, construction="pseudo", truth=opt(a, "--truth"), amplitude=float(opt(a, "--amplitude")),
                                              pseudo_seed=int(opt(a, "--pseudo-seed")), fixed_split_seed=None, eavail_ratio_sha256=None, bootstrap_seed=b, jitter_seed=j,
                                              jitter_mode="edge_safe", coords="float64", varied_streams=None)))
        else:
            first, last = map(int, opt(a, "--bootstrap-seeds").split(":"))
            truth, amp = opt(a, "--truth"), float(opt(a, "--amplitude"))
            for s in range(first, last + 1):
                out.append((name, d / f"boot_b{s}.npz",
                            dict(want, schema="s5n-unfold/1", bkg_mode="negweight-refined", truth=truth, amplitude=amp, pseudo_seed=int(opt(a, "--pseudo-seed")),
                                 bootstrap_seed=s, eavail_ratio_sha256=None, permute_seed=None, no_background=False, prior_matches_truth=False, varied_streams=opt(a, "--vary").split(","))))
    return out


def problem(p, want, code, grid):
    """None if the product passes, else what is wrong with it."""
    if p.is_symlink() or not p.is_file():
        return "missing"
    with np.load(p, allow_pickle=False) as z:
        shape, meta = tuple(z["shape"].tolist()), json.loads(str(z["meta"]))
        xs = {k: z[k] for k in ("xsec_flat", "xtrue_flat")[:2 if "pseudo_seed" in want else 1]}
    if grid is not None and shape != grid:
        return "its shape is not v2's central's"
    for k, x in xs.items():
        if x.size != int(np.prod(shape)) or x.size == 0 or not np.isfinite(x).all():
            return f"its {k} is not finite in its declared shape"
    got = dict(meta["code_sha256"])
    meta["varied_streams"] = got.pop("varied_streams", None)
    for k, v in want.items():
        if k not in meta or meta[k] != v:
            return f"its record's {k} is not {v}"
    if got.pop("candidate", None) != "R":
        return "its record's candidate is not R"
    got.pop("candidate_refine_override", None)
    lacks = {"s5e_candidate.py", *(("s5p_numerics.py",) if want["varied_streams"] is None else ("boot_parts.py", "part_replica.py"))} - set(got)
    if lacks:
        return f"its record does not name {sorted(lacks)}"
    bad = sorted(k for k, v in got.items() if code.get(k) != v)
    return f"its record names other code: {bad}" if bad or not got else None


def control(pw, stored):
    """None, or what is wrong with resampling 819001: all streams give the stored result, a part of them doesn't."""
    def values(p):
        with np.load(p, allow_pickle=False) as z:
            return z["xsec_flat"].tobytes(), z["xtrue_flat"].tobytes()
    want, joint = values(stored), values(pw / "out/control/boot_b819001.npz")
    parts = [values(pw / f"out/819000/{x}/boot_b819001.npz") for x in ("data", "simulation")]
    if joint != want:
        return "all three streams together don't repeat the stored product"
    if any(x[0] == want[0] for x in parts) or parts[0][0] == parts[1][0]:
        return "a part alone gives the same result as another one or as all"
    return None if all(x[1] == want[1] for x in parts) else "another true cross section"


def main(argv):
    pw = Path(argv[0])
    sys.path.insert(0, str(pw / "code/nd-unfolding"))
    import noatime139
    noatime139.install()                              # v2's central is a file whose access time others may watch
    rows = expected((pw / "tasks-139.tsv").read_text().replace("@PW@", str(pw)))
    code = {Path(f).name: h for h, f in (ln.split("  ", 1) for ln in (pw / "code.sha256").read_text().splitlines())}
    bad, lines, grid = 0, [], None
    (pin, ref), = [ln.split("  ", 1) for ln in (pw / "INPUTS-S139.sha256").read_text().splitlines() if ln.endswith("/data_b-_j-.npz")]
    try:
        if sha(ref) != pin:
            raise ValueError
        with np.load(ref, allow_pickle=False) as a:
            grid = tuple(a["shape"].tolist())
    except Exception as e:
        bad += 1
        print(f"BAD v2's central is not the pinned file, or is unreadable ({type(e).__name__}): no product's shape is checked against it")
    for name, p, want in rows:
        try:
            why = problem(p, want, code, grid)
        except Exception as e:  # an unreadable product is a failed product, and the others are still checked
            why = f"unreadable ({type(e).__name__})"
        rel = p.relative_to(pw)
        if why:
            bad += 1
            print(f"BAD {rel} task={name}: {why}")
        else:
            lines.append(f"{sha(p)}  {rel}\n")
            print(f"OK {rel} task={name} bytes={p.stat().st_size}")
    (pin, stored), = [ln.split("  ", 1) for ln in (pw / "INPUTS-S139.sha256").read_text().splitlines() if ln.endswith("/boot_b819001.npz")]
    try:
        why = control(pw, stored) if sha(stored) == pin else "the stored product is not the pinned file"
    except Exception as e:
        why = f"unreadable ({type(e).__name__})"
    bad += why is not None
    print(f"CONTROL {why or 'passes'}")
    with open(pw / "products.sha256", "x") as f:
        f.writelines(lines)
    names = {p for _, p, _ in rows}
    for p in sorted(q for q in (pw / "out").rglob("*") if q.is_file() and q not in names):
        print(f"EXTRA {p.relative_to(pw)}")
    print(f"PRODUCTS {len(lines)} of {len(rows)} pass")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
