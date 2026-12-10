#!/usr/bin/env python3
"""Fix study step (iv), premise P1 (STEP4-T0-INTERFACE-SPEC.md section 5): a read-only probe of the 110 reused products.

For each product in LIST (FD-STAB's 70 control products and s5e's 40 R nominal products, taken from their families'
committed sha256 lists; tests/test_fs4_p1_probe.py rebuilds LIST from those files), the probe opens the path
O_RDONLY | O_NOFOLLOW | O_NOATIME, hashes its bytes, and compares them with the pin. It reads no product's content
beyond its bytes for the hash. It writes nothing: one JSON document goes to stdout. It takes no path from its
arguments or its environment, and it lists no directory.

    fs4_p1_probe.py probe          on the login node (fs4_p1_launch.sh sends these bytes through the bound bootstrap)
    fs4_p1_probe.py verify <json>  on the laptop: re-derives every verdict from the rows

Per row, the status is one of:
- EQUAL: present, sha256 equal to the pin;
- UNEQUAL: present, sha256 not the pin;
- MISSING: no such path;
- NOT-REGULAR: a symlink, a directory or another non-regular file;
- UNREADABLE: the O_NOATIME open was refused, or an I/O error. There is no retry without O_NOATIME;
- MOVED: the file's fstat or its path's inode changed during the read, or the length read is not its size.

Per family (S 52, B 18, C3 40), the verdict is one of:
- REUSE: every row EQUAL;
- FALLBACK: some row MISSING or UNEQUAL and none of the others (the family is rerun, declaration section 4.2);
- INCOMPLETE: some row NOT-REGULAR, UNREADABLE or MOVED (the compute-director rules).

Exit codes. Each STOP still prints its JSON, with "stop":
- 0: the probe read every row, whatever the verdicts;
- 2: usage;
- 3: the platform has no O_NOATIME. Nothing is opened;
- 4: LIST fails its own check. Nothing is opened;
- 6: verify found the document inconsistent with LIST or with its own rows.
"""
import hashlib
import json
import os
import re
import stat
import sys
import time

SCHEMA = "fs4-p1-probe/1"
ROOTS = {"S": "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/",
         "B": "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/",
         "C3": "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/"}
COUNTS = {"S": 52, "B": 18, "C3": 40}
FD_KEYS = ("st_size", "st_mtime_ns", "st_ctime_ns", "st_atime_ns", "st_mode", "st_nlink", "st_ino", "st_dev")
STATUSES = ("EQUAL", "UNEQUAL", "MISSING", "NOT-REGULAR", "UNREADABLE", "MOVED")
NAME = re.compile(r"^[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)?\.npz$")
HEX = re.compile(r"^[0-9a-f]{64}$")

