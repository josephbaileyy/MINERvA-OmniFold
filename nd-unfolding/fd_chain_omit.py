"""Steps a v2 profile may leave out of the C_PL and V_F chains and of phase 2, by name and with a reason (fd_chain_profile.py).

The chain tools' files stay byte-unchanged, because their records carry the tools' own sha256. A step is left out by
editing the text of the chain functions in memory: each edit below names the text it replaces, which must be in the
function exactly once, so a changed tool stops here instead of running half an edit. Nothing is put in a left-out step's
place: no file is written for it, and nothing that would read its output runs.

f0, f0b, f1   the closure grades. Left out together: the edits are written for all three, and f1 reads f0b.
figures       the ratio, modes and sens figures and their check. Readers of the figures' sidecars in the V_F chain go with them.
              When f0b goes and the figures stay, they are drawn with fd_g_figures.py's --without-f0b and f0b's reason: control S
              on Stage G's own S1 product and block takes the place of F0b's checks (the director's ruling of 2026-12-22).
prr, rsn, xk  phase 2's three recomputations from fetched files. prr reads F0b's readout and rsn F1's, so they go when f0b goes.
vatlas        reads F0b's readout beside the new matrix, so it goes when f0b goes.
eav           grades the first-order shift from 135 to 139 MeV.
e2, e2sens    stay dated 135 records, and gover is dropped (the director's rulings of 2026-12-22). Their records may stay v1's.
cr-verdict    cr is made, and its 2D outcomes and their rule are null: the scan that supports them was run at 135 MeV.
cr            is not made here: v2_cr.py makes version 2's quadrant comparison straight from the final product, as differences only.
              xk makes cr too, so it goes when cr goes.
"""
from __future__ import annotations

import inspect

STEPS = ("f0", "f0b", "f1", "figures", "vatlas", "eav", "e2", "e2sens", "gover", "prr", "rsn", "xk", "cr", "cr-verdict")
CLOSURE = {"f0", "f0b", "f1"}
READ_CLOSURE = ("vatlas", "prr", "rsn")                      # each reads F0b's or F1's readout
FIGURES_ALONE = "figures without f0b"                        # not a step: the edits made when f0b goes and the figures stay
# {phase 2 readout: the fd_vf_p2 constants it is made from}. fd_vf_p2 takes a committed record and changes only the matrix,
# so a new profile's record and matrices must all be new: on v1's, the readout would hold 135 MeV numbers
RECORDS = {
    **{k: (k.upper(), "OLD_DP_CPL", "VF_DP") for k in ("gover", "cr")},
    **{k: (k.upper(), "CPL_BLOCK", "OLD_DP_CPL", "VF_DP") for k in ("gch", "gnat")},
    "gdefs": ("GDEFS", "E1_VF", "CPL_BLOCK", "OLD_DP_CPL", "VF_DP"),
    "e2": ("E2", "E1_OLD", "E1_VF", "CPL_BLOCK", "OLD_DP_CPL", "VF_DP"),
    "e2sens": ("E2SENS", "E2", "E1_OLD", "E1_VF", "CPL_BLOCK", "OLD_DP_CPL", "VF_DP"),
}

