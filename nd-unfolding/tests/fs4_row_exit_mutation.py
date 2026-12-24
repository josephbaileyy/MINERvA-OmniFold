#!/usr/bin/env python3
"""Mutation check of tests/test_fs4_row_exit.py: each planted fault in fs4_row_exit.py must fail its named test.

    nice -n 19 python3 -B nd-unfolding/tests/fs4_row_exit_mutation.py
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE.parent / "fs4_row_exit.py").read_text()
SUITE = HERE / "test_fs4_row_exit.py"
MUTANTS = [
    ("the exit routines run", "        os._exit(rc)\n", "        sys.exit(rc)\n", "test_a_crash_in_an_exit_routine_no_longer_changes_the_code"),
    ("every end is 0", "        os._exit(rc)\n", "        os._exit(0)\n", "test_the_programs_own_code_comes_through"),
    ("a number's low byte 0 is 0", "(code & 0xFF) or (1 if code else 0)", "code & 0xFF", "test_a_nonzero_code_never_becomes_0"),
    ("a text is 0", "    print(code, file=sys.stderr)\n    return 1\n", "    print(code, file=sys.stderr)\n    return 0\n",
     "test_a_text_or_another_object_is_printed_and_gives_1"),
    ("a text is not printed", "    print(code, file=sys.stderr)\n", "", "test_a_text_or_another_object_is_printed_and_gives_1"),
    ("an exception is 0", "isinstance(exc, KeyboardInterrupt) else 1", "isinstance(exc, KeyboardInterrupt) else 0",
     "test_an_uncaught_exception_gives_1_and_its_traceback"),
    ("an exception's traceback is not printed", "        sys.excepthook(type(exc), exc, exc.__traceback__)\n", "",
     "test_an_uncaught_exception_gives_1_and_its_traceback"),
    ("this file's frame is shown", "tb.tb_next or tb", "tb", "test_an_uncaught_exception_gives_1_and_its_traceback"),
    ("a failure in the wrapper is 0", "    rc = 1\n    try:\n", "    rc = 0\n    try:\n", "test_other_ends_are_not_0"),
    ("Python's output is not flushed", "                f.flush()\n", "                pass\n", "test_all_output_is_out_before_the_end"),
    ("C's output is not flushed", "ctypes.CDLL(None).fflush(None) == 0 and ok", "ok", "test_all_output_is_out_before_the_end"),
    ("a failed flush is 0", "        rc = rc if flush() else rc or 120\n", "        flush()\n", "test_output_that_cannot_be_written_is_not_0"),
    ("a failed flush hides the code", "else rc or 120", "else 120", "test_output_that_cannot_be_written_is_not_0"),
    ("threads are not waited for", "            t.join()\n", "            pass\n", "test_a_thread_that_is_no_daemon_is_waited_for"),
    ("daemon threads are waited for", " and not t.daemon", "", "test_a_thread_that_is_no_daemon_is_waited_for"),
    ("sys.argv keeps the wrapper", "        sys.argv = list(argv)\n", "", "test_the_program_sees_what_python3_shows_it"),
    ("__file__ is as given", "    main.__file__ = path\n", "    main.__file__ = argv[0]\n", "test_the_program_sees_what_python3_shows_it"),
    ("sys.path[0] is the wrapper's", "        sys.path[0] = os.path.dirname(os.path.realpath(path))\n", "",
     "test_a_module_beside_the_program_is_found_and_annotations_are_not_inherited"),
    ("__main__ stays the wrapper", '        sys.modules["__main__"] = main\n', "", "test_the_program_sees_what_python3_shows_it"),
]


def run(source: str, test: str | None) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as d:
        w = Path(d) / "fs4_row_exit.py"
        w.write_text(source)
        p = subprocess.run([sys.executable, "-B", str(SUITE)] + (["-k", test] if test else []), capture_output=True, text=True,
                           env={**os.environ, "FS4_ROW_EXIT": str(w)}, timeout=300)
    return p.returncode, p.stderr


def main() -> int:
    rc, err = run(SRC, None)
    if rc != 0 or "skipped" in err:
        print(f"UNMUTATED: rc {rc}\n{err[-2000:]}")
        return 1
    bad = [m[0] for m in MUTANTS if SRC.count(m[1]) != 1]
    if bad:
        print(f"these faults have no single place in the file: {bad}")
        return 1
    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda m: run(SRC.replace(m[1], m[2]), m[3]), MUTANTS))
    n = 0
    for (label, _, _, test), (rc, err) in zip(MUTANTS, res):
        ok = rc != 0 and "Ran 1 test" in err
        n += ok
        print(f"{'KILLED  ' if ok else 'SURVIVED'} {label} [{test}]")
    print(f"ROW EXIT MUTATION :: {'PASS' if n == len(MUTANTS) else 'FAIL'} {n}/{len(MUTANTS)}")
    return 0 if n == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
