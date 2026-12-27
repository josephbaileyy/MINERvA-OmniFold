"""Plants one error at a time in v2_newcov_check_read.py and runs its tests: each must fail. python faults_read.py <nd-unfolding of a checkout> [names of errors]"""
import shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ND = Path(sys.argv[1]).resolve(); src = (ND / "v2_newcov_check_read.py").read_text()
F = [
("known answers unchecked", "need(same, f\"known answer", "need(True, f\"known answer"),
("known answer nearly", "same = xsec(p) == xsec(q)", "same = np.allclose(p['xsec_flat'], q['xsec_flat'], rtol=1e-14)"),
("the 167 first", "    out = {f\"ms139_{k}\": (SHAPE, k, None) for k in SHAPES} | {\"old", "    out = {f\"S1_{b}_{i}\": (OWN, b, i) for b, n in N.AGAIN.items() for i in range(n)} | {f\"ms139_{k}\": (SHAPE, k, None) for k in SHAPES} | {\"old"),
("central flux allowed", "need(np.array_equal(np.asarray(d[\"flux\"], float), flux) != own_flux", "need(True"),
("central flux used", "return N.added_integrals(d[\"sum\"], d[\"flux\"]", "return N.added_integrals(d[\"sum\"], flux"),
("no count check", "need(np.array_equal(count, d[\"events\"])", "need(True"),
("tune bins unread", "need(all(np.array_equal(x > 0, central > 0) for x in (exact, kept, was))", "need(True"),
("tune bins, exact only", "for x in (exact, kept, was)", "for x in (exact,)"),
("tune stored loose", "np.abs(kept - central) <= N.LIMIT_VALUE * central", "np.abs(kept - central) <= 1e-9 * central"),
("tune stored unread", "need(np.all(np.abs(kept - central)", "need(True or np.all(np.abs(kept - central)"),
("tune released loose", "np.abs(was - central) <= N.LIMIT_VALUE * central", "np.abs(was - central) <= 1e-9 * central"),
("tune released unread", "need(np.all(np.abs(was - central)", "need(True or np.all(np.abs(was - central)"),
("tune rounding loose", "LIMIT_ROUND = 6.0e-8", "LIMIT_ROUND = 6.0e-7"),
("tune rounding tight", "LIMIT_ROUND = 6.0e-8", "LIMIT_ROUND = 1e-12"),
("tune rounding unread", "need(np.all(np.abs(exact - kept)", "need(True or np.all(np.abs(exact - kept)"),
("tune unread", "            tune_v1_is_central(d, a, central, nn, pot)", "            pass"),
("tune columns", "need({\"sum_stored\", \"sum_released\"} <= set(d)", "need(True"),
("universe unread", "run, says)", "run, {})"),
("A1 names unread", "need(not wrong, f\"{run}: the sums", "need(True, f\"{run}: the sums"),
("A1 missing name ok", "if k not in d or str(d[k]) != v]\n    need(not wrong, f\"{run}: the sums", "if k in d and str(d[k]) != v]\n    need(not wrong, f\"{run}: the sums"),
("A1 run", "want = {\"run\": run, ", "want = {"),
("A1 product", "\"product_sha256\": r[\"product_sha256\"], **", "**"),
("A1 weights", "for k in (\"weights_sha256\", \"own_wt_sha256\")}", "for k in (\"own_wt_sha256\",)}"),
("A1 own weights", "for k in (\"weights_sha256\", \"own_wt_sha256\")}", "for k in (\"weights_sha256\",)}"),
("A1 universe number", ", \"flux_universe\": str(number)}", "}"),
("A1 number always -1", "i if what == \"Flux\" else -1)", "-1)"),
("A1 mean flux ratio", "need(abs(np.mean", "need(True or abs(np.mean"),
("A1 fluxes may repeat", "need(len(set(own_flux.values())) == len(own_flux) ==", "need(len(own_flux) =="),
("A1 flux 0 twice", "need(own_flux.pop(\"old_S1_Flux_0\") == own_flux[\"S1_Flux_0\"]", "need(own_flux.pop(\"old_S1_Flux_0\")"),
("A2 equal allowed", "need(same == kept", "need(same <= True"),
("A2 only one way", "need(same == kept", "need(same <= kept"),
("A2 other way", "need(same == kept", "need(same >= kept"),
("A2 weights one way", "need((r[\"own_wt_sha256\"] == wt) == kept", "need((r[\"own_wt_sha256\"] == wt) >= kept"),
("A2 weights other way", "need((r[\"own_wt_sha256\"] == wt) == kept", "need((r[\"own_wt_sha256\"] == wt) <= kept"),
("A2 not counted", "equal += [run] if same else []", "pass"),
("A2 another report", "need(d[\"match\"][\"sha256\"] == MATCH_SHA256", "need(True"),
("A2 match failed", "need(match[\"passed\"] is True", "need(True"),
("header weights", "need(head[\"bank_weight_sha256\"][\"wt\"] == r[\"own_wt_sha256\"]", "need(True"),
("other weights unread", "wrong += [f\"weights", "wrong += [] and [f\"weights"),
("settings unread", "if k not in old or head.get(k) != old[k]]\n    new_w", "if False]\n    new_w"),
("shape with weights", "need(r[\"own_wt_sha256\"] == \"-\"", "need(True"),
("listed cross section", "need(P.digest(xsec(p)) == r[\"xsec_sha256\"]", "need(True"),
("side link", "need(side.get(\"product_identity_sha256\")", "need(True or side.get(\"product_identity_sha256\")"),
("two products", "need(len(got) == 1, f\"{run}: {len(got)} products\")", "need(got, \"\")"),
("archive unpinned", "need(P.digest(raw) == sha, f\"{path} is not", "need(True, f\"{path} is not"),
("shared file", "need(len(set(shas)) == len(shas)", "need(True"),
("shared added file", "for c in (\"product_sha256\", \"side_sha256\", \"added_sha256\", \"weights_sha256\"):", "for c in (\"product_sha256\", \"side_sha256\", \"weights_sha256\"):"),
("class unread", "need(r[\"class\"] == want[k][0]", "need(True"),
("state unread", "need(t[\"state\"] == \"PASS\"", "need(True"),
("table unread", "need(all(t[c] == r[c] for", "need(True or all(t[c] == r[c] for"),
("made weights unread", "need(t[\"own_wt_sha256\"] ==", "need(True or t[\"own_wt_sha256\"] =="),
("check unread", "need(c == {\"pass\": True", "need(True or c == {\"pass\": True"),
("size unread", "need(len(got) == STEPS[name]", "need(True"),
("twice in lists", "need(not set(got) & set(self.listed)", "need(True"),
("twice in one list", "need(cell[0] not in out", "need(True"),
("foreign archive file", "m.name not in self.at and m.name.split(\"/\")[0] in t", "m.name not in self.at"),
("archive file twice", "m.name not in self.at and m.name.split(\"/\")[0] in t", "m.name.split(\"/\")[0] in t"),
("columns", "tuple(line[0].split(\"\\t\")) == head", "True"),
("report about others", "need(set(self.changed) ==", "need(True or set(self.changed) =="),
("bits not compared", "out[f\"taken over/{k}\"] = bits(mine16[k], their16[k])", "out[f\"taken over/{k}\"] = 0.0"),
("A3 response bits", "for k in (\"f\", *kept, *fractions):", "for k in (\"f\", *(q for q in kept if q != 'C_resp'), *fractions):"),
("A3 periods bits", "for k in (\"f\", *kept, *fractions):", "for k in (\"f\", *kept, 'C_model_frac'):"),
("A3 fraction as absolute", "v2[\"C_PL5D\"] = v2[\"C_PL5D_rel\"] * np.outer(v2[\"f\"], v2[\"f\"])", "v2[\"C_PL5D\"] = v2[\"C_PL5D_rel\"]"),
("B5 blocks may lack", "need(got == want, f\"muon", "need(got <= want, f\"muon"),
("B5 more blocks", "need(got == want, f\"muon", "need(got >= want, f\"muon"),
("missing block there", "need({*blocks, *fractions, \"f\"} <= set(their16)", "need(True"),
("inside not compared", "bits(t[\"inflation\"][\"C_e\"], their16[\"C_e\"])", "0.0"),
("f16 not compared", "bits(their[\"f16\"], their16[\"f\"])", "0.0"),
("C_rep uncompared", "for k in (\"C_e_infl\", \"C_rep\"):\n        out", "for k in (\"C_e_infl\",):\n        out"),
("exit 0", "return 3 if over", "return 0 if over"),
("nan ok", "if not v <= 1}\n    with", "if v > 1}\n    with"),
("cells ignored", "if out[f\"{key}/cells\"]:\n            continue", "out[f\"{key}/cells\"] = 0.0"),
("blocks ignored", "if key in MUON:", "if False:"),
("f ignored", "for k in (\"f\", \"g\"):", "for k in (\"g\",):"),
("V ignored", "out[f\"{key}/V\"] = N.over_matrix(mine[f\"{key}/V\"], their[f\"{key}/V\"], C)", "out[f\"{key}/V\"] = 0.0"),
("place unpinned", "super().raw(self.places.get(sha, path), sha)", "Path(self.places.get(sha, path)).read_bytes()"),
("edges", "np.array_equal(d[\"edges_pt\"], V.UNION[0])", "True"),
("exposure", "float(d[\"data_pot\"]) == data_pot", "True"),
("events 2801", "int(d[\"without\"]) == LOST", "True"),
("overwrites", "need(not a.out.exists(), f\"{a.out} exists\")\n    files = Files()", "files = Files()")]