# {module.function: [(the step whose leaving out makes the edit, or FIGURES_ALONE, old text, new text)]}
EDITS = {
    "fd_cpl_addition.step_argv": [
        (FIGURES_ALONE, '"--f0b-readout", str(up["f0b"]),\n',
         '"--without-f0b", WITHOUT_F0B, "--s1-npz", str(p.s1_npz), "--extra-block-npz", xb[1],\n'),
    ],
    "fd_cpl_addition.curated": [
        ("f0b", 'for r in ("f0b", "f1"):\n        report("T", f"{r}\'s truths', 'for r in ():\n        report("T", f"{r}\'s truths'),
        ("f0b", 'for r in ("f0b", "f1"):\n        truths[r] = [', 'for r in ():\n        truths[r] = ['),
        ("f0b", 'for grp in old[r]["triggers"]["by_group"]} for r in ("f0b", "f1")}',
         'for grp in old[r]["triggers"]["by_group"]} for r in ()}'),
    ],
    "fd_cpl_addition.table_md": [("f0b", 'for k in ("f0b", "f1"):', "for k in ():")],
    "fd_cpl_addition.without_arm": [
        ("figures", '''    fig = W / "figures"
    c.run("figures", "without", "fd_g_figures", step_argv(p, "figures", xb, xb0, up, fig, "without"),
          [fig / f"{n}{e}" for n in FIG_NAMES for e in (".pdf", ".json")], 75)
    cfig = p.T / "fd/figures"
    for n in FIG_NAMES:
''', '''    for n in ():
'''),
    ],
    "fd_cpl_addition.with_arm": [
        ("f0b", '''    b = json.loads(out["f0b"].read_bytes())
    c.check("S f0b: its sqrt(diag(C_total + X))/f is sqrt(diag(C_rep))/f",
            F.worst(np.array(b[f"relative_sigma_plus_{NAME}"]["C_total"]), rep) <= TOL, None)
''', ""),
        (FIGURES_ALONE, '''          pins={**pins_of("fd_g_figures", "PINS"), "g_readout": H["g"], "g_diag_readout": H["g_diag"],
                "g_followup_readout": H["g_followup"], "g_sens2_readout": H["g_sens2"], "f0b_readout": H["f0b"]})
''', '''          pins={"definition": pins_of("fd_g_figures", "PINS")["definition"], "g_readout": H["g"],
                "g_diag_readout": H["g_diag"], "g_followup_readout": H["g_followup"], "g_sens2_readout": H["g_sens2"]})
'''),
        ("figures", '''    fig = Wd / "figures"
    c.run("figures", "with", "fd_g_figures", step_argv(p, "figures", xb, xb0, up, fig, "with"),
          [fig / f"{n}{e}" for n in FIG_NAMES for e in (".pdf", ".json")], 75,
          pins={**pins_of("fd_g_figures", "PINS"), "g_readout": H["g"], "g_diag_readout": H["g_diag"],
                "g_followup_readout": H["g_followup"], "g_sens2_readout": H["g_sens2"], "f0b_readout": H["f0b"]})
    c.run("figures_check", "with", "fd_g_figures_check", step_argv(p, "figures_check", xb, xb0, up, fig, "with"),
          [], 75)
''', ""),
    ],
    "fd_vf_addition.run_s": [
        ("f0b", '''    out["f0b_npz"], out["f1_npz"] = W / "fd_f0b_experiments.npz", W / "fd_f1_experiments.npz"
    c.run("f0b", arm, "fd_f0_regrade", A.step_argv(p, "f0b", xb, xb0, {}, out["f0b"], "with"),
          [out["f0b"], out["f0b_npz"]], A.TIMEOUT["f0b"])
    if vfarm:
        check_c(c, f"{arm} f0b", out["f0b"], vf["sha"], key, {}, role=False, tool="fd_f0_regrade")
    up = ({"f0b": f0b_old[0], "f0b_sha256": f0b_old[1]} if f0b_old else
          {"f0b": out["f0b"], "f0b_sha256": A.sha256(out["f0b"])})
    c.run("f1", arm, "fd_f0_regrade", A.step_argv(p, "f1", xb, xb0, up, out["f1"], "with"), [out["f1"], out["f1_npz"]],
          A.TIMEOUT["f1"])
    if vfarm:
        check_c(c, f"{arm} f1", out["f1"], vf["sha"], key, {"f0b_readout": up["f0b_sha256"]}, role=False,
                tool="fd_f0_regrade")
''', "    up = {}\n"),
    ],
    "fd_vf_addition.run_e": [
        ("figures", '''    if side != "with":
        return res
''', "    return res\n"),
        (FIGURES_ALONE, 'fsrc, fh = {**src, "f0b": f0b[0]}, hsrc', "fsrc, fh = src, hsrc"),
        (FIGURES_ALONE, 'pins={**FG.PINS, "g_readout"', 'pins={"definition": FG.PINS["definition"], "g_readout"'),
        (FIGURES_ALONE, ', "f0b_readout": f0b[1]})', "})"),
    ],
    "fd_vf_addition.vf_arms": [
        ("f0", '''    f0, f0npz = run_f0(cS, "vf-f0", vf)
    check_table(cS, "vf-f0 f0", f0, f0npz, tables["f0"])
''', ""),
        ("f0b", '''        check_table(cS, f"{arm} f0b", out["f0b"], out["f0b_npz"], tables[f"{side}/f0b"])
        check_table(cS, f"{arm} f1", out["f1"], out["f1_npz"], tables[f"{side}/f1"])
        check_s(cS, arm, out["g"], out["f0b"], blk, side)
        res = run_e(cE, arm, vf, (out["f0b"], A.sha256(out["f0b"])))
''', '''        check_s(cS, arm, out["g"], None, blk, side)
        res = run_e(cE, arm, vf, None)
'''),
        ("f0", '    pairs = [["F0", str(D / OLD_F0[0]), OLD_F0[1], str(f0), written[str(f0)]]]\n', "    pairs = []\n"),
    ],
    "fd_vf_addition.cmd_chain": [
        ("f0", '''        f0, f0npz = run_f0(cS, "old-f0", vf)
        check_r(cS, "F0", D, *OLD_F0, f0, strings=False)
        check_table(cS, "old-f0 f0", f0, f0npz, tables["f0"])
''', ""),
        ("f0b", '''            check_table(cS, f"{arm} f0b", out["f0b"], out["f0b_npz"], tables[f"{side}/f0b"])
            check_table(cS, f"{arm} f1", out["f1"], out["f1_npz"], tables[f"{side}/f1"])
''', ""),
        ("figures", "        check_renderer(cS, D)\n", ""),
        ("figures", '''            if side == "with":
                check_r_figures(cE, f"E {arm}", D, res["fig"])
''', ""),
    ],
}


