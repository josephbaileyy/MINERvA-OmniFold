#!/usr/bin/env python3
"""Runs mutate_cov2d_condb_guard.py's MUTANTS against the rev-12 guard, minus the mutants whose target string no longer
occurs once: 3 already dead at rev 11.1 (their strings left the guard before 11.1) and 7 superseded by 'r12 retarget:'
entries aimed at the same defect in the new code. Every other mutant must be KILLED. usage: python3 run_mutants_r12.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["MUT_GUARD"] = os.path.join(HERE, "cov2d_condb_guard.sh")
sys.path.insert(0, HERE)
import mutate_cov2d_condb_guard as m
DEAD_AT_R111 = {"drop stderr merge", "ignore sacct rc", "exempt count line dropped"}
SUPERSEDED = {"exempt row resets bad", "only RUNNING refuses", "state not first word", "exempt by name only (any JobID)",
              "exempt by JobID only (any name)", "exempt row not counted", "several rows per pair allowed"}
src = open(m.GUARD).read()
skip = [n for n, o, _ in m.MUTANTS if src.count(o) != 1]
assert set(skip) == DEAD_AT_R111 | SUPERSEDED, sorted(set(skip) ^ (DEAD_AT_R111 | SUPERSEDED))
for n in sorted(DEAD_AT_R111):
    print(f"SKIP {n}: dead at rev 11.1 (target string absent there too)")
for n in sorted(SUPERSEDED):
    print(f"SKIP {n}: superseded by its 'r12 retarget:' entry")
m.MUTANTS = [t for t in m.MUTANTS if t[0] not in skip]
sys.exit(m.main())
