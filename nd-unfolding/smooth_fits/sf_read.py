#!/usr/bin/env python3
"""Read the candidate 10 first test once, using D's stored plain products.

The independent author supplies a JSON object with schema, product_sha256 and
max_abs_gradient. Schema is "smooth-gradient/1". product_sha256 maps each of
the ten smooth run names and two extra fit names to its product digest.
max_abs_gradient has exactly 152 entries: "<run name>/<iteration>/<role>"
(one-based iteration, role first, missed or last), plus the two extra names.
The values are finite, nonnegative maxima of absolute gradient components.
This reader neither fits nor reproduces the independent calculation.

It runs on a copy of the run folder, on another machine than the job. The job has
hashed the event file and the audit files. Here their checksums are compared with
the job's SHA256SUMS, so neither has to be copied. A wrong, missing or changed file
refuses and writes nothing. Only an incomplete queue or a failed control gives "no result".
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import numpy as np

import sf_design as D
import sf_probe as P
import lp_rules as R

SCHEMA = "smooth-first-test-read/1"


def loop_reader():
    P.loop_environment()
    import lp_read
    return lp_read


def no_result(*why, controls=None):
    return {"schema": SCHEMA, "verdict": R.NONE, "why": list(why), "controls": controls or {}}


def reference_products(root, read_dir):
    """Require D's completed reading and rerun its existing product checks."""
    lp_read = loop_reader()
    receipt = P.read_json(read_dir / "result.json")
    if (receipt.get("schema") != lp_read.SCHEMA or
            receipt.get("declaration_sha256") != D.LP.DECLARATION_SHA256 or
            receipt.get("tests", {}).get("D", {}).get("verdict") not in (R.IN, R.OUT)):
        raise P.Refused("reference D has no completed reading with passing controls")
    return checked_reference(root, receipt=receipt)


def checked_reference(root, *, receipt=None):
    """Check D's controls and the reference files against the loop jobs' checksums."""
    lp_read = loop_reader()
    loop = lp_read.L
    tasks = [task for job in D.LP.JOBS for task in loop.todo(root, job)]
    lost = [t.tid for t in tasks if not loop.product_path(root / "runs", t).exists()]
    products = lp_read.Products(root, lost)
    failed = products.voided("D")
    d_lost = [t.tid for t in tasks if t.tid in lost and "D" in D.LP.parts_of(t)]
    if products.no_d or failed or d_lost:
        raise P.Refused(f"reference D did not pass its controls or is incomplete: {failed + d_lost}")
    if receipt is not None and receipt.get("product_sha256") != products.sums:
        raise P.Refused("reference D products disagree with its earlier reading")
    result = {}
    for run in (*D.COMMON, D.STARTING):
        task = run.plain
        path = loop.product_path(root / "runs", task)
        arrays, meta = loop.M.load_product(path)
        # It compares D's inputs and loop programs with this checkout's: in the job, before the first run.
        if (problem := loop.product_problem(arrays, meta, task)):
            raise P.Refused(f"{task.tid}: {problem}")
        if P.sha256(path) != products.sums[str(path.relative_to(root))]:
            raise P.Refused(f"{task.tid}: checksum disagrees with D's job")
        result[run] = arrays, meta
    return result


def fit_problem(records, labels):
    if not isinstance(records, list) or [r.get("fit") for r in records] != list(labels):
        return "missing or misordered fit records"
    for rec in records:
        label = rec["fit"]
        for key in ("coefficients", "gradient"):
            a = np.asarray(rec.get(key))
            if a.shape != (P.SF.N_COEFFICIENTS,) or a.dtype.kind not in "fiu" or not np.isfinite(a).all():
                return f"{label}: invalid {key}"
        if np.max(np.abs(rec["gradient"])) >= 1e-12:
            return f"{label}: fit stopped above its gradient tolerance"
        if (type(rec.get("steps")) is not int or not 0 <= rec["steps"] <= 50 or
                type(rec.get("halvings")) is not int or not 0 <= rec["halvings"] <= 30 * rec["steps"] or
                not isinstance(rec.get("seconds"), (int, float)) or not 0 <= rec["seconds"] < math.inf or
                type(rec.get("sampled_peak_rss_kib")) is not int or not rec["sampled_peak_rss_kib"] > 0):
            return f"{label}: invalid fit counters, timing or memory"
        low, high = rec.get("min_factor"), rec.get("max_factor")
        if low is None and high is None and label.endswith("/missed"):
            continue
        if not (isinstance(low, (int, float)) and isinstance(high, (int, float)) and 0 < low <= high < math.inf):
            return f"{label}: missing or invalid factor extrema"
    return None