# (family, path, pinned sha256): FD-STAB's fd/receipts-stab-a1r/full/SHA256SUMS lines under runs/control/ (its root is
# the queue's --out root), then s5e's 5d-design-20261023/stage0/INVENTORY.sha256 lines for nominal_a0_s800000-039.
LIST = (
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j10.npz", "531f735102e5ca8ec2fd3f824848bbc05d14b2afe245a0eef3fc4943914d820d"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j11.npz", "ef260a1574b21d7fa0122648bead6af62c77e5036e6e5fe54bec8dda312aa812"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j12.npz", "233b7cc8e693faa95edb01fdd1516a43263dbbb60e96f3ace2e3996038c3cb35"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j13.npz", "af3b3890f93c9808b08a2af0369c7a346201102b96029c568b0893bbd8ce2e4d"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j14.npz", "4ebc038a48e2536cf7c937b16512c1417fd8abe27340a2ececceb9952e165d30"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j15.npz", "0dd8e30a64fc7a595e2f8659d9e005e598ed8c35ea2c4e8f4c7d46f106441227"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j16.npz", "aa5e5d9d7f7da72c1a803c6e58a5590363131c8ac12a9416b311594af9712bff"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j17.npz", "e4b8d2ef0ca43c5e8818b8fbf9d1f2e94643605d036eb279b37167261554d274"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j18.npz", "e6baf14ec95fb511adedca1abdf236365554e3d6613a6779d8a06c3ea5c88222"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j19.npz", "bfc8810ea37c31589773b790b85ea1315bcb1154100770eebc94c2c8446ae441"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j1.npz", "e0f9180380843f8d212ba3113ff839a3e2db56dac937b3b61d5882e55990a59b"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j20.npz", "99d9e9b4e2ca80028e64c6eab7967411ec36caae1ddaa85b6ba5f8cd42d9e895"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j21.npz", "c61378101bbc38178ebe05c81be0a5171cf2c599caa84cf98c744e0eae74f1e8"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j22.npz", "cd1cb9664b6b72376ffc9176ee6e8d475d287a5afc1769675696cd52514d17d6"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j23.npz", "14905540e1f8138b8394debaffc1015ab1fa23522b30b3c6e5ab97cadafb33b2"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j24.npz", "32c1145ecb97d23877d0b5e402be36897d05959abb0c71d3f46087128c59d787"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j25.npz", "30f6544bad3a4de78dd48463aa899244a01043ebd4e1f80b9dbbc19f861ba92b"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j26.npz", "1a1cf34846f7197d05b485b96d8383db9a915c2b3b426bf328320613d957257e"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j27.npz", "af079ba57d7fd05c3072a1ebfa8ce1b81879c30fc96396ef08cd96e5fa723e65"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j28.npz", "791803bb2a3a65a2322132f7258113d7a32c0c92506c6141c6f3e867d755ac6b"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j29.npz", "3adca9d3e35a89960da8963f2da65d5cd7ba21bd678c9f1687e4a12e506635d2"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j2.npz", "ae432bcd71e2ed336bf5b858eba7929ce0a21a9b87d7abf491ad7085815569d7"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j30.npz", "9104752c5f45631ec88beb43037e2279db2631ee167d13c75ed3b0ee09c865da"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j31.npz", "cff19627e1aed319fb0c4631bb34659ff840ce336dd26cbe5749fd2c940be1c9"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j32.npz", "c351dd2df43d3e6536cc5656b8ecdb20458482e7f7a591e28bc3137d50518171"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j33.npz", "a63ee3ff5be4a9ff84e68047221462d954647905f8e6688a8d5796f0662fed2e"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j34.npz", "59267633bbe80852cbd8d053991ffb14f4b56a8e1367fe9db12972c421d3ec74"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j35.npz", "bab7d6a48d29edf476772669f3d2b035660177247fb467dccc2dc750bce56158"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j36.npz", "bd2002c8fe1cac7cfcc85ac15617db5b5079e2dad1bfc0105592a878f2fab517"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j37.npz", "058607e6711651ab83d4c916640471d218a651de6862bcc9ad9996f79166d079"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j38.npz", "6e90c16537afe00ce930e4cb887d87aa89965869db9d5cf939269fd5f00d4c3f"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j39.npz", "7d84cbba44e3ad401f510d926f7e25b2863ba739a0bbc82913d811d1883d1c5c"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j3.npz", "432028e045a12f392fb325472addef0761a0281515c2683f6cc39373e74155ab"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j40.npz", "4266e950c76ea90f6603c65665c430711f239345b61b5e67387abfcd0398c1f9"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j41.npz", "5ae1d765420eaeff9177c552c6b12c73f4bd5a4f99402170e1e5e0fdb6ba6cd6"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j42.npz", "fb7a9bb5ba81dc7cb16b691d23d0d803fab0399e058e9928b19b549d2a5e4e67"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j43.npz", "16516e38bf5a09cfd1663397a293d747cc420d824b3b4eda30616d511070c418"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j44.npz", "5bca062994552d86a63756070369da195a580a88597e2a349c876a7070939769"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j45.npz", "b192c9f0572913b43c490912302027e975e14a45fd292eb343edf0fae7c70d40"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j46.npz", "2c247fc7a0448402cf4fd86156a884af33cff7c6dc4ece9683ed83ef8cf5c25a"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j47.npz", "b57b3de52cedc5721b537c7be6773681dd3188986e331e92fe4253ec818c6c92"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j48.npz", "dce4d13ca07d643a81dd4f2d2239815fc7c09df9f91cf44f49ac39c15275c11e"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j49.npz", "56794a85763ac7d757e0a500e806739d95152684d0ce91d0d1920e30401bab70"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j4.npz", "e191ce02b06fc06aaf6026518c9056be7dfba6c69b450f53a87df6d6cbd754e2"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j50.npz", "6fc0840b505661ad47f756f9f60dec2e7a7d02f24a621f2a047eb3da6a6f5583"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j51.npz", "48c80680ffec4b9d127a8a1e4924a065dbe4aa56de7f405696dc613a4ce7a596"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j5.npz", "47664358261fa44779f10ff329401c717fd1b6c4afd0a41318d37243a1b0e42f"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j6.npz", "04fd7b68babcd9d4fa9faf69a2a04693496a80f102140c17b9c84accf9ed9a5e"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j7.npz", "308581ad9890e00ff6af30504f33919a23f70107f3863375836cd17e6aab4c02"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j8.npz", "5aebce67f5dcd555f59602963b2de442374671750aed8d3e72c9d24bd83d76e8"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j9.npz", "3ebe77fa4973cf796f80a00bb60b27054d07fe73a45f8648428e0233ab6cfb86"),
    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j-.npz", "f7871a93cba0db2923bbf36a5d7ea7d5cbece8c8b36af66630c2f3fd683fae43"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/A7_genie_cv/stab_control_A7_genie_cv_s991000.npz", "0f5c32936c590bee1a90a0a03292105a73eee6ca9dd017b36571ef020e45af19"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/A7_genie_mec/stab_control_A7_genie_mec_s991000.npz", "9e2dd31b05fb7dba3ed3622fe72ffdab77fc975ffef0f17b0a780658efae8134"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/A7_gibuu/stab_control_A7_gibuu_s991000.npz", "b4d2ba5c34199352f90aab36b3a3c1cc9ad55c3cab79b375eb2c398746435179"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/A7_mnvtune/stab_control_A7_mnvtune_s991000.npz", "e651ea2f65618372008d733aaf9c89822b902ffef161d18a12c3582ed8437c5c"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/A7_nuwro/stab_control_A7_nuwro_s991000.npz", "dc8964923578d8e07efb43bd02f537b413017b4f92d7cfc0c0189d6abcc2be3f"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/closure_nuwro/stab_control_closure_nuwro_s991000.npz", "7faa946fb4c13876f8901560187f92ec839837ec99140b6ba65a4729e2d14d9d"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/nominal/stab_control_nominal_s991000.npz", "3753f4149fdcda5b7a67fad0eddb5b783e4642636d1574849743b9eb733f6cf4"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P1g/stab_control_P1g_s991000.npz", "95e2e352a34149badd49225a1d31204f6e62d314385d9d6e2bb23c20b137c618"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P1r/stab_control_P1r_s991000.npz", "d35c9125ee67705c9767cd7ef8079203f2c1667be6d1c476c9b98851b4ddd45c"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P2g/stab_control_P2g_s991000.npz", "b365e638e6a48848d09b62b82560b010bdc5c54b007a00fcc57cae968d0ee6a5"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P2r/stab_control_P2r_s991000.npz", "cd770c4a825e5852914076b4c23c1ecca2379eacb306c88bfed4d5cf107ef030"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P3g/stab_control_P3g_s991000.npz", "6ef2c11570f3d4706c7789d264b7016ef2045fc3bbb6a01c78978ff954091b18"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/P3r/stab_control_P3r_s991000.npz", "e3e145a99e9427297543a6b1b46670b8634983633b971a3876ef5611406d1698"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/q3/stab_control_q3_s991000.npz", "a197610a55ab0e1f9fafb5ae16ddd43eb15f0d4ca9e21ffaef75eccb729a8392"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/stage0c_gibuu/stab_control_stage0c_gibuu_s991000.npz", "604837020b7b6837f46c6c474d20d7cf170ec6d39f9c5ba3b286cbaff05b7ee9"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/W1/stab_control_W1_s991000.npz", "b88374383c78159fc6d8b36d7780e7a78543b9c734f9373c5da993aac30be720"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/W2/stab_control_W2_s991000.npz", "fc6c57316ea66eba131706d6eac81572dcecf193a9f99d828164c550cb3ba3cf"),
    ("B", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/closure/W3/stab_control_W3_s991000.npz", "20443186044b4744fe68762dea1798a38ff658debac0cdba241e6cdeacf61dc6"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800000.npz", "f4f236b7a14bfb1c81e23220d3f10347804e87f51017bb041e118eeb319d4a55"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800001.npz", "01562e2a252a3e25e4989339953f2811c4ce6b7ddc7353fab5bbd96c67c2d0a2"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800002.npz", "ae3abad71b14e8bf399c4e28147b118e7e9c7563548093dc29d859741d2bedfe"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800003.npz", "3a14eb44fc002027dbb4ae74d7fe9b0abd65078eb768065e1b165b8b6e5fcbfe"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800004.npz", "977ed6cc39837ec4a5be1543dbf5797982dd58359175c98a846658c16fa495e1"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800005.npz", "ed9009d3ee0680d955cf983d60c295ca67773c6c9c53d9d2f417075676786349"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800006.npz", "64f1f66ca1c516036e464bc2cfa29140c3e3aa7438856582f8c9dd5ea74093d0"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800007.npz", "e08668e3b96084f2abe0bddcc943c6f3af03c6721198c277f69c8775e4fa62c0"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800008.npz", "e518646020c19b8f24fd550a59a9fb1b165d2b833e107d0290775323e6e143af"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800009.npz", "a7538a8732687ef823f99aae19e713ae8e7a47209e2966a804398d41301e8687"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800010.npz", "286870fc7bb189a82f76d8bfb73edf58b418196bbf1d5859eb29cf9fb8a1499b"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800011.npz", "29236f5d41cf7f599162ad8318301d70b3daae4a14fa4e3cc87df5af458cb098"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800012.npz", "bd85410392d2012b6566e13ade3f992328bc4922017e6fb60a69b8612de57b2b"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800013.npz", "e85f42fd3035b10ef998cb0eda809a9de180c4b2222836f163c4f4dd999a264b"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800014.npz", "0d993262391432fdc3de33a3439652852161556dd42bac9144dbfb0c9eda9245"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800015.npz", "1df174373c12f65f500ee3bdb0b2e77bca05679f11f862aa0359f14a9a260786"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800016.npz", "5e2e7aee916f9d9ba4ebca9dc2d1b3ebd1447ed6ad400756ba86c68faec47dfa"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800017.npz", "1ca579c9014198aa22891f8da2d9b0dd6f713fa6882e34e8234b6cb487f3f172"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800018.npz", "92f81a4b6c9f860e0e94206b33ac20a44083ae97405c093aecb07a3eb34f3b18"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800019.npz", "d4b71e8239bcd0ecb068cfb4c0e51ba94d478a45222deee63ada0d34c192727a"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800020.npz", "e64ad939881948c36b27cca5ee0708a6e628eb00a94bffc72d2b9d7165a4eac2"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800021.npz", "e78b0900184a7001fa0d158be3d4bc7ba046680cfcad19f675c7e34b4e72e479"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800022.npz", "103a0b6d3489b1d754597abaacb1da86ab6eb9c87633cfa1070d21e831f628cb"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800023.npz", "f4905a9d3842081f3fd70bf84feb36fd443ec763fc1f4057094035b70ba4bf77"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800024.npz", "5fc2a6129c137a693338af05dbee8719b72ad7bb3e922e94ccf5acdf0b849266"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800025.npz", "6b5b5e2ce3caaad6caeff39339cecde97ac707aae953ea7f8cd94b1b1c248ab6"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800026.npz", "88b02bc985b2da753733b18d5db98c5a16b89680cac162252d2da86f6eea6010"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800027.npz", "7db7c135821f5d83298717a6a5d3b60ca07b3dbcda092cc7d4108a420149f482"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800028.npz", "7a693432b2c2a3a728017fffaf270a7d4c80f6f6b18206229b576ae72a0dd484"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800029.npz", "199d6252276fceb8c5aa2c52dd6e3866227a2a5d5ce4c7b533753a62199d8ff8"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800030.npz", "af5df6d9f09164f60b02b5d3bd3878052c55dda1f3a5d7d0c3b359c33632d201"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800031.npz", "4b494c1c8bda71ccca07e93250be0fa5bb0d632e69c4a1404c703fef31c9e137"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800032.npz", "c2ad2bcfa3a5b44e31ed7ce5ffe1ccabc2abb4c5f63aeb78516199c455f07439"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800033.npz", "05b797b3478a7baaa3d693a1ee6f75176fc830e1f924bf3c6bec9d5e67f15394"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800034.npz", "f449841d9e122b6162bd892746c9d3e9bd40278d9529c30f4b86b26d05b47f44"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800035.npz", "2d19531928d10b588d6c1e8c1aadd108afbb82c31a37ddb985d0bfc005b75396"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800036.npz", "b60379f751319f827ca0801f3d95a2e8a08f4ec2192800592fd2ca574d1e47b6"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800037.npz", "f3b5c07ea128285a0c0af287cc9d7ba6d010e0c97f37039141b2195f2568e95d"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800038.npz", "3add44508badd2a8859e26c31bc438c2a9dabe941c1625816e430391848ff0d4"),
    ("C3", "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800039.npz", "e88289b5af40b9f74895c361b56853bdaca0fd4ec20b7bf2126b2a1528838753"),
)


