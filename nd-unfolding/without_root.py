"""Paper bin edges and Stay-Positive refinement for ROOT and table workflows."""

import numpy as np


# ---------------------------------------------------------------------------
# Paper binning (arXiv:2106.16210, Phys. Rev. D 104, 092007)
# ---------------------------------------------------------------------------
PT_EDGES = [0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55,
            0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50]  # GeV/c, 14 bins

PZ_EDGES = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0,
            6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]  # GeV/c, 16 bins


def _make_bkg_classifier(estimator, params, device):
    """Construct a single binary classifier matching omnifold's step-1 backend
    defaults, for the Stay-Positive weight refinement (--bkg-mode
    negweight-refined). Mirrors the estimator dispatch in
    omnifold.OmniFold_helper_functions.omnifold so the refinement lives in the
    same estimator family (and honours --seed via random_state) as the unfold
    it feeds.
    """
    params = dict(params or {})
    if estimator == "exact":
        from sklearn.ensemble import GradientBoostingClassifier
        return GradientBoostingClassifier(**params)
    if estimator == "hist":
        from sklearn.ensemble import HistGradientBoostingClassifier
        d = dict(max_iter=100, max_leaf_nodes=8, learning_rate=0.1)
        return HistGradientBoostingClassifier(**{**d, **params})
    if estimator == "xgb":
        from xgboost import XGBClassifier
        d = dict(n_estimators=100, max_depth=3, learning_rate=0.1,
                 tree_method="hist", device=device)
        return XGBClassifier(**{**d, **params})
    if estimator == "lgbm":
        from lightgbm import LGBMClassifier
        d = dict(n_estimators=100, num_leaves=8, learning_rate=0.1, verbose=-1)
        if device != "cpu":
            d["device"] = "gpu"
        return LGBMClassifier(**{**d, **params})
    raise ValueError(f"negweight-refined: unsupported estimator {estimator!r} "
                     "(use exact/hist/xgb/lgbm)")


def refine_stay_positive(feat, signed_w, estimator="exact", device="cpu",
                         params=None, verbose=False, *, classifier_factory=None):
    """Stay-Positive (arXiv:2505.03724) refinement of a signed-weight sample.

    Given the measured (class-1) sample on the reco manifold with signed
    per-event weights `signed_w` -- data at +1, injected background at
    -w_bkg*pot_scale -- refine to an equivalent NON-NEGATIVE-weight sample that
    preserves the conditional average weight <w|x> = D(x) - B(x) everywhere, so
    OmniFold step-1 targets (D-B)/S with a WELL-POSED positive-weight fit
    instead of relying on the p/(1-p) >= 0 structural floor of the raw signed
    fit (which is ill-posed where B>D locally).

    Method (paper eqs 4-7, specialised to our two-population sample):
      Train a binary classifier g(x) separating positive-weight events (label
      1) from negative-weight events (label 0), each carrying |w| as its sample
      weight. Its population optimum is g*(x) = D(x)/(D(x)+B(x)), so
          2 g*(x) - 1 = (D-B)/(D+B),
      and the refined weight of EVERY event is
          w~_i = |w_i| * (2 g(x_i) - 1),
      which sums to D-B at each x (paper eq 6) and is >= 0 wherever D>=B. Where
      B>D locally the factor 2g-1 < 0; we clip w~ at 0 -- the principled
      unbinned analogue of the binned max(0,.) floor, now applied to a SMOOTH
      learned net/absolute ratio rather than to a per-event artifact of the
      [0,1] probability range.

    Returns (w_refined, g_at_events, frac_clipped).
    """
    feat = np.asarray(feat, dtype=float)
    if feat.ndim == 1:
        feat = feat.reshape(-1, 1)
    signed_w = np.asarray(signed_w, dtype=float)
    labels = (signed_w > 0).astype(int)
    absw = np.abs(signed_w)
    if classifier_factory is None:
        classifier_factory = _make_bkg_classifier
    clf = classifier_factory(estimator, params, device)
    clf.fit(feat, labels, sample_weight=absw)
    g = np.clip(clf.predict_proba(feat)[:, 1], 1e-6, 1.0 - 1e-6)
    factor = 2.0 * g - 1.0
    n_clip = int((factor < 0.0).sum())
    w_ref = absw * np.clip(factor, 0.0, None)
    if verbose:
        print(f"[INFO] Stay-Positive refine: {int(labels.sum())} pos / "
              f"{int((labels == 0).sum())} neg events; g in "
              f"[{g.min():.3f},{g.max():.3f}]; clipped(2g-1<0) {n_clip} events; "
              f"sum(w_refined)={w_ref.sum():.6g} (signed sum "
              f"{signed_w.sum():.6g}).")
    return w_ref, g, n_clip / max(len(signed_w), 1)