def check_copy(root):
    """Refuse a folder that isn't the whole copy of an ended job: only what the job itself lacked gives "no result"."""
    log = root / "log-smooth_first"
    ends = [name for name in ("DONE", "STOP") if (log / name).is_file()]
    if len(ends) != 1 or not (log / "SHA256SUMS").is_file():
        raise P.Refused(f"{root} is not the folder of an ended job: it needs SHA256SUMS and either DONE or STOP")
    sums = job_sums(root, whole=ends == ["DONE"])
    for name, digest in sums.items():
        path = root / name
        if not path.is_file():
            if not name.endswith(".audit.npz"):  # these may stay where the job ran
                raise P.Refused(f"the copy lacks {name}")
        elif P.sha256(path) != digest:
            raise P.Refused(f"{name} is not the file the job listed")
    return sums


def inspect_queue(root):
    """Report every missing, stopped or failed work item before opening results."""
    issues = []
    if (root / "queue-stop.json").exists():
        issues.append(P.read_json(root / "queue-stop.json")["why"])
    for name in D.QUEUE:
        path = P.status_path(root, name)
        failed = root / "status" / f"{name}.failed.json"
        if failed.exists() or (path.exists() and P.read_json(path).get("rc") != 0):
            status = P.read_json(failed if failed.exists() else path)
            stage = "stopped fit" if status.get("rc") == 3 else "failed work item"
            issues.append(f"{name}: {stage}, {status.get('why', 'reason unavailable')}")
            continue
        product = root / "made-up.json" if name == D.TOY else P.path_of(root, name)
        if not path.exists() or not product.exists():
            stage = "started without completing" if path.with_suffix(".started").exists() else "missing"
            issues.append(f"{name}: {stage}")
    return issues


RECORDS = {"manifest.json", "knots.json", "controls.json", *(f"status/{name}.json" for name in D.QUEUE)}


def job_sums(root, *, whole=True):
    """What the job listed. ``whole``, after DONE: every product, audit file and record. After STOP: no other name."""
    sums = {}
    for line in (root / "log-smooth_first" / "SHA256SUMS").read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if not m or m[2] in sums:
            raise P.Refused("the job's SHA256SUMS has an unreadable or repeated line")
        sums[m[2]] = m[1]
    want = {*RECORDS, "made-up.json", *(f"products/{name}.npz" for name in D.QUEUE if name != D.TOY),
            *(f"products/{run.name}.audit.npz" for run in D.RUNS if run != D.TREES)}
    allowed = want if whole else {*want, "queue-stop.json", *(f"status/{name}.failed.json" for name in D.QUEUE)}
    if not set(sums) <= allowed or (whole and set(sums) != want):
        raise P.Refused(f"the job's SHA256SUMS differs from the queue in {sorted(set(sums) ^ want)}")
    return sums


def audit_digest(root, name, sums):
    """An audit file's checksum: in the job from the file, in the reading from the job's list (``check_copy``)."""
    path = P.path_of(root, name).with_suffix(".audit.npz")
    return P.sha256(path) if sums is None else sums[f"products/{path.name}"]


