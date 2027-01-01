"""print_tables.py on made-up files whose tables are known in advance. No two bins and no two sources are alike, so that a wrong
area, source, label or statistic changes a number."""
import hashlib
import io
import tarfile
import zipfile

import numpy as np
import pytest

import print_tables as pt

BINS = 205
BIN = np.delete(np.arange(224), np.arange(19) * 11)          # 205 of the 224 places, not the first 205
# the table's label, the array it is read from, its made-up size
SOURCES = (("Flux", "sigma_flux", 1), ("Interaction model", "sigma_interaction", 2), ("Detector", "sigma_detector", 3),
           ("Muon kinematics", "sigma_shifted_kinematics", 4), ("Normalization", "sigma_normalization", 5),
           ("Statistics", "sigma_statistics", 6), ("Starting shape", "sigma_starting_shape", 7),
           ("Energy response", "sigma_response", 8), ("Run-period differences", "sigma_run_periods", 9),
           ("Scaling", "sigma_scaling", 10))
F = 1e-39 * (1 + np.arange(BINS) % 3)
UNIT = 1e-41 * (1 + (np.arange(BINS) % 5) ** 2)          # skewed: the median isn't the mean
AREA = 1.0 + np.arange(224) % 7
PAPER = 4e-39 * (1 + np.arange(224) % 4)
PAPER_SIGMA = 1e-40 * (1 + (np.arange(224) % 6) ** 2)


def npz(**arrays):
    b = io.BytesIO()
    np.savez(b, **arrays)
    return b.getvalue()


def made_up(tmp_path, wrong_total=False, bins=BIN, cell_order=range(16), own_rows=BINS):
    """A data package and the weights' comparison.zip."""
    sigmas = {key: size * UNIT for _, key, size in SOURCES}
    variance = sum(s ** 2 for s in sigmas.values()) * (2 if wrong_total else 1)
    ours = npz(bins=bins, f=F, V_total=np.diag(variance), **sigmas)
    reported = np.isin(np.arange(224), BIN)
    ref = npz(area_paper=AREA, pt_edges=2 * np.arange(15.0), pz_edges=np.arange(17.0), mask_reported=reported,
              paper_v=np.where(reported, PAPER, 0.0), cov_total=np.diag(np.where(reported, PAPER_SIGMA ** 2, 7.0)))
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as t:
        info = tarfile.TarInfo("made-up/data/figs/fig_arrays.npz")
        info.size = len(ref)
        t.addfile(info, io.BytesIO(ref))
    cells = "cell,f_cm2_per_nucleon,sigma_cm2_per_nucleon\n" + "".join(f"R{i:02d},{i + 1}.0e-40,3.0e-41\n" for i in cell_order)
    # r = 3 in five bins and 0.5 in the other 200, both with a statistical error of 2
    own = "misfit_pct\tstat_error_pct\n" + ("6\t2\n" * 5 + "1\t2\n" * 200)[:4 * own_rows]
    names = ("summed2Dresponse_misfit_over_stat", "separate2D_misfit_over_stat", "IBU_misfit_over_stat")
    others = "\t".join(names) + "\n" + "-2.5\t2.0\t0\n" * BINS
    files = {"replay/made-up.tar.gz": archive.getvalue(), "sixteen-cell/cells.csv": cells.encode(),
             pt.PASS_BACK + "table205.tsv": own.encode(), pt.PASS_BACK + "table205-others.tsv": others.encode()}
    package = tmp_path / "package"
    for name, raw in files.items():
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        (package / name).write_bytes(raw)
    (package / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(raw).hexdigest()}  {name}\n" for name, raw in files.items()))
    with zipfile.ZipFile(tmp_path / "comparison.zip", "w") as z:
        z.writestr("comparison/pt_pz.npz", ours)
    (tmp_path / "pt_pz.npz").write_bytes(ours)
    return package


def run(tmp_path, comparison="comparison.zip", out="out"):
    pt.main(["--package", str(tmp_path / "package"), "--comparison", str(tmp_path / comparison), "--out", str(tmp_path / out)])
    return {p.stem: [x.split("\t") for x in p.read_text().splitlines()] for p in (tmp_path / out).iterdir()}


def row(sigma, value, area):
    """The two numbers of a row of the budget: the median of sigma / value in percent, the square-root trace in 1e-39."""
    return [f"{100 * np.median(sigma / value):.2f}", f"{np.sqrt(np.sum((sigma / area) ** 2)) * 1e39:.3f}"]


def test_known_tables(tmp_path):
    made_up(tmp_path)
    tables = run(tmp_path)
    total = np.sqrt(sum(size ** 2 for _, _, size in SOURCES)) * UNIT
    expected = [[label, *row(size * UNIT, F, AREA[BIN])] for label, _, size in SOURCES]
    expected += [["Combined", *row(total, F, AREA[BIN])], ["MINERvA 2021, total", *row(PAPER_SIGMA[BIN], PAPER[BIN], 1.0)]]
    assert tables["muon_uncertainty_budget"][1:] == expected
    assert tables["sixteen_regions"][1:] == [[f"R{i:02d}", f"{i + 1:#.3g}".rstrip("."), f"{30 / (i + 1):.2f}"] for i in range(16)]
    assert [r[1:] for r in tables["muon_pass_back"][1:]] == [["0.5", "5"], ["6.2", "205"], ["4.0", "0"], ["0.0", "0"]]
    assert run(tmp_path, "pt_pz.npz", "again") == tables


def test_a_changed_file_stops(tmp_path):
    package = made_up(tmp_path)
    cells = package / "sixteen-cell/cells.csv"
    cells.write_text(cells.read_text().replace("3.0e-41", "4.0e-41", 1))
    with pytest.raises(SystemExit, match="not the file that SHA256SUMS names"):
        run(tmp_path)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("wrong, message", [
    ({"wrong_total": True}, "don't give the total"),
    ({"bins": np.concatenate([BIN[:1], BIN[:-1]])}, "different bins"),          # a bin twice
    ({"bins": np.arange(BINS)}, "MINERvA's reported bins"),
    ({"cell_order": [1, 0, *range(2, 16)]}, "out of order"),
    ({"own_rows": BINS - 1}, "expected 205 rows"),
])
def test_wrong_files_stop(tmp_path, wrong, message):
    made_up(tmp_path, **wrong)
    with pytest.raises(SystemExit, match=message):
        run(tmp_path)
