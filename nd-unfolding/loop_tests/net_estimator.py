"""CPU neural estimators for the two classifiers and the regressor in OmniFold."""

import argparse
from contextlib import contextmanager
import math
from threading import Lock
from time import perf_counter, process_time

import numpy as np


_TORCH_THREADS_LOCK = Lock()
_FEATURE_CHUNK = 65_536
_ACTIVATIONS = {"gelu": "GELU", "relu": "ReLU", "silu": "SiLU", "tanh": "Tanh"}


@contextmanager
def _torch_threads(torch, count):
    # The CPU thread setting is process-wide. Serialize changes by this module.
    with _TORCH_THREADS_LOCK:
        previous = torch.get_num_threads()
        if count != previous:
            torch.set_num_threads(count)
        try:
            yield
        finally:
            if count != previous:
                torch.set_num_threads(previous)


def _features(X, n_features=None):
    X = np.asarray(X)
    if X.ndim != 2 or X.shape[1] == 0:
        raise ValueError("X must be a two-dimensional array with at least one column")
    if n_features is not None and X.shape[1] != n_features:
        raise ValueError(f"X must have {n_features} columns, got {X.shape[1]}")
    for start in range(0, len(X), _FEATURE_CHUNK):
        if not np.isfinite(X[start:start + _FEATURE_CHUNK]).all():
            raise ValueError("X must contain only finite values")
    return X


def _vector(values, name, n_rows):
    values = np.asarray(values, dtype=np.float64)
    if values.ndim == 2 and values.shape[1] == 1:
        values = values[:, 0]
    if values.shape != (n_rows,):
        raise ValueError(f"{name} must have one value for each of the {n_rows} rows of X")
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must contain only finite values")
    return values


def _paired_count(X, y):
    """Recognize the loop's second-step layout (the same events in both blocks)."""
    pairs = len(y) // 2
    if not pairs or len(y) % 2 or np.any(y[:pairs] != 0) or np.any(y[pairs:] != 1):
        return 0
    for start in range(0, pairs, _FEATURE_CHUNK):
        stop = min(start + _FEATURE_CHUNK, pairs)
        if not np.array_equal(X[start:stop], X[start + pairs:stop + pairs]):
            return 0
    return pairs


def _split_rows(y, weights, regression, fraction, rng, pairs=0):
    n_units = pairs or len(y)
    rows = rng.permutation(n_units)
    n_train = max(1, n_units - round(fraction * n_units))
    # Reserve a randomly ordered positive-weight row or pair per group.
    # This also works when a class has only one row with positive weight.
    if regression:
        positive = weights[rows] > 0
        if not positive.any():
            raise ValueError("regression needs positive sample weight")
        first = int(positive.argmax())
        rows[0], rows[first] = rows[first], rows[0]
    else:
        for label in (0, 1):
            if pairs:
                eligible = weights[rows + label * pairs] > 0
            else:
                eligible = (y[rows] == label) & (weights[rows] > 0)
            if not eligible.any():
                raise ValueError(f"class {label} has no positive sample weight")
            first = int(eligible.argmax())
            if first >= label:
                rows[label], rows[first] = rows[first], rows[label]
                n_train = max(n_train, label + 1)
    train, validation = rows[:n_train], rows[n_train:]
    if pairs:
        train = np.concatenate((train, train + pairs))
        validation = np.concatenate((validation, validation + pairs))
    # Ignore zero-weight rows in scaling and optimization after choosing the
    # holdout. They can still be predicted on in the usual way.
    if (weights == 0).any():
        train = train[weights[train] > 0]
        validation = validation[weights[validation] > 0]
    return train, validation


def _balanced_weights(weights, y, regression):
    """Return unit-mean weights and the log of each group's original mass."""
    groups = (slice(None),) if regression else (y == 0, y == 1)
    normalized = np.zeros(len(weights), dtype=np.float32)
    log_masses = np.full(len(groups), -np.inf)
    for i, group in enumerate(groups):
        group_weights = weights[group]
        peak = group_weights.max(initial=0.0)
        if peak > 0:
            relative = group_weights / peak
            total = relative.sum()
            log_masses[i] = np.log(peak) + np.log(total)
            normalized[group] = relative * (len(weights) / total)
    present = np.isfinite(log_masses).sum()
    if present > 1:
        normalized /= present
    return normalized, log_masses


def _regression_scale(y, weights, train):
    peak = np.abs(y).max(where=weights > 0, initial=0.0)
    if peak == 0:
        return 1.0
    train_weights = weights[train]
    train_weights /= train_weights.max()
    typical = np.average(np.abs(y[train]) / peak, weights=train_weights)
    # Leave room for squared residuals and weighted batch sums in float32.
    max_scaled = math.sqrt(np.finfo(np.float32).max) / (2 * len(y))
    return max(peak * typical, peak / max_scaled) or peak


