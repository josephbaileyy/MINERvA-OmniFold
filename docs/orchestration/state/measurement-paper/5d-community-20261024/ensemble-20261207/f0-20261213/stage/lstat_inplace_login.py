"""F0 stage, step c (a saul login node): lstat ONLY, of the 33 non-protected F0 inputs read in place, for their purge
age (cov2d's term 3). Run by connect_f0_stage.sh as `env -i PATH=/usr/bin:/bin LC_ALL=C <root_6_28>/bin/python3 -I -B
-S -` with this file on stdin. The list is embedded below (fill_embeds.py copies the paths of
tables/f0-inplace.tsv; the test checks the copy). NO FILE IS OPENED, LISTED OR WRITTEN: os.lstat by exact path only.
One JSON line per path. Each directory below PREFIX on the way to the path is lstat'ed first; if one is not a real
directory (a link, say), the line is {"state": "ancestor-not-dir", "at": <it>} and the leaf is not touched; if one is
missing, the path is "absent" and the leaf is not looked up. After the leaf, the same directories are lstat'ed again;
one that is no longer the same directory (device and inode) gives {"state": "ancestor-changed", "at": <it>}. Otherwise
the leaf's lstat: size, mode, uid, atime/mtime/ctime (ns), the atime age in days, whether it is a symlink, or
"absent". No realpath, no other lookup. A symlink leaf's own times are not the file's, so its age is left out of
oldest_atime_days. Exit 0 after the list is walked if no link was met (the readout judges absences and ages); 3 if any
leaf or ancestor is a link, not a directory, changed during the walk, or cannot be lstat'ed ("lstat-error", with
its errno); all counted in symlinks=; a human looks; the launcher stops before b2. 9 if the embedded list is
malformed.
The last stdout line is `F0-STAGE-C DONE paths=<n> absent=<m> symlinks=<l> oldest_atime_days=<d>` or `F0-STAGE-C FAIL <reason>`."""
import json, os, stat as st, sys, time

# --- TABLE (fill_embeds.py: the path column of tables/f0-inplace.tsv)
PATHS = [
"/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/bkg_3d.npz",
"/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/of_inputs_3d.npz",
"/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/bkg_4d.npz",
"/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/of_inputs_4d.npz",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/F.ok",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J2.ok",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J3.ok",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J4.ok",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J5.ok",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-3D/genie_mec.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-3D/gibuu.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-3D/nuwro.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-3D/nuwro_sq.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-3D/tune_v1.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-4D/genie_mec.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-4D/gibuu.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-4D/nuwro.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-4D/nuwro_sq.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-4D/tune_v1.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/genie_mec.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/gibuu.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro_sq.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/tune_v1.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-EW/genie_mec.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-EW/gibuu.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-EW/nuwro.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-EW/nuwro_sq.json",
"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-EW/tune_v1.json",
"/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz",
"/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz",
"/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz",
"/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz"
]
# --- end of TABLE
PREFIX = "/pscratch/sd/j/josephrb/"


def main():
    if not isinstance(PATHS, list) or len(PATHS) != len(set(PATHS)) or not PATHS or not all(
            isinstance(p, str) and p.startswith(PREFIX) and "/../" not in p and "/./" not in p for p in PATHS):
        print("F0-STAGE-C FAIL the embedded list is malformed", flush=True)
        return 9
    now = time.time()
    absent, links, oldest = 0, 0, 0.0
    for p in PATHS:
        bad, missing, cur, seen = None, False, PREFIX.rstrip("/"), []
        for part in p[len(PREFIX):].split("/")[:-1]:
            cur += "/" + part
            try:
                a = os.lstat(cur)
            except FileNotFoundError:
                missing = True                         # absent, and the leaf is not looked up
                break
            except OSError as e:                       # cov2d: a permission error is a clean exit 3, not a traceback
                links += 1
                bad = "error"
                print(json.dumps({"path": p, "state": "lstat-error", "at": cur, "errno": e.errno}, sort_keys=True),
                      flush=True)
                break
            if not st.S_ISDIR(a.st_mode):
                bad = cur
                break
            seen.append((cur, a.st_dev, a.st_ino))
        if bad == "error":
            continue
        if bad:
            links += 1
            print(json.dumps({"path": p, "state": "ancestor-not-dir", "at": bad}, sort_keys=True), flush=True)
            continue
        try:
            if missing:
                raise FileNotFoundError(p)
            s = os.lstat(p)
        except FileNotFoundError:
            absent += 1
            print(json.dumps({"path": p, "state": "absent"}, sort_keys=True), flush=True)
            continue
        except OSError as e:
            links += 1
            print(json.dumps({"path": p, "state": "lstat-error", "at": p, "errno": e.errno}, sort_keys=True), flush=True)
            continue
        for cur, dev, ino in seen:                     # read 3: the ancestors again, after the leaf
            try:
                a = os.lstat(cur)
                same = st.S_ISDIR(a.st_mode) and (a.st_dev, a.st_ino) == (dev, ino)
            except OSError:
                same = False
            if not same:
                bad = cur
                break
        if bad:
            links += 1
            print(json.dumps({"path": p, "state": "ancestor-changed", "at": bad}, sort_keys=True), flush=True)
            continue
        age = (now - s.st_atime) / 86400.0
        if st.S_ISLNK(s.st_mode):
            links += 1                                 # the link's own times are not the file's
        else:
            oldest = max(oldest, age)
        print(json.dumps({"path": p, "state": "present", "regular": st.S_ISREG(s.st_mode), "size": s.st_size,
                          "mode": oct(s.st_mode), "uid": s.st_uid, "atime_ns": s.st_atime_ns,
                          "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns, "atime_age_days": round(age, 3),
                          "symlink": st.S_ISLNK(s.st_mode)}, sort_keys=True), flush=True)
    print("F0-STAGE-C DONE paths=%d absent=%d symlinks=%d oldest_atime_days=%.3f" % (len(PATHS), absent, links, oldest),
          flush=True)
    return 3 if links else 0


if __name__ == "__main__":
    sys.exit(main())