class Stop(Exception):
    def __init__(self, code, reason):
        Exception.__init__(self, reason)
        self.code, self.reason = code, reason


def list_sha256(rows):
    return hashlib.sha256(json.dumps([list(r) for r in rows], separators=(",", ":")).encode()).hexdigest()


def check_list(rows, roots=None, counts=None):
    """LIST's own check, before anything is opened: the declared counts, unique paths, each under its family's root
    as a plain name (no '..', no glob character), and a 64-hex pin."""
    roots = ROOTS if roots is None else roots
    counts = COUNTS if counts is None else counts
    seen = set()
    n = dict((f, 0) for f in counts)
    for row in rows:
        if len(row) != 3:
            raise Stop(4, "a LIST row is not (family, path, sha256): %r" % (row,))
        fam, path, pin = row
        if fam not in roots:
            raise Stop(4, "unknown family %r" % (fam,))
        if path in seen:
            raise Stop(4, "the path %s is listed twice" % path)
        seen.add(path)
        root = roots[fam]
        if not path.startswith(root) or not NAME.match(path[len(root):]) or ".." in path:
            raise Stop(4, "the path %s is not a plain .npz under %s" % (path, root))
        if not HEX.match(pin):
            raise Stop(4, "the pin of %s is not 64 lowercase hex digits" % path)
        n[fam] += 1
    if n != counts:
        raise Stop(4, "the family counts are %s, not %s" % (n, counts))


