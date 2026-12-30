"""rho_scan_139.py from end to end on made-up numbers: random matrices, no measured value. It runs the script's own main() with 11 values of rho,
first as for the projection, then on made-up old inputs (fixed anchors switched off), where version 1's own script must print the same."""
import hashlib
import io
import json
import sys
import tempfile
import types
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_old as C  # noqa: E402
import rho_scan_139 as S  # noqa: E402
import uproot  # noqa: E402

L, N = S.L, 224
rng = np.random.default_rng(1)
idx = np.sort(rng.permutation(N)[:205])
area = S.areas(S.PUB_PT, S.PZ)


def cov(rank, size):
    a = rng.standard_normal((205, rank)) * size / np.sqrt(rank)
    return a @ a.T


x = rng.uniform(1.0, 3.0, 205)                       # densities
f = x * (1 + 0.03 * rng.standard_normal(205))
stat, tot = np.zeros((N, N)), np.zeros((N, N))
vs, vy = cov(400, 0.05), cov(60, 0.1)
stat[np.ix_(idx, idx)], tot[np.ix_(idx, idx)] = vs, vs + vy
dens = {"C_stat": cov(400, 0.04), "syst": cov(60, 0.1), "C_seed": np.zeros((205, 205)), "C_PL5D": cov(2, 0.03), "C_model": cov(4, 0.05),
        "C_resp": cov(4, 0.02), "inflation": cov(16, 0.03)}
to_int = np.outer(area[idx], area[idx])
blocks = {k: v * to_int for k, v in dens.items()}


class Hist:
    axes = [types.SimpleNamespace(edges=lambda: np.array(S.PZ)), types.SimpleNamespace(edges=lambda: np.array(S.PUB_PT))]

    def values(self, flow):
        v = np.zeros(N)
        v[idx] = x
        return v.reshape(14, 16).T


FILE = {"pt_pl_cross_section": Hist(), "TotalCovariance": types.SimpleNamespace(member=lambda _: tot.ravel()),
        "StatOnlyCovariance": types.SimpleNamespace(member=lambda _: stat.ravel())}


def alone(M, at):
    """The shape chi2 with one covariance, by explicit algebra: drop a bin, no function of the script's."""
    a = area[idx]
    t = a @ at
    J = (np.diag(a) - np.outer(a * at, a) / t) / t
    d = f * a / (f @ a) - x * a / (x @ a)
    return float(d[1:] @ np.linalg.solve((J @ M @ J.T)[1:, 1:], d[1:]))


PINS = {"folder": "x/", "sha256": {"projection/projection.npz": "a", "comparison/comparison.json": "b"}}


def run(change=None, rho0=1.0, without=False, digest=lambda d: d, pins=True):
    b, Q = {k: v.copy() for k, v in blocks.items()}, sum(blocks.values())
    if change:
        change(b)
    buf = io.BytesIO()
    np.savez(buf, **{"M205/cells": idx, "M205/V": Q, "M205/f": f * area[idx]})
    comparison = json.dumps({"shape_only": {"primary": {"chi2": alone(tot[np.ix_(idx, idx)], x)}, "secondary": {"chi2_plain": alone(sum(dens.values()), f)}}}).encode()
    S.read_verified = lambda path, digest: {"projection.npz": buf.getvalue(), "comparison.json": comparison}.get(Path(path).name, b"")
    d = f - x
    k3 = {"rank": 205, "full_distance": rho0 * float(d @ np.linalg.solve(sum(dens.values()) + tot[np.ix_(idx, idx)], d))}
    digests = digest({k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest() for k, v in b.items()})
    S.from_head = lambda path: json.dumps({"digests.json": {"arrays": digests}, "rho0.json": k3, "pins.json": PINS}[Path(path).name]).encode()
    S.shared_fail.clear(), S.gates_C.clear()
    S.RHOS = np.arange(11) / 10.0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        np.savez(t / "b.npz", **b)
        (t / "rho0.json").write_text(json.dumps(k3))
        (t / "pins.json").write_text(json.dumps(PINS if pins else {}))
        sys.argv = ["x", *(["--without-blocks"] if without else ["--blocks", str(t / "b.npz")]), "--rho0", str(t / "rho0.json"), "--pins", str(t / "pins.json"), "--out-tsv", str(t / "o.tsv")]
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                S.main()
            except SystemExit as e:
                rc = e.code
        rows = [r.split("\t") for r in (t / "o.tsv").read_text().splitlines()[1:]] if (t / "o.tsv").exists() else []
    return rc, out.getvalue(), rows


