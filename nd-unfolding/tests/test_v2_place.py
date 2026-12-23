"""v2_place.py on made-up files in a made-up checkout. No version 2 value is read."""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND)]
import numpy as np  # noqa: E402

import fd_chain_profile as P  # noqa: E402
import v2_place as L  # noqa: E402
import v2_profile as M  # noqa: E402


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


REAL = L.C.closed
F, TOTAL = np.linspace(1, 2, 16), np.arange(256.0).reshape(16, 16)


class Place(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name).resolve()
        self.root, self.s, self.v2 = self.t / "repo", self.t / "scratch", self.t / "repo" / M.V2
        self.root.mkdir()
        c = mock.patch.object(L.C, "closed", lambda root: self.t)      # test_v2_closed.py tests the real one
        c.start()
        self.addCleanup(c.stop)
        self.profile = self.make("repo/" + L.C.PROFILE, "the profile")
        self.git("init", "-q")
        (self.root / ".gitignore").write_text("*.npz\n")
        self.commit()

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *a], check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def make(self, rel: str, text: str) -> Path:
        p = self.t / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def go(self, *a) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(L.main([*map(str, a), *([] if a[0] == "committed" else ["--scratch", str(self.s)])], self.root), 0)
        return out.getvalue()

    def stops(self, why: str, *a) -> None:
        before = self.files()
        with self.assertRaisesRegex(SystemExit, why):
            self.go(*a)
        self.assertEqual(self.files(), before)

    def files(self) -> dict:
        return {str(p.relative_to(self.t)): p.read_bytes() for d in (self.v2, self.s) if d.exists() for p in d.rglob("*") if p.is_file()}

    def run_dir(self, step: str, **rec) -> Path:
        """A run's directory with every output that the table names."""
        d = self.t / "runs" / step
        for a in L.RUNS[step]:
            q = f"runs/{step}/{a}"
            self.make(q, f"{step} {a}") if Path(a).suffix or a.endswith(".sha256") else [self.make(f"{q}/{x}", f"{step} {a} {x}") for x in ("one.json", "sub/two.pdf")]
        self.make(f"runs/{step}/PROFILE.json", json.dumps({"profile": "v2", "command": step, "rc": 0, "profile_sha256": sha(self.profile), **rec}))
        self.make(f"runs/{step}/logs/a.log", "not placed")
        if step == "cpl-chain":
            self.block(d / "with/block/cpl_block.npz")
            np.savez(self.t / "runs/R.npz", f=F, reported=TOTAL, nopl=2 * TOTAL)
        self.listed(d)
        return d

    def listed(self, d: Path) -> None:
        """The driver's own list of what the chain wrote."""
        if (d / "chain.json").exists():
            made = {str(p): sha(p) for p in d.rglob("*") if p.is_file() and p.name not in ("chain.json", "PROFILE.json", "a.log")}
            self.make(f"runs/{d.name}/chain.json", json.dumps({"steps": [{"step": "x", "outputs": made}, {"step": "y"}]}))

    def block(self, p: Path, **other) -> Path:
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(p, **{"f": F, "C_total_plus_C_resp_plus_C_PL5D": TOTAL, **other})
        return p

    def both(self, d: Path, block=None, result=None) -> list:
        b, r = block or d / "with/block/cpl_block.npz", result or self.t / "runs/R.npz"
        return ["--block", b, sha(b), "--result", r, sha(r)]


