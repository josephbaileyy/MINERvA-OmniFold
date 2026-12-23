#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_place.py, nd-unfolding/v2_closed.py and of the ``ch`` part of nd-unfolding/fd_gencmp139.py, each run against its tests. The broken text is
handed to the tests in memory; no file is changed.
    python3 -B mutants.py        exit 0 when the tests pass and every broken copy fails them"""
import subprocess
import sys
from pathlib import Path

ND = Path(__file__).resolve().parents[4] / "nd-unfolding"
PLACE = [
    ("a file isn't checked", "    need(want is None or hashlib.sha256(raw).hexdigest() == want,", "    need(True,"),
    ("a link is followed", "p.is_file() and not p.is_symlink()", "p.is_file()"),
    ("nobody asks what is committed", "    committed(root)\n", ""),
    ("it works in any checkout", "    d = C.closed(root)\n", "    d = root.parent\n"),
    ("any scratch folder passes", 'need(a.scratch.resolve() == d / "scratch",', "need(True,"),
    ("a file that git ignores isn't seen", '"--ignored", ', ""),
    ("git's failure isn't seen", "need(r.returncode == 0,", "need(True,"),
    ("an empty folder passes", '    need(here, f"{d} is empty")\n', ""),
    ("a folder that is a link passes", "d.is_dir() and not d.is_symlink()", "d.is_dir()"),
    ("a run that didn't end with 0 passes", 'rec["rc"]) == ("v2", step, 0)', '0) == ("v2", step, 0)'),
    ("version 1's run passes", '(rec["profile"], rec["command"]', '("v2", rec["command"]'),
    ("another step's run passes", '(rec["profile"], rec["command"]', '(rec["profile"], step'),
    ("cpl-chain without a block passes", '    need((block is not None) == (step == "cpl-chain"), "--block goes with cpl-chain, and cpl-chain with --block")\n', ""),
    ("the block given isn't checked", "        read(Path(block[0]), block[1])\n", ""),
    ("the two blocks aren't compared", 'need(hashlib.sha256(read(d / "with/block/cpl_block.npz")).hexdigest() == block[1],', "need(True,"),
    ("the run's record isn't kept", '    out = {f"{RECEIPTS}{step}/PROFILE.json": d / "PROFILE.json"}', "    out = {}"),
    ("a folder loses its layout", "{b}/{f.relative_to(d / a)}", "{b}/{f.name}"),
    ("another set passes", '(rec.get("set"), rec.get("def")) == (which, "139")', 'rec.get("def") == "139"'),
    ("a set at 135 passes", '(rec.get("set"), rec.get("def")) == (which, "139")', 'rec.get("set") == which'),
    ("the set's two lists aren't compared", ' and {p["path"]: p["sha256"] for p in rec["predictions"]} == sums', ""),
    ("one more file in a set passes", 'need({str(f.relative_to(d)) for f in tree(d)} ==', "need(True or {0} =="),
    ("a listed file isn't checked", 'None if a == "predictions.json" else sums[a]', "None"),
    ("a universe that the readout doesn't name", 'need(set(places) <= set(sums),', "need(True,"),
    ("V_F isn't named", 'need(set(sums) == {"V_F.csv"},', "need(True,"),
    ("a taken place is written over", '    need(not taken, f"{len(taken)} places are taken, nothing was copied: {taken[:3]}")\n', ""),
    ("half of the files stay after a failure", "            p.unlink(missing_ok=True)\n", "            pass\n"),
    ("the list isn't written", ' | {at(f"{RECEIPTS}placed/{name}.tsv"): ("\\n".join(lines) + "\\n").encode()}', ""),
    ("the list has other digests", 'f"{hashlib.sha256(raw).hexdigest()}  {b}', 'f"{hashlib.sha256(raw).hexdigest()[::-1]}  {b}'),
    ("a file goes to the repository instead of the scratch folder", 'scratch / place[3:] if place.startswith("$P/")', 'root / place[3:] if place.startswith("$P/")'),
    ("run E's own assembly isn't placed", ', "$P/run-e/inputs/s1/s1_assembly.npz")', ",)"),
    ("the C_PL deposit isn't placed", '"data-product", "deposit-candidate", "figures", "table")}\n    | {"chain.json": FD + "receipts-ct', '"data-product", "figures", "table")}\n    | {"chain.json": FD + "receipts-ct'),
    ("the CH figures' list isn't placed", '"with/figures.sha256": FD + "gencmp-e/a2/run/receipts/figures-a2.sha256",\n', ""),
    ("the V_F readouts go to the wrong side", "vf-{x}-{s}\" for s in", "vf-{s}-{x}\" for s in"),
    ("the audit isn't placed where it is read", '"readout/fd_ct_5b_audit.json"', '"readout/fd_ct_audit.json"'),
]
CLOSED = [
    ("a folder that others can read passes", "stat.S_IMODE(st.st_mode) == 0o700 and", "True and"),
    ("make leaves the folder open", "    os.chmod(d, 0o700)\n", "    os.chmod(d, 0o755)\n"),
    ("a place in a checkout passes", 'need(not any((p / ".git").exists() for p in (d, *d.parents)),', "need(True,"),
    ("a place under the hub passes", "need(not d.is_relative_to(HUB) and not d.is_relative_to(HUB.resolve()),", "need(True,"),
    ("make doesn't ask where", "    outside(d.resolve())\n", ""),
    ("a remote passes", 'need(git(root, "remote") == "",', "need(True,"),
    ("make leaves the remote", '    git(root, "remote", "remove", "origin")\n', ""),
    ("the shared repository's branches stay", '        git(root, "update-ref", "--no-deref", "-d", b)\n', "        pass\n"),
    ("a changed setting passes", 'need(git(root, "config", "--local", "--get-all", k, ok=(0, 1)).splitlines() == want,', "need(True,"),
    ("a push address leads somewhere", '"https://", "http://", "ssh://", "git@", "git://", "file://", "/", ".", "~"', '"ftp://", "."'),
    ("its branches show in a fetch", '"transfer.hideRefs": ["refs/", "HEAD"], ', ""),
    ("its HEAD shows in a fetch", '["refs/", "HEAD"]', '["refs/"]'),
    ("the hook lets a push through", ">&2\\nexit 1\\n", ">&2\\nexit 0\\n"),
    ("another hook passes", "hook.read_text() == HOOK and ", ""),
    ("a hook that can't run passes", " and os.access(hook, os.X_OK)", ""),
    ("hooks elsewhere pass", '.strip() == str(hook.parent),', '.strip() != "",'),
    ("another branch passes", 'ok=(0, 1)).strip() == BRANCH,', 'ok=(0, 1)).strip() != "x",'),
    ("another worktree passes", '.count("worktree ") == 1,', '.count("worktree ") > 0,'),
    ("a missing folder passes", "need((d / x).is_dir() and not (d / x).is_symlink(),", "need(True,"),
    ("run doesn't ask", "    d = closed(root)\n    need(re.fullmatch", "    d = Path(root).resolve().parent\n    need(re.fullmatch"),
    ("commit doesn't ask", "    closed(root)\n    need(re.fullmatch", "    need(re.fullmatch"),
    ("errors reach the screen", "stderr=e, cwd", "stderr=None, cwd"),
    ("the output is shown", "    print(f\"{n:03d} {name}: rc {rc}", "    print(text.read_text())\n    print(f\"{n:03d} {name}: rc {rc}"),
    ("the exit code is lost", "    return rc\n", "    return 0\n"),
    ("the start isn't written", '    row("START", ', '    ("START", '),
    ("temporary files go elsewhere", '"TMPDIR": str(d / "tmp"), ', ""),
    ("another checkout's program runs", "Path(argv[0]).resolve().is_relative_to(root) and ", ""),
    ("output goes outside", "out.is_relative_to(d) and ", ""),
    ("an output is written over", "not os.path.lexists(out),", "True,"),
    ("what git ignores is left out without a word", '"--ignored", ', ""),
    ("a commit takes other files along", '"--sparse", "--", *there)', '"--sparse", "--", ".")'),
    ("a commit isn't marked preliminary", "PRELIMINARY. ", ""),
]
CH = [
    ("defs.json isn't checked", "    if sha(defs[0]) != defs[1]:", "    if False:"),
    ("a defs.json at 135 passes", 'd.get("schema"), d.get("def"), d.get("refs_sha256")', 'd.get("schema"), "139", d.get("refs_sha256")'),
    ("another schema passes", '(d.get("schema"), d.get("def")', '("fd-gencmp-defs/1", d.get("def")'),
    ("other references pass", 'd.get("refs_sha256"), d.get("result"', 'refs_sha, d.get("result"'),
    ("another result passes", 'd.get("result", {}).get("sha256")) !=', "result_sha) !="),
    ("a missing carbon row isn't a stop", '    if not all("carbon" in', '    if False and not all("carbon" in'),
    ("Stage G isn't compared", "                             abs(a / b - 1) <= G.TOL_A0,", "                             True,"),
    ("Stage G is compared loosely", "                             abs(a / b - 1) <= G.TOL_A0,", "                             abs(a / b - 1) <= 1e-5,"),
    ("only NuWro is compared", 'for n in ("nuwro", "gibuu"):\n', 'for n in ("nuwro",):\n'),
    ("only the total is compared", '                for part in ("total", "shape_only"):', '                for part in ("total",):'),
    ("the generators' definitions are compared with Stage G", 'c["analysis_definitions"]["chi2"][key][part]', 'c["generator_definitions"]["chi2"][key][part]'),
    ("the matrix without C_PL isn't compared", '{G.READOUT_REPORTED: "reported", G.READOUT_NOPL: "without_C_PL5D"}', '{G.READOUT_REPORTED: "reported"}'),
    ("the record doesn't say what A0 rests on", 'G.Inputs, at["A0"] = through_defs(refs_sha, result[1], defs), AT_139_A0', "G.Inputs = through_defs(refs_sha, result[1], defs)"),
    ("the record doesn't name defs.json", '**({"defs_sha256": defs[1]} if defs else {}),', ""),
    ("ch runs without --defs at 139", '        if (refs["def"] == "139") != (a.defs is not None):', "        if False:"),
]
RUN = """import sys, types, unittest
sys.path[:0] = [{nd!r}, {nd!r} + '/tests']
m = types.ModuleType({mod!r}); m.__file__ = {src!r}; sys.modules[{mod!r}] = m
exec(compile(sys.stdin.read(), {src!r}, 'exec'), m.__dict__)
import {test} as T
assert T.{name} is m
unittest.main(module=T, argv=['x', '-f'{only}])
"""


def run(mod: str, test: str, name: str, only: str, text: str) -> tuple[int, str]:
    code = RUN.format(nd=str(ND), mod=mod, src=str(ND / f"{mod}.py"), test=test, name=name, only=only)
    r = subprocess.run([sys.executable, "-B", "-c", code], input=text, capture_output=True, text=True, timeout=300)
    lines = [x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:", "Ran "))]
    return r.returncode, (lines or r.stderr.splitlines()[-1:] or ["?"])[0]


def main() -> int:
    bad = n = 0
    for mod, test, name, only, copies in (("v2_place", "test_v2_place", "L", "", PLACE), ("v2_closed", "test_v2_closed", "C", "", CLOSED),
                                          ("fd_gencmp139", "test_fd_gencmp139", "W", ", 'Refs.test_refs_then_defs_then_ch', 'Refs.test_ch_refuses_another_stage_g_or_another_defs'", CH)):
        src = (ND / f"{mod}.py").read_text()
        rc, said = run(mod, test, name, only, src)
        print(f"{mod} unbroken: {rc} {said}", flush=True)
        bad += rc != 0
        for what, a, b in copies:
            if src.count(a) != 1:
                raise SystemExit(f"STOP {what}: its text is there {src.count(a)} times")
            rc, said = run(mod, test, name, only, src.replace(a, b))
            ok = rc != 0 and said.startswith(("FAIL:", "ERROR:"))
            bad += not ok
            n += 1
            print(f"{'CAUGHT  ' if ok else 'SURVIVED'} {what} | {said[:140]}", flush=True)
    print("all caught" if not bad else f"{bad} NOT caught", f"({n} broken copies)")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
