"""pytest collection of check_frozen_numbers.py's self-test cases, one test per case (so -rA lists each)."""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("check_frozen_numbers", str(HERE / "check_frozen_numbers.py"))
cfn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cfn)


@pytest.mark.parametrize("case", cfn.CASES, ids=[c[0] for c in cfn.CASES])
def test_case(case):
    ok, msg = cfn.run_case(case)
    assert ok, msg


def test_labels_carry_reasons():
    assert cfn.LABELS, "the label table is empty"
    for label, (cited, reason) in cfn.LABELS.items():
        assert label.startswith("sec:") and cited and "rc11" in reason, (label, cited, reason)


def test_no_number_is_pinned():
    """Joseph, 2026-12-02 (item 7): any renumbering of a cited section must pass, for every cited label."""
    for label in cfn.LABELS:
        aux = "".join(l + "\n" for l in cfn.GOOD_AUX.split("\n")
                      if l and (not l.startswith("\\newlabel{" + label + "}")))
        aux += "\\newlabel{" + label + "}{{9.8.7}{99}{Moved}{subsubsection.9.8.7}{}}\n"
        ok, msg = cfn.run_case(("renumbered " + label, aux, False, cfn.LABELS, False, ""))
        assert ok, msg