def fstat_record(st):
    return dict((k, getattr(st, k)) for k in FD_KEYS)


def probe_one(path, pin, noatime):
    """One row's record. Every OSError is a status, never a retry."""
    rec = {"path": path, "pin": pin}
    try:
        p0 = os.lstat(path)
    except FileNotFoundError:
        return dict(rec, status="MISSING")
    except OSError as exc:
        return dict(rec, status="UNREADABLE", error="lstat: %s" % exc)
    if not stat.S_ISREG(p0.st_mode):
        return dict(rec, status="NOT-REGULAR", mode=p0.st_mode)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | noatime)
    except FileNotFoundError:
        return dict(rec, status="MISSING")
    except OSError as exc:
        return dict(rec, status="UNREADABLE", error="open O_NOATIME: %s" % exc)
    try:
        f0 = fstat_record(os.fstat(fd))
        if not stat.S_ISREG(f0["st_mode"]):
            return dict(rec, status="NOT-REGULAR", mode=f0["st_mode"])
        h, size = hashlib.sha256(), 0
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                break
            h.update(b)
            size += len(b)
        f1 = fstat_record(os.fstat(fd))
    except OSError as exc:
        return dict(rec, status="UNREADABLE", error="read: %s" % exc)
    finally:
        os.close(fd)
    try:
        p1 = os.lstat(path)
    except OSError as exc:
        return dict(rec, status="MOVED", error="lstat after the read: %s" % exc)
    moved = [k for k in FD_KEYS if f0[k] != f1[k]]
    if size != f0["st_size"]:
        moved.append("length")
    for tag, p in (("path before", p0), ("path after", p1)):
        if (p.st_dev, p.st_ino) != (f0["st_dev"], f0["st_ino"]):
            moved.append(tag + " is another file")
    got = h.hexdigest()
    rec.update(sha256=got, bytes=size, fstat=f0)
    if moved:
        return dict(rec, status="MOVED", moved=moved)
    return dict(rec, status="EQUAL" if got == pin else "UNEQUAL")


