#!/usr/bin/env python3
"""Unpack the 38 small files of MINERvA that connect_calib4.sh brought home (copyhome-20261222; stdlib only).

    python3 -I -B unpack_calib4.py <OUT> <new directory>

<OUT>/s.out must be a tar with exactly the 38 files, each a regular file with its recorded size and with the sha256 that the log <OUT>/s.err names, and
<OUT>/s-rc.txt must say 0. Only then the new directory is made, closed to others, with the 38 files, read-only. No content is shown.
The files belong to MINERvA: they stay out of git and out of every public folder. Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

SETS = {
    "MParamFiles/data/Calibrations/energy_calib": {
        "PolyLineWeightCalorimeterConstantsBySubdet_DATA.txt": 627,
        "PolyLineWeightCalorimeterConstantsBySubdet_MC.txt": 631,
        "EMTunings.txt": 510,
        "CCNueCalorimetryTunning.txt": 406,
    },
    "MATFluxAndReweightFiles/neutronInelasticReweight": {
        "inelastic.csv": 779,
        "nGamma.csv": 1073,
        "threeAlpha.csv": 1129,
        "BeAlpha.csv": 1018,
        "Bnp.csv": 224,
        "Bp.csv": 393,
        "Cnn.csv": 263,
        "minerva_neutron_cross_sections.root": 13634,
    },
    "MATFluxAndReweightFiles/hadronReweight": {
        "new_geant4_xsec.root": 22307,
        "cross_section_neutron_carbon.root": 6784,
        "cross_section_neutron_carbon_hd.root": 20349,
        "cross_section_neutron_hydrogen_hd.root": 33617,
        "cross_section_neutron_iron.root": 6739,
        "cross_section_neutron_iron_hd.root": 43362,
        "cross_section_neutron_lead.root": 6815,
        "cross_section_neutron_lead_hd.root": 48056,
        "cross_section_pion_carbon.root": 6035,
        "cross_section_pion_iron.root": 6194,
        "cross_section_pion_lead.root": 6457,
        "cross_section_proton_carbon.root": 6856,
        "cross_section_proton_iron.root": 6813,
        "cross_section_proton_lead.root": 6809,
    },
    "MATFluxAndReweightFiles/mhrwKineRenorm": {
        "Renorm_Kine_Truth_MinervaME1A_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 765987,
        "Renorm_Kine_Truth_MinervaME1B_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 715413,
        "Renorm_Kine_Truth_MinervaME1C_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 740609,
        "Renorm_Kine_Truth_MinervaME1D_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 780328,
        "Renorm_Kine_Truth_MinervaME1E_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 774892,
        "Renorm_Kine_Truth_MinervaME1F_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 785761,
        "Renorm_Kine_Truth_MinervaME1G_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 780259,
        "Renorm_Kine_Truth_MinervaME1L_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 699932,
        "Renorm_Kine_Truth_MinervaME1M_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 816268,
        "Renorm_Kine_Truth_MinervaME1N_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 795929,
        "Renorm_Kine_Truth_MinervaME1O_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 747621,
        "Renorm_Kine_Truth_MinervaME1P_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root": 760496,
    },
}
WANT = {name: size for files_ in SETS.values() for name, size in files_.items()}


def files(out):
    """{name: bytes}, or ValueError."""
    if (out / "s-rc.txt").read_text() != "0\n":
        raise ValueError("s-rc.txt doesn't say 0")
    if (out / "s.out").stat().st_size > 10_000_000:
        raise ValueError("s.out is larger than 10 MB")
    log = re.findall(r"^OK ([0-9a-f]{64}) (\d+) (\S+)$", (out / "s.err").read_text(), re.M)
    sums = {name: (int(n), s) for s, n, name in log}
    if len(log) != len(WANT) or {k: v[0] for k, v in sums.items()} != WANT:
        raise ValueError("s.err doesn't name the 38 files once each at their recorded sizes")
    got = {}
    with tarfile.open(fileobj=io.BytesIO((out / "s.out").read_bytes()), mode="r:") as tar:
        for m in tar:
            if m.name not in WANT or m.name in got or not m.isreg():
                raise ValueError(f"s.out holds {m.name!r}, which isn't one of the 38, is there twice or is no regular file")
            got[m.name] = tar.extractfile(m).read()
    if {k: (len(b), hashlib.sha256(b).hexdigest()) for k, b in got.items()} != sums:
        raise ValueError("s.out and s.err disagree, or a file is missing")
    return got


def main(argv):
    if len(argv) != 2:
        print("STOP usage: unpack_calib4.py <OUT> <new directory>")
        return 2
    out, new = map(Path, argv)
    try:
        got = files(out)
        new.mkdir(mode=0o700)
        for name, body in got.items():
            with open(new / name, "xb") as f:
                f.write(body)
            (new / name).chmod(0o400)
    except (OSError, ValueError, tarfile.TarError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 2
    print(f"PASS {new}: {len(got)} files, {sum(map(len, got.values()))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
