#!/usr/bin/env python3
"""Write records.json for upload.py: which file goes into which of the four Zenodo records, and what the records say about themselves.

    python3 mk_records.py PACK_LOG.txt records.json --creators CREATORS.json [--small FOLDER REMOTE_FOLDER]
    python3 mk_records.py PACK_LOG.txt records-test.json --test

PACK_LOG.txt is the log of the packing job's fetch: it holds SHA256SUMS and every file's size. FOLDER holds the small files (README.md, the programs, ...) as they
will be uploaded, REMOTE_FOLDER is where they lie when upload.py runs. They can't be final before the drafts' DOIs are known, so the first records.json is made
without them. The records name each other as "DOI of record 2" and so on; upload.py puts the DOIs in. CREATORS.json lies outside the
repository, because the authors of these records aren't settled yet: a list like [{"name": "Family, Given"}]. --test makes two small records of three packed
files, with a made-up creator, for the rehearsal on Zenodo's test site."""
import hashlib
import json
import re
import sys
from pathlib import Path

STORE = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228"
STORE_SUMS = "6177ef1cad8a834f4bf86bb5fd971b7a246f60993f6316679e07ba22dd4de546"
FIRST = ["events.h5", "factors.h5", *("weights/" + n for n in ("central.h5", "flux-1.h5", "flux-2.h5", "interaction-detector-1.h5", "interaction-detector-2.h5", "own-tables.h5",
                                                                "starting-shapes.h5"))]
REPLICAS = {1: range(1, 8), 2: range(8, 19), 3: range(19, 30), 4: range(30, 41)}
SMALL = {1: ["README.md", "SHA256SUMS", "LICENSE-MIT.txt", "constants.json", "newbins.py", "compare.py", "comparison.zip"], 2: ["SHA256SUMS"], 3: ["SHA256SUMS"], 4: ["SHA256SUMS"]}
DATA_PACKAGE, OPEN_DATA, DETECTOR = "10.5281/zenodo.24409981", "10.15484/3022562", "10.1016/j.nima.2013.12.053"
WHAT = "Per-event weights of the five-observable neutrino cross section from MINERvA open data"
COMMON = {"upload_type": "dataset", "access_right": "open", "license": "cc-by-4.0", "version": "1.0",
          "keywords": ["neutrino", "cross section", "unbinned unfolding", "OmniFold", "MINERvA", "open data", "covariance"]}


def text(k):
    if k == 1:
        return ("<p>The charged-current muon-neutrino cross section on hydrocarbon, measured with MINERvA open data and unfolded without bins: a weight for each of 32,849,103 simulated events. "
                "With these files you can compute the cross section and its covariance in bins of your own, in the muon's transverse and longitudinal momentum, the available energy, "
                "the three-momentum transfer and the hadronic invariant mass, and in quantities computed from these five.</p>"
                "<p>This is the first of four records and the one to start with. It holds the documentation (README.md), the program, the events, the weights for every source of uncertainty, "
                "and 350 of the 2,000 statistical replicas. The other three records hold the remaining replicas.</p>"
                "<p>The data are under CC BY 4.0, the programs (newbins.py, compare.py) under the MIT license (LICENSE-MIT.txt).</p>")
    a, b = (50 * REPLICAS[k][0] - 49, 50 * REPLICAS[k][-1])
    return (f"<p>Statistical replicas {a:,} to {b:,} of the 2,000 that belong to the per-event weights of the five-observable cross section. They only make the statistical uncertainty more exact. "
            "Start with the first of the four records: it holds the documentation, the program, the events and every source of uncertainty.</p>")


def related(k):
    if k == 1:
        out = [(DATA_PACKAGE, "isSupplementTo"), (OPEN_DATA, "isDerivedFrom"), (DETECTOR, "references")] + [(f"DOI of record {j}", "isSupplementedBy") for j in (2, 3, 4)]
    else:
        out = [(OPEN_DATA, "isDerivedFrom"), ("DOI of record 1", "isSupplementTo")]
    return [{"identifier": i, "relation": r} for i, r in out]