def one(i):
    n, a, b = F[i]
    if a not in src:
        return n, "NOT APPLIED"
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for p in ND.glob("*.py"):
            (d / p.name).symlink_to(p)
        (d / "ensemble").symlink_to(ND / "ensemble")
        (d / "tests").mkdir()
        for k in ("test_v2_newcov_check.py", "test_v2_newcov_check_read.py"):
            shutil.copy(ND / "tests" / k, d / "tests" / k)
        # real copies of our three files: a link would resolve back to the checkout
        for k in ("v2_newcov_check.py", "v2_projection_check_read.py", "v2_projection_check.py", "v2_projection_check_run.py"):
            (d / k).unlink(); shutil.copy(ND / k, d / k)
        (d / "v2_newcov_check_read.py").unlink()
        (d / "v2_newcov_check_read.py").write_text(src.replace(a, b, 1))
        at = src.index(a)                                           # first the tests of the part that holds the error, then all of them
        part = "Listing" if src.index("class Runs") < at < src.index("def belongs") else "NewRuns" if at < src.index("def old_products") else "Comparing"
        for which in ([part], []):
            r = subprocess.run([sys.executable, "-B", "tests/test_v2_newcov_check_read.py", "-f", *which], cwd=d, capture_output=True, text=True, timeout=300)
            if r.returncode:
                break
    last = [x for x in r.stderr.splitlines() if x.strip()][-1:]
    return n, "caught" if r.returncode and "FAILED" in last[0] else f"BROKEN {last}" if r.returncode else "SURVIVED"


only = [i for i, f in enumerate(F) if not sys.argv[2:] or f[0] in sys.argv[2:]]            # further arguments: only these errors
with ThreadPoolExecutor(6) as ex:
    got = []
    for x in ex.map(one, only):
        got.append(x)
        print(len(got), *x, flush=True, file=sys.stderr)
for n, how in got:
    if how != "caught":
        print(n, how, sep=": ")
print(len(got), "errors planted,", sum(h == "caught" for _, h in got), "caught")
