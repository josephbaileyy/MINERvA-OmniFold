"""Tests of the two committed lists: generators.tsv (G0-D) and survey_shapes.tsv.

generators.tsv: every row names a regular file that its own source line recorded.

The producer stops at a path that is not a regular file. The first list named the GiBUU directory, so part D would have
stopped at NERSC (found by cov2d, 2026-12-23). A source line is either "<sha256>  <path>" (a file, or a symlink to one) or an
`ls -l` row, which starts with "-" for a regular file. This test cannot tell a symlink from a file. The receipt of the
12-06 tar can: 93 of the 94 paths are regular files there, and the 94th, the job card, is in git (the review of #2411).

survey_shapes.tsv: every row is what the committed 1B branch survey says, and read_g0.py expects the same type and shape. The
first run stopped because the package took a list (MasterAnaDev_BlobNTracks) for one number per event, although the survey
lists its _sz branch.

Run: python3 -B test_generators.py   (standard library only; reads the repository's committed source files)
"""
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
import read_g0 as RD  # noqa: E402
SURVEY = "docs/orchestration/state/data-survey-20261022/outputs/followup/branches_fhc_%s_1B.json"
VTX_TITLE = ("docs/orchestration/runs/pet-typed-semantic-evidence-20260901/m60/outputs/probe_out.txt", 124)


def problems(text, read_line):
    """[(label, what is wrong)] for a list's text; read_line(path, n) returns line n of a committed file"""
    out, source, labels, paths = [], None, [], []
    for line in text.splitlines():
        m = re.fullmatch(r"# source: (\S+):(\d+)", line)
        if m:
            source = (m.group(1), int(m.group(2)))
        elif line.startswith("# source:"):
            source = None
        elif line and not line.startswith("#"):
            label, _, path = line.partition("\t")
            labels.append(label)
            paths.append(path)
            src = read_line(*source) if source else ""
            if not (re.fullmatch(r"[0-9a-f]{64}  " + re.escape(path), src)
                    or re.fullmatch(r"-[-rwxsStT]{9} .* " + re.escape(path), src)):
                out.append((label, "its source line does not record this path as a file: %r" % src))
            source = None
    out += [(x, "listed twice") for x in sorted(set(labels)) if labels.count(x) > 1]
    out += [(x, "listed twice") for x in sorted(set(paths)) if paths.count(x) > 1]
    return out, labels


def repo_line(path, n):
    lines = (REPO / path).read_text(encoding="utf-8").splitlines()
    return lines[n - 1] if 0 < n <= len(lines) else ""


class Generators(unittest.TestCase):
    def test_every_row_is_a_file_its_source_line_names(self):
        bad, labels = problems((HERE / "generators.tsv").read_text(encoding="utf-8"), repo_line)
        self.assertEqual(bad, [])
        self.assertEqual(len(labels), 94)
        self.assertEqual([x for x in labels if x.startswith("gibuu_task")], ["gibuu_task%d" % n for n in range(1, 81)])

    def test_a_directory_a_wrong_line_and_a_repeat_are_found(self):
        lines = {1: "a" * 64 + "  /d/one.root", 2: "drwxr-x--- 2 u g 4096 Jun  8 11:04 /d/dir",
                 3: "-rw-r----- 1 u g 7 Jun  8 11:04 /d/two.root"}
        good = "# source: S:1\none\t/d/one.root\n# source: S:3\ntwo\t/d/two.root\n"
        self.assertEqual(problems(good, lambda p, n: lines[n])[0], [])
        for text, label in (("# source: S:2\ndir\t/d/dir\n", "dir"), ("# source: S:1\nx\t/d\n", "x"),
                            ("# source: S:1-3 (a range)\nx\t/d/one.root\n", "x"), ("x\t/d/one.root\n", "x")):
            self.assertEqual([b[0] for b in problems(text, lambda p, n: lines[n])[0]], [label], text)
        self.assertEqual(len(problems(good + good, lambda p, n: lines[n])[0]), 4)


def shape_rows():
    """{sample: {branch: (type, shape)}} of survey_shapes.tsv"""
    out = {"mc": {}, "data": {}}
    for line in (HERE / "survey_shapes.tsv").read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            sample, branch, *rest = line.split("\t")
            assert branch not in out[sample], branch
            out[sample][branch] = tuple(rest)
    return out


class SurveyShapes(unittest.TestCase):
    IDENTITY = {"mc": {"mc_run", "mc_subrun", "mc_nthEvtInFile"}, "data": {"ev_run", "ev_subrun", "ev_gate", "vtx"}}

    def test_every_row_is_the_surveys(self):
        self.assertIn('"title": "vtx[4]/D"', repo_line(*VTX_TITLE))
        for s, rows in shape_rows().items():
            tree = json.loads((REPO / (SURVEY % s)).read_text(encoding="utf-8"))["trees"]["MasterAnaDev"]["branches"]
            types = {b[0]: b[1] for b in tree}
            for b, row in rows.items():
                shape = "list" if b + "_sz" in types else "fixed:4" if b == "vtx" else "one"
                self.assertEqual(row, (types[b], shape), (s, b))

    def test_the_reader_expects_the_same_branches_types_and_lists(self):
        for s, rows in shape_rows().items():
            self.assertEqual(set(rows), set(RD.expected_branches(s)) | self.IDENTITY[s])
            for b, t in RD.expected_branches(s).items():
                self.assertEqual(rows[b], (t, "list" if b in {**RD.LISTS, **RD.ARRAYS} else "one"), (s, b))


if __name__ == "__main__":
    unittest.main()
