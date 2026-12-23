# The copies' archives deleted at home on 2026-12-22 and 23 (limitation-resolver)

Each `s.out` was the tar of one finished copy, in `/home/agent/ibu-chi-data/copyhome/`. **Only these 19 archives were deleted, to free disk space.** Every unpacked
file stays, in the folder `unpacked` beside where the archive was, and nothing was deleted at NERSC.

**Before each deletion** (for the last four, see their sections) every file in the archive was compared by sha256 with its unpacked copy, and all were equal. Each archive's sha256 is
the one in the copy's own receipt here (`tar-sha256.txt`). The director allowed each group beforehand.

## First group: 15:38Z, 4 archives, 4,977,152,000 bytes, 236 files

| archive | bytes | files in it | sha256 |
|---|---:|---:|---|
| `central-20261222T053427Z/s.out` | 1,347,471,360 | 3 | `801e235c046df5aa858494d6943366c4e1182d6a2e2d4b86e40f189e4905ebef` |
| `closure-20261222T054338Z/s.out` | 288,675,840 | 224 | `0191f4bb3be4cff713623e29ecd4a9d97168866f45fb86a41bdd8c36215bd8c9` |
| `pool-20261222T050401Z/s.out` | 1,597,009,920 | 6 | `2b2d29512acacddaf20cbfb46e5d9a9f18138ec941625c333c09c6d607cd1d76` |
| `v1replay-20261222T121940Z/s.out` | 1,743,994,880 | 3 | `6af01aeeba48ba14dfa346e393518af7a234d025cec0fca32b34eda1b1a87404` |

## Second group: 20:52Z, 11 archives, 398,899,200 bytes, 844 files

All 11 were compared before the first was deleted. Free space went from 34,539,610,112 to 34,938,531,840 bytes.

| archive | bytes | files in it | sha256 |
|---|---:|---:|---|
| `carbon135-20261222T091803Z/s.out` | 7,946,240 | 5 | `fce9a23b8f1d08b5191b14f3224fae0db9af2871358832554074a8694d9304bf` |
| `dnrepeat-20261222T095825Z/s.out` | 122,880 | 2 | `35736e5935da52d8db108875ad6bc00096ef5192c86375630a3836c935642777` |
| `gencmp-20261222T050823Z/s.out` | 52,848,640 | 35 | `5c71bae98f3d6560552d5d40eb98a53fbaea3cf36b83816cbe2ecc9b7eee781f` |
| `gencmpH-20261222T072725Z/s.out` | 55,736,320 | 42 | `9e9c5befe2de9381139423b8d0d1c56ff4a6cbea9d76759ba54e1440403e9292` |
| `gencmpN-20261222T081524Z/s.out` | 26,378,240 | 21 | `e961898ea1d12929ed8a4bdbffa9082d6d3e2008957fcda753940ce0cc862aa0` |
| `ms139-20261222T045637Z/s.out` | 5,980,160 | 36 | `9a023e0efdc9cab6fa86253e711fe8d2a28805659692f9bcac173601088930b1` |
| `period2d-20261222T100615Z/s.out` | 2,222,080 | 36 | `988d36b59ae1651a635f7dc964155ec935cd2bbb83665025a64285b8e1805cd2` |
| `ptruth-20261222T090537Z/s.out` | 870,400 | 4 | `99bb042106204da3e3ef785151101bb31faf7056c3547788aa423785adc84fe1` |
| `run5a-20261222T095516Z/s.out` | 1,884,160 | 5 | `86070f93022fb93eee5b3e14ad3e1a39031f1fbfd412256d1531732078ea893f` |
| `v2added-20261222T125204Z/s.out` | 10,403,840 | 28 | `1d976db87b12c4f951cb470431699506458326ed609dbb262ca21ef828907311` |
| `v2members-20261222T115224Z/s.out` | 234,506,240 | 630 | `085667a6805889832141bff407c82e9ae6719dcb1e8c0e8f0a4fc3f845ba777d` |

## Two more, right after their copies: 22:30Z and 22:31Z, 952,985,600 bytes, 2,560 files

The archives of `v2b2` and `v2b3`, each deleted once `unpack.py` had passed and the receipt was pushed (the director's yes, in the message that came with the two GOs). `unpack.py`
checks every file in the archive and again as it writes it, against the pinned size and sha256.

| archive | bytes | files in it | sha256 |
|---|---:|---:|---|
| `v2b2-20261222T222434Z/s.out` | 476,487,680 | 1,280 | `f1ef870288ca4cd726b9baab2000788709f54427f106ee448a0e5e50826b6001` |
| `v2b3-20261222T222745Z/s.out` | 476,497,920 | 1,280 | `46f43a27b6a58a3034dba6b833f25bb6d7309c274be3bf3e8e2f3477a3d2507c` |

## Two on 23 December, right after their copies: 501,524,480 bytes, 1,370 files

The archives of `periods139r` and `v2b4`, each deleted once `unpack.py` had passed and the receipt was pushed (the director's yes came with the two GOs). Both sets also passed
the second check named in `UNPACKED-20261222.md`.

| archive | bytes | files in it | sha256 |
|---|---:|---:|---|
| `periods139r-20261223T002924Z/s.out` | 2,703,360 | 30 | `be3880a82f564f8757b847dfb8dcdcad29553f8a27c01ebd94a48a278ec5b2e2` |
| `v2b4-20261223T003138Z/s.out` | 498,821,120 | 1,340 | `c9b51046af95a9f010f01323d3eb2fbac83086d2b648ac5cdc7e1053fe170aaf` |