class Runs(Place):
    def test_every_output_goes_to_its_place_and_is_listed(self):
        for step in L.RUNS:
            with self.subTest(step):
                d = self.run_dir(step)
                said = self.go("run", step, d, *(self.both(d) if step == "cpl-chain" else []))
                for a, b in L.RUNS[step].items():
                    src = [d / a] if (d / a).is_file() else [x for x in (d / a).rglob("*") if x.is_file()]
                    self.assertTrue(src)
                    for x in src:
                        at = self.v2 / b / x.relative_to(d / a) if (d / a).is_dir() else self.v2 / b
                        self.assertEqual(at.read_bytes(), x.read_bytes())
                self.assertEqual((self.v2 / f"fd/receipts-v2/{step}/PROFILE.json").read_bytes(), (d / "PROFILE.json").read_bytes())
                listed = [x.split("\t") for x in (self.v2 / f"fd/receipts-v2/placed/{step}.tsv").read_text().splitlines()]
                for h_at, src in listed:
                    h, at = h_at.split("  ")
                    self.assertEqual((h, sha(d / src)), (sha(self.v2 / at), h))
                    self.assertIn(h_at, said)
                self.assertFalse([x for x in self.files() if x.endswith("a.log")])
                self.commit()

    def test_only_a_finished_run_of_that_step_of_version_2(self):
        for rec in ({"rc": 1}, {"rc": None}, {"profile": "v1"}, {"command": "p2"}):
            with self.subTest(rec):
                self.stops("isn't a vf-block run of profile v2 that ended with 0", "run", "vf-block", self.run_dir("vf-block", **rec))

    def test_the_chain_s_block_must_be_the_one_behind_the_result_file(self):
        d = self.run_dir("cpl-chain")
        other, good = self.block(self.t / "other.npz", more=F), self.both(d)
        self.stops("isn't the one version 2's result file was made from", "run", "cpl-chain", d, *self.both(d, block=other))
        self.stops("isn't the file named", "run", "cpl-chain", d, "--block", other, good[2], *good[3:])
        self.stops("isn't the file named", "run", "cpl-chain", d, *good[:5], "0" * 64)
        for some in ([], good[:3], good[3:]):
            self.stops("--block and --result go with cpl-chain", "run", "cpl-chain", d, *some)
        self.stops("--block and --result go with cpl-chain", "run", "vf-block", self.run_dir("vf-block"), *good)

    def test_the_result_file_must_hold_the_block_s_numbers(self):
        d, r = self.run_dir("cpl-chain"), self.t / "other-R.npz"
        up = np.nextafter(TOTAL, 1e9)
        for why, x in (("another f", {"f": np.nextafter(F, 9)}), ("another f", {"f": F.astype("f4")}), ("another reported", {"reported": up}), ("isn't v2_result.py's", {"more": F})):
            np.savez(r, **{"f": F, "reported": TOTAL, "nopl": TOTAL, **x})
            self.stops(why, "run", "cpl-chain", d, *self.both(d, result=r))

    def test_only_a_run_of_this_folder_with_the_profile_that_is_here(self):
        d = self.run_dir("p2")
        self.stops("isn't one of the closed folder's runs", "run", "p2", d.rename(self.t / "elsewhere"))
        (self.t / "runs/more").mkdir()
        self.stops("isn't one of the closed folder's runs", "run", "p2", (self.t / "elsewhere").rename(self.t / "runs/more/p2"))
        self.stops("made with another profile", "run", "p2", self.run_dir("p2", profile_sha256="0" * 64))
        d = self.run_dir("p2")
        self.profile.write_text("a newer one")
        self.stops("made with another profile", "run", "p2", d)

    def test_a_file_that_changed_after_the_run_or_has_no_place_stops(self):
        d = self.run_dir("first-without")
        self.make("runs/first-without/without/readout/one.json", "changed")
        self.stops("one.json isn't the file named", "run", "first-without", d)
        self.listed(d)
        for x in ("without/new.json", "other/new.json", "chain.json2"):
            p = self.make(f"runs/first-without/{x}", "x")
            self.stops("no place is known for 1 files", "run", "first-without", d)
            p.unlink()
        self.make("runs/first-without/chain.json", json.dumps({"steps": [{"step": "x"}]}))
        self.stops("names no output", "run", "first-without", d)
        self.make("runs/first-without/chain.json", json.dumps({"steps": [{"outputs": {str(self.make("far", "x")): sha(self.t / "far")}}]}))
        self.stops("far isn't in this run's directory", "run", "first-without", d)
        d = self.run_dir("vf-block")
        self.make("runs/vf-block/new.json", "x")
        self.stops("no place is known for 1 files", "run", "vf-block", d)

    def test_a_missing_output_a_link_or_an_empty_folder_stops(self):
        d = self.run_dir("p2")
        (d / "gch.vf.json").unlink()
        self.stops("gch.vf.json isn't a file", "run", "p2", d)
        (d / "gch.vf.json").symlink_to(d / "gnat.vf.json")
        self.stops("gch.vf.json isn't a file", "run", "p2", d)
        d = self.run_dir("first-without")
        (d / "without/figures/empty").mkdir()
        self.stops("empty is empty", "run", "first-without", d)
        (d / "without/figures/empty").rmdir()
        (d / "without/figures/link").symlink_to(d / "logs")
        self.stops("link isn't a folder", "run", "first-without", d)


