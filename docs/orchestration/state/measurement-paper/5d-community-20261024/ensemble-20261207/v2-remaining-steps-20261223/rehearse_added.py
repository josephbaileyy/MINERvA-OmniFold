#!/usr/bin/env python3
"""The steps from the finished assembly to the projection's check, start to end, on MADE-UP files, in a closed folder. No version 2 value is here.

    v2_closed.py make DIR COMMIT --source REPO --sparse sparse.txt; then:   rehearse_added.py DIR [--replicas N] [--v1-files DIR] [--events N] [--close X]

Every step is the real program with its real command line, started by v2_closed.py in the clone DIR/repo, and it reads what the steps before it
wrote. The files that the real run is given are made up here (``world``), and they carry the real files' digests of the inputs they say they
were made from. In the clone, before the first step, these constants are edited and committed, because they name the real files' bytes:
the pins of the central's weights, table and union histogram and of the four model unfolds, in v2_projection.py, v2_projection_check_read.py
and the committed list of the models; and the table that bin-counts.json was counted on. With --replicas, also the number of replicas.
V_F's block is made by the real build_block on a made-up inflation: in the real run it comes from infra-247's chain. ``--v1-files`` runs the real replay of version 1; without it the replay's
record is made up."""
import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from unittest import mock

import numpy as np

ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
ap.add_argument("dir", type=Path)
ap.add_argument("--replicas", type=int, default=2000)
ap.add_argument("--v1-files", type=Path)
ap.add_argument("--events", type=int, help="rows of the event table; the real one has 32849103, of which LEFT_OUT have no true q3 or W. Without it: one per union cell and 300")
ap.add_argument("--close", type=float, help="put the 205 muon bins this close to MINERvA's result, e.g. 0.05 for 5 per cent")
A = ap.parse_args()
D = A.dir.resolve()
REPO, ND = D / "repo", D / "repo/nd-unfolding"
os.umask(0o077)
sys.path[:0] = [str(ND), str(ND / "tests"), str(Path(__file__).resolve().parent)]
import added_steps  # noqa: E402
import test_v2_projection as t  # noqa: E402
import test_v2_period_offsets as t5  # noqa: E402
import v2_closed as C  # noqa: E402
import v2_projection_check as V  # noqa: E402
import v2_projection_compare as vq  # noqa: E402

ta, pj, uc, va, vc, vp = t.ta, t.pj, t.uc, t.va, t.vc, t.vp
sha, W, V2 = t.sha, D / "given", REPO / C.V2 / "projection"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
RUN139 = E + "v2-projection-20261222/run-139/"
H2, DECL = ND / "pv-ladder/readouts/h2_definition.json", REPO / "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md"
RULING = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/period-truth-union-20261222/receipts/build-20261222/RULING-COMPLETENESS-1222.md"
LEFT_OUT = (1327, 1474)                                          # the real table: events with no true q3, and with no true W
pin = lambda p: {"path": str(Path(p).resolve()), "sha256": sha(p)}


def put(p: Path, doc) -> dict:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "xb") as fh:
        fh.write(doc if isinstance(doc, bytes) else (json.dumps(doc, indent=1) + "\n").encode())
    return pin(p)


def absolute(x, base: Path):
    """Every path of an inputs file made absolute, so that the file can be moved. The names of weight files stay."""
    if isinstance(x, dict):
        return {k: str(base / v) if k in ("path", "root") and isinstance(v, str) else absolute(v, base) for k, v in x.items()}
    return [absolute(v, base) for v in x] if isinstance(x, list) else x


def relative(x):
    """The files of the assembly's inputs file by paths from three folders below the closed folder, as the real file has them (from three below
    /home/agent). ``measure`` reads the committed copy, and must find them from there. The folders of the members stay absolute."""
    if isinstance(x, dict):
        return {k: "../../../" + os.path.relpath(v, D) if k == "path" else relative(v) for k, v in x.items()}
    return [relative(v) for v in x] if isinstance(x, list) else x