def _feature_scaling(X, rows):
    # Work one column at a time and scale before computing moments so large
    # finite columns can be standardized without overflowing their variance.
    magnitude = np.ones(X.shape[1])
    center = np.empty(X.shape[1])
    spread = np.ones(X.shape[1])
    for i in range(X.shape[1]):
        column = X[rows, i].astype(np.float64, copy=False)
        peak = np.abs(column).max()
        if peak > 0:
            magnitude[i] = peak
            column /= peak
        center[i] = column.mean()
        std = column.std()
        if std > 0:
            spread[i] = std
    return magnitude, center, spread


def _scale_chunk(X, scaling):
    magnitude, center, spread = scaling
    with np.errstate(over="ignore"):
        return np.asarray((X / magnitude - center) / spread, dtype=np.float32)


def _make_model(torch, n_features, layer_sizes, activation, seed):
    generator = torch.Generator(device="cpu").manual_seed(seed)
    nn = torch.nn
    nonlinearity = getattr(nn, _ACTIVATIONS[activation])
    layers = []
    widths = (n_features, *layer_sizes, 1)
    for i, (fan_in, fan_out) in enumerate(zip(widths, widths[1:])):
        # Meta construction allocates no random CPU parameters. Initialize the
        # real parameters with the fit's private generator.
        layer = nn.Linear(fan_in, fan_out, device="meta", dtype=torch.float32)
        layer.to_empty(device="cpu")
        bound = 1 / math.sqrt(fan_in)
        nn.init.uniform_(layer.weight, -bound, bound, generator=generator)
        nn.init.uniform_(layer.bias, -bound, bound, generator=generator)
        layers.append(layer)
        if i < len(layer_sizes):
            layers.append(nonlinearity())
    return nn.Sequential(*layers)


def _run_epoch(torch, model, X, y, weights, rows, batch_size, loss_fn, optimizer=None):
    training = optimizer is not None
    model.train(training)
    loss_sum = 0.0
    with torch.set_grad_enabled(training):
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            logits = model(X[batch]).flatten()
            loss = (loss_fn(logits, y[batch], reduction="none") * weights[batch]).mean()
            value = loss.item()
            if not math.isfinite(value):
                phase = "training" if training else "validation"
                raise FloatingPointError(f"non-finite {phase} loss")
            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
            loss_sum += value * len(batch)
    return loss_sum / len(rows)


