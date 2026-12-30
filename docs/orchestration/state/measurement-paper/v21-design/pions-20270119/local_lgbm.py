"""For tests on machines without scikit-learn: LightGBM's own training call behind the two methods that the loop uses. Never sent."""
import lightgbm as lgb
import numpy as np


class Local:
    def __init__(self, objective, seed):
        self.p = dict(objective=objective, n_estimators=100, num_leaves=8, learning_rate=.1, verbose=-1, random_state=seed)

    def set_params(self, **kw):
        self.p.update(kw)
        return self

    def get_params(self):
        return dict(self.p)

    def fit(self, x, y, sample_weight=None):
        p = {k: v for k, v in self.p.items() if k not in ("n_estimators", "random_state")}
        p.update(seed=self.p["random_state"], min_data_in_leaf=20, min_sum_hessian_in_leaf=1e-3)
        self.b = lgb.train(p, lgb.Dataset(np.asarray(x, float), np.asarray(y, float), weight=sample_weight), self.p["n_estimators"])
        return self

    def predict(self, x):
        return self.b.predict(np.asarray(x, float), num_threads=self.p.get("num_threads", 0))

    def predict_proba(self, x):
        p = self.predict(x)
        return np.column_stack([1 - p, p])


def make_estimators(kind, nvars, seed=None):
    return Local("binary", seed), Local("binary", seed), Local("regression", seed)