def edit(path: Path, *pairs) -> None:
    s = path.read_text()
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"STOP {path.name}: {a[:60]!r} occurs {s.count(a)} times")
        s = s.replace(a, b)
    path.write_text(s)


# ---------------------------------------------------------------------------------------------------- the made-up files

class World(t.Made):
    """The projection tests' world, with the real number of replicas. Only what no program of this chain makes is used from it."""

    def write_rest(self, rng):
        super().write_rest(rng)
        if A.events:
            self.many_events(np.random.default_rng(32849103))

    def many_events(self, rng) -> None:
        """The table and the weights again, with ``--events`` rows in a random order. Each union cell's events sum to its content."""
        on, (no_q3, no_W) = self.fine >= 0, LEFT_OUT
        xyz, whole, fine, n = self.xyz[on], self.w[on], self.fine[on], A.events - sum(LEFT_OUT)
        at = np.concatenate([np.arange(whole.size), rng.integers(0, whole.size, n - whole.size)])
        w = rng.lognormal(0, 0.5, n)
        w *= (whole / np.bincount(at, weights=w))[at]
        out = rng.integers(0, whole.size, no_q3 + no_W)
        w = np.concatenate([w, rng.lognormal(0, 0.5, out.size) * (whole / np.bincount(at))[out]])
        order = rng.permutation(w.size)
        out_xyz = xyz[out]
        out_xyz[:no_q3, 3], out_xyz[no_q3:, 4] = pj.UNDEFINED, pj.UNDEFINED
        w, xyz = w[order], np.concatenate([xyz[at], out_xyz])[order]
        fine = np.concatenate([fine[at], np.full(out.size, -1, np.int32)])[order].astype(np.int32)
        entry = np.arange(w.size, dtype=np.uint32)
        meta = {**json.loads(str(self.table["meta"])), "n_rows": int(entry.size), "entry_sha256": uc.common.entry_sha256(entry)}
        self.table = None
        t.put_npz(self.base / "table.npz", entry=entry, **{c: xyz[:, i] for i, c in enumerate(pj.COLUMN.values())}, fine_index=fine,
                  w_prior=w * rng.uniform(0.8, 1.2, w.size), meta=np.array(json.dumps(meta)))
        self.column = uc.common.column_meta(entry, entry, "<f8", definition="139", input_npz_sha256=self.e.npz, table_sha256=sha(self.base / "table.npz"),
                                            product_identity_sha256=self.column["product_identity_sha256"])
        t.put_npz(self.base / "w.npz", w=w, meta=np.array(json.dumps(self.column)))


def near_minerva(make):
    """The central's content with each of the 205 muon bins at MINERvA's value times 1 + CLOSE x a normal number."""
    def content():
        c, m = make().ravel(), vq.read_minerva()["x"]
        b = 16 * t.PUB[t.IDX[0]] + t.IDX[1]
        want = m * (1 + A.close * np.random.default_rng(205).normal(size=m.size))
        whole = np.bincount(b, weights=c, minlength=m.size)
        if not np.array_equal(whole > 0, m > 0) or (want[m > 0] <= 0).any():
            raise SystemExit("STOP the made-up content does not fill MINERvA's 205 bins")
        return (c * np.divide(want, whole, out=np.zeros(m.size), where=whole > 0)[b]).reshape(t.SHAPE)
    return content


