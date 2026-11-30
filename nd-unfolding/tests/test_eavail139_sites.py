"""EAVAIL139 C-SITES and C-READERS (no ROOT).

C-SITES: the seven sites of #622 sec. 1 carry the charged-pion mass, the event loop's marker literal equals site
1's constant, and no charged-pion 135 / 0.135 remains on a site or a follower.

C-READERS: every tracked file that can read truth E_avail is classified below. A file counts if it names the
``MC_eavail`` branch, calls the truth collectors (``collect_signal_nd`` / ``collect_truth_denom_nd``), or uses the
axis registry (``EXTRA_AXES[...]``) and subscripts ``["truth"]`` (Grok read 1, MINOR 1: s5p_input_dumps reached
truth E_avail through the collectors and was missed). A file that is not classified, or a classification whose file no longer reads the branch,
fails. A ``routed`` file must import eavail_pion_mass.
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(1, str(REPO / "nd-unfolding"))
import eavail_pion_mass as epm  # noqa: E402

SITES = {   # path: (the line that must be present, the v1 text that must be gone)
    "MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h":
        (r"^\s*double mass_pion = 139\.57;", r"mass_pion = 135\b"),
    "3d-unfolding/genie/genie_to_xsec3d.py": (r"^MASS_PI_PM = 0\.13957\b", r"^MASS_PI_PM = 0\.135\b|E-0\.135;"),
    "3d-unfolding/genie/nuwro_to_flat_5d.C": (r"const double MPI = 0\.13957,", r"MPI = 0\.135,"),
    "3d-unfolding/genie/nuwro_to_flat.C": (r"const double MPI = 0\.13957,", r"MPI = 0\.135,|E-0\.135;"),
    "3d-unfolding/genie/gibuu_to_xsec3d.py": (r"^MASS_PI, MASS_P = 0\.13957, 0\.93827", r"^MASS_PI, MASS_P = 0\.135"),
    "3d-unfolding/genie/gibuu_to_xsec_eavailW.py":
        (r"^MASS_PI, MASS_P, M_NUCLEON, M_MU = 0\.13957,", r"^MASS_PI, MASS_P, M_NUCLEON, M_MU = 0\.135,"),
    "nd-unfolding/pet/pointcloud_projection.py": (r"^M_PION_EAVAIL = 139\.57$", r"^M_PION_EAVAIL = 135"),
}
FOLLOWERS = {
    "measurement-paper/phase1/mp2/mp2_s1_dump.py": r"E - 135\.0",
    "3d-unfolding/genie/genie_to_xsec3d.py": r"mass_pion=135 MeV",
}
CPP = "MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp"

OFF = "off-path"
READERS = {
    # ---- the product path (EAVAIL139-CODE-DESIGN.md sec. 0)
    "nd-unfolding/unfold_nd_omnifold_unbinned.py": ("routed", "the shared collectors; eavail_pion (D4)"),
    "nd-unfolding/eavail139_patch.py": ("routed", "D3's row readers (legacy, current, bank)"),
    "MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp":
        ("writer", "writes MC_eavail from CVUniverse::GetEAvailableTrue (site 1) and the D2 marker"),
    "measurement-paper/phase1/mp2/mp2_s1_dump.py":
        ("routed", "follower: MP-2's join control against the sha-pinned v1 omnifile, at the loop's constant"),
    "nd-unfolding/sweep_bank_5d.py":
        ("patched-not-rerun", "the v1 bank dumper (A2). The v2 bank comes from eavail139_patch.py bank, and a "
                              "re-dump with it records no key, so D5's preflight refuses it as a v2 input"),
    # ---- not on the product path of #622 sec. 2
    "2d-unfolding/cov2d/cov2d_receipt.py": (OFF, "2D (COV2D); the 2D result reads no truth E_avail (#622 sec. 2)"),
    "2d-unfolding/uq/bottom_line_test.py": (OFF, "the 2D/3D bottom-line test; not a v2 product"),
    "3d-unfolding/unfold_3d_omnifold_unbinned.py":
        (OFF, "the 3D driver; RE-1's 3D and 4D central values run unfold_nd (RE1-AMENDMENT-DECLARATION.md:60)"),
    "3d-unfolding/sbatch_evloop_array_3d.sh": (OFF, "comment naming the branch only"),
    "3d-unfolding/sbatch_evloop_array_3d_universes_full.sh": (OFF, "comment naming the branch only"),
    "measurement-paper/phase1/mp5/mp5_tune.py": (OFF, "MP-5's tune study; not in #622's product table"),
    "nd-unfolding/build_fps_prior_genie_5d.py": (OFF, "PET FPS prior envelope (O3, unpriced)"),
    "nd-unfolding/build_fps_prior_nuwro_5d.py": (OFF, "PET FPS prior envelope (O3, unpriced)"),
    "nd-unfolding/fps_gbdt_prior_reunfold_5d.py": (OFF, "PET FPS prior envelope (O3, unpriced)"),
    "nd-unfolding/dump_w_source_fps.py": (OFF, "PET FPS W source (O3, unpriced)"),
    "nd-unfolding/dump_td_q3.py": (OFF, "the 4D unified-throw cross-check (task 14); not in #622's product table"),
    "nd-unfolding/eavailW_covariance.py":
        (OFF, "the (E_avail, W) covariance (task 13). Not in #622 sec. 2's product table: flagged to the "
              "director for the binding"),
    "nd-unfolding/eavail_scale_study.py": (OFF, "a reco-scale study; it never touches truth E_avail"),
    "nd-unfolding/pet/configuration_comparison/characterize_eavail_endpoint.py": (OFF, "PET (O3, unpriced)"),
    "nd-unfolding/pet/dump_pointcloud_inputs.py": (OFF, "PET (O3, unpriced)"),
    "nd-unfolding/pet/improvement_campaign/phase_a/a2_feature_inventory.py": (OFF, "PET (O3, unpriced)"),
    "nd-unfolding/pet/improvement_campaign/phase_b/scalar/prepare_populations.py": (OFF, "PET (O3, unpriced)"),
    "nd-unfolding/pet/pointcloud_projection.py": (OFF, "PET (O3, unpriced); site 7 is its own constant"),
    "nd-unfolding/pet_lateral_band.py": (OFF, "PET lateral band (O3, unpriced)"),
    "nd-unfolding/pet_lateral_band_5d.py": (OFF, "PET lateral band (O3, unpriced)"),
    "nd-unfolding/q3_excess_projection.py": (OFF, "a 4D diagnostic projection; not in #622's product table"),
    "nd-unfolding/q3_vs_ascencio_metrics.py": (OFF, "a 4D diagnostic comparison; not in #622's product table"),
    "nd-unfolding/sweep_bank.py": (OFF, "the 4D (q3) bank; not in #622's product table"),
    "nd-unfolding/nn_dump_inputs.py": ("routed", "A1's dumper; --eavail-pion-mass-mev into the collectors (D4)"),
    "nd-unfolding/s5p_input_dumps.py":
        ("patched-not-rerun", "the v1 detector and lateral dumper (A3, A4, A8). v2's come from eavail139_patch.py "
                              "detector and npz, and a re-dump records no key, so D5's preflight refuses it"),
    "nd-unfolding/rdx/rdx_dump.py": (OFF, "RDX's dump (s5p_input_dumps lateral plus a sidecar); not in #622's table"),
    "nd-unfolding/rdx/rdx_probe_walk.py": (OFF, "RDX's login timing probe; not a product"),
    "nd-unfolding/unified_throw.py": (OFF, "the prepub unified-throw cross-check (item 1); not in #622's table"),
    "nd-unfolding/compare_unified_throw.py": (OFF, "the unified-throw vs block-sum cross-check; not in #622's table"),
    "nd-unfolding/excess_eavail_W.py": (OFF, "the high-E_avail excess localization study; not in #622's table"),
    "nd-unfolding/eavail139_mutation.py":
        (OFF, "the mutation runner; the string appears only in its S_NEW_READER mutant, which edits a copy"),
}
CLASSES = {"routed", "writer", "patched-not-rerun", OFF}


def tracked(*patterns):
    r = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--", *patterns], capture_output=True, check=True)
    return [p for p in r.stdout.decode().split("\0") if p]


def readers():
    out = set()
    lit = re.compile(r"MC_eavail|collect_(signal|truth_denom)_nd\(")
    reg, sub = re.compile(r"EXTRA_AXES\["), re.compile(r"\[[\"']truth[\"']\]")
    for p in tracked("*.py", "*.C", "*.cxx", "*.cpp", "*.cc", "*.h", "*.sh"):
        if p.startswith("docs/") or "/tests/" in p or "/test/" in p or Path(p).name.startswith("test_"):
            continue
        f = REPO / p
        t = f.read_text(errors="replace") if f.is_file() else ""
        if lit.search(t) or (reg.search(t) and sub.search(t)):
            out.add(p)
    return out


class TestSites(unittest.TestCase):
    def test_each_site_carries_the_charged_pion_mass(self):
        for path, (want, gone) in SITES.items():
            text = (REPO / path).read_text()
            self.assertRegex(text, re.compile(want, re.M), path)
            self.assertNotRegex(text, re.compile(gone, re.M), path)

    def test_followers_carry_no_v1_literal(self):
        for path, gone in FOLLOWERS.items():
            self.assertNotRegex((REPO / path).read_text(), gone, path)

    def test_marker_literal_equals_site_1_and_the_helper(self):
        cpp = (REPO / CPP).read_text()
        m = re.findall(r'TNamed\("eavail_mass_pion_MeV", "([0-9.]+)"\)', cpp)
        self.assertEqual(len(m), 1)
        h = re.search(r"double mass_pion = ([0-9.]+);", (REPO / list(SITES)[0]).read_text())
        self.assertEqual(float(m[0]), float(h.group(1)))
        self.assertEqual(float(m[0]), epm.MPI_PM_MEV)
        self.assertIn(f'"{epm.LOOP_MARKER}"', cpp)

    def test_python_site_constants_equal_the_helper(self):
        sys.path.insert(1, str(REPO / "3d-unfolding" / "genie"))
        text = (REPO / "3d-unfolding/genie/genie_to_xsec3d.py").read_text()
        v = float(re.search(r"^MASS_PI_PM = ([0-9.]+)", text, re.M).group(1))
        self.assertEqual(v * 1000.0, epm.MPI_PM_MEV)


# The v1 commit the two v1-provenance pins are checked against: main where this package branched (before
# site 1). D8's follow-up may replace it with the first parent of site 1's merge, which holds the same bytes for
# both files.
V1_PROVENANCE_REV = "aae9cf152cc1878dd66da73d5c25a9933d8956f1"
V1_PROVENANCE_PINS = (
    ("MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp",
     "nd-unfolding/pet/sbatch_p3f_pet_fullevent_evloop_array.sh"),
    ("measurement-paper/phase1/mp2/mp2_s1_dump.py",
     "docs/orchestration/state/measurement-scoping/r10/config.json"),
)


class TestV1ProvenancePins(unittest.TestCase):
    """The director's condition: each KNOWN_PREEXISTING entry EAVAIL139 added is exact and equals the v1 bytes."""

    def test_each_entry_equals_the_v1_bytes_at_the_recorded_v1_sha(self):
        import hashlib
        sys.path.insert(1, str(REPO / "docs" / "orchestration"))
        import verify_hash_bindings as vhb
        for path, source in V1_PROVENANCE_PINS:
            entries = [e for e in vhb.KNOWN_PREEXISTING if e[0] == path and e[1] == source]
            self.assertEqual(len(entries), 1, (path, source))
            v1 = subprocess.run(["git", "-C", str(REPO), "show", f"{V1_PROVENANCE_REV}:{path}"],
                                capture_output=True, check=True).stdout
            self.assertEqual(entries[0][2], hashlib.sha256(v1).hexdigest(), path)
            self.assertNotEqual(entries[0][2], hashlib.sha256((REPO / path).read_bytes()).hexdigest(),
                                f"{path} equals its v1 bytes again: the entry is dead and must go")


class TestReaders(unittest.TestCase):
    def test_every_reader_is_classified_and_every_class_names_a_reader(self):
        found = readers()
        self.assertEqual(sorted(found - set(READERS)), [], "unclassified MC_eavail readers")
        self.assertEqual(sorted(set(READERS) - found), [], "classified files that no longer read MC_eavail")

    def test_classes_and_reasons(self):
        for path, (cls, why) in READERS.items():
            self.assertIn(cls, CLASSES, path)
            self.assertGreater(len(why.strip()), 10, path)

    def test_routed_files_import_the_helper(self):
        for path, (cls, _) in READERS.items():
            if cls == "routed":
                self.assertRegex((REPO / path).read_text(), re.compile(r"^\s*import eavail_pion_mass as epm", re.M),
                                 path)


if __name__ == "__main__":
    unittest.main()
