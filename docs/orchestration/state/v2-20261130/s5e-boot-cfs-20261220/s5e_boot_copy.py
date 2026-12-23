"""CFS copy of the 103 s5e data-bootstrap files (App. A 1.43 evidence; DIR-RULING-S5E-BOOT-TARGET-1220: the durable
target is CFS in a cov2d window, the verified fleet copy stays as the second copy). The 103 files of
/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/ (boot/boot_b1..100.npz + 3 data_R_*.npz; 12293996 B)
listed with sha256 and size in setA-completeness-20261212/rebuild/fetch-group-b-a3-103.tsv go to the NEW directory
/global/cfs/cdirs/m3246/josephrb/s5e-boot-20261220/, flat (the 103 names are unique).
It is gen5d_refs_copy.py (../gen5d-refs-cfs-20261215/, sha256 a647894f, read twice, mutants 74/74) with: two source
directories (data/ and data/boot/, the second opened through the first's descriptor); each file pinned by size and
sha256 only (the committed list carries no mtime; the sha256 carries integrity, as in gen5d); new names.
Run on a Perlmutter login node by connect_s5e_boot.sh: `python3 -I -B -S - <mode>` with this file on stdin.
MODES (argv[1]):
- copy: DEST must NOT exist (a fresh DEST). It is made, every file is copied and verified, and SOURCE.SHA256SUMS is
  written; then the whole verify pass below runs on what copy wrote, closing check included. There is no resume: after
  a partial copy DEST exists and copy refuses (rc 9); a human looks.
- verify: DEST must exist and hold exactly the copy's 208 names (103 finals, 103 records, SOURCE.SHA256SUMS, the lock).
  Each final is re-read from CFS against its record and the pin, each source key is re-checked, and SOURCE.SHA256SUMS
  must be the expected bytes. It writes nothing: a missing lock is refused, never recreated.
- the closing check (both modes): DEST is listed again and every final, record and the sums file must still have the
  identity, size and times of the DESCRIPTOR that was read (each read also re-lstats its name against that descriptor
  when it ends); then DEST_PARENT is walked again and DEST must still name the directory descriptor everything went
  through (a DEST renamed away mid-run, or replaced, is rc 1, never DONE).
CFS: the only CFS paths this opens, lists or writes are DEST and the names inside it. DEST_PARENT and its ancestors
are opened O_PATH (no read, no listing) one component at a time; DEST is made in DEST_PARENT through that descriptor.
DESCRIPTORS: every directory is reached by a walk from "/" that opens each component with O_NOFOLLOW|O_DIRECTORY
through the previous one's descriptor (intermediates O_PATH), so a symlink at, or a swap of, any component refuses
instead of redirecting; SRC_DIR, its subdirectory boot and DEST are then opened once (O_RDONLY) through their parents'
descriptors, and every later lstat, open, listing, link and unlink goes through those descriptors. Every DEST file is
checked on its descriptor (regular, ours, one link) before a byte is read, so a hard link at one of our names to
another inode is refused unread. NOT COVERED (disclosed): a same-uid process racing this one inside its own fresh 0750
DEST (for example an alias created at a sidecar name and removed between the open and the fstat); every check here
bounds an accident or a stale state, not an adversary with our uid. None of the 103 sources, their two directories,
DEST or DEST_PARENT is a cov2d-protected path, under one or above one (the test checks the 36 and the union at M).
Login x CFS is banned for PROTECTED reads (the director, 2026-12-01, job 62363884); this script reads no protected path.
SOURCE ATIMES: unchanged by intent (every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback; login x pscratch
read_noatime under root_6_28's python 3.11.14 is SAFE at 2 GiB/39 days: cov2d-noatime-probe-20261201, rev 3.1 table, the
director's lift of 2026-12-01). The 103 sources are not cov2d-protected, so a move is RECORDED (step "atime-moved") and
counted in the final line, NOT fatal: the sha256 carries integrity. A change of ino, dev, size, mtime or ctime is fatal.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED: an exclusive fcntl lock on DEST/.s5e-boot.lock is held for the
process lifetime. Each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp
name; a final name is taken with os.link(partial, final) then unlink(partial), never a rename, so an existing final is
never replaced (EEXIST is rc 1). A "verified" line before the record and the link makes a dead ssh pipe end the process
(BrokenPipeError) before it can take a final name.
Each final's record `<name>.sha256` holds two lines: `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns>
<ctime_ns>`. Nothing gets its final name unless source sha256 == pin == CFS sha256, and after the link the final is
re-read: it must be the pin, the size and the inode that was verified (else rc 1; if the name still holds the inode
this process verified, that final is withdrawn, i.e. unlinked, so no wrong bytes stay under a final name).
The last stdout line is `CFS-S5EBOOT DONE mode=<mode> files=103 bytes=12293996 atime_moved=<n>` or `CFS-S5EBOOT FAIL
<reason>`. Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after (a partial or
the last state is left), or a verify mismatch; 2 = usage."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
UID = os.getuid()          # the owner the 103 sources and DEST must have
# (subdirectory of SRC_DIR, "" for SRC_DIR itself; name; size bytes; sha256) from the committed
# setA-completeness-20261212/rebuild/fetch-group-b-a3-103.tsv; the test checks every row against it
FILES = [
    ('boot', 'boot_b1.npz', 93845, '1aeabea1490dabbecca1d364471e41e04b89455714c5b11c51556d2a6347c8ed'),
    ('boot', 'boot_b10.npz', 93883, 'e79ea2c9e79b72f86547c72e068c643ab934cfcc6e1596a533ef8ce782e320ac'),
    ('boot', 'boot_b100.npz', 93605, '85a92288f67b11faf3c0731d1fdf7be270a2e20f8bccae559e0c9795e8e1a510'),
    ('boot', 'boot_b11.npz', 93787, '184ca3649a1d235cfc1782dd993d2e3da658ef272b884bc9a9c47f96b0b10721'),
    ('boot', 'boot_b12.npz', 93862, 'b3537e8f1b44f26138e2cf4edd2cd6a0e63b097d3f2f9dc0a2c2a531d4477322'),
    ('boot', 'boot_b13.npz', 93906, '2c654c1019d0332e506fa2edb252baed73541f181a8d20a46fdef44f227c069e'),
    ('boot', 'boot_b14.npz', 93830, 'bd3d418bed26df65e6d6ca8cbd9e98e95e36039d9bc26a1bc8bfe72a69b8db1b'),
    ('boot', 'boot_b15.npz', 93918, 'b6fe1dac2f8673f92ad4fb4e8bfe4221cf463f408830281ed318808761c1d101'),
    ('boot', 'boot_b16.npz', 93964, '7f06b23609b3361791d2229b50794f004e55a49e270d2bcd6695f3026cf529c1'),
    ('boot', 'boot_b17.npz', 94041, '797144d8d9a0f94dff9f586f6c3a9077d8e1e446e53eb71618c0d5d8a2f3b679'),
    ('boot', 'boot_b18.npz', 93818, 'bf937f67086b8c725b0c2f10365e5b347ac3547832e7c572ebeedcee00730494'),
    ('boot', 'boot_b19.npz', 93786, '196eba710b9cb149addb15d486a4a22d40533fa46b1ff924e6b1d5d2640e5e63'),
    ('boot', 'boot_b2.npz', 93867, 'b28fa3864fbc5a492eceedad8736ca26af9d4d25c9b68a9c42fb63c23f6db71d'),
    ('boot', 'boot_b20.npz', 93950, '6152fdcf0c38cd36272e53ea11ed226ae5d17fcd4e5407175c45dd90a8a09eb3'),
    ('boot', 'boot_b21.npz', 93870, '4ab771c2e312ad81bb0f9a7947ca23dcd81f175c9ae7d2d0cbb6f3eb00b59e57'),
    ('boot', 'boot_b22.npz', 93918, '616c8190b0e18fa14c1bedf4422bc5df6ccb3065280fbcdda8bfaf4855786e19'),
    ('boot', 'boot_b23.npz', 93834, 'c7cbf514c5c9a52a5ba6391b7531e4403d9a3736cd9521ffe31c1a5915b78d42'),
    ('boot', 'boot_b24.npz', 93840, '6a025fdaf2d0ebc291146c40d56011185e5867164b8a01e1838b10fd0226c39b'),
    ('boot', 'boot_b25.npz', 93788, '38e53d4ceb7eef0d701d94ccdd3d9cfd2247903e7545dd1d6a0267695ac6c381'),
    ('boot', 'boot_b26.npz', 93806, 'a93bf50b28c105caf9a94d2afb908d098966663d9565f835a42eee66bfb77f4c'),
    ('boot', 'boot_b27.npz', 93924, '2fac323b60ffe02496c6741501dcddbcfc6aba0a0cbdfc5242cd41b1dc926cb9'),
    ('boot', 'boot_b28.npz', 93846, 'a2fb4911bd2a9df538e2e19e84fc59d720e5a5c547e677805fe0e2b042d54253'),
    ('boot', 'boot_b29.npz', 93764, '739b94247a2f9b2e6403424245f118c6c6ab1848df995b45c5bc2ac1b39c727c'),
    ('boot', 'boot_b3.npz', 93844, '4ce987532b4ca7b38c25c81466be893d30af37945b6e77c14351759f95f02fd4'),
    ('boot', 'boot_b30.npz', 93876, 'f88757a89ff858f9f4fc2285cef2e29f8377d4b05a071fb510db251784c65c80'),
    ('boot', 'boot_b31.npz', 93706, '63b53fb20e75c2876aa4ed118b71c2868ba02b23163dd3380fca5723afa5fb02'),
    ('boot', 'boot_b32.npz', 93844, 'd31343b6db145f83c06e373aa4a0b32f60172415eea2edcc981fd2661c12ce2b'),
    ('boot', 'boot_b33.npz', 93802, '5b0cae623fe4e3f1a9a9ded22402d1805d266d7c00c2f2864a281af2061d0ea6'),
    ('boot', 'boot_b34.npz', 93836, '7213f63a76ca94a4cae72addc2dc1622c0bd2df628a1c90f8fe1cab97dc20b31'),
    ('boot', 'boot_b35.npz', 93807, '33ec52f974612618092013d8e3eae2a9215203600589d8b0268863ff837dbf3a'),
    ('boot', 'boot_b36.npz', 93728, 'b24349495fa397939bd77ede5f3d21bb99cac01122595f3b2f965242865160a3'),
    ('boot', 'boot_b37.npz', 93867, '6f2010ea73b1cacbd59d50fcdfcf82cc7e5de2f11a4eda511e3d0e6e8bfd729d'),
    ('boot', 'boot_b38.npz', 93815, '0d1d35c4b93c05e50cc67ace36b135b976d3e69390ef3cba0bb84e06c56da67d'),
    ('boot', 'boot_b39.npz', 93955, 'c0cf15cd8e9f88045a306873f0d053ad4ea97283bb0d05d1bed6ee96c5a8aea3'),
    ('boot', 'boot_b4.npz', 93966, '03ce77da2c6831ddb5641b85b85aa97edb87485ba732dd1132b0b33172eaea5c'),
    ('boot', 'boot_b40.npz', 93822, '79e06027a6137978e30a8b1aa843fa2940a71bc7a7b2f089d20ac98d4d404893'),
    ('boot', 'boot_b41.npz', 93792, 'dca570397cd46acceb7c2e4aec27113d2dc2881f965fabb67a94f57755ce7f0d'),
    ('boot', 'boot_b42.npz', 93799, '7997f7459db4f8583b90c37e20f2dbac031176d7a48b76c19564e12fa5784f1f'),
    ('boot', 'boot_b43.npz', 93958, '6bfddb786fa33cd21a92cc8f6ad379c1536b0db5279d345eb2569a5faaab8f79'),
    ('boot', 'boot_b44.npz', 93887, 'cc90821a6691d03eeffb7d2fdb345b8b7cb07fccbe19738109c8332a9d4797d3'),
    ('boot', 'boot_b45.npz', 93678, '06ace4b104f667ce1af4b7231529b9e5305c1ddf78555d066c37c1c1bf4f0dab'),
    ('boot', 'boot_b46.npz', 93780, '9f57e9aee0b53d5ff4f138f67f0e1142e4049379fd86436c31ad8556c65fcde5'),
    ('boot', 'boot_b47.npz', 93753, '0aebe7bba0b62cd70220b6a7cab96b560280cfb86e2ec40bd7c1e44efa9ba969'),
    ('boot', 'boot_b48.npz', 93680, '644aa310d4d0d319309edbdd3c862ca96907d3ad98ca383675c4913bae4e24f7'),
    ('boot', 'boot_b49.npz', 93758, 'b6ad3f0d6a4fc92f6120fc4d216601677ff85630caeb5ad88a00725c3038f614'),
    ('boot', 'boot_b5.npz', 93648, '3d18d579bd450ea189a51badeb356ba9f8c7292969b4ce69e3b473b7dfda5742'),
    ('boot', 'boot_b50.npz', 93703, '807316c3760ba3804048947a0c605337c37ad9308fc5c682ac8a1ac6bed1042f'),
    ('boot', 'boot_b51.npz', 93804, 'c5b430ea744e0b5149c4edecb0473201ca5406618e6a3ca6cec130e7a0d25551'),
    ('boot', 'boot_b52.npz', 93700, '28d5736e8d6dfe0f559cc475c25931e001f3715390c7b8f8aeba630653b96a18'),
    ('boot', 'boot_b53.npz', 93842, '21810734fcb9bb9de501c9c0e8b68c33dbbac6058ec1f8aecafa1d4581b98b26'),
    ('boot', 'boot_b54.npz', 94055, 'd666f24ee6cf40a54d199281de633ef0cb21be0ac5b1252c390c9777b2c6c47b'),
    ('boot', 'boot_b55.npz', 93830, 'b499bf6a41a3cf8278d3602401e96690624cca76c64d15963b308705c1844f3a'),
    ('boot', 'boot_b56.npz', 93867, '0a74ccde534f20ce801fbe6ed17a3b748befcc2a90d10e6963b50353e477ffd5'),
    ('boot', 'boot_b57.npz', 93659, '707c6ecd27d398d0ef7909ac6e76cc2274184566a174fd4de82eab7f0b379990'),
    ('boot', 'boot_b58.npz', 93810, 'e1ccd5d69786ef25af74befced9f31f275e01cde6327c775b435076e7c66c2a2'),
    ('boot', 'boot_b59.npz', 93870, 'ec09eb8870610d72e1c3c4c01f9bafb1a65d741d62ed7e78b47ba1b3f949bae3'),
    ('boot', 'boot_b6.npz', 93853, '3de481ba3f0d138ce8cba8f923f45d5aeb867d975410c16a3d95ba23e0b2413a'),
    ('boot', 'boot_b60.npz', 93848, '8f018907a4373fe2fa1bb83ed69b9d222843ad80bf59721f5e27ced8b9a2a269'),
    ('boot', 'boot_b61.npz', 93779, 'fe1e7a93eea7d6103740b908c914910b3f4262a472776553a2498306b4403de5'),
    ('boot', 'boot_b62.npz', 93929, 'd84caedb3b16f599d6999ababcb215038b9b6a21961edd029ea85639cd7d6dc9'),
    ('boot', 'boot_b63.npz', 93923, '97eebed1be39dbfc888140faac3ec3bb6270a441e741b2f34e00d0d94a5ae159'),
    ('boot', 'boot_b64.npz', 93854, 'aba7ef6163ee5daba026ffdee59f47f5607f9b76a0820199e961bda4d63c291a'),
    ('boot', 'boot_b65.npz', 94043, 'cb3e441c46ac92ed2d3b8d08c8b34b64d9d2e7bfe2a0b91f4a46299e5d0aded1'),
    ('boot', 'boot_b66.npz', 93928, '68ccd4aa05f0b300374102729f6cf895e20d65b52d77cf5ce4602549a60ed4a1'),
    ('boot', 'boot_b67.npz', 93969, 'c14b1d8898992d33946203c8c8e59132fcdac7b5a0a0f4a4043d2d423eeeae5b'),
    ('boot', 'boot_b68.npz', 93910, '451e4f2a7b29bf6fbf6e750f1e69397c5ab8468cdd5d91a4b9914d86a0cfdd85'),
    ('boot', 'boot_b69.npz', 93695, '43f2da929c9883b857312ed4cd1d0e30c86b7518db539e252988e0604f950f99'),
    ('boot', 'boot_b7.npz', 93862, 'bc0f0bef46a3bc899567670cefeb2aac4ab086471af841a489874d9a0af84e67'),
    ('boot', 'boot_b70.npz', 93734, '60dd32f36284c15932cd949b0f4ace4228952b6db5715918d04d9e60e41291bf'),
    ('boot', 'boot_b71.npz', 93899, 'c7c758e8497b72501439481902c428e241b80ff0a21f4807743e0d86b5f3e791'),
    ('boot', 'boot_b72.npz', 93783, '80f7efcc6160d3241c01144b51dfe6fcfe430f1cd9858e0fefa3a5986805279d'),
    ('boot', 'boot_b73.npz', 93853, '26c877bab27d82105a29ec609d5247ad0bea6d61358a41e000933336cd190e54'),
    ('boot', 'boot_b74.npz', 93865, 'de342deeb1c374f4a0fbddd7cb885d59dfb30395d527459d37bf94bc7f8ccc20'),
    ('boot', 'boot_b75.npz', 93956, '6c5aa1fe16cbe19fe366e195a9c4b881f2a63ef6062a8541a667b1b793d58c4a'),
    ('boot', 'boot_b76.npz', 93984, '705306d816744c17267fdaa8484e292d4c476709148bf1b8bc256f8e8448ccd3'),
    ('boot', 'boot_b77.npz', 93938, 'f8bb0c0bbee415ff39013a05d30201d5ea4801efb15ca9337968fbbba8a61bd9'),
    ('boot', 'boot_b78.npz', 93894, '98195ce8d7901af62dc8d5e968dfed297aef0ed6be9d1688da620d782fcb28d2'),
    ('boot', 'boot_b79.npz', 93807, '470dd0e4d6c10ea602455051726d59f9949861b1ca0043c17bb76defce4eada2'),
    ('boot', 'boot_b8.npz', 93961, '9ad0a89e19d5917123a2ea3995b9d956d79fc374fa58bb3f4cf62454a288daaf'),
    ('boot', 'boot_b80.npz', 93740, '603aa7bd7d11f89a62930915c541c9f4e5c454bf24daa6bff75a26ca5dc7845b'),
    ('boot', 'boot_b81.npz', 93766, 'ffc1cf21f2fb6b2b14ef6a0f4d1051e2995ef367107fd41e055c23e8f77ed735'),
    ('boot', 'boot_b82.npz', 93978, '32134544bc8d70686a6169e1c200101c024a95b7075f7035f9b3dc5142496f3e'),
    ('boot', 'boot_b83.npz', 93736, 'fa3bb4be206d3326146379b1ad6bca7f664b487e6d9fbf9e4106c300aa86bdf3'),
    ('boot', 'boot_b84.npz', 93869, 'd4ea0eb81539fb418252c277c9cce643c90445b1aa316285778865d27f36af78'),
    ('boot', 'boot_b85.npz', 93696, 'fdc547892599f19bad57bf3ae8fc4f8cf2956f1a6c707471d450180978632391'),
    ('boot', 'boot_b86.npz', 93842, '5d00eafba1f4fc2a338e1cf5c94a57618100cfd3868c12ed44684c46700e900f'),
    ('boot', 'boot_b87.npz', 93948, '4e2a16a42153ba74ce315af61c55265f2e34a6161e2d37103cf3d5b861115b50'),
    ('boot', 'boot_b88.npz', 93812, 'e99f925a5b51b58f330100ba02f53cbf9cc7f92035fc7c54cfa708be21f1aad0'),
    ('boot', 'boot_b89.npz', 93934, '662536bdd7f23422ff0ff028a6d540becace963438233f8375727c16893bf268'),
    ('boot', 'boot_b9.npz', 93931, '2fc9a5f6ffc1b804ea5d911600acf142d9c93f847136077240d6890bf3797778'),
    ('boot', 'boot_b90.npz', 93846, '68bd754d6372b87c027bb217b4822e3d145546eb05aa66477bb6796c6f608215'),
    ('boot', 'boot_b91.npz', 93920, '8c6e0347d153dd9d42bee3c326defe8f701d6339aa850a565cf31a475e5f4965'),
    ('boot', 'boot_b92.npz', 93744, 'c5d79afdb95b66aee23d4bb4a3531ec35557ea510a454b53001f047b9582c604'),
    ('boot', 'boot_b93.npz', 93809, 'c1359a9acada820ada2193017742a72f65d1aa56d7a41fe994cc3ad32e7261e7'),
    ('boot', 'boot_b94.npz', 93773, 'c778e32f68296bf652bcdc24970739faa24e113da3699d33899a5000cddd4f9f'),
    ('boot', 'boot_b95.npz', 93921, '0fcf404a140acf7f16c73df3cf04d9ea5b1cb16661419a4aa29526cbd5414832'),
    ('boot', 'boot_b96.npz', 93709, 'feec64ec58e495a8a21dd272c0ca428530016f68f521b9f525e12f0ab4f863b8'),
    ('boot', 'boot_b97.npz', 93984, '5018092e8beada4ea6b23910f894d83e3d5f3668502f6c6f73606f5cac3bf68f'),
    ('boot', 'boot_b98.npz', 93728, 'f31083c52cbc1338175613b793ed2f254695bc3aa25d2b5d1e084750c999c893'),
    ('boot', 'boot_b99.npz', 93792, 'bd98204e2f7710e266b30c90e80a68a95355b7d5d208bab9144b981e5e431af6'),
    ('', 'data_R_jitteredge1.npz', 970024, 'cf215217432709694bd696184415f75647702703d492480c56c7bc1a69719b53'),
    ('', 'data_R_jitteredge2.npz', 969804, 'f9b6af81fe9c78a8cfe26af352c613fc7813afa13ba1addb7d197aa5dfa8b7c2'),
    ('', 'data_R_upcast.npz', 970030, 'edef0104753c112a382e2424518dee5bd38d941b344d0f51f7491421259d9789'),
]
TOTAL = 12293996
# --- end of the block
DEST = DEST_PARENT + "/s5e-boot-20261220"
CAP = 20 * 10 ** 6   # 20 MB: 103 small bootstrap arrays (12.3 MB)
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
LOCKNAME = ".s5e-boot.lock"
SUMSNAME = "SOURCE.SHA256SUMS"
SUBDIRS = ("boot",)  # each opened through SRC_DIR's descriptor; "" is SRC_DIR itself
assert sum(f[2] for f in FILES) == TOTAL <= CAP and len(FILES) == 103 and len(set(f[1] for f in FILES)) == 103
assert all(f[0] in ("",) + SUBDIRS and "/" not in f[1] and f[1] not in ("", ".", "..") and f[1].endswith(".npz")
           and len(f[3]) == 64 and all(c in "0123456789abcdef" for c in f[3]) for f in FILES)
assert all(not f[1].endswith(".sha256") and ".partial" not in f[1] and ".tmp." not in f[1]
           and f[1] not in (LOCKNAME, SUMSNAME) for f in FILES)   # never a name the script's own sidecars could take
WROTE = [False]
DFD = [None]    # DEST's directory descriptor: every DEST access after the mkdir goes through it
SFD = {}        # by subdirectory ("" = SRC_DIR): every source lstat and open goes through one of these
PFD = [None]    # DEST_PARENT's (O_PATH): the mkdir, DEST's open and the closing check go through it
ATIME_MOVED = [0]
OPATH = getattr(os, "O_PATH", 0)   # Linux: a component that is searched, never read or listed
LEAF = DEST.rsplit("/", 1)[1]


class Stop(Exception):
    def __init__(self, rc, msg):
        Exception.__init__(self, msg); self.rc = rc; self.msg = msg


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


def end(rc, msg):
    raise Stop(rc, msg)


def key(s):   # fatal if it changes: identity, size, content times (an atime move alone is recorded, not fatal)
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def atime_check(n, before, after, when):
    if after.st_atime_ns != before.st_atime_ns:
        ATIME_MOVED[0] += 1
        say(step="atime-moved", file=n, when=when, before_ns=before.st_atime_ns, after_ns=after.st_atime_ns)


def opened_regular(fd, what):
    """an opened DEST file must be one regular file of ours with one link: checked on the descriptor, before any read
    (a hard link to an unrelated inode at one of our names is refused unread)"""
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:
        end(1, "%s is not one regular file of ours with one link (a human looks)" % what)
    return s


def read_small(name, limit, what):
    """DEST/<name>: at most `limit` bytes, read through DEST's descriptor; anything else is rc 1"""
    p = DEST + "/" + name
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
    except OSError as e:
        end(1, "%s cannot be opened as %s (%s; a human looks)" % (p, what, e))
    try:
        k = key(opened_regular(fd, p))
        raw = b""
        while len(raw) <= limit:            # up to limit+1 bytes: one more than it may hold
            b = os.read(fd, limit + 1 - len(raw))
            if not b:
                break
            raw += b
        still(name, fd, k)
    finally:
        os.close(fd)
    if len(raw) > limit:
        end(1, "%s is longer than %d bytes: malformed (a human looks)" % (p, limit))
    return raw, k