def given(w: World) -> dict:
    """The files that the real run is given for C_resp, 5A and the run periods. Returns their inputs, without the assembly."""
    central = w.e.u[va.CENTRAL]
    # C_resp: the class's table and its certified record are at w's; the table is new
    bkg = {v: ta.fake("bkg" + v) for v in vc.VARIANTS}
    rows, members = {}, []
    for v, u in w.resp.items():
        s = vc.stem(v)
        rows[s] = ta.write_member(W / "cresp5d", s, u, ta.product_meta("x", npz=ta.fake(v), bkg=bkg[v], truth="nominal"), "139")
        members.append({"name": s, "producer_argv": ["--expect-npz-sha256", ta.fake(v), "--expect-bkg-sha256", bkg[v]]})
    body = ta.manifest_text(rows, W / "cresp5d").encode()
    record = (f'hook\n{{"members": 11, "manifest": "/x/class-manifest.tsv:{t.pj.sha(body)}"}}\nCERTIFIED: cresp139, 11 of 11 C_resp rows certified here\n== HOOK STDERR\n'
              f"== HOOK RC 0\n== FILE class-manifest.tsv sha256={t.pj.sha(body)} bytes={len(body)}\n").encode() + body + b"== END\n"
    cresp = {"members_table": put(W / "cresp-table.json", {"schema": "ensemble-arrays-a/1", "class": "cresp139", "members": members}),
             "record": put(W / "cresp-record.txt", record), "root": str(W / "cresp5d")}
    # the run periods: 33 unfolds in two parts, their tables, reports, verdict, truths and shares
    tool, npz = sha(ND / "s5p_mc_truth_pred.py"), {P: ta.fake(P) for P in vp.PER}
    rng, parts = np.random.default_rng(20261223), {}
    files = {p: {**{k: ta.fake(p + k) for k in vp.PRODUCT_CODE}} for p in vp.PARTS}
    names = [vp.stem(P, b) for P in vp.PER for b in (None, *vp.cp.BOOT[P])]
    roster = put(W / "periods-roster.tsv", "\n".join([va.ROSTER_HEADER, "\t".join(va.ROSTER_COLUMNS), *(f"139\tC_PL,5D\ts5p_numerics\t{s}\t{'a' * 64}" for s in names), ""]).encode())
    for part, (klass, producer) in vp.PARTS.items():
        rows, table = {}, []
        for P in vp.PER:
            for b in (None, *vp.cp.BOOT[P]):
                s = vp.stem(P, b)
                if (b is None) == (part == "centrals"):
                    u = w.per[P] if b is None else w.per[P] * ta.multiplier(rng)
                    m = ta.product_meta("x", npz=npz[P], bkg=ta.fake("bkg" + P), b=b, truth="nominal", code_sha256={**files[part], **vp.PRODUCT_CANDIDATE})
                    rows[s] = ta.write_member(W / f"periods-{part}", s, u, {**m, "jitter_seed": None, "coords": "float32"}, "139")
                if part == "centrals" or b is not None:          # the centrals' table still holds the 30 superseded replicas
                    table.append({"name": s, "producer_commit": producer, "code_sha256": {f"nd-unfolding/{k}": v for k, v in files[part].items()},
                                  "producer_argv": ["--expect-npz-sha256", npz[P], "--expect-bkg-sha256", ta.fake("bkg" + P)]})
        man = put(W / f"periods-{part}.tsv", ta.manifest_text(rows, W / f"periods-{part}").encode())
        rep = put(W / f"periods-{part}-report.json", {"schema": "ensemble-class-verify-part/1", "C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": True}, "manifest": {"sha256": man["sha256"]}})
        parts[part] = {"manifest": man, "report": rep, "root": str(W / f"periods-{part}"), "members_table": put(W / f"periods-{part}-table.json", {
            "schema": "ensemble-arrays-a/1", "class": klass, "producer_commit": producer, "members": table})}
    verdict = put(W / "periods-verdict.json", {"schema": "ensemble-class-join-verdict/1", "class": "C_PL,5D", "definition": "139", "pass": True, "n_members": 33,
                                               "parts": [{"report": p["report"], "producer_commit": vp.PARTS[k][1]} for k, p in parts.items()]})
    fine, union = {}, {}
    for P in (*vp.PER, "ALL"):
        n, u = ta.fake(P), w.truth[P] if P in w.truth else central * ta.multiplier(rng)    # were ALL the central itself, 5A's guard would see ratios of 1
        f = t.put_npz(W / f"truths/truth_{P}.npz", xsec_flat=ta.fine_of(u), shape=np.array(uc.FINE_SHAPE), **{f"edges_{k}": np.asarray(e, float) for k, e in zip(("pt", "pz", "eavail", "q3", "W"), uc.FINE_EDGES)},
                      meta_json=np.array(json.dumps({"schema": "s5p-mc-truth-pred/1", "npz_sha256": n, "code_sha256": tool})))
        m = {"schema": "ensemble-union/1", "definition": "139", "period": P, "input_npz_sha256": n, "product_sha256": sha(f)}
        fine[P] = pin(f)
        union[P] = pin(t.put_npz(W / f"truths/truth_{P}.union.npz", **{f"union_edges_{i}": e for i, e in enumerate(uc.UNION_EDGES)}, union_xsec=u, meta=np.array(json.dumps(m))))
    hist = pin(w.base / "hist.tar")
    truths = {"report": put(W / "truths/report.json", {"tar_sha256": hist["sha256"], "truths": {P: {"union_sha256": union[P]["sha256"]} for P in union}}), "histograms": hist, **union}
    periods = {"rosters": [roster], "parts": parts, "verdict": verdict, "truths": {P: fine[P] for P in vp.PER},
               "exposure": put(W / "exposure.json", {"schema": "fd-ct-5b-periods/1", "constants": {"exposure_share": w.share}})}
    return {"cresp": cresp, "periods": periods, "truths": truths, "prior": fine["ALL"]}