class NetEstimator:
    """Weighted MLP with a NumPy fit/predict interface and lazy CPU torch import.

    The classifier learns balanced-class log odds and adds the original log
    weight ratio at prediction time. Its ``predict`` returns labels 0 and 1.
    Validation keeps both copies of each event together when the classifier
    receives the loop's matching label-0 and label-1 feature blocks.
    The regressor minimizes weighted squared error and predicts real values.
    Targets are scaled by the training weighted mean absolute target with a
    lower bound for numerical range. Losses are in scaled target units squared.

    ``final_lr`` enables linear interpolation from ``lr`` across the configured
    epochs. ``validation_fraction=0`` selects the best epoch by training loss.
    Epoch numbers are one-based. Loss lists include every executed epoch, with
    NaN validation entries when no positive-weight validation rows are available.

    Fitted statistics are available as ``n_epochs_``, ``best_epoch_``,
    ``train_loss_``, ``validation_loss_``, ``n_parameters_``, ``seconds_``
    for the full fit, and ``epoch_seconds_`` for the individual epochs.
    """

    def __init__(self, regression=False, layer_sizes=(32, 32), activation="silu",
                 epochs=30, batch_size=4096, lr=0.003, final_lr=None,
                 validation_fraction=0.1, patience=6, seed=0, num_threads=1):
        self.regression = regression
        self.layer_sizes = layer_sizes
        self.activation = activation
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.final_lr = final_lr
        self.validation_fraction = validation_fraction
        self.patience = patience
        self.seed = seed
        self.num_threads = num_threads
        self._reset_fit()

    def get_params(self):
        """Return the constructor settings."""
        return {name: getattr(self, name) for name in (
            "regression", "layer_sizes", "activation", "epochs", "batch_size", "lr",
            "final_lr", "validation_fraction", "patience", "seed", "num_threads",
        )}

    def set_params(self, **kwargs):
        """Update settings for the next fit."""
        unknown = kwargs.keys() - self.get_params().keys()
        if unknown:
            raise ValueError(f"unknown estimator setting: {', '.join(sorted(unknown))}")
        for name, value in kwargs.items():
            setattr(self, name, value)
        return self

    def _reset_fit(self):
        self._model = None
        self.n_epochs_ = 0
        self.best_epoch_ = None
        self.train_loss_ = []
        self.validation_loss_ = []
        self.n_parameters_ = 0
        self.seconds_ = 0.0
        self.epoch_seconds_ = []

    def _check_settings(self):
        for name in ("epochs", "batch_size", "patience", "num_threads"):
            value = getattr(self, name)
            if not isinstance(value, (int, np.integer)) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        for width in self.layer_sizes:
            if not isinstance(width, (int, np.integer)) or width < 1:
                raise ValueError("layer sizes must be positive integers")
        if self.activation not in _ACTIVATIONS:
            raise ValueError(f"activation must be one of {', '.join(_ACTIVATIONS)}")
        if not math.isfinite(self.lr) or self.lr <= 0:
            raise ValueError("lr must be finite and positive")
        if self.final_lr is not None and not (0 <= self.final_lr <= self.lr):
            raise ValueError("final_lr must be between zero and lr")
        if not 0 <= self.validation_fraction < 1:
            raise ValueError("validation_fraction must be in [0, 1)")

    def fit(self, X, y, sample_weight=None):
        """Fit from scratch and keep the weights of the best monitored epoch."""
        self._reset_fit()
        start = perf_counter()
        try:
            import torch
        except ImportError as error:
            raise ImportError("NetEstimator.fit requires CPU PyTorch") from error
        self._check_settings()
        X = _features(X)
        n_rows, n_features = X.shape
        if n_rows == 0:
            raise ValueError("fit requires at least one row")
        y = _vector(y, "y", n_rows)
        weights = (np.ones(n_rows) if sample_weight is None
                   else _vector(sample_weight, "sample_weight", n_rows))
        if (weights < 0).any():
            raise ValueError("sample_weight must be nonnegative")
        if not self.regression and not ((y == 0) | (y == 1)).all():
            raise ValueError("classifier labels must be 0 or 1")

        rng = np.random.default_rng(self.seed)
        pairs = _paired_count(X, y) if self.validation_fraction and not self.regression else 0
        train, validation = _split_rows(y, weights, self.regression,
                                        self.validation_fraction, rng, pairs)
        fit_weights = np.zeros(n_rows, dtype=np.float32)
        fit_weights[train], train_masses = _balanced_weights(weights[train], y[train],
                                                             self.regression)
        fit_weights[validation], val_masses = _balanced_weights(
            weights[validation], y[validation], self.regression,
        )
        use_validation = np.isfinite(val_masses).any()
        log_odds_offset = 0.0
        target_scale = 1.0
        if self.regression:
            target_scale = _regression_scale(y, weights, train)
        else:
            log_masses = np.logaddexp(train_masses, val_masses)
            log_odds_offset = log_masses[1] - log_masses[0]

        scaling = _feature_scaling(X, train)
        scaled = np.empty(X.shape, dtype=np.float32)
        for offset in range(0, n_rows, _FEATURE_CHUNK):
            chunk = slice(offset, offset + _FEATURE_CHUNK)
            scaled[chunk] = _scale_chunk(X[chunk], scaling)

        features = torch.from_numpy(scaled)
        scaled_targets = np.zeros(n_rows, dtype=np.float32)
        np.divide(y, target_scale, out=scaled_targets, where=weights > 0)
        targets = torch.from_numpy(scaled_targets)
        fit_weights = torch.from_numpy(fit_weights)
        functions = torch.nn.functional
        loss_fn = (functions.mse_loss if self.regression
                   else functions.binary_cross_entropy_with_logits)
        train_loss, validation_loss, epoch_seconds = [], [], []
        best_loss = math.inf
        best_epoch = 0
        with _torch_threads(torch, self.num_threads):
            model = _make_model(torch, n_features, self.layer_sizes, self.activation, int(self.seed))
            optimizer = torch.optim.Adam(model.parameters(), lr=self.lr)
            for epoch in range(1, self.epochs + 1):
                epoch_start = perf_counter()
                if self.final_lr is not None and self.epochs > 1:
                    fraction = (epoch - 1) / (self.epochs - 1)
                    optimizer.param_groups[0]["lr"] = (
                        (1 - fraction) * self.lr + fraction * self.final_lr
                    )
                rng.shuffle(train)
                train_loss.append(_run_epoch(torch, model, features, targets, fit_weights,
                                             train, self.batch_size, loss_fn, optimizer))
                if not all(torch.isfinite(p).all().item() for p in model.parameters()):
                    raise FloatingPointError("non-finite network parameters after training")
                validation_value = math.nan
                if use_validation:
                    validation_value = _run_epoch(torch, model, features, targets, fit_weights,
                                                  validation, self.batch_size, loss_fn)
                validation_loss.append(validation_value)
                epoch_seconds.append(perf_counter() - epoch_start)
                monitored = validation_value if use_validation else train_loss[-1]
                if monitored < best_loss:
                    best_loss = monitored
                    best_epoch = epoch
                    best_state = {name: value.clone() for name, value in model.state_dict().items()}
                elif epoch - best_epoch >= self.patience:
                    break
            model.load_state_dict(best_state)
            model.eval()

        self._scaling = scaling
        self._n_features = n_features
        self._fitted_regression = self.regression
        self._prediction_batch_size = self.batch_size
        self._prediction_threads = self.num_threads
        self._target_scale = target_scale
        self._log_odds_offset = log_odds_offset
        self.n_epochs_ = len(train_loss)
        self.best_epoch_ = best_epoch
        self.train_loss_ = train_loss
        self.validation_loss_ = validation_loss
        self.n_parameters_ = sum(parameter.numel() for parameter in model.parameters())
        self.seconds_ = perf_counter() - start
        self.epoch_seconds_ = epoch_seconds
        self._model = model
        return self

    def _raw_prediction(self, X):
        if self._model is None:
            raise RuntimeError("fit must succeed before prediction")
        X = _features(X, self._n_features)
        import torch

        result = np.empty(len(X), dtype=np.float64)
        with _torch_threads(torch, self._prediction_threads), torch.inference_mode():
            for start in range(0, len(X), self._prediction_batch_size):
                chunk = slice(start, start + self._prediction_batch_size)
                features = torch.from_numpy(_scale_chunk(X[chunk], self._scaling))
                result[chunk] = self._model(features).flatten().numpy()
        if not np.isfinite(result).all():
            raise FloatingPointError("non-finite network prediction")
        return result

    def predict_proba(self, X):
        """Return float64 probabilities in label order (0, 1)."""
        logits = self._raw_prediction(X)
        if self._fitted_regression:
            raise ValueError("predict_proba is only available for the classifier")
        logits += self._log_odds_offset
        p = np.exp(-np.logaddexp(0.0, -logits))
        return np.column_stack((1.0 - p, p))

    def predict(self, X):
        """Return float64 predictions in input row order."""
        output = self._raw_prediction(X)
        if not self._fitted_regression:
            return (output + self._log_odds_offset >= 0).astype(np.float64)
        with np.errstate(over="ignore"):
            output *= self._target_scale
        if not np.isfinite(output).all():
            raise FloatingPointError("non-finite regression prediction")
        return output