def still(name, fd, k):
    """after a read: the descriptor is unchanged AND the name still holds it (a replacement or an edit during the read
    is rc 1)"""
    if key(os.fstat(fd)) != k or key(os.lstat(name, dir_fd=DFD[0])) != k:
        end(1, "%s/%s was replaced or changed while it was read (a human looks)" % (DEST, name))


def hash_file(name):
    """sha256, byte count and identity of DEST/<name>, read through DEST's descriptor"""
    h = hashlib.sha256(); n = 0
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
    try:
        k = key(opened_regular(fd, DEST + "/" + name))
        if HOOK:
            HOOK("in-hash", name)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
        still(name, fd, k)
    finally:
        os.close(fd)
    return h.hexdigest(), n, k


def write_all(fd, data):
    v = memoryview(data)
    while v:
        k = os.write(fd, v); v = v[k:]


def write_small(name, text):
    t = name + ".tmp." + TAG
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
    try:
        write_all(fd, text.encode()); os.fsync(fd)
    finally:
        os.close(fd)
    os.link(t, name, src_dir_fd=DFD[0], dst_dir_fd=DFD[0], follow_symlinks=False)   # never replaces an existing name
    os.unlink(t, dir_fd=DFD[0])


def read_record(n):
    """the per-file record: ('<sha256>', (ino, dev, size, mtime_ns, ctime_ns)); anything malformed is rc 1"""
    shaf = n + ".sha256"
    raw, k = read_small(shaf, 4096, "a record")
    lines = raw.decode("ascii", "replace").splitlines()
    ok = len(lines) == 2 and len(lines[0].split()) == 2 and lines[0].split()[1] == n and len(lines[0].split()[0]) == 64 \
        and all(c in "0123456789abcdef" for c in lines[0].split()[0]) and lines[1].startswith("source-key ") \
        and len(lines[1].split()) == 6 and all(x.isdigit() for x in lines[1].split()[1:])
    if not ok:
        end(1, "%s/%s is empty or malformed (a human looks)" % (DEST, shaf))
    return lines[0].split()[0], tuple(int(x) for x in lines[1].split()[1:]), k