def load_new(root, manifest, sums=None):
    """The products against their receipts. ``sums``: the job's list, which the reading has checked its copy with."""
    products, digests = {}, {}
    for name in D.QUEUE:
        path = root / "made-up.json" if name == D.TOY else P.path_of(root, name)
        receipt = P.read_json(P.status_path(root, name))
        if receipt["name"] != name or receipt["product_sha256"] != P.sha256(path):
            raise P.Refused(f"{name}: product differs from its completion receipt")
        peak = receipt.get("peak_rss_kib")
        if receipt.get("rc") != 0 or type(peak) is not int or peak <= 0:
            raise P.Refused(f"{name}: invalid return code or memory receipt")
        digests[name] = receipt["product_sha256"]
        if name == D.TOY:
            continue
        arrays, meta = P.load_product(path)
        sf = meta if name in D.EXTRAS else meta["sf"]
        for key, value in (("name", name), ("knots_file_sha256", manifest["knots_file_sha256"]),
                           ("code_sha256", manifest["code_sha256"])):
            if sf.get(key) != value:
                raise P.Refused(f"{name}: {key} differs from its frozen manifest")
        if name == D.TREES.name:
            if "fits" in sf or "audit_sha256" in sf:
                raise P.Refused(f"{name}: unexpected smooth fit records")
        else:
            labels = (name,) if name in D.EXTRAS else D.FIT_LABELS
            records = [sf["fit"]] if name in D.EXTRAS else sf.get("fits")
            if (why := fit_problem(records, labels)):
                raise P.Refused(f"{name}: {why}")
            audit_owner = D.extra_source(name).name if name in D.EXTRAS else name
            if name in D.EXTRAS and sf["source"] != audit_owner:
                raise P.Refused(f"{name}: the extra fit used a different source")
            if audit_digest(root, audit_owner, sums) != sf["audit_sha256"]:
                raise P.Refused(f"{name}: audit inputs differ from the stored checksum")
        products[name] = arrays, meta
    return products, digests


