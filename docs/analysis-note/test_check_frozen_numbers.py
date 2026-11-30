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


def test_pins_carry_reasons():
    assert cfn.PINS, "the pin table is empty"
    for label, (number, reason) in cfn.PINS.items():
        assert label.startswith("sec:") and number and "rc11" in reason, (label, number, reason)