def sums_text():
    return "".join("%s  %s\n" % (pin, n) for _, n, _, pin in FILES)


def dparent(when):
    d = os.fstat(PFD[0])   # recorded, not gating: an mkdir moves its mtime/ctime; nothing here lists or reads it
    say(step="dest-parent", when=when, atime_ns=d.st_atime_ns, mtime_ns=d.st_mtime_ns, ctime_ns=d.st_ctime_ns, ino=d.st_ino)


def walk(path):
    """an O_PATH descriptor for the directory `path`, opened one component at a time from "/" with O_NOFOLLOW through
    the previous component's descriptor: a symlink at any component, or one swapped in mid-walk, refuses (ELOOP or
    ENOTDIR) instead of redirecting. Nothing is read or listed (O_PATH)"""
    parts = path.strip("/").split("/")
    if os.path.realpath(path) != path or any(c in ("", ".", "..") for c in parts):
        end(9, "%s is not its own realpath" % path)
    if HOOK:
        HOOK("before-walk", path)
    fd = os.open("/", OPATH | os.O_DIRECTORY)
    for c in parts:
        try:
            nfd = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        finally:
            os.close(fd)
        fd = nfd
    return fd


def open_dir(pfd, leaf, path, want=None):
    """the directory `leaf` in the directory `pfd` (= `path`), opened through that descriptor: ours, and, for copy,
    the one just made"""
    fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=pfd)
    s = os.fstat(fd)
    if s.st_uid != UID or (want is not None and (s.st_ino, s.st_dev) != want):
        os.close(fd)
        end(9, "%s is not our directory, the one just checked" % path)
    return fd


