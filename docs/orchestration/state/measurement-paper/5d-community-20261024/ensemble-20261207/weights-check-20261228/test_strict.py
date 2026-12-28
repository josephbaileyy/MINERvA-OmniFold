"""check_strict.py on results made backwards from the references: they pass, and each planted fault is noticed.
python3 test_strict.py                      on made-up references and comparison files (needs numpy)
STRICT_REFS=<folder> python3 test_strict.py  on the accepted covariance's own references and this folder's comparison files"""
import contextlib, io, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
import check_strict as c

HERE = Path(__file__).resolve().parent
K = json.loads((HERE / "constants.json").read_text())       # the names of the unfoldings and the flux weights
REFS = os.environ.get("STRICT_REFS")
rng = np.random.default_rng(1)
SIZE = {"pt_pz": 12, "pt": 6, "pz": 5, "total": 1, "eavail": 7, "q3": 6, "W": 5, "eavail_q3": 14, "eavail_W": 11, "sixteen": 16}


def made_up():
    """References and comparison files with invented numbers, in the form of the real ones."""
    r, ours = {n: {} for n in c.PINS}, {}
    for name, n in SIZE.items():
        f = rng.uniform(1, 9, n) * 1e-39
        muon, all16 = name in c.MUON, name == "sixteen"
        g = f / (1 + rng.uniform(1e-4, 1e-2, n)) if muon else f
        some = lambda m, size: rng.normal(size=(m, n)) * f * size
        V, A = {}, r["hm_assembly.npz"]
        for t in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
            V[t] = 0
            for q, ms in K["groups"][t].items():
                C = c.band(some(len(ms), .02), K["flux_weights"] if t == "flux" else None)
                if all16:
                    (r["hm_cresp.npz"] if t == "response" else A)[{"response": "C_resp_", "shifted_kinematics": "C_lat_"}.get(t, "C_band_") + q] = C
                elif muon and t in ("flux", "interaction"):
                    r["muon_blocks.npz"][f"{c.MUON[name]}/C_band_{q}"] = C
                V[t] = V[t] + C
            if not all16 and not (muon and t in ("flux", "interaction")):      # only the source's own uncertainty is kept
                V[t] = np.outer(x := np.sqrt(np.diag(V[t])), x)
        X = f + some(len(K["groups"]["statistics"]), .03)
        V["statistics"] = np.cov(X, rowvar=False, ddof=1).reshape(n, n) if all16 or name == "pt_pz" else np.outer(x := .03 * f, x)
        V["normalization"] = .014 ** 2 * np.outer(f, f)
        V["starting_shape"] = (lambda d: d.T @ d)(some(3 if all16 else 1, .04))
        V["run_periods"], V["scaling"] = (c.band(some(5, .02)) for _ in range(2))
        base = sum(m for t, m in V.items() if t != "scaling")
        ours[name] = {"bins": np.sort(rng.choice(n + 3, n, replace=False)), "f": f, "V_total": base + V["scaling"], "V_without_scaling": base,
                      **{f"sigma_{t}": np.sqrt(np.diag(m)) for t, m in V.items()}}
        if muon:
            r["p.npz"][f"{c.MUON[name]}/g"] = g
        if name == "pt_pz":
            r["p.npz"] |= {"M205/X_stat": X, "M205/V_stat": V["statistics"]}
        if all16:
            A |= {"X_stat": X, "C_stat": V["statistics"], "C_normalization": V["normalization"], "C_model_abs": V["starting_shape"]}
            r["hm_cresp.npz"]["C_resp"] = V["response"]
            r["vf_block.npz"] = {"DeltaC_e": V["scaling"], "C_resp_plus_DeltaC_e": V["response"] + V["scaling"],
                                 "C_resp_plus_C_PL5D_plus_DeltaC_e": V["response"] + V["scaling"] + V["run_periods"]}
    return r, ours


if REFS:
    R = {n: dict(np.load(Path(REFS) / n)) for n in c.PINS}
    OURS = {n: dict(np.load(HERE / f"comparison/{n}.npz")) for n in c.NAMES}
else:
    R, OURS = made_up()