uproot.open = lambda _: FILE
rc, text, rows = run()
assert rc == 0, text[-3000:]
assert {r[0] for r in rows} == {"B", "C", "C10", "Bp", "C+"} and {r[1] for r in rows} == {"pub"} and len(rows) == 5 * 2 * 11, len(rows)
# the headline number of C at rho = 0.5, by explicit algebra
half = lambda m: (lambda s, w, u: (s[:, None] * u * np.sqrt(np.where(w > L.tau(205) * w.max(), w, 0))) @ u.T)(
    np.sqrt(np.diag(m)), *np.linalg.eigh(m / np.sqrt(np.outer(np.diag(m), np.diag(m)))))
a, V205, Q205 = area[idx], tot[np.ix_(idx, idx)], sum(dens.values())
jac = lambda at: (np.diag(a) - np.outer(a * at, a) / (a @ at)) / (a @ at)
d = (f * a / (f @ a) - x * a / (x @ a))[1:]


def shape_at(rho, syst):
    K = half(dens["C_stat"]) @ half(vs).T + half(syst) @ half(V205 - vs).T
    M = jac(f) @ Q205 @ jac(f).T + jac(x) @ V205 @ jac(x).T - rho * (jac(f) @ K @ jac(x).T + jac(x) @ K.T @ jac(f).T)
    return float(d @ np.linalg.solve(M[1:, 1:], d))


for fam, syst in (("C", dens["syst"]), ("C+", dens["syst"] + dens["C_model"] + dens["C_resp"] + dens["inflation"])):
    got = next(float(r[9]) for r in rows if r[0] == fam and float(r[2]) == 1e-15 and r[3] == "0.500")
    assert abs(got / shape_at(0.5, syst) - 1) < 1e-7, (fam, got, shape_at(0.5, syst))
rc, text, rows = run(pins=False)                               # not the committed list of files
assert rc == "STOP: --pins is missing or not committed" and not rows
rc, text, rows = run(rho0=1.01)
assert rc == 2 and not rows and "K3" in text                       # a wrong bound value stops the scan before any rho > 0


def swap(b):
    b["C_model"] = b["C_model"] * 1.001


rc, text, rows = run(change=swap)
assert rc == 0 and {r[0] for r in rows} == {"B", "Bp"} and "under family B only" in text      # blocks that miss the total: C is out, B goes on
rc, text, rows = run(digest=lambda d: {**d, "C_resp": "0" * 64})
assert rc == 0 and {r[0] for r in rows} == {"B", "Bp"} and "P1 digest of C_resp" in text              # a changed block: C is out
rc, text, rows = run(digest=lambda d: {})
assert isinstance(rc, str) and "digests.json is not committed" in rc and not rows
whole = run()
rc, text, rows = run(without=True)                                                                     # write_blocks.py refused: B and B' alone, unchanged
assert rc == 0 and {r[0] for r in rows} == {"B", "Bp"} and "under family B only" in text and "K7b worst" in text
assert rows == [r for r in whole[2] if r[0] in ("B", "Bp")]
# --- the added term is zero: right in the set without the scaling, a wrong input in the other one
kept = dens["inflation"], blocks["inflation"], PINS["folder"]
dens["inflation"] = blocks["inflation"] = np.zeros((205, 205))
rc, text, rows = run()
assert rc == 2 and not rows and "CONTROL-FAIL: G1 (a) inflation is zero in the set with the scaling" in text, text[-3000:]
PINS["folder"] = "x/without-scaling/projection/"
rc, text, rows = run()
assert rc == 0 and {r[0] for r in rows} == {"B", "C", "C10", "Bp", "C+"} and "(a) inflation  every entry is exactly zero  PASS" in text and "nan" not in text, text[-3000:]
for fam, syst in (("C", dens["syst"]), ("C+", dens["syst"] + dens["C_model"] + dens["C_resp"])):
    Q205 = sum(dens.values())
    got = next(float(r[9]) for r in rows if r[0] == fam and float(r[2]) == 1e-15 and r[3] == "0.500")
    assert abs(got / shape_at(0.5, syst) - 1) < 1e-7, (fam, got, shape_at(0.5, syst))
