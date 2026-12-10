#!/usr/bin/env python3
"""Mutation check of PILOT-FB-S's tests (tests/test_fb_pilot_s.py; STEP3-INTERFACE-SPEC.md §4 test 11), in the pattern
of tests/fb_pilot_mutation.py.

Each mutation plants one defect in a copy of one file and must make the NAMED test fail. The run is on a mirror tree
outside the live one: the mutated files and the test files are copies, everything else is a symlink. Exit 0 only if the
unmutated suite passes in the mirror with the expected test count (none skipped) and every mutation is killed by its
named test.

    OMP_NUM_THREADS=1 nice -n 19 <python with LightGBM 4.6.0> -B nd-unfolding/tests/fb_pilot_s_mutation.py [--only LABEL] [--jobs 1]
"""
import argparse
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
FILES = ("fb_pilot_s.py", "fb_pilot_s_analyze.py", "sbatch_pfb_s.sh", "pfb_s_smoke_prep.sh", "fb_pilot_edges.py",
         "pfb_s_copy_remote.py", "pfb_s_copy_launch.sh")
S_, SA, SB, SM, ED, CR, CL = FILES
T = "test_fb_pilot_s"
sys.path.insert(0, str(HERE))
import fb_pilot_s_derived as DV  # noqa: E402  (the paths of erratum 3's mutants, none retyped)
COPIED_TESTS = (f"{T}.py", "fb_pilot_s_derived.py", "fb_pilot_s_mutation.py")
EXPECTED_TESTS = 29
MUTATIONS = [
    # 1. the identity
    ("place_s drops E2's offset", S_, "        t = (i + offset) / (n + 1) * N\n", "        t = i / (n + 1) * N\n",
     "test_place_s_with_p_equal_f_is_place_bitwise"),
    ("place_s counts #(P < u_k)", S_, 'B = np.searchsorted(Ps, lower, side="right")', 'B = np.searchsorted(Ps, lower, side="left")',
     "test_place_s_with_p_equal_f_is_place_bitwise"),
    ("place_s takes the right end of a plateau", S_,
     "        k = int(np.argmin(np.abs(B - t)))  # the lowest k among tied distances (numpy.argmin returns the first)\n",
     "        k = int(B.size - 1 - np.argmin(np.abs(B - t)[::-1]))\n", "test_place_s_with_p_equal_f_is_place_bitwise"),
    ("reg's reference is its scored rows", S_, '            src = np.asarray(exp["MCgen"])[pt][pr]\n        else:',
     '            src = np.asarray(exp["MCgen"])[pt][pr]\n            mask[:] = False\n            mask[:1] = True\n'
     '            src = fit[:1]\n        else:', "test_reg_is_the_bound_build_for_free"),
    # 2. placement reads only P
    ("placement counts the full F", S_, "    Ps = np.sort(Pr)\n", "    Ps = np.sort(F)\n",
     "test_a_moved_observed_cluster_moves_place_not_place_s"),
    ("admissibility from P only", S_, "    lower, edges = E.admissible_gaps(U)\n", "    lower, edges = E.admissible_gaps(Pr)\n",
     "test_an_observed_row_in_a_used_gap_moves_the_edge_off_it"),
    # 3. z from the full F
    ("z from P", S_, "    zb = E.zero_bounds(F)\n", "    zb = E.zero_bounds(Pr)\n", "test_negative_observed_rows_count_in_z"),
    # 4. the ref reference
    ("ref's reference is the observed block", S_, "            mask[n_o:] = True\n", "            mask[:n_o] = True\n",
     "test_ref_p_is_signed_samples_template_block"),
    ("ref's reference keeps zero-weight template rows", S_,
     '            src = np.asarray(exp["tmpl"])[np.asarray(exp["tmpl_w"]) > 0]\n', '            src = np.asarray(exp["tmpl"])\n',
     "test_ref_p_is_signed_samples_template_block"),
    ("clf1's measured rows are simulation", S_, "            mask[:n_mc] = True\n", "            mask[:] = True\n",
     "test_ref_p_is_signed_samples_template_block"),
    ("the reference check is skipped", S_,
     "        if Pr.shape != np.shape(src) or not np.array_equal(Pr.astype(np.float64), np.asarray(src, np.float64)):\n",
     "        if False:\n", "test_a_fit_that_is_not_role_matrices_refuses"),
    # 5. INDEX.json
    ("the index has no variant", S_, '    return {"variant": VARIANT, "placement": PLACEMENT,\n', '    return {"placement": PLACEMENT,\n',
     "test_the_index_fields_are_present_and_complete"),
    ("the index's schema is pfb-s-edges/1", S_, 'SCHEMA = "pfb-edges/1"', 'SCHEMA = "pfb-s-edges/1"',
     "test_the_index_fields_are_present_and_complete"),
    ("the reference hashes float32 bytes", S_, "    Pr = np.ascontiguousarray(np.asarray(ref[\"P\"], np.float64))\n",
     "    Pr = np.ascontiguousarray(np.asarray(ref[\"P\"], np.float32))\n", "test_the_index_fields_are_present_and_complete"),
    ("N_reference is |F|", S_, '        out["N_reference"] = int(refs[r]["P"].shape[0])\n', '        out["N_reference"] = int(np.asarray(F).shape[0])\n',
     "test_the_index_fields_are_present_and_complete"),
    ("the analysis drops the variant check", SA, '        if index.get("variant") != VARIANT:\n', "        if False:\n",
     "test_an_index_without_the_variant_is_refused"),
    ("the run path drops the variant check", S_, '    if index.get("variant") != VARIANT:\n', "    if False:\n",
     "test_an_index_without_the_variant_is_refused"),
    # 6. the z witness
    ("z always passes", S_, '"pass": got == want})', '"pass": True})', "test_a_replica_without_values_beyond_k_reads_premise_failed_z_and_is_written"),
    ("the refinement's fits record no z", S_, '                    record_z(state, "ref", X)\n', "",
     "test_a_replica_without_values_beyond_k_reads_premise_failed_z_and_is_written"),
    ("the analysis ignores z", SA, '        if not isinstance(z, dict) or z.get("pass") is not True:', "        if False:",
     "test_a_replica_without_values_beyond_k_reads_premise_failed_z_and_is_written"),
    ("a failed z witness drops the product", S_, '        meta = {**meta, "pfb_s": witness_block(state, s, o3)}\n',
     '        meta = {**meta, "pfb_s": witness_block(state, s, o3)}\n        if not meta["pfb_s"]["z"]["pass"]:\n'
     '            return 0\n', "test_a_replica_without_values_beyond_k_reads_premise_failed_z_and_is_written"),
    ("the analysis accepts a product with no witness block", SA,
     '        elif not isinstance(meta.get("pfb_s"), dict) or meta["pfb_s"].get("variant") != VARIANT:\n'
     '            why = "the product\'s meta has no pfb_s witness block of the pfb-s-edges/1 variant"\n', "",
     "test_a_product_without_the_witness_block_fails_the_binding"),
    ("the wrapper skips the estimator's fit", S_, "        record_z(self.state, self.role, X)\n        self.base.fit(X, y, sample_weight=sample_weight)\n",
     "        record_z(self.state, self.role, X)\n", "test_real_lightgbm_fits_carry_the_witnesses_and_pass_the_bound_g3"),
    # 7. D-STRAD
    ("D-STRAD classes swapped", S_, '        out.append({"simulation": n_sim, "observed": int(hf[~sim].sum())})\n',
     '        out.append({"simulation": int(hf[~sim].sum()), "observed": n_sim})\n',
     "test_prep_counts_are_zero_and_an_injected_observed_row_counts_one"),
    ("D-STRAD's envelope is half as wide", S_, "    h = E.half_step(u)\n", "    h = 0.5 * E.half_step(u)\n",
     "test_prep_counts_are_zero_and_an_injected_observed_row_counts_one"),
    ("realized crossings count every row as simulation", S_,
     '            sim = sim_fit[r] if name == "fit" else np.ones(d.shape[0], bool)\n', "            sim = np.ones(d.shape[0], bool)\n",
     "test_realized_crossings_are_g2s_rows_split_by_class"),
    ("a straddler at prep is not refused", S_, "            if bad:\n", "            if False:\n",
     "test_a_straddler_at_prep_refuses_and_writes_nothing"),
    ("a refused prep leaves its partial directory", S_, "            shutil.rmtree(tmp, ignore_errors=True)\n", "            pass\n",
     "test_a_straddler_at_prep_refuses_and_writes_nothing"),
    # 8. the derived files
    ("the job's time limit is an hour more", SB, "#SBATCH --time=0:50:00\n", "#SBATCH --time=1:50:00\n",
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the job accepts a stale root", SB, '[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || { record refused "the root is not fresh: $OUT exists"; exit 2; }\n', "",
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the smoke runs inside a job", SM, '[ -z "${SLURM_JOB_ID:-}" ] || no "this is a login-node step and runs outside any Slurm job"\n', "",
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the analysis's time limit is an hour", SA, "TIME_LIMIT_S = 3000", "TIME_LIMIT_S = 3600",
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the S job keeps PILOT-FB's family", SB, 'in pfbs_*) ;;', 'in pfb_*) ;;', "test_the_s_root_and_family_are_separate_from_pilot_fbs"),
    ("the S analysis keeps PILOT-FB's root", SA, 'ROOT_DECLARED = "/pscratch/sd/j/josephrb/pfbs-20261209"',
     'ROOT_DECLARED = "/pscratch/sd/j/josephrb/pfb-20261117"', "test_the_s_root_and_family_are_separate_from_pilot_fbs"),
    # 12. the derived stage copy (erratum 2): each allowed change reverted, and a line outside the allowlist per file
    ("the S copy keeps PILOT-FB's stage", CR, '"/pscratch/sd/j/josephrb/pfbs-20261209-stage"',
     '"/pscratch/sd/j/josephrb/pfb-20261117-stage"', "test_the_copy_stage_is_the_s_stage_and_binds_only_the_s_smoke"),
    ("the S copy's fence lacks pfbs_", CR, "|pfb_|pfbs_|", "|pfb_|", "test_the_copy_fence_holds_pfbs_beside_every_parent_family"),
    ("the S copy's fence drops pfb_ for pfbs_", CR, "|pfb_|pfbs_|", "|pfbs_|",
     "test_the_copy_fence_holds_pfbs_beside_every_parent_family"),
    ("the S copy's usage names the parent", CR, 'usage: pfb_s_copy_remote.py <deploy>', 'usage: pfb_copy_remote.py <deploy>',
     "test_the_copy_stage_is_the_s_stage_and_binds_only_the_s_smoke"),
    ("the S launcher pins the parent's sha", CL, "SHA=686006bbaf09a2f332f6f5a3fa14e9db0719cb8811af72ccdddc4f30d9351568",
     "SHA=6e38baa49a13c41a9370fe3db048e26fe0a5e382c78aca898e95d1ebb2c6faba",
     "test_the_copy_launcher_pins_and_sends_the_derived_remote"),
    ("the S launcher reads the parent remote", CL, 'S="$HERE/pfb_s_copy_remote.py"', 'S="$HERE/pfb_copy_remote.py"',
     "test_the_copy_launcher_pins_and_sends_the_derived_remote"),
    ("the S launcher's usage names the parent", CL, "# Usage: bash pfb_s_copy_launch.sh ", "# Usage: bash pfb_copy_launch.sh ",
     "test_the_copy_launcher_pins_and_sends_the_derived_remote"),
    ("the S copy calls RUNNING terminal", CR, '"COMPLETED", "FAILED", "CANCELLED",', '"COMPLETED", "FAILED", "CANCELLED", "RUNNING",',
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the S copy reads another A0 source", CR, 'A0_DIR_DECLARED = "/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A0"',
     'A0_DIR_DECLARED = "/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A1"', "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the S launcher's hop skips host keys", CL, "-o StrictHostKeyChecking=yes", "-o StrictHostKeyChecking=no", "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    ("the S launcher skips the capture check", CL,
     '[ "$got" = "$SHA" ] || { echo "STOP: the captured copy script is not the approved one (sha256 $got)"; exit 8; }\n', "",
     "test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines"),
    # 12b. erratum 3: the inputs are the ensemble stage's copies (one mutant per derived file, and the pins)
    ("the S job reads cov2d's original npz", SB, f"NPZ={DV.STAGED_NPZ}\n", f"NPZ={DV.ORIGINAL_NPZ}\n", "test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies"),
    ("the S smoke reads cov2d's original bkg", SM, f"BKG={DV.STAGED_BKG}\n", f"BKG={DV.ORIGINAL_BKG}\n", "test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies"),
    ("the S analysis checks cov2d's original npz", SA, f'NPZ = "{DV.STAGED_NPZ}"', f'NPZ = "{DV.ORIGINAL_NPZ}"', "test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies"),
    ("the S job's npz pin is changed", SB, "--expect-npz-sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f\n",
     "--expect-npz-sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649e\n", "test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies"),
    # 9. the bound files
    ("a bound file is edited", ED, "K = float(np.float32(1e-35))", "K = float(np.float32(1e-35))  # edited", "test_every_bound_file_is_at_its_bound_sha256"),
    # 10. O3
    ("O3 accepts any version", S_, "    if version != want:\n", "    if False:\n", "test_a_stub_4_5_0_refuses_and_4_6_0_passes"),
    ("O3 is checked after the probe runs", S_,
     "    try:\n        o3 = o3_check(lightgbm_version)\n    except Refusal as exc:\n        print(f\"refusing: {exc}\", file=sys.stderr)\n        return 5\n",
     "    o3 = None\n", "test_the_job_refuses_before_the_bound_probe_runs"),
    ("O3 ignores the receipt's exit", S_, ' or not text.rstrip().endswith("# exit 0")', "",
     "test_a_receipt_that_did_not_pass_refuses"),
]