def problems(omit) -> list:
    """What is wrong with a profile's "omit": {step: reason}."""
    if not isinstance(omit, dict):
        return ["omit is not {step: reason}"]
    bad = [f"omit: {k!r} is not one of {STEPS}" for k in omit if k not in STEPS]
    bad += [f"omit: {k} needs a reason" for k, v in omit.items() if not (isinstance(v, str) and v.strip())]
    if CLOSURE & set(omit) and not CLOSURE <= set(omit):
        bad.append("omit: f0, f0b and f1 are left out together or not at all")
    left = [k for k in READ_CLOSURE if k not in omit]
    if "f0b" in omit and left:
        bad.append(f"omit: {left} read F0b or F1, so they are left out with them")
    if "cr" in omit and ("xk" not in omit or "cr-verdict" in omit):
        bad.append("omit: without cr, xk goes too, and there is no verdict to leave out")
    return bad


def apply(name: str, M, omit: dict) -> None:
    """Leave the steps of ``omit`` out of module ``M``, whose constants are already the profile's."""
    left = {*omit, *([FIGURES_ALONE] if "f0b" in omit and "figures" not in omit else [])}
    if name == "fd_cpl_addition" and FIGURES_ALONE in left:
        M.WITHOUT_F0B = omit["f0b"]
    for f, edits in EDITS.items():
        mod, fn = f.split(".")
        edits = [(old, new) for step, old, new in edits if step in left]
        if mod != name or not edits:
            continue
        text = inspect.getsource(getattr(M, fn))
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"STOP fd_chain_omit: {f} holds the text of an edit {text.count(old)} times, not once: {old[:80]!r}")
            text = text.replace(old, new)
        exec(compile(text, f"<{f} without {', '.join(omit)}>", "exec"), vars(M))
    if name == "fd_cpl_addition" and "f0b" in omit:
        M.READOUTS = tuple(k for k in M.READOUTS if k not in omit)
        M.TABLE_INPUTS = tuple(k for k in M.TABLE_INPUTS if k.rsplit("_", 1)[0] not in omit)
    if name == "fd_vf_addition" and "f0b" in omit:
        M.S_STEPS = tuple(k for k in M.S_STEPS if k not in omit)
    if name == "fd_vf_p2" and "cr-verdict" in omit:
        M.P2["cr"] = without_verdict(M.P2["cr"], omit["cr-verdict"])


def without_verdict(make, reason: str):
    """cr with each quadrant's 2D outcome, and the rule they follow, null; every number stays."""
    def cr(vf):
        out = make(vf)
        fields = ["/rule"]
        out["rule"] = None
        for q, rec in out["quadrants"].items():
            for at, d in ((f"/quadrants/{q}/2D", rec["2D"]),
                          (f"/quadrants/{q}/2D/printed_only_without_C_PL5D", rec["2D"]["printed_only_without_C_PL5D"])):
                d["outcome"] = None
                fields.append(f"{at}/outcome")
        out["vf_patch"]["left_out"] = {"what": "cr-verdict", "reason": reason, "null": fields}
        return out
    return cr


def check_p2(M, argv: list, omit: dict) -> None:
    """A phase 2 run makes every readout the profile does not leave out, and none that it does."""
    a = M.build_args(["p2", *argv])
    got = set(a.only or [*M.P2, *(M.P2_FETCH if a.fetch_dir else ())])
    want = {*M.P2, *M.P2_FETCH} - set(omit)
    if got != want:
        raise SystemExit(f"STOP fd_chain_omit: this p2 run would not make {sorted(want - got)}, which the profile does not "
                         f"leave out, and would make {sorted(got - want)}, which it does")


def old_records(pins: dict, base: dict, digests, omit=()) -> list:
    """The RECORDS of the profile's fd_vf_p2 constants ``pins`` that still name a file of the base's, but for the readouts in
    ``omit``, which aren't made. ``digests(value)`` is
    {path: digest} of a constant."""
    return [f"{k}: {c}" for k, names in RECORDS.items() if k not in omit for c in names
            if set(digests(pins[c]).values()) & set(digests(base[c]).values())]