dens["inflation"], blocks["inflation"], PINS["folder"] = kept
assert run()[2] == whole[2]                                       # with a block that isn't zero nothing depends on the set's name
PINS["folder"] = "x/without-scaling/projection/"
assert run()[2] == whole[2]
PINS["folder"] = kept[2]
# --- C fails after the scan (K5 at rho = 0.5): C+ is left out with it, and only B is a headline family
keep_k0, keep_rate, seen = L.k0_C, L.rate_var, []


def first_k0(*q, **k):
    r = keep_k0(*q, **k)
    seen.append(r)
    return r


L.k0_C = first_k0
L.rate_var = lambda aE, aP, q, v, k0, rho: -1.0 if seen and k0 is seen[0] and rho == 0.5 else keep_rate(aE, aP, q, v, k0, rho)
rc, text, rows = run()
L.k0_C, L.rate_var = keep_k0, keep_rate
assert rc == 1 and "C+ is left out, because C is" in text and {r[0] for r in rows} == {"B", "C", "C10", "Bp"} and "under family B only" in text, (rc, text[-2500:])
# --- C+ fails alone: C stays
seen.clear()
L.k0_C = first_k0
L.rate_var = lambda aE, aP, q, v, k0, rho: -1.0 if len(seen) > 4 and k0 is seen[4] and rho == 0.5 else keep_rate(aE, aP, q, v, k0, rho)
rc, text, rows = run()
L.k0_C, L.rate_var = keep_k0, keep_rate
assert rc == 0 and "C+ is left out" in text and {r[0] for r in rows} == {"B", "C", "C10", "Bp"} and "[B and C]" in text, (rc, text[-2500:])
# --- a failed 1e-6 falls back to 50 digits; a value that is really off stops
keep_quad = L.quad
for off, want in ((1e-5, 0), (1e-2, 2)):
    first = [True]

    def nudged(*q, **k):
        r = keep_quad(*q, **k)
        if first[0]:
            first[0] = False
            (t, rank, res), rest = r[2][0], r[2][1:]
            return r[0], r[1], [(t * (1 + off), rank, res)] + rest
        return r

    L.quad = nudged
    rc, text, rows = run()
    L.quad = keep_quad
    assert rc == want and "with 50 digits" in text, (off, rc, text[-1500:])
# --- the old inputs' path, its fixed anchors switched off
old = {"Q": sum(dens.values()), "cells": idx, "x": f, "stat": dens["C_stat"], "universe": dens["syst"], "c08": dens["C_model"] + dens["C_resp"],
       "C_PL": dens["C_PL5D"] + dens["inflation"]}
e = np.zeros(N)
e[idx] = f
refs = {"er": e, "paper": e * 1.001, "er_pt_edges": np.array(S.OUR_PT), "paper_pt_edges": np.array(S.PUB_PT), "er_pz_edges": np.array(S.PZ), "paper_pz_edges": np.array(S.PZ)}
pack = {}
for name, d_ in (("q.npz", old), ("references.npz", refs)):
    b_ = io.BytesIO()
    np.savez(b_, **d_)
    pack[name] = b_.getvalue()
old_code = Path(S.V1, "rho_scan.py").read_text()
old_code = old_code[:old_code.rstrip().rindex("main()")]
O = {"__name__": "version1", "__file__": str(Path(S.V1, "rho_scan.py"))}
sys.path.insert(0, S.V1)
exec(compile(old_code, "rho_scan.py", "exec"), O)
sys.path.remove(S.V1)
O["RHOS"] = S.RHOS