def _benchmark():
    import resource
    import sys

    parser = argparse.ArgumentParser(description="Benchmark NetEstimator on synthetic data.")
    parser.add_argument("--rows", type=int, default=200_000)
    parser.add_argument("--columns", type=int, default=5)
    parser.add_argument("--regression", action="store_true")
    parser.add_argument("--layer-sizes", type=int, nargs="*")
    parser.add_argument("--activation", choices=_ACTIVATIONS)
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--lr", type=float)
    parser.add_argument("--final-lr", type=float)
    parser.add_argument("--validation-fraction", type=float)
    parser.add_argument("--patience", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--num-threads", type=int)
    parser.set_defaults(**NetEstimator().get_params())
    settings = vars(parser.parse_args())
    rows = settings.pop("rows")
    columns = settings.pop("columns")
    if rows < 2 or columns < 1:
        parser.error("rows must be at least two and columns must be positive")
    rng = np.random.default_rng(settings["seed"])
    X = rng.standard_normal((rows, columns), dtype=np.float32)
    if settings["regression"]:
        y = np.sin(X[:, 0]) + 0.2 * rng.standard_normal(rows, dtype=np.float32)
    else:
        y = np.arange(rows) % 2
    weights = rng.uniform(0.5, 2.0, rows)
    estimator = NetEstimator(**settings)
    cpu_start = process_time()
    estimator.fit(X, y, weights)
    fit_cpu_seconds = process_time() - cpu_start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = peak / (1024 ** 2 if sys.platform == "darwin" else 1024)
    print(f"epochs={estimator.n_epochs_} seconds_per_epoch={np.mean(estimator.epoch_seconds_):.3f} "
          f"fit_seconds={estimator.seconds_:.3f} fit_cpu_seconds={fit_cpu_seconds:.3f} "
          f"peak_memory_mib={peak_mib:.1f}")


if __name__ == "__main__":
    _benchmark()
