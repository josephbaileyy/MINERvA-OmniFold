"""read_records.py on a made-up fetch output. Run: python3 -B tests/test_read_records.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
WHOLE = [f"shifted_{b}_{i}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS") for i in (0, 1)] \
    + [f"response_{s}_{p}" for s in ("em", "meson", "other", "proton", "xtalk") for p in ("m1", "p1")] + ["response_zero"]


def fetched(**top):
    """What fetch_remote.sh prints for each record: a header, the file, an empty line, an end line."""
    n = {**{w: 2801 for w in WHOLE}, "period_PA": 1500, "period_PB": 800, "period_PC": 501, **top}
    rows = [("central", 0), *n.items()]
    return "host=x\n" + "".join(f"== FILE out/{k}{'' if k == 'central' else '_2v'}.done\n" + json.dumps({"on_top": v, "on_top_selected": v // 2, "background_on_top": v % 7}, indent=1)
                                + f"\n\n== END out/{k}{'' if k == 'central' else '_2v'}.done\n" for k, v in rows if v is not None)


class Read(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "s.out").write_text(text)
            r = subprocess.run([sys.executable, "-B", str(PKG / "read_records.py"), f"{d}/s.out"], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout.splitlines()

    def test_the_table(self):
        rc, out = self.read(fetched(response_em_p1=2890, shifted_MuonResolution_1=2799, period_PC=500))
        self.assertEqual((rc, len(out)), (0, 1 + 21 + 1 + 3 + 1))
        self.assertEqual(out[1].split(), ["response_em_p1", "2890", "+89", "+89.0", "1445", "6"])          # the farthest first
        self.assertEqual(out[2].split(), ["shifted_MuonResolution_1", "2799", "-2", "-2.0", "1399", "6"])
        self.assertEqual(out[3].split(), ["response_em_m1", "2801", "+0", "+0.0", "1400", "1"])
        self.assertEqual(out[22], "median of the 21 files of the whole exposure: 2801.0")
        self.assertEqual(out[23].split(), ["period_PA", "1500", "750", "2"])
        self.assertEqual(out[26], "sum of the 3 run periods: 2800, -1 against 2801")

    def test_a_missing_a_second_or_a_broken_record_stops(self):
        for text in (fetched(response_zero=None), fetched(period_PB=None), fetched() + fetched(), fetched().replace('"on_top_selected"', '"x"'),
                     fetched().replace('{\n "on_top": 1500', '{\n "on_top": 15,00')):
            rc, out = self.read(text)
            self.assertEqual((rc, len(out), out[0][:5]), (1, 1, "STOP "))


if __name__ == "__main__":
    unittest.main()