def world() -> tuple[World, dict]:
    W.mkdir()
    base = W / "world/v2"
    base.mkdir(parents=True)
    (W / "MADE-UP.txt").write_text("MADE-UP DATA for a rehearsal. Nothing here is a version 2 result.\n")
    fake, make = ta.fake, ta.Ensemble

    def claimed(*a, **k):
        return {("PB",): pj.PB_INPUT, ("ALL",): pj.PINS["input_npz_periods_all"]}.get(a) or fake(*a, **k)

    def ensemble(tmp, n_stat=None, definition="139"):
        e = make(tmp, n_stat=A.replicas, definition=definition)
        run = e.run
        e.run = lambda doc, **k: run(relative(absolute(doc, tmp)), **k)
        return e
    meta = ta.product_meta                                      # the real products of s5p_numerics.py also say which truth they are of
    nominal = lambda klass, *a, **k: meta(klass, *a, **({} if klass == "universe" else {"truth": "nominal"}), **{x: v for x, v in k.items() if x != "truth"})
    write = ta.write_member                                     # and the real union files name their product's input

    def named(d, stem, u, m, definition="135", side_meta=None):
        r = write(d, stem, u, {**m, "slurm_job": stem}, definition, {"input_npz_sha256": m["input_npz_sha256"], **(side_meta or {})})
        if stem == "L-5D-PV_e_tune_v1":                         # as measured: the central's fine grid exactly, its split pT bins up to 5e-8 apart
            with np.load(r["side"]) as z:
                side = {k: z[k] for k in z.files}
            x, par = side["union_xsec"].copy(), np.asarray(uc.parent_pt())
            for i in np.flatnonzero(par[1:] == par[:-1]):
                move = 2e-8 * np.minimum(x[i] * t.VOL[i], x[i + 1] * t.VOL[i + 1])
                x[i], x[i + 1] = x[i] + move / t.VOL[i], x[i + 1] - move / t.VOL[i + 1]
            np.savez(r["side"], **{**side, "union_xsec": x})
            r = {**r, "side_sha256": sha(r["side"])}
        return r
    if A.close is not None:                                     # as in the real table, all 205 bins are filled
        t.NO_EVENT, t.ZERO = [], []
        t.content = near_minerva(t.content)
    with mock.patch.object(t, "TUNE_V1", 0), mock.patch.object(ta, "write_member", named), mock.patch.object(ta, "product_meta", nominal), mock.patch.object(ta, "fake", claimed), mock.patch.object(ta, "Ensemble", ensemble), mock.patch.object(ta, "sha", lambda p: (
            pj.PINS["input_npz"] if isinstance(p, Path) and p.name == "inputs.npz" else sha(p))):     # the ensemble says it was made from the central's real event file
        w = World(base)
        return w, given(w)


