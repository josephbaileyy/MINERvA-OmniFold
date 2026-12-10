"""Tests for tools/v1_copy_eligible.py: one pytest test per fixture case and one per mutant (director, 2026-12-10).

Each case builds on a throwaway git repo (main base, a main change, a note/v1 lineage lacking a guard) and asserts the
verdict. Each mutant edits one rule out of the script's source and must flip at least one case's verdict.
"""
from __future__ import annotations

import importlib.util
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("v1_copy_eligible", os.path.join(HERE, "v1_copy_eligible.py"))
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASES = ["eligible", "extra-file", "resolver-touched", "not-a-copy", "conflicting", "v1-diverged",
         "conflict-markers-committed", "merged-no-base", "merged-explicit-base", "bad-explicit-base"]


@pytest.fixture(scope="module")
def fx(tmp_path_factory):
    return mod._fixture(str(tmp_path_factory.mktemp("v1copy")))


def test_case_list_is_complete(fx):
    assert sorted(fx["cases"]) == sorted(CASES)


@pytest.mark.parametrize("name", CASES)
def test_case(fx, name):
    one = dict(fx, cases={name: fx["cases"][name]})
    assert mod._run_cases(mod.decide, one) == []


@pytest.mark.parametrize("mutant", [m[0] for m in mod.MUTANTS])
def test_mutant_is_caught(fx, mutant):
    src = open(os.path.join(HERE, "v1_copy_eligible.py")).read()
    _, old, new = next(m for m in mod.MUTANTS if m[0] == mutant)
    assert src.count(old) == 1, f"mutant '{mutant}' no longer matches the source"
    ns: dict = {}
    exec(compile(src.replace(old, new), "<mutant>", "exec"), ns)
    assert mod._run_cases(ns["decide"], fx) != [], f"mutant '{mutant}' survives every case"


def test_cli_fails_closed_on_bad_input(capsys):
    assert mod.main(["not-a-sha", "x", "y"]) == 1
    assert capsys.readouterr().out.strip().startswith("V1-COPY :: FULL-GATES")