class Files(Place):
    def given(self, name: str, **other) -> Path:
        """A file of that name as its program makes it, as far as v2_place.py looks."""
        p = self.make(f"given/{name}", name)
        if name in L.ARRAYS:
            with open(p, "wb") as fh:
                np.savez(fh, **{k: F for k in L.ARRAYS[name] - set(other)})
        elif name in L.KINDS:
            schema, of = L.KINDS[name]
            p.write_text(json.dumps({"schema": schema, **{k: sha(self.s / f) for k, f in of.items()}, **other}))
        return p

    def test_each_named_file_at_its_digest(self):
        for name, places in L.FILES.items():
            p = self.given(name)
            self.stops("isn't the file named", "file", name, p, "0" * 64)
            self.go("file", name, p, sha(p))
            for b in places:
                at = self.s / b[3:] if b.startswith("$P/") else self.v2 / b
                self.assertEqual(at.read_bytes(), p.read_bytes())
            self.commit()

    def test_a_file_under_another_s_name_stops(self):
        self.assertEqual({*L.KINDS, *L.ARRAYS, "cresp-table"}, set(L.FILES))
        for name in ("assembly", "cresp"):
            p = self.given(name, **{sorted(L.ARRAYS[name])[0]: "left out"})
            self.stops(f"isn't {name}: it lacks", "file", name, p, sha(p))
            p = self.given(name)
            self.go("file", name, p, sha(p))
            self.commit()
        for name in L.KINDS:
            p = self.given(name, schema="another/1")
            self.stops(f"isn't {name}: its schema", "file", name, p, sha(p))
        for name in ("assembly-readout", "cresp-readout"):
            p = self.given(name, assembly_sha256="0" * 64)
            self.stops("is about another file", "file", name, p, sha(p))

    def test_a_taken_place_stops_before_anything_is_copied(self):
        p = self.given("assembly")
        self.make("scratch/run-e/inputs/s1/s1_assembly.npz", "old")          # the second of the two places
        self.stops("1 places are taken, nothing was copied", "file", "assembly", p, sha(p))

    def test_a_failed_copy_takes_the_others_away(self):
        p, real, n = self.given("assembly"), open, []

        def second_fails(path, mode="r", *a, **k):
            if mode == "xb":
                n.append(path)
                if len(n) == 2:
                    raise OSError("full")
            return real(path, mode, *a, **k)
        with mock.patch.object(L, "open", second_fails, create=True), self.assertRaisesRegex(OSError, "full"):
            self.go("file", "assembly", p, sha(p))
        self.assertEqual((len(n), self.files()), (2, {}))

    def test_nothing_is_placed_while_something_isn_t_committed(self):
        a, b = self.given("periods"), self.given("audit")
        self.go("file", "periods", a, sha(a))
        self.stops("1|2 files in version 2's folder aren't committed", "file", "audit", b, sha(b))
        self.stops("aren't committed", "committed")
        self.commit()
        self.assertIn("PASS", self.go("committed"))
        at = self.v2 / L.FILES["periods"][0]
        at.write_text("changed")
        self.stops("1 files in version 2's folder aren't committed", "committed")
        self.commit()
        (self.v2 / "x.npz").write_text("git ignores this one")
        self.git("add", "-A")
        self.stops("1 files in version 2's folder aren't committed", "file", "audit", b, sha(b))

    def test_only_in_a_closed_folder_and_with_its_own_scratch(self):
        p = self.make("given/a", "a")
        with self.assertRaisesRegex(SystemExit, "isn't the closed folder's own"):
            L.main(["file", "assembly", str(p), sha(p), "--scratch", str(self.t / "elsewhere")], self.root)
        mock.patch.stopall()
        with mock.patch.object(L.C, "closed", REAL):
            for a in (["file", "periods", p, sha(p)], ["committed"]):
                self.stops("isn't mode 700|isn't a folder", *a)

    def test_a_folder_that_isn_t_a_checkout_stops(self):
        with self.assertRaisesRegex(SystemExit, "git can't say"):
            L.committed(self.t / "nowhere")


