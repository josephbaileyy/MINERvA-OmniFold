"""F0 stage, step b1 (a saul login node): write stage_tape_f0.py's table into the F0 root, exclusively.
Run by connect_f0_stage.sh as `env -i PATH=/usr/bin:/bin LC_ALL=C <root_6_28>/bin/python3 -I -B -S -` with this file
on stdin, after step a made the root. The table is embedded below (fill_embeds.py copies tables/f0-stage-table.json
between the markers; the test checks the copy). The file is created with O_EXCL|O_NOFOLLOW (never over a name),
written in full, fsync'ed, re-read and hashed, and must hash to TABLE_SHA, which step b2 then names in --table.
A rerun accepts an existing file only if it is a regular file of ours, mode 0444, whose bytes hash to TABLE_SHA;
anything else (a short file from an interrupted write included) is rc 9 and a human looks.
NOTHING ELSE IS WRITTEN OR DELETED. Exit 0 = the table is in place; 9 = refused before writing; 1 = refused after.
The last stdout line is `F0-STAGE-B1 DONE <sha256>` or `F0-STAGE-B1 FAIL <reason>`."""
import hashlib, os, stat as st, sys

# --- environment-bound constants (the test rewrites only this block)
ROOT = "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213"
# --- end of the block
NAME = "f0-stage-table.json"
# --- TABLE (fill_embeds.py: tables/f0-stage-table.json verbatim)
TABLE = r'''{
 "dest_top": "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213",
 "groups": {
  "bank_detector": {
   "members": [
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Neutron_0_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_0_bkgw.npy",
     "pin": "pins.json",
     "sha256": "4f207f4600027a5878f43c8bcd88e13e0698c8fa45cb2435be23c0076f30f956"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Neutron_0_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_0_wr.npy",
     "pin": "pins.json",
     "sha256": "745de05b51596960edf3523a2ac68345a536cdec0a909049304433640cd9ad18"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Neutron_0_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_0_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Neutron_1_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_1_bkgw.npy",
     "pin": "pins.json",
     "sha256": "fa8db1cc73920467145acc834990d1b363e89112fc27c482b7b8425165ce0a75"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Neutron_1_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_1_wr.npy",
     "pin": "pins.json",
     "sha256": "291d1bc5aeb65a4d90b5c434cc58eec74f5089ff9675ac57703a42c97b4f4254"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Neutron_1_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Neutron_1_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Pion_0_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_0_bkgw.npy",
     "pin": "pins.json",
     "sha256": "398583a19786a933df8252122d967007fc7c8e448b14e8d135bf30a934f2a9db"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Pion_0_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_0_wr.npy",
     "pin": "pins.json",
     "sha256": "76dc0d33de858f26da462cbce0b2d93930b723f474dca9cc91485ba49818fc5f"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Pion_0_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_0_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Pion_1_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_1_bkgw.npy",
     "pin": "pins.json",
     "sha256": "c95f59bb6f925a86d0f429a1eb955d19a5414ddcdcc91f6ac654869e39b81637"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Pion_1_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_1_wr.npy",
     "pin": "pins.json",
     "sha256": "2a9dbadc40ecac636d457055c9f53a8f22eaf93ee7fa48124eaf6e21232f2fd0"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Pion_1_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Pion_1_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Proton_0_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_0_bkgw.npy",
     "pin": "pins.json",
     "sha256": "e69b6a2336155e10f6be4d3836113a138a101ddf11da45c95cf194f0eafc61f5"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Proton_0_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_0_wr.npy",
     "pin": "pins.json",
     "sha256": "bb074b8ce9f1ae8b4754f6aa622f21153b158e89730620b27a00167ac10a47d1"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Proton_0_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_0_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/GEANT_Proton_1_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_1_bkgw.npy",
     "pin": "pins.json",
     "sha256": "eaccb0dcfeff1590647eccbd938cafb579a61cd441d9b6fa28ce5ad4fb6753c2"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Proton_1_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_1_wr.npy",
     "pin": "pins.json",
     "sha256": "f514fc8600d5f70828563c8e84a54963a382362a8afc8288928b939c981819cf"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/GEANT_Proton_1_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/GEANT_Proton_1_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/MinosEfficiency_0_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_0_bkgw.npy",
     "pin": "pins.json",
     "sha256": "3629ae7e1d9dc3b036ed457c0b31cdb887767f5405e44dd849871bf5b4719637"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/MinosEfficiency_0_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_0_wr.npy",
     "pin": "pins.json",
     "sha256": "de73eae6a0643180e737b9339d124c28ebfadc4844fec601b601c0635e1c978c"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/MinosEfficiency_0_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_0_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    },
    {
     "bytes": 2486316,
     "dest": "bank_detector/MinosEfficiency_1_bkgw.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_1_bkgw.npy",
     "pin": "pins.json",
     "sha256": "4dcf31a6af85f0c7a9559ff05fb385be0793b159e6783ab8de388058ddcbb4c0"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/MinosEfficiency_1_wr.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_1_wr.npy",
     "pin": "pins.json",
     "sha256": "4d9f951c27a3a0e89028f6207c6aaadda95f367d0d036ba477a69728118b7903"
    },
    {
     "bytes": 131396540,
     "dest": "bank_detector/MinosEfficiency_1_wt.npy",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/bank_detector/MinosEfficiency_1_wt.npy",
     "pin": "pins.json",
     "sha256": "df9d872711db61ab10f15a07c510052452cfe9c001c618142897e1b3bc4f0396"
    }
   ],
   "source": {
    "bytes": 4785049600,
    "hpss": "/home/j/josephrb/cov2d-protected-stream-20261206/cov2d-protected-stream-20261206.tar",
    "md5": null,
    "pscratch_copy": null,
    "records": [
     "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/hpss-stdout.txt"
    ],
    "sha256": "65baa6a1ca09991f0dde14243cafebbd086bf9905dbd79b008da7c42609e61d2"
   }
  },
  "inputs": {
   "members": [
    {
     "bytes": 1548438020,
     "dest": "inputs/of_inputs_5d.npz",
     "member": "pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
     "pin": "SHA256SUMS.shared_inputs",
     "sha256": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
    },
    {
     "bytes": 16017201,
     "dest": "inputs/bkg_dump.npz",
     "member": "pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz",
     "pin": "SHA256SUMS.shared_inputs",
     "sha256": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955"
    }
   ],
   "source": {
    "bytes": 1564460032,
    "hpss": "/home/j/josephrb/mnv-at-risk-20261111/shared_inputs.tar",
    "md5": "678b4c4300169eefa5940e368d1f23dc",
    "pscratch_copy": null,
    "records": [
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hsi-ls-after.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hashcreate-shared_inputs.log.txt"
    ],
    "sha256": null
   }
  }
 },
 "schema": "tapestage/1"
}
'''
TABLE_SHA = "64de1f0fcfbe80191e88f5f96130800d84e5cbc706113e4782e64d8e70655f6a"
# --- end of TABLE