def along_the_old_path(names, args, folder):
    """One script's main() on the made-up old inputs, its fixed anchors switched off."""
    was = {k: names[k] for k in ("need", "read_verified")}
    names.update(need=lambda ok, msg, gate=None: True, read_verified=lambda path, digest: pack.get(Path(path).name, b""))
    names["shared_fail"].clear(), names["gates_C"].clear()
    folder.mkdir()
    sys.argv = ["x", *args, "--out-tsv", str(folder / "scan.tsv")]
    out = io.StringIO()
    with redirect_stdout(out):
        try:
            names["main"]()
        except SystemExit as err:
            assert err.code == 0, out.getvalue()[-1500:]
    names.update(was)
    (folder / "run.txt").write_text(out.getvalue())


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    along_the_old_path(O, ["--qr", "q.npz", "--release", "r.root"], t / "old")
    along_the_old_path(vars(S), ["--old-2d", "q.npz"], t / "new")
    say = io.StringIO()
    with redirect_stdout(say):
        assert C.main("0", t / "old", t / "old") == 0
        assert C.main("I", t / "old", t / "new") == 0, say.getvalue()[-3000:]            # version 1's own script and this one, on the same made-up inputs
        assert C.main("II", t / "old", t / "old", t / "new") == 0

    def edited(name, change):
        d = t / name
        d.mkdir()
        for n in ("run.txt", "scan.tsv"):
            (d / n).write_text((t / "old" / n).read_text())
        change(d)
        return d

    def cell(row, col, by):
        def change(d):
            ls = (d / "scan.tsv").read_text().splitlines()
            r = ls[row].split("\t")
            r[col] = by(r[col])
            ls[row] = "\t".join(r)
            (d / "scan.tsv").write_text("\n".join(ls) + "\n")
        return change

    def line(a, b):
        def change(d):
            s = (d / "run.txt").read_text()
            assert a in s, a
            (d / "run.txt").write_text(s.replace(a, b, 1))
        return change

    times = lambda f: lambda x: "%.10g" % (float(x) * f)
    sets_line = next(x for x in (t / "old/run.txt").read_text().splitlines() if "JOINT D" in x)
    digit = next(x for x in (t / "old/run.txt").read_text().splitlines() if ": declared " in x)
    first = digit.split("declared ")[1].split()[0]
    cases = [("a T_s by 1e-4", cell(5, 9, times(1.0001)), 1, 0), ("a T_s by 2 %", cell(5, 9, times(1.02)), 1, 1), ("a rank", cell(5, 8, lambda x: str(int(x) - 1)), 1, 1),
             ("a flag", cell(5, 7, lambda x: "0"), 1, 1), ("v by 1e-6", cell(5, 13, times(1 + 1e-6)), 1, 1), ("a residual", cell(5, 11, lambda x: "1.000000e-03"), 1, 0),
             ("a set", line(sets_line, sets_line.replace("rho*", "rho* 9.999")), 1, 1), ("a table by 2 %", line(": declared " + first, ": declared %.2f" % (float(first) * 1.02)), 1, 1),
             ("a control", line("PASS", "FAIL"), 1, 1), ("an achieved error", line("rel Frobenius 1", "rel Frobenius 2"), 1, 0)]
    for i, (what, change, want_one, want_two) in enumerate(cases):
        d = edited(f"case{i}", change)
        with redirect_stdout(io.StringIO()):
            got = C.main("I", d, t / "new"), C.main("II", d, t / "old", t / "new")
        assert got == (want_one, want_two), (what, got)
print("PASS: end to end on made-up numbers; C and C+ at rho = 0.5 agree with explicit algebra; a wrong rho = 0 value stops; wrong, changed or refused blocks remove C and leave B as it was; C+ falls with C; the 50-digit fallback works; version 1's own script and this one print the same on made-up old inputs; compare_old.py finds the changes it must find")