def still_dest():
    """closing: a fresh walk to DEST_PARENT reaches the directory PFD holds, and DEST in it is the directory DFD holds
    (a DEST renamed away or replaced during the run is rc 1)"""
    fd = walk(DEST_PARENT)
    try:
        p, q, d = os.fstat(fd), os.fstat(PFD[0]), os.fstat(DFD[0])
        if (p.st_ino, p.st_dev) != (q.st_ino, q.st_dev):
            end(1, "%s is no longer the directory this run opened (a human looks)" % DEST_PARENT)
        try:
            t = os.lstat(LEAF, dir_fd=fd)
        except FileNotFoundError:
            end(1, "%s is gone: the directory this run wrote is no longer at DEST (a human looks)" % DEST)
        if (t.st_ino, t.st_dev) != (d.st_ino, d.st_dev):
            end(1, "%s is no longer the directory this run read and wrote (a human looks)" % DEST)
    finally:
        os.close(fd)


def lock(mode):
    """one instance at a time, held for the process lifetime: copy creates the lock; verify needs it (writes nothing)"""
    p = DEST + "/" + LOCKNAME
    if mode == "copy":
        lk = os.open(LOCKNAME, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
    else:
        try:
            lk = os.open(LOCKNAME, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
        except OSError as e:
            end(1, "%s cannot be opened (%s): verify creates nothing; a human looks" % (p, e))
    opened_regular(lk, p)
    try:
        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in (errno.EAGAIN, errno.EACCES):
            end(9, "another instance holds %s (%s)" % (p, e))
        end(9, "lockf on %s failed: %s" % (p, e))
    say(step="lock", file=p)
    return lk


def src_path(sub, n):
    return SRC_DIR + ("/" + sub if sub else "") + "/" + n


def copy_one(sub, n, size, pin, before):
    src, final = src_path(sub, n), DEST + "/" + n
    part, shaf = n + ".partial." + TAG, n + ".sha256"
    for q in (n, shaf):
        try:
            os.lstat(q, dir_fd=DFD[0])
            end(1, "%s/%s exists in a fresh DEST: another instance; a human looks" % (DEST, q))
        except FileNotFoundError:
            pass
    if HOOK:
        HOOK("before-open", src)
    fd = os.open(n, os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=SFD[sub])
    try:
        f = os.fstat(fd)
        if key(f) != key(before[n]):
            end(1, "%s changed between pass 1 and the open" % src)
        if HOOK:
            HOOK("after-open", src)
        h = hashlib.sha256(); copied = 0
        out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
        try:
            ps = os.fstat(out); pkey = (ps.st_ino, ps.st_dev)   # the partial this process wrote
            while True:
                b = os.read(fd, CHUNK)
                if not b:
                    break
                if copied + len(b) > size:      # never write past the pin: the partial stays <= size
                    end(1, "%s grew during the read: more than the pinned %d bytes" % (src, size))
                h.update(b); copied += len(b)
                write_all(out, b)
            os.fsync(out)
        finally:
            os.close(out)
    finally:
        os.close(fd)
    if HOOK:
        HOOK("after-copy", src)
    after = os.lstat(n, dir_fd=SFD[sub])
    if key(after) != key(before[n]):
        end(1, "%s: the source changed during the read (before %s, after %s)" % (src, key(before[n]), key(after)))
    atime_check(n, before[n], after, "after-read")
    before[n] = after
    src_sha = h.hexdigest()
    if copied != size:
        end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
    if src_sha != pin:
        end(1, "%s: sha256 %s differs from the committed pin %s" % (src, src_sha, pin))
    if HOOK:
        HOOK("before-verify", DEST + "/" + part)
    dst_sha, dst_n, dkey = hash_file(part)
    if dst_sha != src_sha or dst_n != size or dkey[:2] != pkey:
        end(1, "%s/%s: CFS copy %s (%d bytes) differs from the source %s" % (DEST, part, dst_sha, dst_n, src_sha))
    say(step="verified", file=n, sha256=src_sha)   # a dead pipe ends the process here, before any final name
    write_small(shaf, "%s  %s\nsource-key %d %d %d %d %d\n" % ((src_sha, n) + key(after)))
    if HOOK:
        HOOK("before-link", DEST + "/" + part)
    q = os.lstat(part, dir_fd=DFD[0])
    if (q.st_ino, q.st_dev) != pkey or not stat.S_ISREG(q.st_mode):
        end(1, "%s/%s is not the partial this process wrote and verified (a human looks)" % (DEST, part))
    try:
        os.link(part, n, src_dir_fd=DFD[0], dst_dir_fd=DFD[0], follow_symlinks=False)   # never replaces a final
    except FileExistsError:
        end(1, "%s exists: another instance finished this file; a human looks" % final)
    os.unlink(part, dir_fd=DFD[0])
    if HOOK:
        HOOK("after-link", final)
    try:
        got, got_n, gkey = hash_file(n)      # the final, re-read after the link: the pin, its size, the verified inode
        ok = got == pin and got_n == size and gkey[:2] == pkey
    except Stop:
        ok = False
    if not ok:
        q = os.lstat(n, dir_fd=DFD[0])
        if (q.st_ino, q.st_dev) == pkey:     # our verified inode, changed after its link: withdrawn
            os.unlink(n, dir_fd=DFD[0])
            end(1, "%s changed after its link: withdrawn (unlinked); a human looks" % final)
        end(1, "%s is not the verified copy after its link (a human looks)" % final)
    say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=got)


def verify_one(sub, n, size, pin, before):
    src, final = src_path(sub, n), DEST + "/" + n
    if HOOK:
        HOOK("before-verify-one", src)
    if key(os.lstat(n, dir_fd=SFD[sub])) != key(before[n]):
        end(1, "%s changed since pass 1 (a human looks)" % src)
    want, rec_key, kr = read_record(n)
    if want != pin:
        end(1, "%s: its record %s is not the pin %s (a human looks)" % (n, want, pin))
    if rec_key != key(before[n]):
        end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[n]), rec_key))
    got, got_n, kf = hash_file(n)
    if got != want or got_n != size:
        end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
    say(step="verify-ok", file=n, sha256=want)
    return kf, kr       # the keys of the DESCRIPTORS read: the closing check compares the names against these


