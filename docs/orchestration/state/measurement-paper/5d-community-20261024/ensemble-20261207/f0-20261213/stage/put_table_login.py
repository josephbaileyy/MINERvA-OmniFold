"""F0 stage, step b1 (a saul login node): write stage_tape_f0.py's table into the F0 root, exclusively.
Run by connect_f0_stage.sh as `env -i PATH=/usr/bin:/bin LC_ALL=C <root_6_28>/bin/python3 -I -B -S -` with this file
on stdin, after step a made the root, which must be ours, a real directory, and neither group-writable nor open to
others (step a makes it 0750; checked on every run, reruns included). The table is embedded below (fill_embeds.py copies tables/f0-stage-table.json
between the markers; the test checks the copy). The file is created with O_EXCL|O_NOFOLLOW (never over a name),
written in full, fsync'ed, re-read and hashed, and must hash to TABLE_SHA, which step b2 then names in --table.
The file is mode 0444 from its creation (fchmod'ed again before close, whatever the umask). A rerun accepts an
existing file only if it is a regular file of ours, mode 0444, whose bytes hash to TABLE_SHA; anything else (a short
file from an interrupted write included) is rc 9, and recovery is manual: removing it needs its own director GO.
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
  "f0b": {
   "members": [
    {
     "bytes": 183795,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801000.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "dd5805f5501e1fac2d1164991d7fa006f9fd23b50a276ad4698eb1568f094eed"
    },
    {
     "bytes": 184007,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801001.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2735765bbf989b1bc11c00a759b1da896f2fe8aa20c1927f4cd27cba9e9ee10e"
    },
    {
     "bytes": 184092,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801002.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "da16183f75026398221cb6a030d8945e6f1dd80a3b567e40fc71c23b34565597"
    },
    {
     "bytes": 183909,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801003.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "db0fa7716c409ebc1403f7e848507600f4c4f5dc57381a0f3eaec5e4ce64d428"
    },
    {
     "bytes": 183660,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801004.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2dc56c30b5ca5d01023ae21d59aa4eee8183b478108275c08c0b817bb3cb284f"
    },
    {
     "bytes": 183754,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801005.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4140dd655278a99c00d7ea990f989511898e28f2f7b4abc656736b4363cc9b00"
    },
    {
     "bytes": 183899,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801006.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "939f5324624fa284465aec64724b29e0d68f1c8346cbef35fd73a15f4a7bde73"
    },
    {
     "bytes": 183958,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801007.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4ce28f9074ace64eff5242aac1a101784e0c2bd1f5d7375e4d8d955e4f15f193"
    },
    {
     "bytes": 183888,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801008.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "03d2366936bef205b212d12ddd77bf07182411ff86d09ba13b5abb65a4504140"
    },
    {
     "bytes": 183916,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801009.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b6f4edf2f3c4fe145fdfe244a7b92999cef557baefafc910ef1250442054c9b7"
    },
    {
     "bytes": 183870,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801010.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "cf10489b1c2a4f1a2bca043a0809dc09d878e52648dfef8ab6264a323180a0ae"
    },
    {
     "bytes": 183864,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801011.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ed4a9d29a30a215bf07adb26dd6115bd7c65f0a1da3ae330cfbb34039884dfdb"
    },
    {
     "bytes": 183768,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801012.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "04fb0425f2c9c73fcf7c6b740eca3a6d5aedd420c6ddfa4bf149cf6567e8ba9e"
    },
    {
     "bytes": 183961,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801013.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b6d29751d87db3b0f9a0728796f6d904b8716b0310860ff9aafbf29eb699b02a"
    },
    {
     "bytes": 184007,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801014.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e0070b66711259639018c549822c2baa647b91f247fdfe3c51ca37ac17eabc39"
    },
    {
     "bytes": 183962,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801015.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4da06b5ec7afce9dd5df2bd15d62b3b25d8667b330c3abe171d38a9b82f434a3"
    },
    {
     "bytes": 183735,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801016.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "12be72298158bfbc5f6addb96691a4c9f0dc128b1d105b5f890a6ae4c161edf9"
    },
    {
     "bytes": 183981,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801017.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7184e5b4978140bd878df05b11fabdf9578146e4857d832b7657d9fc3d82db3e"
    },
    {
     "bytes": 183840,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801018.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "cec06f7f1562c38092211991eaac678236c3a4d75ec1f5d9446f92e0084f0010"
    },
    {
     "bytes": 183902,
     "dest": "f0b/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801019.npz",
     "member": "pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ae1e28327c54b43b9ed8674c162553bbde35c746a7416a16f46b00264b2c59ba"
    },
    {
     "bytes": 188455,
     "dest": "f0b/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz",
     "member": "pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182"
    },
    {
     "bytes": 188532,
     "dest": "f0b/pv-ladder-20261024/products/L-5D-PV_e_closure_tune_v1.npz",
     "member": "pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_tune_v1.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "eb3e218866dd36e093c85e85a791f8dd8de1491f4ad0694924644b01c8e55f08"
    },
    {
     "bytes": 183941,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803000.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "03fc8dc958e58d2ca51623b66696fe81c68dfc66759525e1164564956ace4b2b"
    },
    {
     "bytes": 183854,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803001.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "91352dedeed288462cb913e9078e1702dba786559c82b3b283e3523a1fcfd150"
    },
    {
     "bytes": 184018,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803002.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "55a1ac7a9c5846f0d88e4aa299263345f5cd40917d7e9be5e5917b0a2593351a"
    },
    {
     "bytes": 183998,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803003.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f0ec3797ed277d2fa733995bf609dd52b9641f848ec36c160911d5ba4d2c0613"
    },
    {
     "bytes": 183922,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803004.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7fec2e1a4af6d7ed7fad1630ca5b39b03e7d3b74397245673fd2d0b0b823a470"
    },
    {
     "bytes": 184005,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803005.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "dc4e4357bf550042243919e6911b5b74b2b83d010e7c36a7716e7ae174d07d28"
    },
    {
     "bytes": 184050,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803006.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "8c775f72c12ae81a4ce4d63688e34cda969bd1f9d95c6b84720ec03a0066e40f"
    },
    {
     "bytes": 183934,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803007.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ec5b0e23c367fa87ded3cd6b8737b0f3bd9eea3c2f54bcfdbcddfbcbcb5f85df"
    },
    {
     "bytes": 183914,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803008.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "bd579caf1b06a6a5dbf43f29413ae86cbf86b7e9ac97850cd4700756b2c6feef"
    },
    {
     "bytes": 184007,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803009.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7271fd84f7b743e6ad22e7e79c1938f19fc97ad1a836d1edb4f9848611745fbb"
    },
    {
     "bytes": 184113,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803010.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "bec6cb5d4af6b9dc1124c0ad3d11f2c19707916cb08538cb21389210727a5565"
    },
    {
     "bytes": 183744,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803011.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c5cc85c609a377c1deba5640f86253ebca71d22f180f9becfd6e6ba6000cdc21"
    },
    {
     "bytes": 184039,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803012.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "fe24bc49a903416987a673ed0dd774c8a341ab947340d8e7e02f570876c99993"
    },
    {
     "bytes": 183831,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803013.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "79390a3f7d8e66d2b948161d9bb07da6d740836a37c74e7ec17dab07272200a6"
    },
    {
     "bytes": 184090,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803014.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "fd1cea1fb881ac4abaf49e2f5757c32aa9aeb62171ba6ac1a724ea4251a71080"
    },
    {
     "bytes": 183937,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803015.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2c7e8b5ac07a4e563612518b02a4b6ea1bb8c36a07ad980a86b743301bb3f9b0"
    },
    {
     "bytes": 184110,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803016.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2e6a49e9326049512f58102e95beb31c5b0351ac2bb2fdc180debdb57dcf31b6"
    },
    {
     "bytes": 183938,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803017.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c085a81fbc0ba7c5e1833ac13671f656e2f7c8d60883baf84092f0b43760a92c"
    },
    {
     "bytes": 183984,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803018.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "453cf3b26e5ac64277ffc6572cf484f3e19915e83efe260fbdb845d327de337f"
    },
    {
     "bytes": 183889,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803019.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W1/eavail_shape_a1_s803019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d4405cb1b36f724f8007aa35998041ad3bd3b281ac6f619ad681763eb3927d0c"
    },
    {
     "bytes": 183958,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804000.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "67395302bd89d23b75ba518b7c929c4ebeb99399202ff53fd2efddd87cc14985"
    },
    {
     "bytes": 183925,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804001.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "92743437873f6c4d4b99929ceb820f4088ec387c46cf204256ea30ca9b60d6e7"
    },
    {
     "bytes": 183997,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804002.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "41827a7f61435bfe4dbf1f376ce1fc8229ba4f9f2aae24295476a9ed00e2f70c"
    },
    {
     "bytes": 184026,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804003.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d9adf68b58b1fd963cd998c9ad03e22234037455ae7ebfc206e68a5fd39eb3d9"
    },
    {
     "bytes": 183961,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804004.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1a4138772185553e98c0d42dc55619562965f2b251c0e1ae9f9bfbd17d3857ed"
    },
    {
     "bytes": 183948,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804005.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5843e5c76b026a9cae74a4c3a17f0747c3a988412d666cd5cff1cfcef313e897"
    },
    {
     "bytes": 183895,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804006.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "90ad68523e7d3581924a97a779e079af80b97c22bda27c2a2e6d11eb373f0f37"
    },
    {
     "bytes": 184147,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804007.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "97a49bc0e5b4fa16674114fa6ba2d071a3c9c16f1118e140aaa0a2fe5f293cda"
    },
    {
     "bytes": 184021,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804008.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b6573effbc910288bbe5ed34cb717df17320a6d10ede2a24e22502b50a86eb12"
    },
    {
     "bytes": 183920,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804009.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d7ce0bee927d320d5bc11632675c2c36932d8b0d3f1947b0c5d09aa674e23656"
    },
    {
     "bytes": 184048,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804010.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "420d1ef0088d990fbd1c0a9dde936b9e6af25087709e5af12219033d116bd76f"
    },
    {
     "bytes": 184058,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804011.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "152d104432e6dc9f78abcc29f2fb3f392d0de86325f0b7fc759f1ae99949e0d4"
    },
    {
     "bytes": 184087,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804012.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "46df04ba7227a173dac5b6f3c678b30dc87096124ce4a065769f1ad8b1133c53"
    },
    {
     "bytes": 184070,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804013.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "67ca244a8659016a880c9a161c3639b517334175bfa7a6f9a2d19fe7885e6e0e"
    },
    {
     "bytes": 183969,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804014.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "cd1f75134da7ce9a4a3d7ea7f4268945ec65873fe4cc5f6b5163b6ffef489051"
    },
    {
     "bytes": 184039,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804015.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "effb56175633d5075933b29ce053d004742c41a27eb71d1158215749fcbdc879"
    },
    {
     "bytes": 184008,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804016.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "980e9c9b31420da3550ad9e26c8cb80b2d0456bd42614a256debbf2fdc7e4e43"
    },
    {
     "bytes": 184081,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804017.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f4da859c7b79339211b95280b63742bbf8347783b1750867dc1e82d8bebf5cc0"
    },
    {
     "bytes": 183909,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804018.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e28e966a4728d9f86fb0781a2b2730db8b42177e3ff094b643510c898a062c33"
    },
    {
     "bytes": 184083,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804019.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W2/ratio_nd_a1_s804019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a6382bfb773d010f69fca141fc9c72a873e631825bbdfbed1e7460742f56f0d6"
    },
    {
     "bytes": 183847,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805000.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "943a4360be7550624461742f04eea32bba0403f5ec508fb5a405cbd7ce2d7a69"
    },
    {
     "bytes": 183875,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805001.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "46d9ccff9d770296cb96f31540b384c8ca90496c1f8f890c6bb7c1640cf62343"
    },
    {
     "bytes": 183946,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805002.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "bddccca2b2de1b05dee2ec679725c5c9307974630ef006af8d2d112928501420"
    },
    {
     "bytes": 183920,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805003.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "dceba212bc4a50b6d16d1c88d29831240ee558376e2050317fcf484db394e878"
    },
    {
     "bytes": 183787,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805004.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "71f4d071351a22cdf8b8414dbf37fd2d0c0b490b74050b5fb1993a8a2d9616ec"
    },
    {
     "bytes": 183857,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805005.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "79aaeaa9f8d17b2ddfa2ce69922ef75d285a28d513ddbdca101814fcedc93ce4"
    },
    {
     "bytes": 183862,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805006.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "61ba2fc8a41316bd27648280f51c51c1e7fec90323701f51651e16f89e0032a1"
    },
    {
     "bytes": 183901,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805007.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4b2a4ce7a6c222abd1e1f5eb8de6c5040514acef3d6635c586e572bb2062f3ff"
    },
    {
     "bytes": 183903,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805008.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "87164f04c350ba5dbd8a1483280ec94387c69ea8b5099ae5ab4d3b809dd7db0c"
    },
    {
     "bytes": 183777,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805009.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3294278c144768310cfa18e96e48f6702fc456d52e43b3cb0e525931424dc193"
    },
    {
     "bytes": 183855,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805010.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3098be8d4fef2e7e7e8c72f63d2ec827e7629c1e70cb9f3d7b154bb8b106d186"
    },
    {
     "bytes": 183802,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805011.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d41ab992db0ca7daa823abe2a239a4f99bbc5de2acbbd6d63630a7ea28aa8ca5"
    },
    {
     "bytes": 183887,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805012.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3800a8e0d7f2d95a29f1d5fbf156b259556f1403c4ccfed794ab94eee5d8aeff"
    },
    {
     "bytes": 183874,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805013.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2a892a43b67117109f30a73c892c84507403f63f4feec60b13f7ff5719dfd25b"
    },
    {
     "bytes": 183846,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805014.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ae380020b9fb0f2f9909d9e73130cd84c974ca6129be252b8a0090923a7bd243"
    },
    {
     "bytes": 183898,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805015.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0ed37f0b7ade5af002de3bef5fef3040ada42b74b1e8ce6d49c71cfadb2f159f"
    },
    {
     "bytes": 183893,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805016.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5ea134cd1b7e75ba12515a3a3cb15506c6021de7b4008fe94487c7c1a0448d91"
    },
    {
     "bytes": 183716,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805017.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "6dcbf0863a8ed7f6e426486df9e73a9dfc485722f15d17c46fbeaf815d41313a"
    },
    {
     "bytes": 183862,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805018.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4b751034df3feb227db9010b17d511dcc519a675858d5da8181016c8ff4e3a14"
    },
    {
     "bytes": 183718,
     "dest": "f0b/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805019.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/W3/ratio_nd_a1_s805019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "250a6863b6f2de33628979c008a098108e9df42706ca15d4f56081529c9fdfbc"
    },
    {
     "bytes": 183934,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800000.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f4f236b7a14bfb1c81e23220d3f10347804e87f51017bb041e118eeb319d4a55"
    },
    {
     "bytes": 183742,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800001.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "01562e2a252a3e25e4989339953f2811c4ce6b7ddc7353fab5bbd96c67c2d0a2"
    },
    {
     "bytes": 183803,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800002.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ae3abad71b14e8bf399c4e28147b118e7e9c7563548093dc29d859741d2bedfe"
    },
    {
     "bytes": 183961,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800003.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3a14eb44fc002027dbb4ae74d7fe9b0abd65078eb768065e1b165b8b6e5fcbfe"
    },
    {
     "bytes": 183839,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800004.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "977ed6cc39837ec4a5be1543dbf5797982dd58359175c98a846658c16fa495e1"
    },
    {
     "bytes": 183879,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800005.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ed9009d3ee0680d955cf983d60c295ca67773c6c9c53d9d2f417075676786349"
    },
    {
     "bytes": 183791,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800006.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "64f1f66ca1c516036e464bc2cfa29140c3e3aa7438856582f8c9dd5ea74093d0"
    },
    {
     "bytes": 183846,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800007.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e08668e3b96084f2abe0bddcc943c6f3af03c6721198c277f69c8775e4fa62c0"
    },
    {
     "bytes": 183888,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800008.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e518646020c19b8f24fd550a59a9fb1b165d2b833e107d0290775323e6e143af"
    },
    {
     "bytes": 183925,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800009.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a7538a8732687ef823f99aae19e713ae8e7a47209e2966a804398d41301e8687"
    },
    {
     "bytes": 183874,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800010.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "286870fc7bb189a82f76d8bfb73edf58b418196bbf1d5859eb29cf9fb8a1499b"
    },
    {
     "bytes": 184063,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800011.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "29236f5d41cf7f599162ad8318301d70b3daae4a14fa4e3cc87df5af458cb098"
    },
    {
     "bytes": 183938,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800012.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "bd85410392d2012b6566e13ade3f992328bc4922017e6fb60a69b8612de57b2b"
    },
    {
     "bytes": 183778,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800013.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e85f42fd3035b10ef998cb0eda809a9de180c4b2222836f163c4f4dd999a264b"
    },
    {
     "bytes": 183922,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800014.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0d993262391432fdc3de33a3439652852161556dd42bac9144dbfb0c9eda9245"
    },
    {
     "bytes": 183672,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800015.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1df174373c12f65f500ee3bdb0b2e77bca05679f11f862aa0359f14a9a260786"
    },
    {
     "bytes": 183889,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800016.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5e2e7aee916f9d9ba4ebca9dc2d1b3ebd1447ed6ad400756ba86c68faec47dfa"
    },
    {
     "bytes": 183953,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800017.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1ca579c9014198aa22891f8da2d9b0dd6f713fa6882e34e8234b6cb487f3f172"
    },
    {
     "bytes": 184093,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800018.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "92f81a4b6c9f860e0e94206b33ac20a44083ae97405c093aecb07a3eb34f3b18"
    },
    {
     "bytes": 183870,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800019.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d4b71e8239bcd0ecb068cfb4c0e51ba94d478a45222deee63ada0d34c192727a"
    },
    {
     "bytes": 183862,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800020.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800020.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e64ad939881948c36b27cca5ee0708a6e628eb00a94bffc72d2b9d7165a4eac2"
    },
    {
     "bytes": 183819,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800021.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800021.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e78b0900184a7001fa0d158be3d4bc7ba046680cfcad19f675c7e34b4e72e479"
    },
    {
     "bytes": 183900,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800022.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800022.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "103a0b6d3489b1d754597abaacb1da86ab6eb9c87633cfa1070d21e831f628cb"
    },
    {
     "bytes": 183884,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800023.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800023.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f4905a9d3842081f3fd70bf84feb36fd443ec763fc1f4057094035b70ba4bf77"
    },
    {
     "bytes": 183901,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800024.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800024.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5fc2a6129c137a693338af05dbee8719b72ad7bb3e922e94ccf5acdf0b849266"
    },
    {
     "bytes": 183940,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800025.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800025.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "6b5b5e2ce3caaad6caeff39339cecde97ac707aae953ea7f8cd94b1b1c248ab6"
    },
    {
     "bytes": 183986,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800026.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800026.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "88b02bc985b2da753733b18d5db98c5a16b89680cac162252d2da86f6eea6010"
    },
    {
     "bytes": 183916,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800027.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800027.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7db7c135821f5d83298717a6a5d3b60ca07b3dbcda092cc7d4108a420149f482"
    },
    {
     "bytes": 183858,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800028.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800028.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7a693432b2c2a3a728017fffaf270a7d4c80f6f6b18206229b576ae72a0dd484"
    },
    {
     "bytes": 183912,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800029.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800029.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "199d6252276fceb8c5aa2c52dd6e3866227a2a5d5ce4c7b533753a62199d8ff8"
    },
    {
     "bytes": 183954,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800030.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800030.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "af5df6d9f09164f60b02b5d3bd3878052c55dda1f3a5d7d0c3b359c33632d201"
    },
    {
     "bytes": 183969,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800031.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800031.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4b494c1c8bda71ccca07e93250be0fa5bb0d632e69c4a1404c703fef31c9e137"
    },
    {
     "bytes": 183919,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800032.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800032.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c2ad2bcfa3a5b44e31ed7ce5ffe1ccabc2abb4c5f63aeb78516199c455f07439"
    },
    {
     "bytes": 183986,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800033.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800033.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "05b797b3478a7baaa3d693a1ee6f75176fc830e1f924bf3c6bec9d5e67f15394"
    },
    {
     "bytes": 184001,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800034.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800034.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f449841d9e122b6162bd892746c9d3e9bd40278d9529c30f4b86b26d05b47f44"
    },
    {
     "bytes": 183878,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800035.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800035.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2d19531928d10b588d6c1e8c1aadd108afbb82c31a37ddb985d0bfc005b75396"
    },
    {
     "bytes": 183875,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800036.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800036.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b60379f751319f827ca0801f3d95a2e8a08f4ec2192800592fd2ca574d1e47b6"
    },
    {
     "bytes": 184043,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800037.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800037.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f3b5c07ea128285a0c0af287cc9d7ba6d010e0c97f37039141b2195f2568e95d"
    },
    {
     "bytes": 183931,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800038.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800038.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3add44508badd2a8859e26c31bc438c2a9dabe941c1625816e430391848ff0d4"
    },
    {
     "bytes": 183965,
     "dest": "f0b/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800039.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800039.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e88289b5af40b9f74895c361b56853bdaca0fd4ec20b7bf2126b2a1528838753"
    },
    {
     "bytes": 183934,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802000.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9ad0cdc0462bd6f1ef06af042c4f70a42b2659118e3da35795e68b720c4681a2"
    },
    {
     "bytes": 184146,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802001.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "6b48f8a6e6446e9ca8ec3da65cbb91e08f1fc6c2dc9c5fb7969621f9a633ffa9"
    },
    {
     "bytes": 183995,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802002.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d937c196c9d455d544111ca1b0d66580cca5f8c42884042a56ed6cb7e69f757a"
    },
    {
     "bytes": 183857,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802003.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "78a44a1ba4f015539e0c754428635690b2bea3c7a610966f25014146a2f99c94"
    },
    {
     "bytes": 184049,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802004.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ceaa8957bcb1f210dbc251cc779bf2f068d33e2a323ea0a821a6637bb4b15fc9"
    },
    {
     "bytes": 184114,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802005.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2cc3774d828df4d2e11e3c9e0fff46b13dc1c50b946464bc9d5a30bcd4678caf"
    },
    {
     "bytes": 184068,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802006.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3caa51bbb7b120a993fd38446afe392e7e50674e589506244f1e52a6a3b516c0"
    },
    {
     "bytes": 184045,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802007.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "6b7247252f7ff7ad2eec4d26d08527e520c5ea812e8605379ca85b4d640f0d3d"
    },
    {
     "bytes": 183987,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802008.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d171da0472415d6442b3c4934652c9aeaa741b9d72fcf6bb9f6775c3c5201781"
    },
    {
     "bytes": 183930,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802009.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d4607768d0f36e15e4ca1410e1cb542d25c4cfc12b953aa782e9de444c2de24e"
    },
    {
     "bytes": 183880,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802010.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e39c8836909289878959dff63c4ea82576900ec66386c91a0b2cf21e67b4c207"
    },
    {
     "bytes": 183959,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802011.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0150a1a6b008764041539a57504982db0f7e5c48e46a6c2ce3f330d216ea074f"
    },
    {
     "bytes": 183893,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802012.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a456457689c750cf12395107d77e23b5fc73325410cb8ef063f027ec35be21a6"
    },
    {
     "bytes": 183954,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802013.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "3be0da9b87ffa46f1fc3285337bf18dfd60006431b6f13bc6e11327fff0b380a"
    },
    {
     "bytes": 184227,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802014.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d16dc1a556938b21031723d16baa8be150ee60d8d2dc876f13d13eb4af82e3dd"
    },
    {
     "bytes": 183961,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802015.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "fb99424a7aae7979db23a8b7d73690c0324d6a66522bd9a07081f0e23cce0159"
    },
    {
     "bytes": 184034,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802016.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802016.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d746d87b6d32a1e68797eb0b862aab6c139d281d100a6c537265504dbefc2f75"
    },
    {
     "bytes": 184017,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802017.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802017.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d8d34b4369c3ab8148b1fb06b46fb984ccd2b5c1905ace6df579e457c3499add"
    },
    {
     "bytes": 183908,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802018.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802018.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a82d5763087f241647293ceb243d6804925dd4a7917780a06ea3995be134b2e5"
    },
    {
     "bytes": 184063,
     "dest": "f0b/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802019.npz",
     "member": "pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/q3/q3_given_eavail_w_a0.3_s802019.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0a1efea9e4fd088676162e4d7618149f31b106008be17f114d3371491a4b02dd"
    },
    {
     "bytes": 184022,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970000.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a1fa35bc6bf4d3bb0126918d75ea712e6823b222e16b7174133b051ecd7db689"
    },
    {
     "bytes": 184025,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970001.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "dd558cfc7250c525f9d4ab9ae69c156097c02f4cd9b41f4ea21b4088dc85f341"
    },
    {
     "bytes": 183933,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970002.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a88a7eb6d7d9de21a835055d05b2d6c8cc6e9620a55be92fce72b3d934502cba"
    },
    {
     "bytes": 184019,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970003.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9e2110825317cfbc32ea76b979b33e0a10425ce4e6a1f28647b072f1d3604ac4"
    },
    {
     "bytes": 184139,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970004.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "db73888bed4ddb138066e4c35db1e1bc86164c323642e8fb7aa71b941ca2752d"
    },
    {
     "bytes": 184217,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970005.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9942378c467727226c07d019ca2ef8d20a6254ae89193a7a6a0697f8fc997128"
    },
    {
     "bytes": 184269,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970006.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f75b9360f72da81c68e48d607990944d95b28633f86ba27b2fd1fb821477d62a"
    },
    {
     "bytes": 184445,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970007.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d73573019776a5939aca900841b2bf96cb3297ab06ad80e01c9f9505aecfe280"
    },
    {
     "bytes": 184331,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970008.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5d523cfea601ba8d9bf9c5d1c6f4751ba5e426e7d2aef5572cf3a36d91750a3f"
    },
    {
     "bytes": 184284,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970009.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7602e01ec96fdb26da41fd5015fa53070a3f0ee816f87a329225791306de59c5"
    },
    {
     "bytes": 184289,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970010.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b4c5f7b8ea0f44236ee870e7e643f2808f872da6b99a2ebefa5b3386e6aef534"
    },
    {
     "bytes": 184343,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970011.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5d7f7d47479249b775d4753011a05d431ff9ed98c65aea71f71f00d9ee00326e"
    },
    {
     "bytes": 184429,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970012.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "084a1db875ef2ba373030b45f7ea3f44a501a21e94df15ed25d5bdea5791e059"
    },
    {
     "bytes": 184311,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970013.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "303d063f92e9dfb34b07529dd590a613b86456b908c939956cc649f893d6560e"
    },
    {
     "bytes": 184220,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970014.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d1f84a5940054acaf049b9bb3d1fca7226e230ac50d0c80d289422746e998f0d"
    },
    {
     "bytes": 184292,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970015.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b80d4f814e81bba4067312072ad0c1b7111f6c4ba703f27319cc411ed74e0219"
    },
    {
     "bytes": 184077,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970000.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1dd7857446e7f1ee8bf538394c86049ad9674edbb83614008f3f42515d698ef7"
    },
    {
     "bytes": 184057,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970001.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "db6ec2c37c28d7df80f25147546b24bb3dfc5bb6d8ba5b5bea5080d3ec661a83"
    },
    {
     "bytes": 183971,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970002.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "bf0dd8efadaff1b5f254321977a629d41275908f529804a6d6b5b2001d92d58c"
    },
    {
     "bytes": 183966,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970003.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "93d85f55cf1faaede6f1f451fedecee6884bd31c4c9f30b672ccf8c75c42e5bb"
    },
    {
     "bytes": 184130,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970004.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "68c31d40a3b457f3b1ab19b7f3afc76353e4155330c84ee5accf20cf3e998bd7"
    },
    {
     "bytes": 184316,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970005.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9e53f3139734d9e28286c27803620a975799cbc133b2a45ceac75652c6d4be7d"
    },
    {
     "bytes": 184321,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970006.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "5b2b59ed466ca60a7bfd1eebc7f46dc52810252a287274770d48baeb37e55f7e"
    },
    {
     "bytes": 184428,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970007.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2808937e5778156f3494d0a074df45fd39a4fec577bef3aba5522096f3049b53"
    },
    {
     "bytes": 184291,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970008.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "08b00d87614699e3c49cef0ce4cea6ac353707cd51b65ae43111137fbea910ef"
    },
    {
     "bytes": 184292,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970009.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ce00c0bcf8ba491eb93a8ab3d12e14bcf775c4c849e8aaa8228a4d07a6d376a1"
    },
    {
     "bytes": 184351,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970010.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ba1cb08620abb57cab8631d521e14d6ffd9eb8fb708d232c25f92dd5faa2fe1e"
    },
    {
     "bytes": 184296,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970011.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e4a962d369d80e3873a8172a9da9db9c41f2e1af24ea0967864c1e3882ab8048"
    },
    {
     "bytes": 184427,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970012.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "cf8f39683a0a8348457909f3caa42fed9b12c17751e91a7e6fdcafefa5cbf5eb"
    },
    {
     "bytes": 184286,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970013.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b7073fa91d9bfbc0ed60d64475c0340787ea5585dddf463e6facae387b8bc918"
    },
    {
     "bytes": 184205,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970014.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "47dde6f03d7aecda2d81faef1a43fa00612263991cdc6a47c0d07e94e6594161"
    },
    {
     "bytes": 184320,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970015.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_mec_half/f4_genie_mec_half_s970015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f0dd6ec723d33edd2c1e51f874acd278f7edc2264697d289234991aa073e8b86"
    },
    {
     "bytes": 184137,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970000.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0a73cf532a74673f8179a1cae92f8e282db4c6e68a2516261fda46e127eb2fbb"
    },
    {
     "bytes": 184073,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970001.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "8eb7b7d306cdbed2ec65262da64707c0dde9da0517d9c9cc0b7d463b1e061a22"
    },
    {
     "bytes": 184016,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970002.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "52c7bc5b322aa9ece8065dcfa3a3432687c5c0c9180cdd6b831fe66f9b4010c7"
    },
    {
     "bytes": 184008,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970003.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "13ef90915b196fde44b11af95172c6162cb07292c2bcae236b0b26b37f4f1f42"
    },
    {
     "bytes": 184164,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970004.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "59d43c501414889c5f1573bc62d2df6f3bfa2b0498418ec25de077c7b387773a"
    },
    {
     "bytes": 184350,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970005.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a75eada9678abb67456dfba1b3f6309e2eed97be7aa99e201908194a23192b89"
    },
    {
     "bytes": 184320,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970006.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1e6dcc6541ad107fcf5177997921b91d8f3c73cc1699d6cdf42a47281c88a8af"
    },
    {
     "bytes": 184519,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970007.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "de491b37e8422538c290af150cbfedcf3a871827d18eebcc855e0260e1513a1c"
    },
    {
     "bytes": 184373,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970008.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e27e3844935d10e3ded35ff1d7512063008222d5a8ab23a4a043f715d7d752b9"
    },
    {
     "bytes": 184358,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970009.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4d6f519df7d8db073f0aa6174fcdb7ec8a0b3d5af5ac6c9e660020008e9e1bb6"
    },
    {
     "bytes": 184427,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970010.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "06e4bc4996550d81882adc73313535f3449a4e87cee79c19dbf781bddd60d530"
    },
    {
     "bytes": 184364,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970011.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "10b6ab5648dee490199ea36bd84ef9faf3d34566d5411a2ecd518444748424c1"
    },
    {
     "bytes": 184473,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970012.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ddba22e9c7ced640926cf3a11ea8df41189c873550ee2cdbcee983d85016e1c2"
    },
    {
     "bytes": 184341,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970013.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "15890e68c5b4f1a3be3921f0de6b69b319093445c97d89d44116c339b4ca71de"
    },
    {
     "bytes": 184285,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970014.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "edd53797c702b190ff2cb6c378d00bb4610bf525552c91705667957a7c2a680f"
    },
    {
     "bytes": 184405,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970015.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/gibuu_cv_half/f4_gibuu_cv_half_s970015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "fd09c780ae3480df4168b582dafcc3ca1a27736dc77e20740ca6c3a9ee732c33"
    },
    {
     "bytes": 184102,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970000.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "7ff283575c3339807221a0c45d5045d14b34e0fa7ff6ed80486fd17e462c63f7"
    },
    {
     "bytes": 184025,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970001.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "56b1e1979313caa95dabe5326ecb075f4ec4547a789f639c2b62cae41e5890ee"
    },
    {
     "bytes": 183921,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970002.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "723f7ee2aabdf3c2886fc491ba1cf402becac4eebf0fd06806500a7d44c3eab1"
    },
    {
     "bytes": 183994,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970003.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b5b7ab468926ebcfce407f12e920c88a2096b331aad0d2bf8aab13a17f3a9c3b"
    },
    {
     "bytes": 184129,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970004.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "0f231ecdc76fadf85859f25a9ce6d73aca19b0764860407395f1fc72ec7915a5"
    },
    {
     "bytes": 184259,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970005.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "078316e82b3da683bcf6462fb2c30d912bd7d1ab846e091142809525cb5fbeaf"
    },
    {
     "bytes": 184287,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970006.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "a0a58c75dcb8b88872572a24408d4535696f630736192b458cddd4589113a65d"
    },
    {
     "bytes": 184430,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970007.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b4a2397d609e232f107e5640b4b060839f8867a6e19a9023dea49e55bee52ebc"
    },
    {
     "bytes": 184303,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970008.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "1d5d9d04bee1d8154959c8b4ac43fb61978eb2df8c9a2c473f0f2e638d802880"
    },
    {
     "bytes": 184245,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970009.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c9d9e3471028b824da1c1f31e7f690a83c6f4f48a99189b03e20210533a9ece2"
    },
    {
     "bytes": 184347,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970010.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9a78061c9455ac6be73cd826bb6b579110013f527f9d13901791cf4e1ea96bc1"
    },
    {
     "bytes": 184377,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970011.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b6f8f1c159d861c24f3a12529816a1a3f6a6e0265fff4216d2c199567cf612c4"
    },
    {
     "bytes": 184382,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970012.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c4af2d769194d8153645c7e90bca96e668f517670043c35c66d16238d15e9a3e"
    },
    {
     "bytes": 184308,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970013.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b49e9297465087f27573486eb29e9e1a1e8813816083c41e038364058da4f72b"
    },
    {
     "bytes": 184213,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970014.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "c0cf51dbabd0921fda292adecf258d535f91346f0ae0a30b7f0e55b2e975c9d5"
    },
    {
     "bytes": 184317,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970015.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/mnvtune_half/f4_mnvtune_half_s970015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "d4f488c4c891f53c2cd8b9ef0b56cd069411ee730bb8568e0a14500541722d18"
    },
    {
     "bytes": 184284,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970000.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970000.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "ae610bdc12f788c5ed2d7267563c66a70c94041ce652dd6b3f37084fb264170b"
    },
    {
     "bytes": 184192,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970001.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970001.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "8a0613d2e4f78681476042e98d77650bbdcb1f1f9d3f9caa17420e3450046463"
    },
    {
     "bytes": 184180,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970002.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970002.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "6102df18c0f8fcb41c29cbd51a268ef84ad1c4d629b1970e081e670bd22ac1f7"
    },
    {
     "bytes": 184142,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970003.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970003.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "f47a63c254f1da5973ce216af5c049fbdcfab253e78d787bbb55b7cfb31213bc"
    },
    {
     "bytes": 184010,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970004.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970004.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "8b3db8233e5cd8b09e07931b9cd87c471a29db31ed061274360eb20041c71d40"
    },
    {
     "bytes": 184191,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970005.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970005.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "4a00ea5aa19f582eabbbecb78e66d0442522d752c9ba9afe358faec44b516c9f"
    },
    {
     "bytes": 184201,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970006.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970006.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "17b37c535d21e95274a2cddbb3ed996a1e59cb00dc7ae1edde03fb3397d52316"
    },
    {
     "bytes": 184298,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970007.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970007.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "2b21b7f6c7dfafdf0857299bebe955e456cc30889441d087099d0016092aacb7"
    },
    {
     "bytes": 184172,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970008.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970008.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "32763369a9cad3cb25dcfc9ce9cb8bb9da28925393dcf6acf9be9a7c1127be71"
    },
    {
     "bytes": 184156,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970009.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970009.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "317a2c69a57c156d465618cb0619e6e7a09e517b5a626c83502aa7672544995c"
    },
    {
     "bytes": 184242,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970010.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970010.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "981c1105e79d975e268fd5fe41a8aa5b0f8079dcdd5ec9a5963524b192343964"
    },
    {
     "bytes": 184198,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970011.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970011.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "acc7573b5cee70d2984d1c82cac99419c7cb14a6dee9b395972a412569f9ae41"
    },
    {
     "bytes": 184238,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970012.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970012.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "8223ebbf0da74eae1b5824a0fe118d8ac984104ae3785c050e4fef2e529f747b"
    },
    {
     "bytes": 184188,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970013.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970013.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "b0c2e3513f2c4b039472ae8d46081135132fc63a12d473a19e4bf862567ddbb9"
    },
    {
     "bytes": 184124,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970014.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970014.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "9ec05ae0592ebf1a8d916637181d6b8f22a67ff20aa95f5d2f049c96a92e1d2e"
    },
    {
     "bytes": 184213,
     "dest": "f0b/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970015.npz",
     "member": "pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/nuwro_cv_half/f4_nuwro_cv_half_s970015.npz",
     "pin": "SHA256SUMS.f0b",
     "sha256": "e498e617c0bb4be32685518d73d3248e9d31b31f69c0f35b2bed2768a668a958"
    }
   ],
   "source": {
    "bytes": 1590736896,
    "hpss": "/home/j/josephrb/mnv-at-risk-20261111/f0b.tar",
    "md5": "c95d3c2b87639ca09009b628ed396056",
    "pscratch_copy": null,
    "records": [
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hsi-ls-after.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/archive.log.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hashcreate-f0b.log.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/htar-f0b.log.txt"
    ],
    "sha256": null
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
TABLE_SHA = "fca211005f73493748e809b14d51b0b5514d9db1a40fc0b3ce58376c9dd55703"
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
    if st.S_IMODE(r.st_mode) & 0o027:                                     # step a makes it 0750 (umask may narrow it)
        return done(9, "%s is mode %o: group-writable or open to others (a human looks)" % (ROOT, st.S_IMODE(r.st_mode)))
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