class Folders(Place):
    def prediction_set(self, which: str, **rec) -> Path:
        d = f"pred/{which}"
        specs = [{"name": n, "path": f"g/{n}.npz", "sha256": sha(self.make(f"{d}/g/{n}.npz", f"{which} {n}"))} for n in ("a", "b")]
        self.make(f"{d}/SHA256SUMS", "".join(f"{s['sha256']}  {s['path']}\n" for s in specs))
        self.make(f"{d}/predictions.json", json.dumps({"set": which, "def": "139", "predictions": specs, **rec}))
        return self.t / d

    def test_a_prediction_set_goes_over_whole(self):
        for name, (which, scratch, record) in L.SETS.items():
            d = self.prediction_set(which)
            self.go("folder", name, d, sha(d / "SHA256SUMS"))
            for f in ("SHA256SUMS", "predictions.json", "g/a.npz", "g/b.npz"):
                self.assertEqual((self.s / scratch[3:] / f).read_bytes(), (d / f).read_bytes())
            self.assertEqual((self.v2 / record).read_bytes(), (d / "predictions.json").read_bytes())
            self.assertEqual((self.v2 / [b for b in L.FOLDERS[name][1]["SHA256SUMS"] if not b.startswith("$P/")][0]).read_bytes(), (d / "SHA256SUMS").read_bytes())
            self.commit()

    def test_a_prediction_set_that_isn_t_the_one_stops(self):
        for rec in ({"set": "ch"}, {"def": "135"}, {"predictions": []}):
            d = self.prediction_set("fig10", **rec)
            self.stops("isn't fd_g_predictions139.py's set fig10 at 139", "folder", "fig10", d, sha(d / "SHA256SUMS"))
        d = self.prediction_set("fig10")
        self.make("pred/fig10/g/c.npz", "one more")
        self.stops("holds another file", "folder", "fig10", d, sha(d / "SHA256SUMS"))
        (d / "g/c.npz").unlink()
        self.make("pred/fig10/g/a.npz", "changed")
        self.stops("a.npz isn't the file named", "folder", "fig10", d, sha(d / "SHA256SUMS"))

    def test_the_flux_universes_are_the_readout_s(self):
        sums = {f"S1_Flux_{i}.npz": sha(self.make(f"flux/S1_Flux_{i}.npz", str(i))) for i in range(100)}
        r = self.make("flux/s1_assembly.json", json.dumps({"meta": {"inputs_sha256": {**sums, "central": "x"}}}))
        self.make("flux/S1_Flux_7.npz", "another")
        self.stops("S1_Flux_7.npz isn't the file named", "folder", "flux", self.t / "flux", sha(r))
        self.make("flux/S1_Flux_7.npz", "7")
        self.go("folder", "flux", self.t / "flux", sha(r))
        self.assertEqual({p.name: sha(p) for p in (self.v2 / "s1/readout/s1_assembly").iterdir()}, sums)
        self.commit()
        r = self.make("flux/s1_assembly.json", json.dumps({"meta": {"inputs_sha256": {k: v for k, v in sums.items() if k != "S1_Flux_99.npz"}}}))
        self.stops("doesn't name the 100", "folder", "flux", self.t / "flux", sha(r))

    def test_v_f_s_two_inputs(self):
        h = sha(self.make("vf/V_F.csv", "1,2"))
        for sums, why in (({"V_F.csv": "0" * 64}, "V_F.csv isn't the file named"), ({}, "doesn't name V_F.csv")):
            r = self.make("vf/vf_inputs.json", json.dumps({"matrices_sha256": sums}))
            self.stops(why, "folder", "vf-inputs", self.t / "vf", sha(r))
        r = self.make("vf/vf_inputs.json", json.dumps({"matrices_sha256": {"V_F.csv": h}}))
        self.go("folder", "vf-inputs", self.t / "vf", sha(r))
        self.assertEqual({p.name for p in (self.v2 / "fd/with-vf/inputs").iterdir()}, {"V_F.csv", "vf_inputs.json"})


class Table(unittest.TestCase):
    def test_the_places_are_the_profile_s(self):
        """Every file or folder that the derived profile looks for in version 2's folder is one that a table fills, and so is each file under --scratch."""
        base = json.loads(P.BASE.read_bytes())
        named = {P.place(x) for _, x in P.leaves({k: base[k] for k in P.PARTS}) if isinstance(x, str) and "/" in x and not any(c.isspace() for c in x)}
        fds = [f"{base['modules'][m]['FD']}/{r}" for m, rels in P.UNDER_FD.items() for r in rels]
        wanted = {M.moved(x) for x in (*named, *fds)} - {None}
        places = [b for t in L.RUNS.values() for b in t.values()] + [b for t in L.FILES.values() for b in t] + \
                 [b for _, t in L.FOLDERS.values() for to in t.values() for b in to] + [r for _, _, r in L.SETS.values()]
        full = {b[3:] if b.startswith("$P/") else f"{M.V2}/{b}" for b in places}
        ours = {x for x in wanted if x.startswith(M.V2 + "/")}
        self.assertGreater(len(ours), 40)
        lost = {x for x in ours if not any(x == p or x.startswith(p + "/") or p.startswith(x.rstrip("/") + "/") for p in full)}
        self.assertEqual(lost, set())
        for x in (b for t in L.FILES.values() for b in t if b.startswith("fd/")):         # the audit is named on command lines only
            self.assertTrue((M.REPO / M.V1 / x).is_file(), f"version 1 has no {x}")
        for x in M.NEEDED:
            self.assertTrue(x in full or any(x.startswith(s[3:]) for _, s, _ in L.SETS.values()), x)


if __name__ == "__main__":
    unittest.main()