def main(mode):
    say(step="start", mode=mode, host=os.uname()[1], pid=os.getpid(), src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL)
    try:
        sp = walk(SRC_DIR.rsplit("/", 1)[0])
        try:
            SFD[""] = open_dir(sp, SRC_DIR.rsplit("/", 1)[1], SRC_DIR)
        finally:
            os.close(sp)
        for sub in SUBDIRS:
            SFD[sub] = open_dir(SFD[""], sub, SRC_DIR + "/" + sub)
    except OSError as e:
        end(9, "%s: %s" % (SRC_DIR, e))
    before = {}
    for sub, n, size, pin in FILES:      # pass 1: no open, nothing written
        p = src_path(sub, n)
        try:
            s = os.lstat(n, dir_fd=SFD[sub])
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != UID or s.st_nlink != 1 or s.st_size != size:
            end(9, "%s: mode %o uid %d nlink %d size %d, expected regular, uid %d, nlink 1, %d"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, UID, size))
        before[n] = s
        say(step="pass1", file=n, size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    try:
        PFD[0] = walk(DEST_PARENT)
    except OSError as e:
        end(9, "%s: %s" % (DEST_PARENT, e))
    dparent("before")
    try:
        os.lstat(LEAF, dir_fd=PFD[0]); there = True
    except FileNotFoundError:
        there = False
    if mode == "copy":
        if there:
            end(9, "%s exists: copy needs a fresh DEST (there is no resume; a human looks)" % DEST)
        os.mkdir(LEAF, 0o750, dir_fd=PFD[0]); WROTE[0] = True
        made = os.lstat(LEAF, dir_fd=PFD[0])
        DFD[0] = open_dir(PFD[0], LEAF, DEST, (made.st_ino, made.st_dev))
        say(step="dest", state="created")
    else:
        if not there:
            end(9, "%s does not exist: nothing to verify" % DEST)
        DFD[0] = open_dir(PFD[0], LEAF, DEST)
        say(step="dest", state="exists (verify)")
    lk = lock(mode)
    if mode == "copy":
        for sub, n, size, pin in FILES:
            copy_one(sub, n, size, pin, before)
        write_small(SUMSNAME, sums_text())
    # verify (and copy, on what it just wrote): exactly the 208 names, each final and record re-read, the sums file
    want = sorted([n for _, n, _, _ in FILES] + [n + ".sha256" for _, n, _, _ in FILES] + [SUMSNAME, LOCKNAME])
    got = sorted(os.listdir(DFD[0]))     # our own DEST only, through its descriptor
    if got != want:
        end(1, "%s holds %s, not exactly the copy's %d names (a human looks)" % (DEST, sorted(set(got) ^ set(want)), len(want)))
    seen = {n: verify_one(sub, n, size, pin, before) for sub, n, size, pin in FILES}
    raw, ks = read_small(SUMSNAME, len(sums_text().encode()), "the sums file")   # 103 lines: the exact length
    if raw.decode("ascii", "replace") != sums_text():
        end(1, "%s/%s is not the expected 103 lines (a human looks)" % (DEST, SUMSNAME))
    if HOOK:
        HOOK("before-reverify", DEST)
    # the closing check: the same names, each still the descriptor that was read, and DEST still this directory
    if sorted(os.listdir(DFD[0])) != want or key(os.lstat(SUMSNAME, dir_fd=DFD[0])) != ks or any(
            (key(os.lstat(n, dir_fd=DFD[0])), key(os.lstat(n + ".sha256", dir_fd=DFD[0]))) != seen[n] for n in seen):
        end(1, "%s changed while it was verified (a human looks)" % DEST)
    still_dest()
    for sub, n, size, pin in FILES:      # the last lstat: every source unchanged (an atime move recorded)
        s = os.lstat(n, dir_fd=SFD[sub])
        if key(s) != key(before[n]):
            end(1, "%s changed after the %s" % (n, mode))
        atime_check(n, before[n], s, "end")
        say(step="source-after", file=n, size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    os.close(lk)
    end(0, "mode=%s files=103 bytes=%d atime_moved=%d" % (mode, TOTAL, ATIME_MOVED[0]))


def run():
    if sys.argv[1:] not in (["copy"], ["verify"]):
        print("CFS-S5EBOOT FAIL usage: python3 -I -B -S - copy|verify", flush=True)
        sys.exit(2)
    try:
        main(sys.argv[1])
        rc, msg = 1, "main returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except BrokenPipeError:
        os._exit(1)                        # the ssh pipe is gone: nothing can be reported; stop at once
    except OSError as e:
        rc, msg = 9, "%s: %s" % (type(e).__name__, e)   # 9 if nothing was written, else 1 (below)
    if rc == 9 and WROTE[0]:
        rc = 1
    try:
        print("CFS-S5EBOOT %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
