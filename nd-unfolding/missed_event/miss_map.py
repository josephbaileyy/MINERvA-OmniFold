#!/usr/bin/env python3
"""Match the signal and truth lists in the saved 5D simulation weight bank."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO
from zipfile import BadZipFile

import numpy as np

ND = Path(__file__).resolve().parents[1]
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))
from s1_assemble import N_CELLS, fine_map  # noqa: E402
from s5p_stage1_inspect import AXES, FINE  # noqa: E402

MANIFEST_SHA256 = "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"
H2_DEFINITION = ND / "pv-ladder" / "readouts" / "h2_definition.json"
PLAYLIST_ROWS = {
    "1A": 2_682_267, "1B": 721_082, "1C": 1_376_832, "1D": 4_003_632,
    "1E": 3_350_021, "1F": 4_660_210, "1G": 3_922_748, "1L": 383_848,
    "1M": 5_917_406, "1N": 3_416_266, "1O": 1_042_088, "1P": 1_372_703,
}
EXPECTED_MISSED = 8_999_007
EXPECTED_VARIATIONS = 167
CENTRAL = "EtaNCEL_0"
TRUTH_KEYS = ("td_pt", "td_pz", "td_ea", "td_q3", "td_w")
WEIGHT_RTOL = 2.4e-7
COMPLETENESS_TOL = 1e-6
CHUNK_ROWS = 1_048_576


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def load_manifest(path: Path) -> tuple[dict[str, str], list[str]]:
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, "manifest sha256 mismatch")
    listing = {}
    for row in json.loads(raw)["inputs"]:
        if not row["name"].startswith("bank_v2/"):
            continue
        name = row["name"].removeprefix("bank_v2/")
        require(re.fullmatch(r"[A-Za-z0-9_]+\.(npy|npz)", name) is not None,
                f"invalid bank filename {name!r}")
        require(name not in listing, f"duplicate manifest entry for {name}")
        require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                f"invalid sha256 for {name}")
        listing[name] = row["sha256"]
    variations = sorted(name.removesuffix("_wt.npy") for name in listing if name.endswith("_wt.npy"))
    require(len(variations) == EXPECTED_VARIATIONS,
            f"expected {EXPECTED_VARIATIONS} variations, found {len(variations)}")
    require({"cv.npz", f"{CENTRAL}_wt.npy"} <= listing.keys(), "manifest lacks cv.npz or central weights")
    require({name for name in listing if name.endswith("_tdw.npy")}
            == {f"{tag}_tdw.npy" for tag in variations}, "manifest weight pairs do not match")
    return listing, variations


@contextmanager
def open_verified(path: Path, expected: str) -> Iterator[BinaryIO]:
    resolved = path.resolve()
    if not resolved.is_relative_to(path.parent.resolve()) or not resolved.is_file():
        raise ValueError(f"{path.name}: expected a regular file within the bank")
    with resolved.open("rb") as source:
        require(hashlib.file_digest(source, "sha256").hexdigest() == expected,
                f"{path.name}: sha256 mismatch")
        source.seek(0)
        yield source


def float32_array(value: np.ndarray, shape: tuple[int, ...], name: str) -> np.ndarray:
    require(value.shape == shape, f"{name}: expected shape {shape}, got {value.shape}")
    require(value.dtype.kind == "f" and value.dtype.itemsize == 4, f"{name}: expected float32")
    return value


def load_cv(source: BinaryIO, rows: int) -> tuple[np.ndarray, tuple[np.ndarray, ...], np.ndarray, list[np.ndarray]]:
    with np.load(source, allow_pickle=False) as cv:
        signal = float32_array(cv["MCgen"], (rows, len(AXES)), "MCgen")
        truth = tuple(float32_array(cv[key], (rows,), key) for key in TRUTH_KEYS)
        passed = cv["pass_reco"]
        for name, flag in (("pass_reco", passed), ("pass_truth", cv["pass_truth"])):
            require(flag.shape == (rows,) and flag.dtype == np.bool_, f"{name}: expected {rows} booleans")
            if name == "pass_truth":
                require(flag.all(), "pass_truth: all signal rows must belong to the truth list")
        edges = [cv[f"edges_{i}"] for i in range(len(AXES))]
    for axis, edge in zip(AXES, edges):
        require(edge.dtype.kind == "f" and np.array_equal(edge, np.asarray(FINE[axis], dtype=edge.dtype)),
                f"grid edges for {axis} differ from the H2 fine grid")
    return signal, truth, passed, edges


def slices(counts: dict[str, int]) -> dict[str, slice]:
    blocks = {}
    start = 0
    for playlist, count in counts.items():
        blocks[playlist] = slice(start, start + count)
        start += count
    return blocks


def raw_bits(column: np.ndarray) -> np.ndarray:
    return column.view(np.dtype(f"{column.dtype.byteorder}u4"))


def duplicate_rows(keys: tuple[np.ndarray, ...], order: np.ndarray) -> int:
    if order.size < 2:
        return 0
    adjacent_equal = np.ones(order.size - 1, dtype=bool)
    for key in keys:
        adjacent_equal &= key[order[:-1]] == key[order[1:]]
    # Each run of k equal keys contributes k-1 adjacent pairs and one run start.
    starts = np.count_nonzero(adjacent_equal[1:] & ~adjacent_equal[:-1])
    return int(np.count_nonzero(adjacent_equal) + starts + adjacent_equal[0])


def match_rows(signal: np.ndarray, truth: tuple[np.ndarray, ...],
               blocks: dict[str, slice], pool: ThreadPoolExecutor) -> np.ndarray:
    truth_row = np.empty(len(signal), dtype=np.int32)

    def match_block(block: slice) -> tuple[int, int, bool]:
        signal_keys = tuple(raw_bits(col) for col in signal[block].T)
        truth_keys = tuple(raw_bits(col[block]) for col in truth)
        signal_order = np.lexsort(signal_keys[::-1])
        truth_order = np.lexsort(truth_keys[::-1])
        signal_duplicates = duplicate_rows(signal_keys, signal_order)
        truth_duplicates = duplicate_rows(truth_keys, truth_order)
        same_keys = False
        if not (signal_duplicates or truth_duplicates):
            same_keys = all(np.array_equal(a[signal_order], b[truth_order])
                            for a, b in zip(signal_keys, truth_keys))
            if same_keys:
                truth_row[block][signal_order] = truth_order + block.start
        return signal_duplicates, truth_duplicates, same_keys

    results = dict(zip(blocks, pool.map(match_block, blocks.values())))
    if any(s or t for s, t, _ in results.values()):
        counts = ", ".join(f"{name}: signal={s}, truth={t}" for name, (s, t, _) in results.items())
        raise ValueError(f"indistinguishable rows by playlist ({counts})")
    mismatches = [name for name, (_, _, same_keys) in results.items() if not same_keys]
    require(not mismatches, f"signal and truth bit patterns differ by playlist: {', '.join(mismatches)}")
    return truth_row


def read_weights(bank: Path, listing: dict[str, str], tag: str, side: str, rows: int) -> np.ndarray:
    name = f"{tag}_{side}.npy"
    with open_verified(bank / name, listing[name]) as source:
        return float32_array(np.load(source, allow_pickle=False), (rows,), name)


def equal_weights(actual: np.ndarray, expected: np.ndarray, rtol: float = 0.0) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        if rtol:
            reference = expected.astype(np.float64)
            close = np.abs(actual - reference) <= rtol * np.abs(reference)
            close &= np.isfinite(actual) & np.isfinite(expected)
        else:
            close = actual == expected
    return close | (~np.isfinite(actual) & ~np.isfinite(expected))


def missed_mask(bank: Path, listing: dict[str, str], variations: list[str], central: np.ndarray,
                truth_row: np.ndarray, passed: np.ndarray, blocks: dict[str, slice]) -> np.ndarray:
    """Constrain each suffix boundary with the flags, weight evidence, and total."""
    low = []
    high = []
    for block in blocks.values():
        passing = np.flatnonzero(passed[block])
        low.append(block.start + (int(passing[-1]) + 1 if passing.size else 0))
        high.append(block.stop)
    low, high = np.array(low), np.array(high)
    boundary_sum = sum(block.start for block in blocks.values()) + len(passed) - EXPECTED_MISSED
    # Flux usually distinguishes both sides of the boundary in a single pass.
    evidence = [tag for tag in variations if tag != CENTRAL]
    evidence.sort(key=lambda tag: tag != "Flux_0")
    for tag in [*evidence, None]:
        require(np.all(low <= high) and low.sum() <= boundary_sum <= high.sum(),
                f"missed count or suffix position disagrees with reconstruction flags and weight evidence "
                f"(expected {EXPECTED_MISSED} missed rows)")
        # Intersect each interval with the boundaries allowed by the total.
        allowed_low = np.maximum(low, boundary_sum - (high.sum() - high))
        allowed_high = np.minimum(high, boundary_sum - (low.sum() - low))
        if np.array_equal(allowed_low, allowed_high):
            missed = np.zeros(len(passed), dtype=bool)
            for first_missed, block in zip(allowed_low, blocks.values()):
                missed[first_missed:block.stop] = True
            return missed

        if tag is None:
            break
        wt = read_weights(bank, listing, tag, "wt", len(passed))
        tdw = read_weights(bank, listing, tag, "tdw", len(passed))
        for i, (start, stop) in enumerate(zip(allowed_low, allowed_high)):
            # Only these rows could change sides between two feasible boundaries.
            rows = slice(start, stop)
            could_be_missed = equal_weights(wt[rows], central[rows])
            could_be_seen = equal_weights(wt[rows], tdw[truth_row[rows]], WEIGHT_RTOL)
            seen_only = np.flatnonzero(~could_be_missed)
            missed_only = np.flatnonzero(~could_be_seen)
            if seen_only.size:
                low[i] = start + seen_only[-1] + 1
            if missed_only.size:
                high[i] = start + missed_only[0]
    raise ValueError("missed-event suffix boundaries are ambiguous given the saved weights and total")


def chunks(rows: int) -> Iterator[slice]:
    for start in range(0, rows, CHUNK_ROWS):
        yield slice(start, min(start + CHUNK_ROWS, rows))


def grid_indices(signal: np.ndarray, edges: list[np.ndarray], n_cells: int) -> np.ndarray:
    """C-order histogramdd indices, with a sentinel cell for out-of-grid rows."""
    cells = np.empty(len(signal), dtype=np.intp)
    for rows in chunks(len(signal)):
        coords = signal[rows]
        inside = np.ones(len(coords), dtype=bool)
        index = np.zeros(len(coords), dtype=np.intp)
        for col, edge in zip(coords.T, edges):
            bins = len(edge) - 1
            axis_index = np.searchsorted(edge, col, side="right") - 1
            axis_index[col == edge[-1]] = bins - 1
            inside &= (axis_index >= 0) & (axis_index < bins)
            index = index * bins + axis_index
        cells[rows] = np.where(inside, index, n_cells)
    return cells


def completeness(signal: np.ndarray, truth: np.ndarray, regions: np.ndarray) -> dict:
    """Summarize ratios of sums. A zero denominator is reported as JSON null."""

    def ratio(a: float, b: float) -> float | None:
        return float(a / b) if b != 0 else None

    supported = truth != 0
    deviation = np.abs(signal[supported] / truth[supported] - 1)
    reported = regions >= 0
    signal_region = np.bincount(regions[reported], weights=signal[reported], minlength=N_CELLS)
    truth_region = np.bincount(regions[reported], weights=truth[reported], minlength=N_CELLS)
    return {
        "global": ratio(signal.sum(), truth.sum()),
        "regions": {f"R{i:02d}": ratio(a, b) for i, (a, b) in enumerate(zip(signal_region, truth_region))},
        "max_cell_deviation": float(deviation.max()) if deviation.size else None,
    }


def audit_variation(tag: str, wt: np.ndarray, tdw: np.ndarray, central: np.ndarray,
                    truth_row: np.ndarray, missed: np.ndarray, cells: np.ndarray,
                    regions: np.ndarray) -> dict:
    n_cells = len(regions)
    before, after, truth = np.zeros((3, n_cells + 1))
    matched_weights = True
    central_on_missed = True
    changed = 0
    for rows in chunks(len(wt)):
        signal = wt[rows]
        partner = tdw[truth_row[rows]]
        miss = missed[rows]
        correct = equal_weights(signal[~miss], partner[~miss], WEIGHT_RTOL)
        matched_weights &= bool(correct.all())
        if tag == CENTRAL:
            matched_weights &= bool(equal_weights(signal[miss], partner[miss], WEIGHT_RTOL).all())
        central_on_missed &= bool(equal_weights(signal[miss], central[rows][miss]).all())
        changed += int(np.count_nonzero(~equal_weights(signal[miss], partner[miss])))
        signal = np.where(np.isfinite(signal), signal, 0)
        partner = np.where(np.isfinite(partner), partner, 0)
        index = cells[rows]
        before += np.bincount(index, weights=signal, minlength=n_cells + 1)
        after += np.bincount(index, weights=np.where(miss, partner, signal), minlength=n_cells + 1)
        truth += np.bincount(index, weights=partner, minlength=n_cells + 1)
    before_summary = completeness(before[:n_cells], truth[:n_cells], regions)
    after_summary = completeness(after[:n_cells], truth[:n_cells], regions)
    deviation = after_summary["max_cell_deviation"]
    checks = {
        "matched_weights": matched_weights,
        "missed_weights_are_central": central_on_missed,
        "cell_completeness": deviation is None or deviation <= COMPLETENESS_TOL,
    }
    return {
        "missed_weights_changed": changed,
        "before": before_summary,
        "after": after_summary,
        "checks": checks,
        "passed": all(checks.values()),
    }


def run(bank: Path, manifest: Path, out: Path, workers: int) -> int:
    require(not (out.exists() or out.is_symlink()), f"output folder already exists: {out}")
    listing, variations = load_manifest(manifest)
    rows = sum(PLAYLIST_ROWS.values())
    blocks = slices(PLAYLIST_ROWS)
    regions = fine_map(H2_DEFINITION)
    with open_verified(bank / "cv.npz", listing["cv.npz"]) as source:
        signal, truth, passed, edges = load_cv(source, rows)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        truth_row = match_rows(signal, truth, blocks, pool)
        del truth
        cells = grid_indices(signal, edges, len(regions))
        del signal
        central = read_weights(bank, listing, CENTRAL, "wt", rows)
        missed = missed_mask(bank, listing, variations, central, truth_row, passed, blocks)

        def audit(tag: str) -> dict:
            wt = central if tag == CENTRAL else read_weights(bank, listing, tag, "wt", rows)
            tdw = read_weights(bank, listing, tag, "tdw", rows)
            return audit_variation(tag, wt, tdw, central, truth_row, missed, cells, regions)

        results = dict(zip(variations, pool.map(audit, variations)))

    failed = [tag for tag, result in results.items() if not result["passed"]]
    report = {
        "passed": not failed,
        "rows": rows,
        "missed": int(np.count_nonzero(missed)),
        "playlists": {name: {"rows": PLAYLIST_ROWS[name], "missed": int(np.count_nonzero(missed[block]))}
                      for name, block in blocks.items()},
        "sha256": {"miss_map.py": sha256(Path(__file__)), "cv.npz": listing["cv.npz"], "miss_map.npz": None},
        "variations": results,
    }
    out.mkdir()
    with TemporaryDirectory(dir=out) as directory:
        map_path = Path(directory) / "miss_map.npz"
        report_path = Path(directory) / "report.json"
        if not failed:
            np.savez(map_path, truth_row=truth_row, missed=missed)
            report["sha256"]["miss_map.npz"] = sha256(map_path)
        report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if not failed:
            map_path.rename(out / map_path.name)
        report_path.rename(out / report_path.name)
    if failed:
        print(f"Checks failed for {', '.join(failed)}. See report.json.", file=sys.stderr)
    return int(bool(failed))


def benchmark_match(bank: Path, counts: dict[str, int], workers: int) -> None:
    import resource
    import time

    with (bank / "cv.npz").open("rb") as source:
        signal, truth, _, _ = load_cv(source, sum(counts.values()))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        start = time.perf_counter()
        match_rows(signal, truth, slices(counts), pool)
        elapsed = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = peak / (2**20 if sys.platform == "darwin" else 2**10)
    print(f"Matched {len(signal):,} rows in {elapsed:.3f} s. Peak process RSS {peak_mib:.1f} MiB.")


def benchmark(rows: int, workers: int) -> int:
    """Make a synthetic bank, then measure matching in a fresh process."""
    import multiprocessing

    rng = np.random.default_rng(58)
    labels = list(PLAYLIST_ROWS)[:rows]
    bounds = np.round(np.linspace(0, rows, len(labels) + 1)).astype(int)
    counts = dict(zip(labels, map(int, np.diff(bounds))))
    blocks = slices(counts)
    signal = rng.random((rows, len(AXES)), dtype=np.float32)
    # Encode the row number in two columns so every row is unique at any bank size.
    index = rng.permutation(rows).astype(np.uint32)
    signal[:, 0] = 0.25 + (index % 2**20) * 2.0**-25
    signal[:, 1] = 3.0 + (index // 2**20) * 0.125
    passed = np.ones(rows, dtype=bool)
    truth = np.empty_like(signal)
    for block in blocks.values():
        truth[block] = signal[block][rng.permutation(block.stop - block.start)]
    with TemporaryDirectory(prefix="miss-map-benchmark-") as directory:
        bank = Path(directory)
        np.savez(bank / "cv.npz", MCgen=signal, pass_reco=passed, pass_truth=passed,
                 **dict(zip(TRUTH_KEYS, truth.T)), **{f"edges_{i}": FINE[axis] for i, axis in enumerate(AXES)})
        np.save(bank / f"{CENTRAL}_wt.npy", np.ones(rows, dtype=np.float32))
        np.save(bank / f"{CENTRAL}_tdw.npy", np.ones(rows, dtype=np.float32))
        del signal, truth, index, passed
        match = multiprocessing.get_context("spawn").Process(target=benchmark_match, args=(bank, counts, workers))
        match.start()
        match.join()
        return int(match.exitcode != 0)


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return value


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=positive_int, default=16)
    if args[:1] == ["benchmark"]:
        parser.prog += " benchmark"
        parser.add_argument("--rows", type=positive_int, required=True)
        bench = parser.parse_args(args[1:])
        return benchmark(bench.rows, bench.workers)

    parser.epilog = "Use 'benchmark --rows N [--workers 16]' to time matching on a synthetic bank."
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args(args)
    try:
        return run(options.bank, options.manifest, options.out, options.workers)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, EOFError) as error:
        print(f"miss_map: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