def packed(log):
    """{name: (bytes, sha256)} from the log, whose copy of SHA256SUMS has to be the one that is pinned here."""
    lines = Path(log).read_text().splitlines()
    i = next(i for i, x in enumerate(lines) if x.startswith("== cat run/STORE.sha256 "))
    j = next(j for j in range(i, len(lines)) if lines[j].startswith("== END "))
    sums = lines[i + 1:j]
    if hashlib.sha256(("\n".join(sums) + "\n").encode()).hexdigest() != STORE_SUMS:
        raise SystemExit("STOP the log holds another SHA256SUMS")
    size = {m[2]: int(m[1]) for m in (re.fullmatch(r"(\d+) \d{3} (\S+)", x) for x in lines) if m}
    return {x[66:]: (size[x[66:]], x[:64]) for x in sums}


def rehearsal(log):
    """Two records with everything that the real ones have: several files, links to each other, one file of hundreds of megabytes."""
    have, out = packed(log), {}
    for k, names in {1: ["factors.h5", "weights/starting-shapes.h5"], 2: ["weights/central.h5"]}.items():
        links = [{"identifier": OPEN_DATA, "relation": "isDerivedFrom"}, {"identifier": f"DOI of record {3 - k}", "relation": "isSupplementedBy" if k == 1 else "isSupplementTo"}]
        out[f"record {k}"] = {"metadata": COMMON | {"creators": [{"name": "Test, Upload"}], "title": f"TEST of an upload, part {k} of 2", "description": "<p>A test of the upload program. Please ignore it.</p>", "related_identifiers": links},
                              "files": [{"name": n.split("/")[-1], "path": f"{STORE}/{n}", "bytes": have[n][0], "sha256": have[n][1]} for n in names]}
    return out


def authors(path):
    who = json.loads(Path(path).read_text())
    if not (isinstance(who, list) and who and all(isinstance(x, dict) and set(x) <= {"name", "affiliation", "orcid"} and re.fullmatch(r"[^,]+, [^,]+", str(x.get("name"))) for x in who)):
        raise SystemExit(f"STOP {path} isn't a list of creators")
    return who


def make(log, creators, small=None):
    have, who = packed(log), authors(creators)
    out, used = {}, []
    for k, numbers in REPLICAS.items():
        names = (FIRST if k == 1 else []) + [f"weights/statistics-{i:02d}.h5" for i in numbers]
        used += names
        files = [{"name": n.split("/")[-1], "path": f"{STORE}/{n}", "bytes": have[n][0], "sha256": have[n][1]} for n in names]
        for n in SMALL[k] if small else []:
            b = (Path(small[0]) / n).read_bytes()
            files.append({"name": n, "path": f"{small[1]}/{n}", "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
        what = "all sources of uncertainty, the program and its documentation" if k == 1 else f"statistical replicas {50 * numbers[0] - 49:,} to {50 * numbers[-1]:,}"
        out[f"record {k}"] = {"metadata": COMMON | {"creators": who, "title": f"{WHAT}, part {k} of 4: {what}", "description": text(k), "related_identifiers": related(k)}, "files": files}
    if sorted(used) != sorted(n for n in have if n.startswith("weights/") or n in FIRST):
        raise SystemExit("STOP a packed file is in no record, or in two")
    for r in out.values():
        if len({f["name"] for f in r["files"]}) != len(r["files"]) or len(r["files"]) > 100:
            raise SystemExit("STOP a name twice in a record, or more than 100 files")
    return out


def main(argv):
    a, small, creators, test = [x for x in argv if x != "--test"], None, None, "--test" in argv
    if "--creators" in a:
        i = a.index("--creators"); creators = "".join(a[i + 1:i + 2]); del a[i:i + 2]
    if "--small" in a:
        i = a.index("--small"); small = a[i + 1:i + 3]; del a[i:i + 3]
    if len(a) != 2 or test and (small or creators):
        print(__doc__)
        return 2
    if not test and not (creators and Path(creators).is_file()):
        raise SystemExit("STOP the file with the creators is missing (--creators)")
    out = rehearsal(a[0]) if test else make(a[0], creators, small)
    Path(a[1]).write_text(json.dumps(out, indent=1) + "\n")
    for n, r in out.items():
        print(n, len(r["files"]), "files", sum(f["bytes"] for f in r["files"]), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