def unique_json(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise P.Refused(f"independent gradient file repeats {key}")
        out[key] = value
    return out


def gradients(path, digests):
    obj = json.loads(path.read_text(), object_pairs_hook=unique_json)
    expected = set(D.QUEUE) - {D.TREES.name, D.TOY}
    if (obj.get("schema") != "smooth-gradient/1" or
            obj.get("product_sha256") != {name: digests[name] for name in expected}):
        raise P.Refused("independent gradient file does not identify these exact 12 products")
    values = obj.get("max_abs_gradient", {})
    ids = D.gradient_ids()
    if not isinstance(values, dict):
        raise P.Refused("independent gradient file has no gradient table")
    if set(values) != ids:
        raise P.Refused(f"independent gradients missing {sorted(ids - set(values))}; extra {sorted(set(values) - ids)}")
    for key, value in values.items():
        if type(value) not in (int, float) or not 0 <= value < math.inf:
            raise P.Refused(f"independent gradient is invalid for {key}")
    return values


def error_reader(cells, spectra):
    lp = loop_reader()
    return lp.Errors(SimpleNamespace(M16=lp.L.T._cell_matrix()), cells, spectra)


def local_controls(root, products, reference, project):
    """Run the product controls using file-order outputs from both smooth runs."""
    controls = {"inputs": [], "more protons fine cells": [], "same loop": [], "one solution": [], "made-up events": []}
    loop = P.loop_environment()
    for run in D.RUNS:
        arrays, meta = products[run.name]
        ref, stored = reference[run._replace(kind="smooth")]
        lp, want = meta["lp"], stored["lp"]
        for k in ("input_sha256", "code_sha256", "extras_sha256"):
            if lp.get(k) != want.get(k):
                controls["inputs"].append(f"{run.name}: {k} differs from D")
        input_keys = (*loop.TRUTH_KEYS, "xtrue_flat", "completeness", "flux", "data_pot", "n_nucleons",
                      "cell_of_fine", "R16_D", "R16_true", "R16_prior", "reco_in_cells")
        if not P.same_bits({k: arrays[k] for k in input_keys}, {k: ref[k] for k in input_keys}):
            controls["inputs"].append(f"{run.name}: the plain build or binning differs from D")
        if run.truth == "protons" and not lp.get("extras_sha256"):
            controls["more protons fine cells"].append(f"{run.name}: no checked proton input")
    matched = P.same_bits(products[D.TREES.name][0], reference[D.FIRST][0])
    if not matched:
        controls["same loop"].append(D.TREES.name)
    reversed_ = products[D.REVERSE.name]
    expected = {f"{i + 1}/{fit}": v.tolist() for (i, fit), v in P.starts_for(D.REVERSE).items()}
    if reversed_[1]["sf"]["order"] != "reverse" or reversed_[1]["sf"]["starts"] != expected:
        controls["one solution"].append("reverse order or starting numbers differ")
    bad = P.reversal_problem(project(products[D.FIRST.name][0]["xsec_flat"]), project(reversed_[0]["xsec_flat"]))
    if bad:
        controls["one solution"].append(f"{D.REVERSE.name}: a bin moved in {bad}")
    if not P.toy_pass(P.read_json(root / "made-up.json")):
        controls["made-up events"].append(D.TOY)
    return controls


def judge(errors):
    bad = [f"{truth}/{seed}/{s}" for seed, rows in errors.items() for truth in D.TRUTHS
           for s in R.SETS if rows[truth][s]["bad_new"]]
    if bad:
        return {"verdict": R.OUT, "why": [f"bin without a value in {b}" for b in bad],
                "G": None, "G_at_most_0.90": None}
    gain = R.gain(errors, D.TRUTHS)
    protons = R.gain(errors, ("protons",))
    why = [f"more protons error grows by over 10% in {s}" for s, x in protons["sets"].items() if x > R.MAX_LOSS]
    if gain["ratio"] > D.OUT_G:
        why.insert(0, "G exceeds 1.00")
    return {"verdict": R.OUT if why else R.IN, "why": why or ["goes on to the rounding test"],
            "G": gain, "G_at_most_0.90": gain["ratio"] <= D.PRINT_G, "more_protons": protons}


def diagnostics(products, project):
    fits, missed = {}, {}
    for run in D.RUNS:
        if run == D.TREES:
            continue
        records = products[run.name][1]["sf"]["fits"]
        fits[run.name] = [fit_summary(r) for r in records]
        extrema = [v for r in records if r["fit"].endswith("/missed") for v in (r["min_factor"], r["max_factor"]) if v is not None]
        missed[run.name] = {"min": min(extrema), "max": max(extrema)} if extrema else None
    return {"fits": fits, "missed_event_factors": missed,
            "true_weight_last_fits": {name: {**fit_summary(products[name][1]["fit"]),
                                            "sample": D.EXTRA_SAMPLE,
                                            "rms_log_factor_error": products[name][1]["rms_log_factor_error"],
                                            "source": products[name][1]["source"],
                                            **{key: {s: a.tolist() for s, a in project(products[name][0][array]).items()}
                                               for key, array in (("fitted_cross_section", "xsec_flat"),
                                                                  ("oracle_cross_section", "xtrue_flat"))}}
                                      for name in D.EXTRAS}}


def fit_summary(record):
    return {**{k: record[k] for k in ("fit", "steps", "halvings", "seconds", "sampled_peak_rss_kib", "min_factor", "max_factor")},
            "last_gradient": max(abs(x) for x in record["gradient"])}


def prepare_products(root, *, in_job=False):
    manifest = P.read_json(root / "manifest.json")
    if (manifest.get("schema") != P.SCHEMA or manifest.get("queue") != list(D.QUEUE) or
            manifest.get("code_sha256") != P.own_code()):
        raise P.Refused("the run manifest differs from the queued tasks or reading code")
    if manifest["events_sha256"] != P.loop_environment().M.pin_of("of_inputs_5d"):
        raise P.Refused("the run used another event file than D")
    event = P.check_inputs(Path(manifest["inputs"])) if in_job else None
    P.load_knots(root, event, manifest)
    return load_new(root, manifest, None if in_job else check_copy(root))


def prepare_read(root, reference, reference_read):
    products, digests = prepare_products(root)
    return products, digests, reference_products(reference, reference_read)


def job_controls(root, reference):
    try:
        products, _ = prepare_products(root, in_job=True)
        stored = checked_reference(reference)
        spectra = loop_reader().LT.read_spectra_sigma()
        controls = local_controls(root, products, stored, error_reader({}, spectra).sets)
    except Exception as exc:
        controls = {"reference or products": [f"{type(exc).__name__}: {exc}"]}
    P.write_json(root / "controls.json", controls)
    for name, failures in controls.items():
        P.say_control(root, name, not failures)
    return int(any(controls.values()))


def failed_controls(controls):
    return no_result(*(f"{name}: {', '.join(failed)}" for name, failed in controls.items() if failed), controls=controls)


def read(root, reference, reference_read, uncertainty, gradient_path):
    check_copy(root)
    if (issues := inspect_queue(root)):
        return no_result(*issues)
    products, digests, stored = prepare_read(root, reference, reference_read)
    lp = loop_reader()
    spectra = lp.LT.read_spectra_sigma()
    e = error_reader(lp.LT.read_uncertainty(uncertainty), spectra)
    controls = local_controls(root, products, stored, e.sets)
    if any(controls.values()):
        return failed_controls(controls)
    scores = gradients(gradient_path, digests)
    controls["right loss"] = [name for name, value in scores.items() if not value < D.GRADIENT_LIMIT]
    if any(controls.values()):
        return failed_controls(controls)
    errors = {s: {} for s in D.SPLITS}
    for run in (*D.COMMON, D.STARTING):
        ref = stored[run][0]
        errors[run.seed][run.truth] = R.errors(e.sets(products[run.name][0]["xsec_flat"]), e.sets(ref["xsec_flat"]),
                                             e.sets(ref["xtrue_flat"]), e.sigma(run.truth))
    starting = errors[D.STARTING.seed].pop(D.NOMINAL)
    return {"schema": SCHEMA, **judge(errors), "controls": controls, "product_sha256": digests,
            "gradient_sha256": P.sha256(gradient_path), "independent_gradients": scores, "errors": errors,
            "starting_simulation": {str(D.STARTING.seed): starting}, **diagnostics(products, e.sets)}


def page(result):
    lines = ["Candidate 10 first test, simulated truth", result["verdict"].upper(), *result["why"]]
    for name, failed in result["controls"].items():
        lines.append(f"Control {name} {'FAIL' if failed else 'PASS'}")
    for key in ("G", "G_at_most_0.90", "more_protons", "errors", "starting_simulation",
                "missed_event_factors", "true_weight_last_fits", "fits"):
        if key in result:
            lines += ["", key, json.dumps(result[key], indent=2, allow_nan=False)]
    if "G" in result:
        lines.append("The truths have been used before. The fake data have zero background. "
                     "The reversal checks the program on these inputs.")
    return "\n".join(lines) + "\n"


def publish(root, out, result):
    if out.exists():
        raise P.Refused(f"{out} already exists")
    # Both texts first: a value that can't be written must not use up the one reading.
    texts = {"result.json": json.dumps(result, indent=2, allow_nan=False) + "\n", "result.txt": page(result)}
    P.write_json(root / "reading.json", {"out": str(out)})
    out.mkdir(parents=True)
    for name, text in texts.items():
        with (out / name).open("x") as f:
            f.write(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    for name in ("run-dir", "reference", "reference-read", "uncertainty", "gradients", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        root, out = a.run_dir.resolve(), a.out.resolve()
        if (root / "reading.json").exists() or out.exists():
            raise P.Refused("the run already has a reading or the output directory exists")
        res = read(root, a.reference.resolve(), a.reference_read.resolve(), a.uncertainty, a.gradients)
        publish(root, out, res)
    except (RuntimeError, ValueError, OSError, KeyError) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    with (root / "job.log").open("a") as log:
        for name, failed in res["controls"].items():
            log.write(json.dumps({"control": name, "pass": not failed}) + "\n")
    print(page(res), end="")
    return 1 if res["verdict"] == R.NONE else 0


if __name__ == "__main__":
    sys.exit(main())