def members(C, n, w=None):
    """n rows of deviations whose weighted, mean-centred covariance is C."""
    w = np.full(n, 1 / n) if w is None else np.asarray(w, float) / np.sum(w)
    v, U = np.linalg.eigh(C / np.outer(d := np.sqrt(np.diag(C)) + (np.diag(C) == 0), d))
    r = min(n - 1, len(C))
    v, U = np.clip(v[-r:], 0, None), U[:, -r:]
    Q = np.linalg.qr(np.column_stack([np.sqrt(w), rng.normal(size=(n, r))]))[0][:, 1:]
    return (Q / np.sqrt(w)[:, None]) @ (np.sqrt(v)[:, None] * U.T) * d


def theirs(name):
    o = OURS[name]; b, f, n = o["bins"], o["f"], o["bins"].size
    muon = name in c.MUON
    g = R["p.npz"][f"{c.MUON[name]}/g"] if muon else f
    s = f / g
    X, V = {"central": g}, {}
    a, r = R["hm_assembly.npz"], R["hm_cresp.npz"]
    for t in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        own = t in ("flux", "interaction")
        for i, (q, ms) in enumerate(K["groups"][t].items()):
            if name == "sixteen": C = r["C_resp_" + q] if t == "response" else a[("C_lat_" if t == "shifted_kinematics" else "C_band_") + q]
            elif muon and own: C = R["muon_blocks.npz"][f"{c.MUON[name]}/C_band_{q}"]
            else: C = np.outer(x := o["sigma_" + t] * (i == 0), x)
            D = members(C, len(ms), K["flux_weights"] if t == "flux" else None) / (1 if own else s)
            for m, d in zip(ms, D): X[m] = g + d
            V[t] = V.get(t, 0) + C
    st = R["p.npz"]["M205/X_stat"] / s if name == "pt_pz" else a["X_stat"] if name == "sixteen" else None
    for i, m in enumerate(K["groups"]["statistics"]): X[m] = g if st is None else st[i]
    V["statistics"] = np.outer(o["sigma_statistics"], o["sigma_statistics"]) if st is None else np.cov(st * s, rowvar=False, ddof=1)
    V["normalization"] = .014 ** 2 * np.outer(f, f)
    V["starting_shape"] = a["C_model_abs"] if name == "sixteen" else np.outer(o["sigma_starting_shape"], o["sigma_starting_shape"])
    V["run_periods"] = o["V_without_scaling"] - sum(V.values())
    V["scaling"] = o["V_total"] - o["V_without_scaling"]
    for m in (K["groups"]["shape_reference"], *K["groups"]["starting_shape"], *(f"{p}_{q}" for p in ("period", "truth") for q in K["period_exposure"])): X[m] = g
    N = b.max() + 2
    big = lambda M: (lambda Z: (Z.__setitem__(np.ix_(b, b), M), Z)[1])(np.full((N, N), np.nan))
    wide = lambda x: (lambda Z: (Z.__setitem__((..., b), x), Z)[1])(np.full((*np.shape(x)[:-1], N), np.nan))
    names = sorted(X)
    return {"f": wide(f), "V_total": big(o["V_total"]), "V_without_scaling": big(o["V_without_scaling"]), **{f"V_{t}": big(M) for t, M in V.items()},
            "names": np.array(names), "X": wide(np.array([X[m] for m in names]))}, o


def judged(name, z, o):
    k = c.Check(); c.one(name, z, K, o, R, k); return k