def mirror(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    for e in REPO.iterdir():
        if e.name != "nd-unfolding":
            (repo / e.name).symlink_to(e)
    nd = repo / "nd-unfolding"
    nd.mkdir()
    for e in ND.iterdir():
        if e.name in FILES or e.name == "tests":
            continue
        if e.suffix == ".py" and e.is_file() and not e.is_symlink():
            # a copy: a module that puts Path(__file__).resolve().parent on sys.path would, as a symlink, put the live
            # tree first, and the mutated copies would never be imported
            (nd / e.name).write_bytes(e.read_bytes())
        else:
            (nd / e.name).symlink_to(e)
    for f in FILES:
        (nd / f).write_bytes((ND / f).read_bytes())
        (nd / f).chmod((ND / f).stat().st_mode & 0o777)
    tests = nd / "tests"
    tests.mkdir()
    for e in HERE.iterdir():
        if e.name in COPIED_TESTS:
            (tests / e.name).write_bytes(e.read_bytes())  # a copy: a symlink would resolve back to the real modules
        else:
            (tests / e.name).symlink_to(e)
    return nd


def run_suite(nd: Path) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"],
                       cwd=nd.parent, capture_output=True, text=True, timeout=3600,
                       env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1",
                            "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set:
    return set(re.findall(r"^(?:FAIL|ERROR): (\w+)", out, re.M))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-3000:])
        return 1
    print(f"unmutated suite: {ran.group(1)} tests OK, none skipped, in the mirrored tree")
    todo = [m for m in MUTATIONS if not a.only or a.only in m[0]]
    ok = True

    def one(m):
        label, fname, old, new, test = m
        src = (ND / fname).read_text()
        if src.count(old) != 1:
            return label, test, None, f"anchor occurs {src.count(old)} times"
        with tempfile.TemporaryDirectory() as d:
            nd = mirror(Path(d))
            (nd / fname).write_text(src.replace(old, new))
            _, out = run_suite(nd)
        return label, test, failing(out), ""

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, test, fails, why in ex.map(one, todo):
            if fails is None:
                print(f"MUTATION NOT APPLIED  {label}: {why}", flush=True)
                ok = False
                continue
            killed = test in fails
            ok &= killed
            print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:52s} by {test}"
                  + ("" if killed else f"  (failing: {sorted(fails)})"), flush=True)
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL", f"({len(todo)} mutations)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