def verdicts(rows, counts=None):
    counts = COUNTS if counts is None else counts
    out = {}
    for fam in counts:
        st = [r["status"] for r in rows if r["family"] == fam]
        if any(s in ("NOT-REGULAR", "UNREADABLE", "MOVED") for s in st) or len(st) != counts[fam]:
            v = "INCOMPLETE"
        elif all(s == "EQUAL" for s in st):
            v = "REUSE"
        else:
            v = "FALLBACK"
        out[fam] = {"n": len(st), "status_counts": dict((s, st.count(s)) for s in STATUSES if s in st), "verdict": v}
    return out


def document(rows_out, stop=None, noatime=None):
    d = {"schema": SCHEMA, "host": os.uname()[1], "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "list_sha256": list_sha256(LIST), "n_list": len(LIST), "o_noatime": noatime, "rows": rows_out}
    if stop is not None:
        d["stop"] = {"code": stop.code, "reason": stop.reason}
    else:
        d["families"] = verdicts(rows_out)
    return d


def run(rows, noatime):
    out = []
    for fam, path, pin in rows:
        rec = probe_one(path, pin, noatime)
        rec["family"] = fam
        out.append(rec)
    return out


def probe():
    try:
        check_list(LIST)
        noatime = getattr(os, "O_NOATIME", None)
        if not noatime:
            raise Stop(3, "this platform has no O_NOATIME: nothing is opened")
    except Stop as s:
        print(json.dumps(document([], stop=s), sort_keys=True))
        return s.code
    print(json.dumps(document(run(LIST, noatime), noatime=True), sort_keys=True))
    return 0


def verify(doc):
    """Problems in a probe document against LIST: every row once, in LIST's order, a known status, and every verdict
    re-derived from the rows."""
    bad = []
    if doc.get("schema") != SCHEMA:
        bad.append("schema %r" % doc.get("schema"))
    if doc.get("list_sha256") != list_sha256(LIST):
        bad.append("list_sha256 is not LIST's")
    if "stop" in doc:
        bad.append("the probe stopped: %s" % doc["stop"])
        return bad
    rows = doc.get("rows", [])
    if [(r.get("family"), r.get("path"), r.get("pin")) for r in rows] != [tuple(x) for x in LIST]:
        bad.append("the rows are not LIST's rows in LIST's order")
    for r in rows:
        if r.get("status") not in STATUSES:
            bad.append("%s: status %r" % (r.get("path"), r.get("status")))
        elif r["status"] in ("EQUAL", "UNEQUAL") and (r.get("sha256") == r.get("pin")) != (r["status"] == "EQUAL"):
            bad.append("%s: status %s does not match its sha256" % (r["path"], r["status"]))
    if not bad and doc.get("families") != verdicts(rows):
        bad.append("the families' verdicts are not those of the rows")
    return bad


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["probe"]:
        return probe()
    if len(argv) == 2 and argv[0] == "verify":
        with open(argv[1]) as fh:
            doc = json.load(fh)
        bad = verify(doc)
        for b in bad:
            print("VERIFY: " + b)
        if bad:
            return 6
        for fam, v in sorted(doc["families"].items()):
            print("P1 %-2s %-10s %s" % (fam, v["verdict"], v["status_counts"]))
        return 0
    sys.stderr.write("usage: fs4_p1_probe.py probe | verify <json>\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