def done(rc, msg):
    print("F0-STAGE-B1 %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    return rc


def digest(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            h.update(b)
        return h.hexdigest()
    finally:
        os.close(fd)


def main():
    data = TABLE.encode("utf-8") if isinstance(TABLE, str) else None
    if data is None or hashlib.sha256(data).hexdigest() != TABLE_SHA:
        return done(9, "the embedded table does not hash to TABLE_SHA")
    r = os.lstat(ROOT) if os.path.lexists(ROOT) else None
    if r is None or not st.S_ISDIR(r.st_mode) or r.st_uid != os.getuid() or os.path.realpath(ROOT) not in (
            ROOT, "/global" + ROOT):
        return done(9, "%s is not our own directory (step a makes it)" % ROOT)
    path = ROOT + "/" + NAME
    if os.path.lexists(path):
        s = os.lstat(path)
        if st.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and st.S_IMODE(s.st_mode) == 0o444 \
                and digest(path) == TABLE_SHA:
            return done(0, TABLE_SHA + " (already in place)")
        return done(9, "%s exists and is not the table (a human looks)" % path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)   # read-only from birth
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
        os.fchmod(fd, 0o444)
    finally:
        os.close(fd)
    got = digest(path)
    if got != TABLE_SHA:
        return done(1, "%s re-reads as %s, not %s (left in place; a human looks)" % (path, got, TABLE_SHA))
    return done(0, TABLE_SHA)


if __name__ == "__main__":
    sys.exit(main())
