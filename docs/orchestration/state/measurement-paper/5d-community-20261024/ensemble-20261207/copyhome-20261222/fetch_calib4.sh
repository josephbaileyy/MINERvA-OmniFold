#!/bin/bash
# Sends 38 small files of MINERvA home, read-only (four on calibration, 34 of its two neutron corrections): sent on stdin by connect_calib4.sh as `bash -s calib4`.
# They lie in MINERvA's public parameter archive (2.6 GB), which data-survey-20261022 fetched and only listed. First the archive: a regular file, no link,
# with the recorded size; if it's missing or has another size, the step stops there and reads nothing. Then ONE pass through it: the sha256 of the whole
# archive, and the 38 files into memory. Only if that sha256 is the recorded one and each file is there once with its recorded size does stdout get one
# tar with the 38 files; otherwise it stays empty. The log goes to stderr: names, sizes and sums, no content.
# It writes, submits, unpacks and deletes nothing on NERSC. The read is O_NOATIME, so the access time stays as it was.
# Exit 0: sent; 3: a check failed; 2: usage.
[ "$#" -eq 1 ] && [ "$1" = calib4 ] || { echo "STOP usage" >&2; exit 2; }
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
[ -x "$PY" ] || { echo "STOP no $PY; nothing sent" >&2; exit 3; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) set=$1" >&2
"$PY" -I -S -B - <<'@@END'
import hashlib
import io
import os
import stat
import sys
import tarfile
import time

F = "/pscratch/sd/j/josephrb/data-survey-20261022/FluxAndReweightFiles_Tarred_Feb_20_2026_1145_FNALTime.tgz"
SIZE = 2596125261
SHA = "aa75e6296d1baf58d31ee507b54388ada8bf7ba9ea9bf0ee7c1f4225457d77ca"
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


def say(text):
    print(text, file=sys.stderr, flush=True)


def stop(text):
    say(f"STOP {text}; nothing sent; end={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} rc=3")
    sys.exit(3)


class Hashed:
    """The archive as a stream: every byte that is read is counted and hashed."""

    def __init__(self, fd):
        self.fd, self.sum, self.n = fd, hashlib.sha256(), 0

    def read(self, size=1 << 22):
        b = os.read(self.fd, size)
        self.sum.update(b)
        self.n += len(b)
        return b


def main():
    try:
        st = os.lstat(F)
    except FileNotFoundError:
        stop("the archive is missing")
    if not stat.S_ISREG(st.st_mode):
        stop("the archive is not a regular file")
    say(f"SIZE {st.st_size}")
    if st.st_size != SIZE:
        stop(f"the archive has {st.st_size} bytes, not {SIZE}")
    src = Hashed(os.open(F, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME))
    got = {}
    with tarfile.open(fileobj=src, mode="r|gz", bufsize=1 << 20) as tar:
        for m in tar:
            name = m.name[2:] if m.name.startswith("./") else m.name
            folder, _, short = name.rpartition("/")
            if short in SETS.get(folder, {}):
                if short in got or not m.isreg() or m.size != WANT[short]:
                    stop(f"{short}: there twice, not a regular file, or {m.size} bytes, not {WANT[short]}")
                got[short] = tar.extractfile(m).read()
    while src.read():
        pass
    if (src.n, src.sum.hexdigest()) != (SIZE, SHA):
        stop(f"read {src.n} bytes with sha256 {src.sum.hexdigest()}, not {SIZE} with {SHA}")
    say(f"OK archive {SHA}")
    if set(got) != set(WANT):
        stop(f"not in the archive: {sorted(set(WANT) - set(got))}")
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in WANT:
            info = tarfile.TarInfo(name)
            info.size = len(got[name])
            tar.addfile(info, io.BytesIO(got[name]))
            say(f"OK {hashlib.sha256(got[name]).hexdigest()} {len(got[name])} {name}")
    sys.stdout.buffer.write(out.getvalue())
    sys.stdout.buffer.flush()
    say(f"end={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} files={len(got)} rc=0")


try:
    main()
except Exception as e:                    # a damaged archive, a failed read: stop with its name, not with a traceback
    stop(f"{type(e).__name__}: {e}")
@@END