# ---------------------------------------------------------------------------------------------------- the clone's constants

def constants(w: World) -> None:
    old, new = {k: pj.PINS[k] for k in ("weights", "table", "central_union")}, {
        "weights": sha(w.base / "w.npz"), "table": sha(w.base / "table.npz"), "central_union": w.e.rows["central"][va.CENTRAL]["side_sha256"]}
    models = [(a, w.rows[v][f"{k}_sha256"]) for v, two in pj.MODELS.items() for k, a in zip(("product", "side"), two)]
    n = [("N_STAT = 2000", f"N_STAT = {A.replicas}")] if A.replicas != 2000 else []
    edit(ND / "v2_projection.py", *((old[k], new[k]) for k in old), *models, *n)
    edit(ND / "v2_projection_check_read.py", *((old[k], new[k]) for k in old), *n)
    for folder, rows in (("cmodel139-20261222", models[::2]), ("copyhome-20261222", models[1::2])):
        edit(REPO / E / folder / "files.tsv", *rows)
    edit(REPO / RUN139 / "bin-counts.json", (old["table"], new["table"]))
    edit(ND / "v2_projection_figure.py", (re.search(r'bin-counts\.json",\s+"sha256": "([0-9a-f]{64})"', (ND / "v2_projection_figure.py").read_text())[1], sha(REPO / RUN139 / "bin-counts.json")))
    C.git(REPO, "add", "-u")
    C.git(REPO, "commit", "-q", "-m", "rehearsal: the constants that name this made-up world's files")


# ---------------------------------------------------------------------------------------------------- the steps

