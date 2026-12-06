"""Round 19's real-bytes fixtures for pg_lib.streamer_list, and their expected lists from an independent parser.

Run from this directory: `python3 make_fixtures.py`. It needs ROOT (`root`, `hadd`, `root-config`) and uproot.
- gst.root: a TTree "gst" with the kinds of branch gntpc's gst holds (int, double, bool and a variable-length int
  array), written by ROOT itself, so its StreamerInfo is ROOT's own bytes.
- merged.root: hadd of gst.root and a second write, as pg_generate's hadd writes out/gst/*_ALL.gst.root.
- expected.json: for each file, uproot's streamers (sorted, distinct [class name, class version, checksum] from
  file.streamers' fClassVersion and fCheckSum) and the number of streamer rules (ROOT's listOfRules), with the ROOT
  and uproot versions. pg_lib is never imported here: the expected values come from uproot alone.
"""
import json
import os
import subprocess
import sys

MACRO = r"""
void mk(const char* out, int off) {
  TFile f(out, "RECREATE");
  TTree t("gst", "GENIE Summary Event Tree");
  int iev = 0, nf = 0, pdgf[5] = {0}; double Ev = 0; bool cc = false;
  t.Branch("iev", &iev, "iev/I"); t.Branch("Ev", &Ev, "Ev/D"); t.Branch("cc", &cc, "cc/O");
  t.Branch("nf", &nf, "nf/I"); t.Branch("pdgf", pdgf, "pdgf[nf]/I");
  for (iev = 0; iev < 100; ++iev) { Ev = 0.1 * (iev + off); cc = iev % 2; nf = iev % 5; pdgf[0] = 211; t.Fill(); }
  t.Write(); f.Close();
}
"""


def run(argv):
    subprocess.run(argv, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def expected(path):
    import uproot
    f = uproot.open(path)
    streamers = sorted({(n, v, s.member("fCheckSum")) for n, d in f.file.streamers.items() for v, s in d.items()})
    return {"streamers": [list(x) for x in streamers], "n_rules": len(f.file.streamer_rules)}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.chdir(here)
    with open("mk.C", "w") as fh:
        fh.write(MACRO)
    try:
        run(["root", "-l", "-b", "-q", 'mk.C("gst.root", 0)'])
        run(["root", "-l", "-b", "-q", 'mk.C("second.root", 100)'])
        run(["hadd", "-f", "merged.root", "gst.root", "second.root"])
    finally:
        for f in ("mk.C", "second.root"):
            if os.path.exists(f):
                os.remove(f)
    import uproot
    root_version = subprocess.run(["root-config", "--version"], check=True, capture_output=True,
                                  text=True).stdout.strip()
    out = {"generator": "make_fixtures.py (uproot only; pg_lib is not imported)", "root_version": root_version,
           "uproot_version": uproot.__version__, "files": {f: expected(f) for f in ("gst.root", "merged.root")}}
    with open("expected.json", "w") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "files"}), file=sys.stderr)


if __name__ == "__main__":
    main()