def planted(name, z, o):
    i = {n: j for j, n in enumerate(z["names"])}; b = o["bins"]
    def copy(**new): return {**z, **new}
    def x(change): X = z["X"].copy(); change(X); return copy(X=X)
    swap = lambda p, q: x(lambda X: X.__setitem__([i[p], i[q]], X[[i[q], i[p]]]))
    up = lambda key, d: copy(**{key: z[key] * (1 + d)})
    yield "central value 1e-9 higher", up("f", 1e-9)
    yield "total 1e-7 higher", up("V_total", 1e-7)
    yield "scaling left out", copy(V_total=z["V_without_scaling"])
    yield "total without the scaling 1e-7 higher", up("V_without_scaling", 1e-7)
    yield "normalization 1e-6 higher", up("V_normalization", 1e-6)                  # too little for E
    for t in ("statistics", "flux", "interaction", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling"):
        yield f"{t} left out", up(f"V_{t}", -1)
    yield "flux and one interaction unfolding swapped", swap("Flux_3", K["groups"]["interaction"]["MaRES"][0])
    if name in c.MUON or name == "sixteen":
        p, q = [ms for ms in K["groups"]["interaction"].values() if len(ms) == 2][:2]
        yield "two sources of the interaction swapped", x(lambda X: X.__setitem__([i[m] for m in (*p, *q)], X[[i[m] for m in (*q, *p)]]))      # their sum stays
    if name in ("pt_pz", "sixteen"):
        yield "two replicas swapped", swap("stat_5", "stat_6")
        yield "one replica 1e-9 higher", x(lambda X: X.__setitem__(i["stat_7"], X[i["stat_7"]] * (1 + 1e-9)))
    if name in c.MUON and np.abs(o["f"] / z["X"][i["central"]][b] - 1).max() > 1e-6:
        yield "the 2,801 events left out", copy(f=z["X"][i["central"]])
    yield "an uncertainty that isn't a number", copy(V_response=np.full_like(z["V_response"], np.nan))


class Test(unittest.TestCase):
    def test_right_results_pass_and_each_fault_is_noticed(self):
        whole, count = c.Check(), 0
        for name in c.NAMES:
            z, o = theirs(name)
            with self.subTest(name):
                self.assertEqual(judged(name, z, o).bad, [])
            c.one(name, z, K, o, R, whole)
            for what, y in planted(name, z, o):
                count += 1
                with self.subTest(name, fault=what):
                    self.assertTrue(judged(name, y, o).bad)
        self.assertGreaterEqual(count, 150)
        self.assertEqual(set(whole.worst), set(c.LIMIT))
        if REFS:
            c.report(whole)
            print(f"{count} faults")

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for d in ("theirs", "ours", "refs"):
                (t / d).mkdir()
            for n in c.NAMES:
                np.savez(t / f"theirs/{n}.npz", **theirs(n)[0])
                np.savez(t / f"ours/{n}.npz", **OURS[n])
            for n in c.PINS:
                np.savez(t / "refs" / n, **R[n])
            pins = {"PINS": {n: c.sha((t / "refs" / n).read_bytes()) for n in c.PINS}, "COMPARISON": c.sha(c.listing(t / "ours"))}

            def go(constants=HERE / "constants.json"):
                said = io.StringIO()
                with contextlib.redirect_stdout(said), mock.patch.multiple(c, **pins):
                    return c.main(t / "theirs", constants, t / "ours", t / "refs"), said.getvalue().splitlines()[-1]

            def refused(words, p, constants=HERE / "constants.json"):
                old = p.read_bytes()
                p.write_bytes(old + b" ")
                with self.assertRaises(SystemExit) as e:
                    go(constants)
                self.assertIn(words, str(e.exception))
                p.write_bytes(old)

            self.assertEqual(go(), (0, "ALL WITHIN THE LIMITS"))
            (t / "k.json").write_bytes((HERE / "constants.json").read_bytes())
            refused("constants.json isn't the one", t / "k.json", t / "k.json")
            refused("the comparison files aren't those", t / "ours/W.npz")
            for n in c.PINS:
                refused(f"{n} isn't the accepted one", t / "refs" / n)
            z = dict(np.load(t / "theirs/W.npz"))
            keep = z["names"] != "stat_9"
            np.savez(t / "theirs/W.npz", **{**z, "names": z["names"][keep], "X": z["X"][keep]})
            with mock.patch.object(c, "one"):                     # so that only the count is judged
                self.assertEqual(go(), (1, "W: not 2,204 unfoldings"))

    def test_too_few_numbers_fail(self):
        k = c.Check()
        k("C", "enough", [0.0, 0.0], 2)
        self.assertEqual(k.bad, [])
        for d, need in (([0.0], 2), ([], 1), ([np.nan], 1)):
            k = c.Check()
            k("C", "too few, or no number", d, need)
            self.assertEqual(len(k.bad), 1)

    def test_the_sums_are_those_of_this_folder(self):
        self.assertEqual(c.sha((HERE / "constants.json").read_bytes()), c.CONSTANTS)
        self.assertEqual(c.sha(c.listing(HERE / "comparison")), c.COMPARISON)


if __name__ == "__main__":
    unittest.main()