def main() -> int:
    C.closed(REPO)
    if W.exists() or (REPO / C.V2).exists():
        raise SystemExit("STOP this needs a new closed folder")
    w, g = world()
    constants(w)
    st = added_steps.Steps(D)
    r, asm, inp = D / "runs", w.base / "out.npz", w.base / "INPUTS.json"
    src = sha(asm)
    print("the made-up files are there; the steps:", flush=True)

    st.convert(asm, src, w.base / "out.json", sha(w.base / "out.json"), inp)
    s1 = {"definition": "139", "h2_definition": pin(H2), "assembly": pin(r / "s1_assembly.npz"), "source_assembly_sha256": src}

    ci = put(r / "cresp-inputs.json.txt", {"schema": "v2-cresp-inputs/1", **s1, **g["cresp"]})
    st.cresp(Path(ci["path"]))

    # 5A: infra-247's program, with version 1's real 2D offsets
    play = {k: playlist(k) for k in ("playlist_npz", "playlist_json")}
    fi = put(r / "5a-inputs.json.txt", {"schema": "v2-period-offsets-inputs/1", **s1, "cresp": pin(r / "cresp/cresp.npz"), "central": pin(w.e.rows["central"][va.CENTRAL]["product"]),
                                        "central_made_from": {"input_npz_sha256": w.e.npz, "bkg_dump_sha256": w.e.bkg}, "prior": g["prior"], **play})
    st.step("5a", "v2_period_offsets.py", "--inputs", fi["path"], "--expect-inputs-sha256", fi["sha256"], "--out", r / "5a.json")

    pi = put(r / "periods-inputs.json.txt", {"schema": "v2-run-periods-inputs/1", **s1, "cresp": pin(r / "cresp/cresp.npz"), **g["periods"], "readout_5a": pin(r / "5a.json")})
    st.periods(Path(pi["path"]))

    # V_F: the real program's block, with its own checks, on a made-up inflation. In the real run its inputs come from infra-247's chain
    with np.load(asm) as a, np.load(r / "cresp/cresp.npz") as c:
        a, c = {k: a[k] for k in ("f", "C_e", "C_model_abs", "C_total")}, {k: c[k] for k in ("C_resp", "C_total_resp")}
    pl = np.array(json.loads((r / "run-periods.json").read_bytes())["C_PL5D"]["C_PL5D_rel"]) * np.outer(a["f"], a["f"])
    lam, vec = np.linalg.eigh(a["C_e"])
    L = (vec * np.linspace(1.0, 1.05, 16)) @ vec.T
    L = (L + L.T) / 2
    VF = L @ a["C_e"] @ L.T
    VF, rep = (VF + VF.T) / 2, c["C_total_resp"] + pl
    dp = {"f": a["f"], "matrices": {"C_e": a["C_e"], "C_model_abs": a["C_model_abs"], "C_resp": c["C_resp"], "C_PL5D": pl, "C_total_plus_C_resp": c["C_total_resp"],
                                    "C_total_plus_C_resp_plus_C_PL5D": rep}}
    fv = pj.fv
    cpl = {"f": a["f"], "C_resp": c["C_resp"], "C_PL5D": pl, fv.X_PL: c["C_resp"] + pl, fv.A.REPORTED: rep}
    with contextlib.redirect_stdout(io.StringIO()):
        (r / "vf_block.npz").write_bytes(fv.A.npz_bytes(fv.build_block(VF, L, a["C_e"], dp, cpl)))

    if A.v1_files:
        st.step("replay", "v2_projection.py", "replay", "--files", A.v1_files, "--out", r / "replay")
        replay = r / "replay/replay.json"
    else:
        fresh = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys,json; sys.path.insert(0,{str(ND)!r}); import v2_projection as p; print(json.dumps(p.code_digests()))"],
                               capture_output=True, text=True, check=True)
        replay = Path(put(r / "replay.json", {**t.replay_record(), "code_sha256": json.loads(fresh.stdout)})["path"])
    st.step("empty", "v2_projection.py", "empty", "--table", w.base / "table.npz", "--declaration", DECL, "--out", r / "empty")

    label = put(W / "model-label.json", {"positive_control": {"verdict": "PASS"}, "inputs": {"products_sha256": {f"L-5D-PV_e_{v}": x["product_sha256"] for v, x in w.rows.items()}}})
    rel = str(V2.relative_to(REPO))
    go = pin(st.place(f"{rel}/GO.md", b"made up\nV2-PROJ FIRST NUMBER GO\n", "a made-up GO"))
    ai = pin(st.place("docs/v2-assembly/inputs.json.txt", inp.read_bytes(), "inputs file of the assembly"))      # three folders below the closed one
    mi = put(V2 / "inputs.json.txt", {
        "schema": "v2-projection-inputs/1", "definition": "139", "first_number_go": go, "replay": pin(replay), "empty": pin(r / "empty/empty.json"),
        "assembly": {"inputs": ai, "npz": pin(asm)}, "central": {"weights": str(w.base / "w.npz"), "table": str(w.base / "table.npz")},
        "cresp": {"inputs": ci, "run": pin(r / "cresp/run.json"), "npz": pin(r / "cresp/cresp.npz")}, "run_periods": {"inputs": pi, "readout": pin(r / "run-periods.json")},
        "truths": g["truths"], "models": {v: {k: str(x[k]) for k in ("product", "side")} for v, x in w.rows.items()}, "model_label": label,
        "inflation": pin(r / "vf_block.npz"), "completeness_ruling": pin(RULING)})
    st.projection(Path(mi["path"]))
    print(f"REHEARSAL PASS: every step ended with 0, {A.replicas} replicas, {A.events or "few"} events" + ("" if A.v1_files else ", the replay's record made up"))
    return 0


def playlist(k: str) -> dict:
    """Version 1's 2D run-period offsets, as 5A's real run reads them. They are published-side numbers of version 1, not made up."""
    p = {"playlist_npz": Path("/home/agent/ibu-chi-data/copyhome/run5a-20261222T095516Z/unpacked/tmp-playlist-term-20261016/out/playlist_term.npz"),
         "playlist_json": REPO / "docs/orchestration/state/2d-closeout/playlist-term/outputs/playlist_term.json"}[k]
    if sha(p) != t5.po.PLAYLIST[k]:
        raise SystemExit(f"STOP {p.name} is not version 1's file")
    return pin(p)


if __name__ == "__main__":
    sys.exit(main())
