"""Tests of gradient_control.py on made-up events. The fits are made here, by a Newton solver of this file's own on the full matrix of 681 functions
(scipy's B-splines), so the control and what it controls share no formula. Each planted fault goes into ONE fit; the fits after it are right again and use
the faulty result. So exactly that fit's gradient has to be too large, and no other.

A wrong sign: with the sign of one side's sum turned round, the loss of these fits has no minimum (the constant runs away), so no such fit could ever be
stored. The sign faults planted in fits are those with a solution: the penalty's sign for three of the single functions, and the factor turned upside
down. The sign of each single sum is turned round in the control itself (MUTANTS); there the right fits have to fail.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.interpolate import BSpline

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gradient_control as gc  # noqa: E402

LAMBDA = 1e-6
FAULTY = 1e-9       # and in a fit with a planted fault, by its own wrong formula; the control must find at least 100 times that
ALONE = ("no penalty", "not normalized", "penalty's sign")      # so few events don't hold such a fit: its factors are extreme, and nothing is fitted after it
SOLVED = 2e-11      # what this file's own solver must reach, in every fit; right fits must then stay below the control's limit


def matrix(values, points, undefined=0):
    v, cols = np.array(values, float), []
    for c in range(5):
        x = np.where(np.isnan(v[:, c]), points[c][undefined], v[:, c])
        x = np.clip(x, points[c][0], points[c][-1])
        cols.append(BSpline.design_matrix(x, np.r_[[points[c][0]] * 3, points[c], [points[c][-1]] * 3], 3).toarray())
    pairs = [cols[i][:, p] * cols[j][:, q] for i in range(5) for j in range(i + 1, 5) for p in range(8) for q in range(8)]
    return np.column_stack(pairs + [c[:, p] for c in cols for p in range(8)] + [np.ones(len(v))])


def newton(value, slope, bend, c, pen, reach=None):
    """Minimum of value(c); slope and bend are its first and second derivatives. Halved steps, then the point with the smallest slope."""
    best, small = c, np.inf
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(100):
            g = slope(c)
            if np.abs(g).max() < small:
                best, small, since = c, np.abs(g).max(), 0
            else:
                since += 1
            if small < 1e-13 or (since > 4 and small < 1e-7):
                break
            step, v = np.linalg.solve(bend(c) + np.diag(np.where(np.abs(pen) < 1e-10, 1e-10, pen)), g), value(c)
            h = next((h for h in range(40) if value(c - step / 2 ** h) <= v + 1e-12 * abs(v)), None)
            if h is None:
                break
            c = c - step / 2 ** h
    assert small < (reach or SOLVED), small
    return best


def pens(fault, total=1.0):
    p = np.full(681, LAMBDA)
    p[680] = 0
    return {"no penalty": 0 * p, "penalty twice": 2 * p, "constant penalized": np.full(681, LAMBDA),
            "penalty's sign": p * np.where((np.arange(681) // 3 == 214), -1, 1),
            "not normalized": p / total}.get(fault, p)                 # the plain sum plus the penalty has the same minimum as this


def logistic(X0, b, X1, a, c, fault=None):
    W, s = b.sum() if fault == "one side's norm" else a.sum() + b.sum(), lambda f: 1 / (1 + np.exp(-f))
    p = pens(fault, W)
    val = lambda c: (a @ np.logaddexp(0, -X1 @ c) + b @ np.logaddexp(0, X0 @ c)) / W + p @ c ** 2 / 2
    slo = lambda c: (-X1.T @ (a * s(-X1 @ c)) + X0.T @ (b * s(X0 @ c))) / W + p * c
    ben = lambda c: ((X1.T * (a * s(X1 @ c) * s(-X1 @ c))) @ X1 + (X0.T * (b * s(X0 @ c) * s(-X0 @ c))) @ X0) / W
    if fault == "penalty's sign":
        return stationary(slo, ben, logistic(X0, b, X1, a, c), p)
    return newton(val, slo, ben, c, p, FAULTY if fault else None)


def poisson(X, t, c, fault=None, w=None):
    w = np.ones(len(X)) if w is None else w
    N, p = w.sum(), pens(fault)
    val = lambda c: w @ (np.exp(X @ c) - t * (X @ c)) / N + p @ c ** 2 / 2
    slo = lambda c: X.T @ (w * (np.exp(X @ c) - t)) / N + p * c
    ben = lambda c: (X.T * (w * np.exp(X @ c))) @ X / N
    if fault == "penalty's sign":
        return stationary(slo, ben, poisson(X, t, c), p)
    return newton(val, slo, ben, c, p, FAULTY if fault else None)


def stationary(slope, bend, c, p):
    """Where the slope is zero, near c; with a negative penalty that is no minimum."""
    for _ in range(60):
        if np.abs(slope(c)).max() < 1e-12:
            break
        c = c - np.linalg.solve(bend(c) + np.diag(p), slope(c))
    assert np.abs(slope(c)).max() < FAULTY, np.abs(slope(c)).max()
    return c


def events(seed=1, n=2600, m=1500):
    g = np.random.default_rng(seed)
    gen = g.gamma(3.0, 1.0, (n, 5)).astype(np.float32)
    reco = (gen * g.normal(1, 0.15, (n, 5))).astype(np.float32)
    gen[g.choice(n, 25, replace=False), 3] = np.nan
    gen[g.choice(n, 25, replace=False), 4] = np.nan
    a = dict(MCgen=gen, MCreco=reco, pass_truth=g.random(n) < 0.95, pass_reco=g.random(n) < 0.7, w_truth=g.uniform(0.5, 1.5, n).astype(np.float32),
             w_reco=g.uniform(0.4, 1.4, n).astype(np.float32), measured=(g.gamma(3.3, 0.97, (m, 5))).astype(np.float32),
             measured_weights=g.uniform(0.8, 1.2, m).astype(np.float32), r=g.uniform(0.7, 1.3, n))
    hidden = ~(a["pass_truth"] & a["pass_reco"])
    a["MCreco"][hidden] = -9999                                      # must never be looked at
    q = lambda v: np.array([[float(f"{x:.4g}") for x in np.nanquantile(v[:, c], (0.001, .2, .4, .6, .8, .999))] for c in range(5)])
    return a, {"reco": q(reco[~hidden]), "truth": q(gen[a["pass_truth"]])}


def loop(a, k, iterations=2, fault=None, where=None, keep=None):
    """The loop's fits by the rules' text; ``fault`` acts in the fit ``where`` alone. ``keep`` holds what the second iteration
    starts from: a fault is planted in the second one only, so the first needs one fit for all faults."""
    keep = {} if keep is None else keep
    u = a["pass_truth"]
    d, wt = a["pass_reco"][u], a["w_truth"][u].astype(float)
    wr = a["w_reco"][u][d].astype(float)
    gen, reco = a["MCgen"][u], a["MCreco"][u][d]
    if not keep:
        keep["X"] = matrix(gen, k["truth"]), matrix(reco, k["reco"]), matrix(a["measured"], k["reco"])
    (T, R, D), wd = keep["X"], a["measured_weights"].astype(float)
    push, c, F1_old = keep.get("state", (np.ones(u.sum()), [np.zeros(681)] * 3, None))
    out = [] if "state" not in keep else list(c)
    for i in range(1 if "state" not in keep else 2, iterations + 1):
        on = lambda f: fault if where == f"{i}/{f}" else None
        h = on("first")
        b, X0, X1 = push[d] * wr, R, D
        if h == "no push": b = wr
        if h == "true weight": b = push[d] * wt[d]
        if h == "sides swapped": c1 = logistic(X1, wd, X0, b, c[0], h)
        elif h == "true points": c1 = logistic(matrix(reco, k["truth"]), b, matrix(a["measured"], k["truth"]), wd, c[0], h)
        elif h == "one event's weight": b = b.copy(); b[7] *= 1.01; c1 = logistic(X0, b, X1, wd, c[0], h)
        elif h == "data unweighted": c1 = logistic(X0, b, X1, np.ones_like(wd), c[0], h)
        else: c1 = logistic(X0, b, X1, wd, c[0], h)
        zero = np.zeros(681)
        if h in ALONE: return out + [c1, zero, zero]
        t = np.exp(R @ c1)
        h = on("missed")
        w = {"weighted": wt[d]}.get(h)
        target = t * push[d] if h == "target with push" else F1_old if h == "old target" else 1 / t if h == "factor upside down" else t
        X = matrix(gen[d], k["truth"], undefined=-1) if h == "undefined at the upper end" else T[d]
        c2 = poisson(X, target, c[1], h, w)
        if h in ALONE: return out + [c2 if q else c1 for q in (0, 1)] + [zero]
        F = np.exp(T @ c2); learned = F.copy(); F[d] = t
        h = on("last")
        new = push * F * wt
        X, c0 = T, c[2]
        if h == "no push": new = F * wt
        if h == "missed fit for all": new = push * learned * wt
        if h == "detected only": new = np.where(d, new, wt)
        if h == "reco weight": new = push * F * a["w_reco"][u]
        if h == "undefined at the upper end": X = matrix(gen, k["truth"], undefined=-1)
        if h == "undefined left out":
            ok = np.isfinite(gen).all(1)
            c3 = logistic(T[ok], wt[ok], T[ok], new[ok], c0, h)
        elif h == "sides swapped": c3 = logistic(T, new, T, wt, c0, h)
        else: c3 = logistic(X, wt, X, new, c0, h)
        if h == "columns swapped": c3 = np.r_[c3[64:128], c3[:64], c3[128:]]
        if h == "block turned": c3 = np.r_[c3[:64].reshape(8, 8).T.ravel(), c3[64:]]
        if h == "single precision": c3 = c3.astype(np.float32).astype(float)
        push, c, F1_old = np.exp(T @ c3), [c1, c2, c3], t
        out += c
        if i == 1: keep["state"] = push, c, F1_old
    return out


FAULTS = {
    "first": ["penalty's sign", "no penalty", "one event's weight", "no push", "true weight", "penalty twice", "constant penalized", "not normalized",
              "one side's norm", "sides swapped", "true points", "data unweighted"],
    "missed": ["penalty's sign", "no penalty", "weighted", "factor upside down", "target with push", "old target", "constant penalized",
            "undefined at the upper end"],
    "last": ["penalty's sign", "no penalty", "sides swapped", "no push", "reco weight", "missed fit for all", "detected only", "constant penalized",
            "undefined left out",
             "undefined at the upper end", "columns swapped", "block turned", "single precision"],
}


class Gradients(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.k = events()
        cls.keep = {}
        cls.c = loop(cls.a, cls.k, keep=cls.keep)

    def top(self, coef, a=None):
        return np.abs(gc.gradients(a or self.a, self.k, coef)).max(axis=1)

    def test_right_fits_pass(self):
        top = self.top(self.c)
        self.assertTrue((top < 2 * SOLVED).all(), top)
        self.assertGreater(min(np.abs(c).max() for c in self.c), 1e-2)           # not trivially zero

    def test_chunks_change_nothing(self):
        old = gc.CHUNK
        try:
            gc.CHUNK = 311
            self.assertTrue((self.top(self.c) < 2 * SOLVED).all())
        finally:
            gc.CHUNK = old

    def test_gradient_is_the_slope_of_the_loss(self):
        """Away from the solution, against numerical slopes of the loss written out here."""
        g = np.random.default_rng(3)
        coef = [c + g.normal(0, 0.05, 681) for c in self.c]
        G, a, k, u = gc.gradients(self.a, self.k, coef), self.a, self.k, self.a["pass_truth"]
        d, wt = a["pass_reco"][u], a["w_truth"][u].astype(float)
        T, R, D = matrix(a["MCgen"][u], k["truth"]), matrix(a["MCreco"][u][d], k["reco"]), matrix(a["measured"], k["reco"])
        push = np.exp(T @ coef[2]); t = np.exp(R @ coef[3]); F = np.exp(T @ coef[4]); F[d] = t
        b, wd, new = push[d] * a["w_reco"][u][d], a["measured_weights"].astype(float), push * F * wt
        pen = lambda c: LAMBDA / 2 * (c[:680] @ c[:680])
        ln = np.logaddexp
        loss = [lambda c: (wd @ ln(0, -D @ c) + b @ ln(0, R @ c)) / (wd.sum() + b.sum()) + pen(c),
                lambda c: np.mean(np.exp(T[d] @ c) - t * (T[d] @ c)) + pen(c),
                lambda c: (new @ ln(0, -T @ c) + wt @ ln(0, T @ c)) / (new.sum() + wt.sum()) + pen(c)]
        for q in range(3):
            for _ in range(5):
                v = g.normal(size=681)
                num = (loss[q](coef[3 + q] + 1e-5 * v) - loss[q](coef[3 + q] - 1e-5 * v)) / 2e-5
                self.assertLess(abs(num - G[3 + q] @ v), 1e-6 * max(1, abs(num)))

    def test_extra_fit(self):
        u = self.a["pass_truth"]
        T, w = matrix(self.a["MCgen"][u], self.k["truth"]), self.a["w_truth"][u].astype(float)
        c = logistic(T, w, T, w * self.a["r"][u], np.zeros(681))
        self.assertLess(np.abs(gc.extra_gradient(self.a, self.k, c)).max(), 2 * SOLVED)
        c = logistic(T, w, T, w / self.a["r"][u], np.zeros(681))
        self.assertGreater(np.abs(gc.extra_gradient(self.a, self.k, c)).max(), 1e-6)

    def test_refused(self):
        for name, change in (("w_truth", lambda x: np.where(np.arange(x.size) == 5, -0.1, x)), ("w_reco", lambda x: np.where(np.arange(x.size) == 5,
                             np.nan, x)),
                             ("measured", lambda x: np.where(np.arange(len(x))[:, None] == 5, -9999, x)), ("pass_reco", lambda x: x.astype(int)),
                             ("measured", lambda x: np.where(np.arange(len(x))[:, None] == 5, np.nan, x)), ("MCgen", lambda x: np.where([[1, 0, 0, 0,
                              0]], np.nan, x))):
            with self.subTest(name), self.assertRaises(SystemExit):
                gc.gradients({**self.a, name: change(self.a[name])}, self.k, self.c)
        p = self.k["reco"].copy(); p[2, 3] = p[2, 2]
        with self.assertRaises(SystemExit):
            gc.points_of({"reco": p.tolist(), "truth": self.k["truth"].tolist()})


MUTANTS = {
    "data term's sign": ("total[q] -= moments(B, w", "total[q] += moments(B, w"),
    "simulation term's sign": ("b * share(f))\n            norm[q] += b.sum()", "-b * share(f))\n            norm[q] += b.sum()"),
    "target's sign": ("F[d] - t)", "F[d] + t)"),
    "new weights' sign": ("w * share(f) - new * share(-f))\n            norm[q + 2]", "w * share(f) + new * share(-f))\n            norm[q + 2]"),
    "penalty's sign": ("+ PENALTY * c", "- PENALTY * c"),
    "no penalty": ("+ PENALTY * c", "+ 0 * c"),
    "constant penalized": ("    g[680] = total[680] / norm ", "    pass "),
    "push never set": ("push = np.exp(f)", "push = push"),
    "missed fit for detected events": ("            F[d] = t\n", ""),
    "upper end in the wrong interval": ('side="right") - 1, 0, 4)', 'side="right") - 1, 0, 5)'),
    "undefined at the upper end": ("= points[c][0]", "= points[c][-1]"),
    "pass_truth ignored": ("rows = np.flatnonzero(use)", "rows = np.arange(n)[use | seen]"),
}


def fault_test(fit, fault):
    def test(self):
        lab = f"2/{fit}"
        top = self.top(loop(self.a, self.k, 2, fault, lab, self.keep))
        for name, v in zip(gc.labels(2), top):
            if name == lab:
                self.assertGreater(v, 10 * gc.LIMIT if fault == "single precision" else 100 * FAULTY, name)
                if fault in ALONE: break
            else: self.assertLess(v, 2 * SOLVED, name)
    return test


class Base(unittest.TestCase):
    setUpClass, top = Gradients.__dict__["setUpClass"], Gradients.top


class FirstFaults(Base):
    pass


class MissedFaults(Base):
    pass


class LastFaults(Base):
    pass


class MoreLastFaults(Base):
    pass


FAULT_CLASS = {"first": FirstFaults, "missed": MissedFaults, "last": LastFaults}
for _f, _l in FAULTS.items():
    for _x in _l:
        setattr(MoreLastFaults if _f == "last" and _l.index(_x) % 2 else FAULT_CLASS[_f], f"test_fault_{_f}_{_x}".replace(" ", "_").replace("'", ""),
                fault_test(_f, _x))


def mutant_test(name):
    def test(self):
        old, new = MUTANTS[name]
        src = Path(gc.__file__).read_text()
        self.assertEqual(src.count(old), 1)
        scope = {"__name__": "mutant"}
        exec(compile(src.replace(old, new), name, "exec"), scope)
        try:
            top = np.abs(scope["gradients"](self.a, self.k, self.c)).max()
        except (SystemExit, IndexError):
            return                                                       # stopped is noticed, too
        self.assertFalse(top < 10 * gc.LIMIT, top)
    return test


for _x in MUTANTS:
    setattr(Gradients, f"test_mutant_{_x}".replace(" ", "_").replace("'", ""), mutant_test(_x))


class Files(unittest.TestCase):
    """The whole program on a made-up run folder: ten runs share one event sample."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.run_dir = r = Path(cls.tmp.name)
        (r / "products").mkdir()
        a, k = events(5)
        c = loop(a, k, 5)
        g = gc.gradients(a, k, c)
        (r / "knots.json").write_text(json.dumps({s: v.tolist() for s, v in k.items()} | {"events_sha256": "0", "knots_sha256": "0"}))
        cls.fits = [{"fit": l, "coefficients": x.tolist(), "gradient": y.tolist()} for l, x, y in zip(gc.labels(5), c, g)]
        for n in gc.RUNS:
            p = r / "products" / f"{n}.audit.npz"
            np.savez(p, **a, only_for_its_own_sum=np.array(n))
            cls.product(n, {"sf": {"audit_sha256": gc.sha_of(p), "fits": cls.fits}})
        u = a["pass_truth"]
        T, w = matrix(a["MCgen"][u], k["truth"]), a["w_truth"][u].astype(float)
        x = logistic(T, w, T, w * a["r"][u], np.zeros(681)).tolist()
        for t in ("q3", "gibuu"):
            cls.product(f"sf_true_last_{t}", {"audit_sha256": gc.sha_of(r / "products" / f"sf_smooth_{t}_s997000.audit.npz"),
                                              "fit": {"coefficients": x, "gradient": [0.0] * 681}})

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def product(cls, name, meta):
        np.savez(cls.run_dir / "products" / f"{name}.npz", meta=np.array(json.dumps(meta)))

    def go(self):
        out = self.run_dir / f"out{len(list(self.run_dir.glob('out*')))}.json"
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            rc = gc.main(["--run", str(self.run_dir), "--out", str(out)])
        return rc, json.loads(out.read_text()), s.getvalue()

    def test_whole(self):
        rc, doc, text = self.go()
        self.assertEqual((rc, set(doc), doc["schema"], len(doc["max_abs_gradient"]), len(doc["product_sha256"])),
                         (0, {"schema", "product_sha256", "max_abs_gradient"}, "smooth-gradient/1", 152, 12))
        self.assertIn("sf_smooth_gibuu_s997000/1/first", doc["max_abs_gradient"])
        self.assertIn("sf_true_last_q3", doc["max_abs_gradient"])
        self.assertEqual(doc["product_sha256"]["sf_true_last_q3"], gc.sha_of(self.run_dir / "products/sf_true_last_q3.npz"))
        self.assertIn("152 gradients, 0 not below", text)

    def test_extra_fit_on_other_events(self):
        p = self.run_dir / "products" / "sf_true_last_q3.npz"
        good = p.read_bytes()
        try:
            self.product("sf_true_last_q3", {**gc.meta_of(p)[0], "audit_sha256": gc.sha_of(self.run_dir / "products/sf_smooth_q3_s997001.audit.npz")})
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                gc.main(["--run", str(self.run_dir), "--out", str(self.run_dir / "never.json")])
        finally:
            p.write_bytes(good)

    def test_one_bad_fit_and_bad_files(self):
        n = gc.RUNS[3]
        p = self.run_dir / "products" / f"{n}.npz"
        good, sha = p.read_bytes(), gc.sha_of(self.run_dir / "products" / f"{n}.audit.npz")
        try:
            fits = json.loads(json.dumps(self.fits)); fits[14]["coefficients"][100] += 1e-5
            self.product(n, {"sf": {"audit_sha256": sha, "fits": fits}})
            rc, doc, text = self.go()
            self.assertEqual((rc, [k for k, v in doc["max_abs_gradient"].items() if v >= 1e-10]), (3, [f"{n}/5/last"]))
            self.assertIn("FAILED", text)
            for meta in ({"sf": {"audit_sha256": "0" * 64, "fits": self.fits}}, {"sf": {"audit_sha256": sha, "fits": self.fits[:14]}},
                         {"sf": {"audit_sha256": sha, "fits": self.fits[1:] + self.fits[:1]}}, {"sf": {"fits": self.fits}}):
                self.product(n, meta)
                with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                    gc.main(["--run", str(self.run_dir), "--out", str(self.run_dir / "never.json")])
                self.assertFalse((self.run_dir / "never.json").exists())
        finally:
            p.write_bytes(good)


if __name__ == "__main__":
    unittest.main()
