"""Offline fault tests. No scheduler, credential, data or network required."""
import json
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build
import hc_cards as cards
import hc_flux as flux
import hc_combine
import diagnostics as diag
import production
import compare_carbon
import pilot_gate


def ready(data):
    p = data["pilot"]
    p.update(selected_step_GeV="fine, if step 1 passes",result_sha256="a"*64,
             window_reading_sha256=production.WINDOW_READING_SHA256)
    p["measurements"] = {k:20 for k in p["measurements"]}
    for k,q in data["production"]["estimates"].items():
        q["estimate"] = 20 if k == "overhead_seconds" else 16384 if k.endswith("retained_KiB") else 65536
    return data


def write_ready(directory):
    data = ready(production.settings(directory))
    write_settings(directory,data)


def write_settings(directory,data):
    del data["production"]["limits"]
    (directory/"settings.json").write_text(json.dumps(data)+"\n")


class Unit(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        flux.write_grids(self.d)
        self.data = ready(production.settings())

    def test_flux_and_weight(self):
        t = flux.checked(self.d)
        self.assertEqual([t[k][0]["original_or_merged_checked"] for k in (1, 5)], [128, 60])
        narrow = t[5][0]["narrow_bins"]
        self.assertEqual(len(narrow), 85)
        self.assertAlmostEqual(narrow[9]["difference"], -1.04374665874862e-6, places=17)
        for a, b, v in flux.source():
            corrected = math.fsum(flux.production_weight(i/10, t)*t[5][1][i//5]/10
                                  for i in range(a, b))
            self.assertTrue(math.isclose(corrected, v, rel_tol=1e-12, abs_tol=0))
        self.assertNotEqual(flux.production_weight(1.55, t), 1)
        self.assertEqual(flux.production_weight(100, t), 1)
        for e in [-.01, 100.01, math.nan]:
            with self.assertRaises(ValueError):
                flux.production_weight(e, t)

    def test_flux_faults(self):
        for k, name in flux.FILES.items():
            p = self.d/name
            lines = p.read_text().splitlines(True)
            for i, value in [(0, ""), (3, "0.777 1\n"), (-1, "0"), (4, "nan"),
                             (5, str(float(lines[5].split()[1])*k/10))]:
                new = lines.copy()
                new[i] = value if i in (0, 3) else new[i].split()[0]+" "+value+"\n"
                p.write_text("".join(new))
                with self.assertRaises(ValueError):
                    flux.verify(p, k, flux.source())
            p.write_text("0 20 20\n")
            with self.assertRaises(ValueError):
                flux.verify(p, k, flux.source())
            p.write_text("".join(lines))

    def test_bundle_and_schedule(self):
        for name, raw in build.render(ROOT).items():
            self.assertEqual((ROOT/name).read_bytes(),raw)
        self.assertEqual([len(ns) for _,ns in production.waves(self.data)],[16]*5+[40,40])
        self.assertEqual(len({production.seed(self.data,n) for n in production.run_ids(self.data)}),160)
        self.assertEqual(production.resources(self.data)["expected_seconds"],160)
        d = ready(production.settings())
        d["pilot"]["window_reading_sha256"] = None
        with self.assertRaisesRegex(ValueError,"window_reading_sha256"):
            production.resources(d)
        d["pilot"]["window_reading_sha256"] = "a"*64
        with self.assertRaisesRegex(ValueError,"does not match the recorded receipt"):
            production.resources(d)
        d["pilot"]["window_reading_sha256"] = production.WINDOW_READING_SHA256
        d["pilot"]["judgment_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError,"bound conditional decision"):
            production.resources(d)
        d = production.settings()
        timing = production.resources(d)
        self.assertEqual(timing["maximum_seconds"],5280)
        self.assertEqual((timing["task_seconds"],timing["expected_seconds"]),(2563-300,2563))
        for mode in ("none","coarse",0.5,0.1):
            d = ready(production.settings())
            d["pilot"]["selected_step_GeV"] = mode
            with self.assertRaisesRegex(ValueError,"pilot choice"):
                production.resources(d)
        for key,value in (("C_seconds",451),("H_seconds",151),("overhead_seconds",301),("C_peak_KiB",None)):
            d = ready(production.settings())
            if key in d["pilot"]["measurements"]:
                d["pilot"]["measurements"][key] = value
            else:
                d["production"]["estimates"][key]["estimate"] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                production.resources(d)

    def test_frozen_cards_and_planted_pilot_settings(self):
        node = Path("/tmp/chABCDEFGH")
        data = ready(production.settings())
        tasks = production.run_ids(data)
        for n in tasks:
            card = cards.make(n,node,data)
            cards.check(n,node,card.encode(),data)
            for a,b in (("100.0","20.0"),("minimumEnergy=0.005","minimumEnergy=0.0"),
                        ("SEED="+str(production.seed(data,n)),"SEED="+str(data["pilot"]["tasks"]["3001"])),
                        ("include2p2hQE   = F","include2p2hQE   = T"),("/in'","/else'")):
                if a in card:
                    with self.subTest(n=n, edit=a), self.assertRaises(ValueError):
                        cards.check(n,node,card.replace(a,b).encode(),data)
        with self.assertRaises(ValueError):
            cards.make(3001,node,data)
        self.assertIn("Enu_upper_cut    = 100.0",cards.make(4001,node,data))

        changed = cards.make(4001,node,data)
        data["production"]["card"]["numTimeSteps"] = 151
        self.assertIn("numTimeSteps=151",cards.make(4001,node,data))
        with self.assertRaises(ValueError):
            cards.check(4001,node,changed.encode(),data)

    def test_complete_logs(self):
        good = "BUU simulation: finished\nSTOP: 09.01.2027 18:01:00\n"
        folder = self.d
        (folder/"rc").write_text("0")
        (folder/"FinalEvents.dat").write_text("invented")
        log = folder/"gibuu.log"
        log.write_text("reconstructed Qs out of bounds\n"+good)
        t = diag.runtime(folder)
        self.assertTrue(t["ok"])
        self.assertEqual(t["log"]["FATAL"]["lines"],1)
        self.assertEqual(t["log"]["NOTICE"]["lines"],2)
        for error in ("ERROR opening", "Fortran runtime error", "forrtl: severe", "STOP: too many particles"):
            log.write_text("NOTICE out of bounds\n"*24+error+"\n"+good)
            self.assertFalse(diag.runtime(folder)["ok"])
        for bad in ("",good.splitlines()[0],good.splitlines()[1],good+good,good+"bad\n",
                    good.replace("09.01.2027","39.01.2027"),good.replace("18:01:00","18:01:00 more")):
            log.write_text(bad)
            self.assertFalse(diag.runtime(folder)["ok"])
        log.write_text(good)
        (folder/"rc").write_text("1")
        self.assertFalse(diag.runtime(folder)["ok"])
        (folder/"rc").write_text("0")
        (folder/"FinalEvents.dat").unlink()
        self.assertFalse(diag.runtime(folder)["ok"])

    @staticmethod
    def rows(n=1,e=25,w=1,channel=33,run=1):
        return [(run,n,902,-1,w,0,0,0,2,.2,0,2.1,0,channel,e),
                (run,n,1,1,0,0,0,0,1,0,0,0,0,channel,e),
                (run,n,101,1,w,0,0,0,.20,0,0,0,0,channel,e)]

    def test_signed_events_and_target(self):
        rows = self.rows(w=-.05)
        self.assertEqual(diag.event(rows,False,self.data["production"]["limits"],1)[0][4],-.05)
        faults = [rows[:1]+rows, rows[1:], self.rows(w=0), self.rows(w=-.05,channel=34),
                  rows[:-1]+[rows[-1][:4]+(.05,)+rows[-1][5:]],
                  rows+[rows[1]]]
        for bad in faults:
            with self.assertRaises(ValueError):
                diag.event(bad,False,self.data["production"]["limits"],1)
        with self.assertRaises(ValueError):
            diag.event(rows,True,self.data["production"]["limits"],1)
        with self.assertRaises(ValueError):
            diag.event([rows[0][:4]+(.05,)+rows[0][5:]],True,self.data["production"]["limits"],1)
        t = flux.checked(self.d)
        pairs = [(1.55, 1.0), (1.85, -0.01), (15, .2), (15.01, .2), (25, .15), (95, .02),
                 (21, .1)]
        grouped = {(1,i):self.rows(n=i,e=e,w=w,channel=(1,33,35,34,34,34,34)[i])
                   for i,(e,w) in enumerate(pairs)}
        source, bins = flux.source(),diag.muon_bins()
        once = diag.evaluate(grouped, False, 5,t,self.data,bins,source)
        fine = diag.evaluate(grouped,False,1,t,self.data,bins,source)
        factors = [t[1][1][int(e*10)]/t[5][1][int(e*10)//5] for e,_ in pairs]
        expected = math.fsum(w*f for (_,w),f in zip(pairs,factors))
        expect2 = math.fsum((w*f)**2 for (_,w),f in zip(pairs,factors))
        self.assertAlmostEqual(once["windows"]["all"]["sum_w"],expected)
        self.assertAlmostEqual(once["windows"]["all"]["sum_w2"],expect2)
        self.assertAlmostEqual(fine["windows"]["all"]["sum_w"],math.fsum(w for _,w in pairs))
        self.assertNotAlmostEqual(expected,fine["windows"]["all"]["sum_w"])
        self.assertNotAlmostEqual(expected,math.fsum(w*f*f for (_,w),f in zip(pairs,factors)))
        self.assertEqual(once["windows"]["15-20"]["muons"],2)
        self.assertEqual(once["T4"]["negative_events"],1)
        grouped[2,1] = self.rows(n=1,run=2)
        self.assertFalse(diag.evaluate(grouped,False,5,t,self.data,bins,source)["T4"]["ok"])
        del grouped[2,1]
        grouped[1,1] = self.rows(n=1,e=100.01,w=-.01)
        self.assertFalse(diag.evaluate(grouped,False,5,t,self.data,bins,source)["T3"]["ok"])

    def test_gate_t3_sees_negative_event_and_t4_sees_weight_mismatch(self):
        limits = self.data["production"]["limits"]
        grouped = {(1,0):self.rows(0,w=.8,channel=1),
                   (1,1):self.rows(1,w=.8,channel=34),
                   (1,2):self.rows(2,w=.8,channel=35),
                   (1,3):self.rows(3,e=100.5,w=-.01,channel=33)}
        checks = diag.validate_events(grouped,False,limits)
        self.assertFalse(checks["T3"]["ok"])
        self.assertEqual(checks["T3"]["first"][0]["energies"],[100.5]*3)
        self.assertTrue(checks["T4"]["ok"])
        grouped[1,3] = self.rows(3,e=5,w=-.01,channel=1)
        self.assertFalse(diag.validate_events(grouped,False,limits)["T4"]["ok"])
        grouped[1,3] = self.rows(3,e=5,w=-.01,channel=33)
        last = grouped[1,3][-1]
        grouped[1,3][-1] = last[:4]+(.01,)+last[5:]
        self.assertIn("particle weight differs",diag.validate_events(grouped,False,limits)["T4"]["first"][0])

    def test_fixed_limits_cannot_be_loosened(self):
        shutil.copyfile(ROOT/"settings.json",self.d/"settings.json")
        original = (ROOT/"limits.json").read_text()
        for old,new in (("0.01","0.10"),("32,","33,"),('"C_two_nucleon_max": 2','"C_two_nucleon_max": 3')):
            self.assertIn(old,original)
            (self.d/"limits.json").write_text(original.replace(old,new,1))
            with self.assertRaisesRegex(ValueError,"fixed acceptance limits changed"):
                production.settings(self.d)

    def test_struck_nucleon_counts_and_faults(self):
        limits = self.data["production"]["limits"]
        base = { (1,i):self.rows(i,channel=c) for i,c in enumerate((1,35,34)) }
        base[1,0].pop(1)
        base[1,1].append(base[1,1][1][:3]+(0,)+base[1,1][1][4:])
        t4 = diag.validate_events(base,False,limits)["T4"]
        self.assertTrue(t4["ok"])
        self.assertEqual(t4["zero_weight_rows_by_channel"][1]["0"],1)
        self.assertEqual(t4["zero_weight_rows_by_channel"][35]["2"],1)
        self.assertEqual(t4["zero_weight_rows_by_channel"][34]["1"],1)
        zero = self.rows(0,channel=1)[1]
        for key, extra in (((1,0),[zero,zero]), ((1,1),[base[1,1][1]]),
                           ((1,0),[zero[:2]+(101,)+zero[3:]])):
            test = dict(base)
            test[key] = test[key]+extra
            self.assertFalse(diag.validate_events(test,False,limits)["T4"]["ok"])
        base[2,9] = self.rows(9,w=-.01,channel=33,run=2)
        self.assertFalse(diag.validate_events(base,False,limits)["T4"]["ok"])

    def test_inner_protons_by_energy(self):
        def proton(mev, x, charge=1, w=.8):
            return (1,0,1,charge,w,x,0,0,.93827+mev/1000,0,0,0,0,1,5)
        # (signed event weight, protons): both sides of 6 fm and of 50 MeV
        events = [(4,[proton(49,5.9)]), (3,[proton(51,5.9),proton(51,6.1)]), (2,[proton(51,6.1)]),
                  (1,[proton(5,0),proton(7,0),proton(150,-5.9)]), (-.5,[proton(95,0)]),
                  (.5,[proton(-3,0),proton(60,0,charge=0),proton(60,0,w=0)])]
        got = diag.inner_protons([(rows,w) for w,rows in events])
        filled = {k:(v["events"],v["rows"],v["sum_w"]) for k,v in got.items() if v["rows"]}
        self.assertEqual(filled,{"40-50":(1,1,4),"50-60":(1,1,3),"0-10":(1,2,1),"from_100":(1,1,1),
                                 "90-100":(1,1,-.5),"below_0":(1,1,.5),"above_50":(3,3,3.5)})
        self.assertAlmostEqual(got["above_50"]["sigma_share"],.35)
        self.assertEqual(len(got),13)
        alert, = diag.inner_alert(got,4001)
        self.assertEqual((alert["task"],alert["share"]),(4001,got["above_50"]["sigma_share"]))
        below = diag.inner_protons([([proton(51,0)],.02),([proton(49,0)],.98)])
        self.assertEqual(diag.inner_alert(below,4001),[])
        self.assertEqual(diag.inner_alert(None,4101),[])
        # exact decimal energies as the file gives them, and both neighbours
        names = diag.INNER_BINS
        for i in range(11):
            edge = float(f"{.93827+i/100:.5f}")
            self.assertEqual(edge,diag.INNER_EDGES[i])
            for en,line in ((math.nextafter(edge,0),names[i]),(edge,names[i+1]),(math.nextafter(edge,2),names[i+1])):
                row = (1,0,1,1,.8,0,0,0,en,0,0,0,0,1,5)
                one = diag.inner_protons([([row],1)])
                self.assertEqual([k for k in names if one[k]["rows"]],[line])
                self.assertEqual(one["above_50"]["rows"],int(en > float("0.98827")))
        # total weight zero: the share is null, and no alert
        zero = diag.inner_protons([([proton(60,0)],1),([proton(60,0)],-1)])
        self.assertEqual(zero["above_50"],dict(events=2,rows=2,sum_w=0,sigma_share=None))
        self.assertEqual(diag.inner_alert(zero,4001),[])

    def test_threshold_jump_and_error(self):
        limits = self.data["production"]["limits"]
        source = flux.source()
        for n,expected in ((10000,47.7),(19000,52.3),(24000,53.8),(48000,58.8)):
            self.assertAlmostEqual(diag.highest_limit(n,source,limits["false_alarm"]),expected,delta=.1)
        a = diag.energy_flux(source,15,20)
        b = diag.energy_flux(source,20,30)
        moments = {"15-20":dict(sum_w=a,sum_w2=(a*.001)**2),
                   "20-30":dict(sum_w=b,sum_w2=(b*.001)**2)}
        self.assertTrue(diag.jump(moments,source,limits)["ok"])
        moments["20-30"]["sum_w"] *= 1.07
        self.assertTrue(diag.jump(moments,source,limits)["jump"])
        moments["20-30"]["sum_w"] = b
        moments["15-20"]["sum_w2"] = (a*.011)**2
        self.assertFalse(diag.jump(moments,source,limits)["ok"])
        m = diag.mean_moment([dict(muons=1,sum_w=2,sum_w2=4)]*80,80)
        self.assertEqual(m,dict(muons=80,sum_w=2.0,sum_w2=.05))
        self.assertTrue(diag.combine(m,m,1/3)["H_stat_ok"])
        self.assertFalse(diag.combine(dict(sum_w=0,sum_w2=0),m,1/3)["H_stat_ok"])

    def test_carbon_comparison(self):
        old, new = [(0,10,1),(10,20,1)], [(0,10,1),(10,20,3),(20,100,1)]
        factor,scale = compare_carbon.common_flux(old,new)
        for value,expected in zip((factor(9),factor(10),scale),(.5,1.5,3)):
            self.assertAlmostEqual(value,expected)
        with self.assertRaisesRegex(ValueError,"lacks support"):
            compare_carbon.common_flux([(0,10,0),(10,20,1)],new)
        old_path, new_path = self.d/"old.dat",self.d/"new.dat"
        for path, weights in ((old_path, ((5,2),(10,-.2))), (new_path, ((5,1/3),(10,-.1),(20,.2)))):
            path.write_text("".join(" ".join(map(str,row))+"\n" for i,(energy,w) in enumerate(weights)
                                   for row in self.rows(i,energy,w)))
        bins = diag.muon_bins()
        lim = self.data["production"]["limits"]
        result = compare_carbon.compare([(old_path,diag.digest(old_path))],[(new_path,diag.digest(new_path))],
                                        old,new,1,{},bins,lim)
        cell = next(r for r in result.values() if r["old"]["muons"])
        self.assertAlmostEqual(cell["old"]["sum_w"],.7)
        self.assertAlmostEqual(cell["new"]["sum_w"],.7)
        self.assertEqual(cell["new"]["muons"],2)
        with self.assertRaisesRegex(ValueError,"changed file"):
            compare_carbon.per_sample([(old_path,"0"*64)],bins,lambda w,e:w,lim)


GH = "/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU"
P = "/pscratch/sd/j/josephrb"
# NERSC's own answer for the held job of 2 January 2027, with the job number 42. The stand-in adds the other three fields.
HELD = ("JobId=42 JobName=gibuuchprod UserId=josephrb(112498) GroupId=josephrb(112498) MCS_label=N/A "
        "Priority=0 Nice=0 Account=m5425 QOS=regular_1 JobState=PENDING Reason=JobHeldUser Dependency=(null) "
        "Requeue=0 Restarts=0 BatchFlag=1 Reboot=0 ExitCode=0:0 RunTime=00:00:00 TimeLimit=01:30:00 "
        "TimeMin=N/A SubmitTime=2027-01-02T02:36:33 EligibleTime=Unknown AccrueTime=Unknown StartTime=Unknown "
        "EndTime=Unknown Deadline=N/A SuspendTime=None SecsPreSuspend=0 LastSchedEval=2027-01-02T02:36:33 "
        "Scheduler=Main Partition=regular_milan_ss11 AllocNode:Sid=login19:286156 ReqNodeList=(null) "
        "ExcNodeList=(null) NodeList= StepMgrEnabled=Yes NumNodes=1-1 NumCPUs=1 NumTasks=1 CPUs/Task=1 "
        "ReqB:S:C:T=0:0:*:* ReqTRES=cpu=1,mem=487802M,node=1,billing=1 AllocTRES=(null) Socks/Node=* "
        "NtasksPerN:B:S:C=0:0:*:* CoreSpec=* MinCPUsNode=1 MinMemoryNode=0 MinTmpDiskNode=0 "
        "DelayBoot=00:00:00 OverSubscribe=NO Contiguous=0 Licenses=scratch:1 LicensesAlloc=(null) "
        "Network=(null) SubmitLine=sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --mem=0 "
        "--no-requeue --licenses=scratch --chdir=/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z -q "
        "regular -t 01:30:00 -J gibuuchprod -o "
        "/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z/logs/job-%j.out -e "
        "/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z/logs/job-%j.err "
        "/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z/job.sh "
        "/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z "
        "d4838a190bb42fb6a12f6408aa78238a356093fd6e97300a21d933c7c75a9d82 "
        "StdErr=/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z/logs/job-42.err StdIn=/dev/null "
        "StdOut=/pscratch/sd/j/josephrb/gibuuchprod-20270102T103628Z/logs/job-42.out")

FAKE = r''' 
from pathlib import Path
import os
import sys
n = int(Path.cwd().name)
h = n >= 4101
card = sys.stdin.read()
assert "SEED="+str(7919*n+12345)+"\n" in card
assert "Enu_upper_cut    = 100.0" in card
assert "numEnsembles="+("48000" if h else "4000") in card
assert os.environ["OMP_NUM_THREADS"] == ("1" if h else "16")
grid = Path.cwd().parent / "f.dat"
assert str(grid) in card and len(grid.read_text().splitlines()) == 1000
if n == 4001 and os.getenv("FAULT") == "failed":
    print("ERROR opening something")
    sys.exit(2)
print("reconstructed Qs out of bounds")
print("BUU simulation: finished")
print("STOP: 09.01.2027 18:01:00")
norm = 2.1 if h else 3.5
rows = [(17+(i%5+.5)/50, .08/400, 2 if h else 1) for i in range(400)]
rows += [(23+(i%5+.5)/50, .088682*1.0/400, 34) for i in range(400)]
rows += [(90,.001,34),(8,.830318 if h else .831318,2 if h else 36)]
if not h:
    rows.append((8,-.001,33))
with open("FinalEvents.dat","x") as f:
    for i,(e,w,channel) in enumerate(rows):
        event = n*10000+i
        print(1,event,902,-1,w*norm,0,0,0,2,0.2,0,2.1,0,channel,e,file=f)
        print(1,event,1,1,0,0,0,0,1,0,0,0,0,channel,e,file=f)
'''

class EndToEnd(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = self.d = Path(t.name)
        self.scratch = d/"scratch"
        self.local = d/"node"
        self.bin = d/"bin"
        self.gh = d/"gh"
        self.own = self.gh/"buuinput2019"
        for p in [self.local, self.scratch, self.bin, self.gh/"bin", self.own/"neutrino"]:
            p.mkdir(parents=True)
        self.exe = self.gh/"bin/GiBUU.x"
        self.exe.write_text("#!"+sys.executable+"\n"+FAKE)
        self.exe.chmod(0o700)
        shipped = self.own/"neutrino/MINERvA_MEflux.dat"
        shipped.write_bytes(b"1"*5188)
        for i in range(237):
            (self.own/(f"p {i}.bz2" if i >= 225 else f"part{i}")).write_text(str(i))
        self.env = dict(PATH=f"{self.bin}:/usr/bin:/bin", HOME=str(d), TMPDIR=str(d),
                        CALLS=str(d/"calls"), FIELD=HELD, STATE="COMPLETED")
        (self.bin/"python3").write_text(f'#!/bin/bash\nexec "{sys.executable}" "$@"\n')
        (self.bin/"python3").chmod(0o700)
        for name, body in {
            "nproc": "echo 256",
            "mkdir": '''/bin/mkdir "$@" || exit $?
if [[ $# == 1 && $1 == */logs ]]; then
  case $COLLISION in
    file) printf preserve > "${1%/logs}/sent.sha256";;
    link) ln -s "$EARLIER" "${1%/logs}/sent.sha256";;
  esac
fi''',
            "conda": "echo 'conda() { :; }'",
            "df": 'echo header; case "$2" in */gibuuchprod-*) echo "disk 0 0 ${TARGET_ROOM:-40000000}";; *) echo "disk 0 0 ${ROOM:-40000000}";; esac',
            "squeue": 'echo "$QUEUE"',
            "sacct": '''case "$*" in
  *"-S "*)
    start=$(echo "$*" | awk '{for(i=1;i<NF;i++) if($i=="-S") print $(i+1)}')
    if [[ $start =~ ^now-([0-9]+)days$ ]]; then
      days=${BASH_REMATCH[1]}
    else
      when=$(date -u -d "$start" +%s) || exit 2
      days=$(( ($(date -u -d 2027-01-01 +%s) - when) / 86400 ))
    fi
    if (( days > 30 )); then echo "Too wide of a date range in query" >&2; exit 1; fi
    echo "$RECENT";;
  *"-o JobIDRaw,JobName,State%64") printf '%s\n' "${RECORD:-42|gibuuchprod|$STATE}";;
esac''',
            "iris": 'echo "m5425 0 0 0 ${BALANCE:-6}"',
            "lfs": 'echo "disk 0 ${SPACE:-6000000} 0"',
            "sbatch": 'echo "$0 $*" >> "$CALLS"; echo "$@" > args; echo "${ID:-42;perlmutter}"',
            "scancel": 'echo "cancel $*" >> "$CALLS"',
            "scontrol": '''echo "$*" >> "$CALLS"
if [ "$1" = release ]; then exit "${FAIL_RELEASE:-0}"; fi
if [ -n "$SIGNAL" ]; then kill -TERM "$PPID"; fi
if [ -n "$DRIFT" ]; then echo changed > sent.sha256; fi
echo "$FIELD Features=${FEATURE:-cpu} Command=${COMMAND:-$PWD/job.sh} WorkDir=${WORKDIR:-$PWD}"''',
        }.items():
            f = self.bin/name
            f.write_text("#!/bin/bash\n"+body+"\n")
            f.chmod(0o700)
        # Adapt copies only, then regenerate all pins. No test switch in the job.
        for name in (*build.SENT, "submit_head.sh.in", "submit_tail.sh.in", "fetch_remote.sh", "connect.sh.in", "compare_carbon.py"):
            s = (ROOT/name).read_text()
            if name != "frozen.job":
                s = s.replace(P, str(self.scratch)).replace(GH, str(self.gh))
            if name == "job.sh":
                s = s.replace("LOCAL=/tmp", f"LOCAL={self.local}")
                s = s.replace("CONDA=/global", f"CONDA={self.bin}/conda\n# /global")
                s = s.replace("/global/homes/j/josephrb/.conda/envs/root_6_28", sys.prefix)
                s = s.replace("export HOME=/global/homes/j/josephrb", "export PW")
                s = s.replace("/proc/meminfo",f"{d}/meminfo")
            if name == "hc_cards.py":
                s = s.replace("/tmp/ch", str(self.local)+"/ch")
            if name == "inputs.py":
                s = s.replace("MAX_PATH = 27", "MAX_PATH = 512")
                s = s.replace("37b56a0a0f12d33a5100cd4a3896c09b9ab745a7d57d4118bafb66aec0f4dc95",
                              build.sha(shipped.read_bytes()))
            (d/name).write_text(s)
        unsigned = production.settings(d)
        unsigned["pilot"]["window_reading_sha256"] = None
        write_settings(d,unsigned)
        self.unsigned = build.render(d)["submit_remote.sh"]
        write_ready(d)
        (d/"meminfo").write_text("MemTotal: 526000000 kB\nMemAvailable: 414572800 kB\n")
        self.pilot_dir = d/"pilot-fixture"
        self.plant_pilot()
        self.payload = build.render(d)["submit_remote.sh"]

    def plant_pilot(self,fault=""):
        data = production.settings(self.d)
        pilot = data["pilot"]["fine_input"]
        pilot["folder"] = str(self.pilot_dir)
        for n,spec in pilot["runs"].items():
            path = self.pilot_dir/"gen"/n/"FinalEvents.dat"
            path.parent.mkdir(parents=True,exist_ok=True)
            carbon = spec["target"] == "C"
            rows = []
            channels = [1,35,34,33] if carbon else [2,2,34,33]
            for i,channel in enumerate(channels):
                w = -.008 if carbon and channel == 33 else .8
                e = 19.99 if carbon and i == 3 else 18
                if carbon and i == 3 and fault == "negative-energy":
                    e = 100.5
                if carbon and i == 3 and fault == "negative-share":
                    w = -.04
                if carbon and i == 3 and fault == "negative-channel":
                    channel = 1
                event = Unit.rows(i,e,w,channel)
                if carbon and i == 3 and fault == "different-weight":
                    event[-1] = event[-1][:4]+(.008,)+event[-1][5:]
                if carbon and i == 0 and fault == "two-qe":
                    event.extend([event[1]])
                if carbon and i == 1 and fault == "three-2p2h":
                    event.extend([event[1],event[1]])
                if carbon and i == 0 and fault == "zero-pion":
                    r = event[-1]
                    event[-1] = r[:4]+(0,)+r[5:]
                if carbon and i == 3 and fault == "negative-run":
                    event = [(2,)+r[1:] for r in event]
                rows.extend(event)
            path.write_text("".join(" ".join(map(str,r))+"\n" for r in rows))
            spec["sha256"] = diag.digest(path)
            os.utime(path,(1000000000,1000000000))
            log = path.with_name("gibuu.log")
            last = "STOP: 09.01.2027 18:01:00"
            if carbon and fault == "long-log":
                last += " "*300+"ERROR opening"
            if carbon and fault == "invalid-date":
                last = "STOP: 39.01.2027 25:01:00"
            log.write_text("BUU simulation: finished\n"+last+"\n")
            spec["log_sha256"] = diag.digest(log)
            os.utime(log,(1000000000,1000000000))
        old = self.d/"old-reference"/"FinalEvents.dat"
        old.parent.mkdir(exist_ok=True)
        carbon = self.pilot_dir/"gen/3001/FinalEvents.dat"
        shutil.copyfile(carbon,old)
        os.utime(carbon,(1000000000,1000000000))
        data["production"]["old_carbon"] = dict(file=str(old),size_bytes=old.stat().st_size,sha256=diag.digest(old))
        os.utime(old,(1000000000,1000000000))
        write_settings(self.d,data)
        return old

    def shell(self, body, *args, **env):
        return subprocess.run(["/bin/bash", "-s", *args], input=body, cwd=self.d,
                              env={**self.env, **env}, capture_output=True, timeout=70)

    def submit(self, **env):
        return self.shell(self.payload, "submit", **env)

    def calls(self):
        p = self.d/"calls"
        return p.read_text() if p.exists() else ""

    def start(self):
        r = self.submit()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.pw, = self.scratch.glob("gibuuchprod-*")
        args = (self.pw/"args").read_text().split()
        for flag in ("--hold", "--exclusive", "--mem=0", "--no-requeue", "cpu", "regular"):
            self.assertIn(flag, args)
        self.assertIn("release 42", self.calls())
        self.assertEqual(args[args.index("-N")+1],"1")
        self.assertEqual(args[args.index("-t")+1],"01:30:00")
        self.assertIn(f"--chdir={self.pw}",args)
        self.pin = args[-1]

    def job(self, fault="", **env):
        r = self.shell((self.pw/"job.sh").read_bytes(), str(self.pw), self.pin, FAULT=fault, **env)
        (self.pw/"logs/job-42.out").write_bytes(r.stdout)
        (self.pw/"logs/job-42.err").write_bytes(r.stderr)
        self.assertFalse(list(self.local.iterdir()))
        return r

    def fetch(self, state="COMPLETED",**env):
        return self.shell((self.d/"fetch_remote.sh").read_bytes(),"fetch",self.pw.name,STATE=state,**env)

    def test_full_schedule_and_fetch(self):
        self.start()
        for name in build.SENT:
            self.assertEqual((self.pw/name).read_bytes(),(self.d/name).read_bytes())
        self.assertNotEqual(self.submit().returncode,0)
        self.assertEqual(self.calls().count("/sbatch"),1)
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-900:],r.stderr[-1500:]))
        self.assertEqual(r.stdout.count(b"--- frozen.job"),160)
        self.assertEqual(r.stdout.count(b" exit=0 "),160)
        out = json.loads((self.pw/"production.json").read_text())
        self.assertEqual(len(out["runs"]),160)
        self.assertEqual(len(out["CH"]),206)
        self.assertFalse(out["stop_use"])
        self.assertEqual(out["recorded"],dict(above_estimate=[],runs_without_reading=[],node_work_remaining=[],notes=[],bad_journal_lines=[]))
        self.assertEqual(out["old_carbon_T6"]["T6"]["low_pi"]["sigma_share"],0)
        self.assertIn("T6",out["targets"]["C"])
        for d in (out["old_carbon_T6"],out["runs"]["4001"],out["targets"]["C"]):
            self.assertEqual(len(d["inner_protons_MeV"]),13)
        self.assertNotIn("inner_protons_MeV",out["runs"]["4101"])
        self.assertEqual(out["targets"]["H"]["inner_protons_MeV"],{})
        self.assertEqual((self.d/"old-reference/FinalEvents.dat").stat().st_atime,1000000000)
        self.assertEqual((self.pilot_dir/"gen/3001/FinalEvents.dat").stat().st_atime,1000000000)
        self.assertEqual(out["pilot_gate"]["selected_step_GeV"],0.1)
        self.assertEqual((self.pilot_dir/"gen/3001/gibuu.log").stat().st_atime,1000000000)
        resources = [json.loads(l) for l in (self.pw/"wave_resources.jsonl").read_text().splitlines() if l]
        self.assertEqual(len(resources),15)
        self.assertEqual(len(resources[1]["tasks"]),16)
        self.assertEqual(len(resources[11]["tasks"]),40)
        self.assertEqual(len(resources[13]["tasks"]),40)
        self.assertEqual(resources[12]["first"],"4141")
        self.assertEqual(resources[-1]["stage"],"final")
        self.assertTrue(all(r["ok"] and not r["node_work_remaining"] for r in resources))
        self.assertTrue(all(m["events_copied"] for r in resources if r["stage"]=="after"
                            for m in r["tasks"].values()))
        self.assertIn(b"MemTotal:",r.stdout)
        start = json.loads((self.pw/"pilot_gate.json").read_text())
        self.assertAlmostEqual(start["runs"]["3001"]["T7"]["signed_below20"][-1]["sum_w"],-.008)
        self.assertAlmostEqual(out["targets"]["C"]["windows"]["all"]["sum_w"],3.5)
        self.assertEqual(out["runs"]["4001"]["T4"]["negative_events"],1)
        self.assertEqual(out["runs"]["4001"]["T1"]["log"]["NOTICE"]["lines"],2)
        self.assertNotEqual(self.fetch("RUNNING").returncode,0)
        for record in ("42|gibuuchprod|CANCELLED by 7\n42|gibuuchprod|RUNNING",
                       "42|gibuuchprod|CANCELLED by 7extra","17|gibuuchprod|COMPLETED",
                       "42|wrong-job|COMPLETED","42|gibuuchprod|COMPLETED\n"):
            blocked = self.fetch(RECORD=record)
            self.assertEqual(blocked.returncode,3)
            self.assertNotIn(b"== FILE",blocked.stdout)
        r = self.fetch()
        self.assertEqual(r.returncode,0,(r.stdout[-300:],r.stderr[-700:]))
        self.assertIn(b"== FILE production.json",r.stdout)

        # Read the same invented files again after planting independent faults.
        # Grids for this diagnostic-only test are regenerated in a local fixture.
        grids = self.d/"grids"
        grids.mkdir()
        flux.write_grids(grids)
        data = ready(production.settings())
        gen = self.pw/"gen"
        events = gen/"4001/FinalEvents.dat"
        old_root = self.d/"old"
        old_root.mkdir()
        old = old_root/"FinalEvents.dat"
        source = flux.source()
        conditional_scale = math.fsum(w for _,_,w in source)/math.fsum(w for a,b,w in source if b <= 200)
        with old.open("w") as stream:
            for line in events.read_text().splitlines():
                fields = line.split()
                if float(fields[14]) < 20:
                    fields[4] = str(float(fields[4])*conditional_scale)
                    print(" ".join(fields),file=stream)
        old_manifest = self.d/"old.sha256"
        old_manifest.write_text(f"{diag.digest(old)}  FinalEvents.dat\n")
        old_flux = self.d/"flux_phi_t.json"
        comparison = self.d/"compare.json"
        proc = subprocess.run([sys.executable,"-B",str(self.d/"compare_carbon.py"),
            "--old-root",str(old_root),"--old-manifest",str(old_manifest),
            "--old-manifest-sha256",diag.digest(old_manifest),"--old-flux",str(old_flux),
            "--old-flux-sha256",diag.digest(old_flux),"--production-root",str(self.pw),
            "--production-json-sha256",diag.digest(self.pw/"production.json"),
            "--grids",str(grids),"--out",str(comparison)],capture_output=True,timeout=25)
        self.assertEqual(proc.returncode,0,proc.stderr)
        cells = json.loads(comparison.read_text())["cells"]
        filled = [v for v in cells.values() if v["new"]["muons"]]
        self.assertEqual(len(filled),1)
        self.assertAlmostEqual(filled[0]["new_over_old"],1)
        original = events.read_text()
        lines = [line.split() for line in original.splitlines()]
        for fields in lines:
            fields[4] = str(abs(float(fields[4])))
        events.write_text("".join(" ".join(fields)+"\n" for fields in lines))
        out = diag.report(self.pw,grids,data)
        self.assertTrue(out["stop_use"])
        self.assertEqual(out["C_runs_without_negative_weights"],[4001])
        other = gen/"4002/FinalEvents.dat"
        shutil.copyfile(other,events)
        out = diag.report(self.pw,grids,data)
        self.assertTrue(out["stop_use"])
        self.assertTrue(any("duplicate events" in f for f in out["faults"]))
        events.unlink()
        (gen/"4001").rename(gen/"4999")
        out = diag.report(self.pw,grids,data)
        self.assertTrue(out["stop_use"])
        self.assertIn("missing or unexpected task directory",out["faults"])
        self.assertIn("incomplete target samples",out["faults"])
        self.assertNotEqual(self.fetch().returncode,0)

    def test_pilot_gate_rejects_before_any_event(self):
        for fault in ("negative-energy","negative-channel","negative-share","different-weight","negative-run",
                      "two-qe","three-2p2h","zero-pion","long-log","invalid-date","digest","missing"):
            self.plant_pilot(fault)
            self.payload = build.render(self.d)["submit_remote.sh"]
            self.start()
            carbon = self.pilot_dir/"gen/3001/FinalEvents.dat"
            if fault == "digest":
                with carbon.open("a") as stream:
                    stream.write("# changed\n")
            if fault == "missing":
                carbon.unlink()
            r = self.job()
            self.assertEqual(r.returncode,5,(fault,r.stdout[-700:],r.stderr[-800:]))
            gate = json.loads((self.pw/"pilot_gate.json").read_text())
            self.assertFalse(gate["ok"])
            bad_file = carbon.with_name("gibuu.log") if fault in ("long-log","invalid-date") else carbon
            self.assertIn(str(bad_file),[x["path"] for x in gate["faults"]])
            self.assertFalse(list((self.pw/"gen").iterdir()))
            self.assertNotIn(b" exit=",r.stdout)
            self.assertFalse((self.pw/"production.json").exists())
            self.assertIn(b"== FILE pilot_gate.json",self.fetch("FAILED").stdout)
            shutil.rmtree(self.scratch)
            self.scratch.mkdir()
            (self.d/"calls").unlink()

    def test_failed_task_still_gets_terminal_diagnostics(self):
        self.start()
        job = self.job("failed")
        self.assertEqual(job.returncode,4,(job.stdout[-600:],job.stderr[-800:]))
        output = json.loads((self.pw/"production.json").read_text())
        self.assertTrue(output["stop_use"])
        self.assertFalse(output["runs"]["4001"]["T1"]["events_present"])
        self.assertEqual(output["runs"]["4001"]["T1"]["log"]["FATAL"]["texts"],{"ERROR opening":1})
        self.assertTrue(output["runs"]["4180"]["T1"]["ok"])
        fetch = self.fetch("FAILED")
        self.assertEqual(fetch.returncode,3)
        self.assertIn(b"== FILE production.json",fetch.stdout)

    def test_login_refuses_missing_decision_and_conflicts(self):
        r = self.shell(self.unsigned,"submit")
        self.assertIn(b"pilot decision or resource checks",r.stdout)
        self.assertFalse(self.calls())
        for env in [dict(QUEUE="7 gibuuchprod RUNNING"),dict(QUEUE="7 gibuuch PENDING"),
                    dict(RECENT="7|cov2dtest|RUNNING|0"),dict(RECENT="7|gibuuchprod|COMPLETED|1"),
                    dict(BALANCE="2.99"),dict(SPACE="10"),dict(SBATCH_ACCOUNT="wrong"),
                    dict(SLURM_JOB_ID="8")]:
            self.assertEqual(self.submit(**env).returncode,2,env)
        self.assertFalse(self.calls())

    def test_held_drift_and_single_submission(self):
        r = self.submit(FIELD=HELD.replace("Requeue=0","Requeue=1"))
        self.assertEqual(r.returncode,2)
        self.assertIn("cancel 42",self.calls())
        self.assertNotIn("release",self.calls())
        self.assertTrue((self.scratch/".gibuuchprod-registered-2/path").exists())
        self.assertIn(b"already reserved",self.submit().stdout)
        self.assertEqual(self.calls().count("/sbatch"),1)

    def test_regular_queue_name(self):
        self.assertEqual(HELD.count("QOS=regular_1 "),1)
        for name,good in (("regular_1",True),("regular",True),("regular_0",False),("regular_11",False),
                          ("debug",False),("premium",False),("xregular",False),("",False)):
            with self.subTest(name=name):
                r = self.submit(FIELD=HELD.replace("QOS=regular_1 ",f"QOS={name} "))
                self.assertEqual(r.returncode,0 if good else 2,r.stdout)
                self.assertEqual("release 42" in self.calls(),good)
                self.assertEqual("cancel 42" in self.calls(),not good)
                self.reset_submission()

    def test_first_reservation_does_not_block_and_stays(self):
        first = self.scratch/".gibuuchprod-registered"
        first.mkdir()
        (first/"path").write_text("first")
        self.assertEqual(self.submit().returncode,0)
        self.assertEqual((first/"path").read_text(),"first")
        self.assertIn(b"already reserved",self.submit().stdout)

    def test_held_identity_mismatch_cannot_release_or_cancel(self):
        for changed in (dict(ID="malformed"),dict(COMMAND="/invented/other.sh"),dict(WORKDIR="/invented/other")):
            report = self.submit(**changed)
            self.assertEqual(report.returncode,2)
            self.assertIn(b"SUBMISSION UNCERTAIN",report.stdout)
            self.assertNotIn("cancel ",self.calls())
            self.assertNotIn("release ",self.calls())
            self.assertTrue((self.scratch/".gibuuchprod-registered-2/path").is_file())
            self.reset_submission()
        self.assertEqual(self.submit(FEATURE="gpu").returncode,2)
        self.assertIn("cancel 42",self.calls())
        self.assertNotIn("release ",self.calls())

    def reset_submission(self):
        shutil.rmtree(self.scratch)
        self.scratch.mkdir()
        (self.d/"calls").unlink()

    def test_sent_manifest_collision_preserves_existing_bytes(self):
        earlier = self.d/"earlier"
        earlier.write_text("prior content")
        for kind in ("file","link"):
            with self.subTest(kind=kind):
                result = self.submit(COLLISION=kind,EARLIER=str(earlier))
                self.assertEqual(result.returncode,2,(result.stdout,result.stderr))
                self.assertIn(b"sent manifest already exists",result.stdout)
                folder, = self.scratch.glob("gibuuchprod-*")
                manifest = folder/"sent.sha256"
                self.assertEqual(manifest.is_symlink(),kind=="link")
                self.assertEqual(manifest.read_text(),"prior content" if kind=="link" else "preserve")
                self.assertEqual(earlier.read_text(),"prior content")
                self.assertFalse(self.calls())
                self.assertFalse((self.scratch/".gibuuchprod-registered-2").exists())
                shutil.rmtree(folder)

    def test_preexisting_output_is_preserved(self):
        self.start()
        original = self.d/"earlier-file"
        original.write_text("preserve")
        (self.pw/"preflight.sha256").symlink_to(original)
        (self.pw/"products.sha256").write_text("also preserve")
        result = self.job()
        self.assertEqual(result.returncode,2)
        self.assertIn(b"existing job output",result.stdout)
        self.assertEqual(original.read_text(),"preserve")
        self.assertEqual((self.pw/"products.sha256").read_text(),"also preserve")
        self.assertFalse(list((self.pw/"gen").iterdir()))

    def test_task_output_collision_before_wave(self):
        self.start()
        old = self.d/"do-not-change"
        old.write_text("keep")
        # Plant after creation of the task tree and before its first wave.
        job = self.pw/"job.sh"
        source = job.read_text().replace("|| stop preflight",
            f'|| stop preflight\nln -s "{old}" gen/4001/gibuu.log || stop test-fixture',1)
        job.write_text(source)
        manifest = self.pw/"sent.sha256"
        entries = [f"{diag.digest(job)}  job.sh" if l.endswith("  job.sh") else l
                   for l in manifest.read_text().splitlines()]
        manifest.write_text("\n".join(entries)+"\n")
        self.pin = diag.digest(manifest)
        r = self.job()
        self.assertEqual(r.returncode,2,(r.stdout[-300:],r.stderr[-300:]))
        self.assertIn(b"existing output for task 4001",r.stdout)
        self.assertEqual(old.read_text(),"keep")
        self.assertFalse((self.pw/"gen/4002/FinalEvents.dat").exists())

    def test_wave_checks_free_space_and_memory(self):
        for env,available in (({"ROOM":"1"},"node_KiB"), ({"TARGET_ROOM":"1"},"target_KiB"),
                              ({"SPACE":"1"},"target_KiB"), ({},"memory_KiB")):
            with self.subTest(available=available,env=env):
                self.start()
                if not env:
                    (self.d/"meminfo").write_text("MemTotal: 526000000 kB\nMemAvailable: 1 kB\n")
                r = self.job(**env)
                self.assertEqual(r.returncode,6,(r.stdout[-400:],r.stderr[-400:]))
                data = [json.loads(l) for l in (self.pw/"wave_resources.jsonl").read_text().splitlines() if l]
                self.assertEqual(len(data),1)
                self.assertEqual(data[0]["available"][available],1)
                self.assertFalse(data[0]["ok"])
                self.assertFalse((self.pw/"gen/4001/FinalEvents.dat").exists())
                self.reset_submission()

    def adapt_job(self, old, new):
        job = self.pw/"job.sh"
        text = job.read_text()
        self.assertIn(old,text)
        job.write_text(text.replace(old,new,1))
        manifest = self.pw/"sent.sha256"
        entries = [f"{diag.digest(job)}  job.sh" if l.endswith("  job.sh") else l
                   for l in manifest.read_text().splitlines()]
        manifest.write_text("\n".join(entries)+"\n")
        self.pin = diag.digest(manifest)

    def test_one_hydrogen_wave_of_eighty_refused(self):
        path = self.d/"settings.json"
        raw = path.read_text()
        cfg = json.loads(raw)
        cfg["production"]["targets"]["H"]["parallel"] = 80
        path.write_text(json.dumps(cfg))
        with self.assertRaisesRegex(ValueError,"production schedule"):
            production.settings(self.d)
        payload = build.render(self.d)["submit_remote.sh"]
        result = self.shell(payload,"submit")
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b"production schedule",result.stderr)
        self.assertFalse(self.calls())

    def test_combined_memory_requirement(self):
        self.start()
        (self.d/"meminfo").write_text("MemTotal: 526000000 kB\nMemAvailable: 3145728 kB\n")
        r = self.job()
        self.assertEqual(r.returncode,6)
        before, = [json.loads(l) for l in (self.pw/"wave_resources.jsonl").read_text().splitlines() if l]
        need, have = before["required"],before["available"]
        self.assertLessEqual(max(need["rss_KiB"],need["node_KiB"]),have["memory_KiB"])
        self.assertLess(have["memory_KiB"],need["memory_KiB"])
        self.assertFalse((self.pw/"gen/4001/FinalEvents.dat").exists())

    def test_second_hydrogen_wave_refuses_and_keeps_first(self):
        self.start()
        needle = '  node=$(free_kib "$L")'
        self.adapt_job(needle,
            '  if [ "$first" = 4141 ]; then printf "MemTotal: 526000000 kB\\nMemAvailable: 1 kB\\n" >| "'
            +str(self.d/"meminfo")+'"; fi\n'+needle)
        r = self.job()
        self.assertEqual(r.returncode,6,(r.stdout[-400:],r.stderr[-400:]))
        before = [json.loads(l) for l in (self.pw/"wave_resources.jsonl").read_text().splitlines() if l][-1]
        self.assertEqual((before["stage"],before["target"],before["first"]),("before","H","4141"))
        self.assertFalse(before["ok"])
        self.assertTrue(all((self.pw/f"gen/{i}/FinalEvents.dat").stat().st_size > 0 for i in range(4101,4141)))
        self.assertFalse((self.pw/"gen/4141/FinalEvents.dat").exists())

    def test_uncleared_task_files_are_recorded(self):
        # 4001 in the first wave and 4180 in the last one leave their folders on the node.
        self.start()
        self.adapt_job('  rm -rf -- "$w" ||','  [ "$n" = 4001 ] || [ "$n" = 4180 ] || rm -rf -- "$w" ||')
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        out = json.loads((self.pw/"production.json").read_text())
        self.assertFalse(out["stop_use"])
        left = out["recorded"]["node_work_remaining"]
        self.assertEqual((left[0]["first"],left[0]["tasks"]),("4017",["4001"]))
        self.assertEqual((left[-1]["stage"],left[-1]["tasks"]),("final",["4001","4180"]))

    def test_runs_without_a_reading(self):
        # 4002: no time and memory. The run is good, and the sample stays usable.
        # 4003: no exit code. The run counts as failed, the job goes on, the sample isn't used.
        # "cat": the same when the copy of its events breaks off after a part.
        needles = '  read -r rss elapsed < "$w/task-time" ||','  echo "$rc" > "$dest/rc" || return 2'
        for lost in ("time","code","cat"):
            with self.subTest(lost=lost):
                self.start()
                needle = needles[lost=="code"]
                if lost == "cat":
                    (self.bin/"cat").write_text('#!/bin/bash\nf="${@: -1}"\ncase "$f" in */ch*/4003/FinalEvents.dat) head -c 1000 "$f"; exit 1;; esac\nexec /bin/cat "$@"\n')
                    (self.bin/"cat").chmod(0o700)
                else: self.adapt_job(needle,('  [ "$n" != 4002 ] || rm "$w/task-time"\n'+needle) if lost=="time"
                               else '  [ "$n" = 4003 ] || echo "$rc" > "$dest/rc" || return 2')
                r = self.job()
                out = json.loads((self.pw/"production.json").read_text())
                task, = out["recorded"]["runs_without_reading"]
                self.assertEqual(len(self.journal()),15)
                self.assertTrue((self.pw/"gen/4180/FinalEvents.dat").exists())
                if lost == "time":
                    self.assertEqual((r.returncode,task["task"],out["stop_use"],out["faults"]),(0,"4002",False,[]))
                    self.assertEqual(task["unreadable"],["peak_KiB","seconds"])
                else:
                    if lost == "cat":
                        self.assertEqual((self.pw/"gen/4003/FinalEvents.dat").stat().st_size,1000)
                    self.assertEqual((r.returncode,task["task"],out["stop_use"]),(4,"4003",True))
                    self.assertTrue(any(f.startswith("4003:") and "rc" in f for f in out["faults"]),out["faults"])
                    self.assertEqual(out["CH"],{})
                self.reset_submission()

    def test_room_is_asked_three_times(self):
        # lfs quota fails a given number of times before the wave 4017.
        (self.bin/"sleep").write_text('#!/bin/bash\n[ "$1" != 20 ] || { echo "waited 20" >> "$CALLS"; exit 0; }\nexec /bin/sleep "$@"\n')
        (self.bin/"sleep").chmod(0o700)
        needle = "  for try in 1 2 3; do\n"
        for failures in (2,3):
            with self.subTest(failures=failures):
                self.start()
                self.adapt_job(needle,needle+f'    export SPACE=; [ "$first" = 4017 ] && [ "$try" -le {failures} ] && export SPACE=x\n')
                r = self.job()
                self.assertEqual(self.calls().count("waited 20"),2)
                notes = [x for x in self.journal() if x["stage"]=="note"]
                self.assertEqual([(x["first"],x["reason"][-5:]) for x in notes],[("4017",f"try {i+1}") for i in range(failures)])
                if failures == 2:
                    self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
                    out = json.loads((self.pw/"production.json").read_text())
                    self.assertEqual(len(out["recorded"]["notes"]),2)
                    self.assertFalse(out["stop_use"])
                else:
                    self.assertEqual(r.returncode,6)
                    self.assertIn(b"cannot read free memory or space for wave 4017",r.stdout)
                    self.assertFalse((self.pw/"gen/4017/FinalEvents.dat").exists())
                self.reset_submission()

    def test_failed_report_on_packed_files_is_recorded(self):
        self.start()
        self.adapt_job('inputs.py packed "$IN"','inputs.py packed "$IN-absent/x"')
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        out = json.loads((self.pw/"production.json").read_text())
        self.assertEqual([x["reason"] for x in out["recorded"]["notes"]],["report on the packed input files failed"])
        self.assertFalse(out["stop_use"])

    def observe(self, *values):
        """Replace what the job measured, as (task, variable, value)."""
        needle = "  printf '%s %s %s %s\\n' \"${rss:--}\" \"$peak\" \"${kept:--}\" \"${elapsed:--}\""
        self.adapt_job(needle,"".join(f'  if [ "$n" = {n} ]; then {k}={v}; fi\n' for n,k,v in values)+needle)

    def journal(self):
        return [json.loads(l) for l in (self.pw/"wave_resources.jsonl").read_text().splitlines() if l]

    def test_above_estimate_is_recorded_and_never_stops(self):
        estimates = production.settings(self.d)["production"]["estimates"]
        keys = dict(rss="peak_KiB",peak="node_KiB",kept="retained_KiB")
        # One run above each estimate, in a middle carbon wave and in the last wave.
        # In the last wave the memory is so large that no further wave would fit.
        self.start()
        self.observe(*((first+i,k,estimates[f"{t}_{name}"]["estimate"]+1) for t,first in (("C",4017),("H",4141))
                       for i,(k,name) in enumerate(keys.items())),(4145,"rss",10**9))
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        out = json.loads((self.pw/"production.json").read_text())
        self.assertFalse(out["stop_use"])
        above = out["recorded"]["above_estimate"]
        self.assertEqual([(w["target"],w["what"],w["runs"]) for w in above],
                         [("C","peak_KiB",["4017"]),("C","node_KiB",["4018"]),("C","retained_KiB",["4019"]),
                          ("H","peak_KiB",["4141","4145"]),("H","node_KiB",["4142"]),("H","retained_KiB",["4143"])])
        self.assertEqual([w["largest"]-w["estimate"] for w in above if w["largest"] != 10**9],[1]*5)
        records = self.journal()
        self.assertEqual(len(records),15)
        before = {r["first"]:r["required"] for r in records if r["stage"]=="before"}
        for name,key in (("peak_KiB","rss_KiB"),("node_KiB","node_KiB"),("retained_KiB","target_KiB")):
            c,h = (estimates[f"{t}_{name}"]["estimate"] for t in "CH")
            self.assertEqual([before[n][key] for n in ("4001","4017","4033","4065","4101","4141")],
                             [32*c,32*c,32*(c+1),32*(c+1),80*h,80*h])

    def test_measured_memory_stops_a_wave_that_does_not_fit(self):
        self.start()
        # The kept size can't be read for the same run: its memory still counts.
        self.observe((4017,"rss",2*10**7),(4017,"kept",""))
        r = self.job()
        self.assertEqual(r.returncode,6)
        self.assertIn(b"next wave 4033 does not fit",r.stdout)
        after,before = self.journal()[-2:]
        self.assertTrue(after["ok"])
        self.assertEqual(after["tasks"]["4017"]["unreadable"],["retained_KiB"])
        self.assertEqual(before["required"]["rss_KiB"],64*10**7)
        self.assertFalse(before["ok"])
        self.assertTrue((self.pw/"gen/4032/FinalEvents.dat").exists())
        self.assertFalse((self.pw/"gen/4033/FinalEvents.dat").exists())

    def test_missing_copy_stops(self):
        # Also in the last wave, and when the journal can't be written there.
        needle = '  echo "$rc" > "$dest/rc" || return 2'
        for run,first,journal in ((4002,4001,True),(4142,4141,False)):
            with self.subTest(run=run):
                self.start()
                self.adapt_job(needle,f'  if [ "$n" = {run} ]; then rm "$dest/FinalEvents.dat"; fi\n'+needle)
                if not journal:
                    self.adapt_job("  pids=()\n",'  [ "$first" != 4141 ] || exec 3> /dev/full\n  pids=()\n')
                r = self.job()
                self.assertEqual(r.returncode,6)
                self.assertIn(f"wave {first}: the copy of a successful run is missing".encode(),r.stdout)
                if journal:
                    self.assertEqual(self.journal()[-1]["missing_successful_copies"],["4002"])
                    self.assertFalse((self.pw/"gen/4017/FinalEvents.dat").exists())
                self.reset_submission()

    def test_journal_that_cannot_be_written_stops_nothing(self):
        self.start()
        self.adapt_job("  pids=()\n",'  [ "$first" != 4141 ] || exec 3> /dev/full\n  pids=()\n')
        self.observe((4150,"rss",10**9))
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        self.assertIn(b"JOURNAL not written",r.stderr)
        out = json.loads((self.pw/"production.json").read_text())
        self.assertFalse(out["stop_use"])
        self.assertEqual([w["runs"] for w in out["recorded"]["above_estimate"]],[["4150"]])

    def test_failing_record_leaves_the_judgment(self):
        self.start()
        self.adapt_job('python3 -B diagnostics.py "$L"',"python3 -B -c 'import sys,wave_resources,diagnostics; "
                       "wave_resources.recorded=lambda d: 1/0; sys.exit(diagnostics.main())' \"$L\"")
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        out = json.loads((self.pw/"production.json").read_text())
        self.assertEqual(out["recorded"],dict(error="ZeroDivisionError: division by zero"))
        self.assertFalse(out["stop_use"])
        self.assertEqual(len(out["CH"]),206)

    def test_unreadable_node_folder_keeps_the_decision_on_copies(self):
        # The lookup of left task folders fails after every wave, with and without a missing copy.
        call = 'python3 -B wave_resources.py after '
        fault = ("python3 -B -c 'import sys,wave_resources as w\ndef bad(*a): raise OSError(\"invented\")\n"
                 "w.remaining_work=bad\nsys.exit(w.main())' after ")
        for lost in (False,True):
            with self.subTest(lost=lost):
                self.start()
                self.adapt_job(call,fault)
                if lost:
                    needle = '  echo "$rc" > "$dest/rc" || return 2'
                    self.adapt_job(needle,'  if [ "$n" = 4142 ]; then rm "$dest/FinalEvents.dat"; fi\n'+needle)
                r = self.job()
                if lost:
                    self.assertEqual(r.returncode,6)
                    last = self.journal()[-1]
                    self.assertEqual(last["missing_successful_copies"],["4142"])
                    self.assertIn("invented",last["node_work_error"])
                else:
                    self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
                    out = json.loads((self.pw/"production.json").read_text())
                    self.assertFalse(out["stop_use"])
                    self.assertEqual([x["first"] for x in out["recorded"]["notes"]],
                                     ["4001","4017","4033","4049","4065","4101","4141"])
                self.reset_submission()

    def test_bad_journal_lines(self):
        # A broken line and a number that JSON can't hold, before the second and third wave.
        self.start()
        self.observe((4001,"rss",70000),(4170,"kept",""))
        needle = "  for try in 1 2 3; do\n"
        self.adapt_job(needle,"""  [ "$first" != 4017 ] || printf '{"stage":"note","targ' >&3
  [ "$first" != 4033 ] || printf '{"stage":"note","target":"C","first":"4033","reason":1e999}' >&3
  [ "$first" != 4049 ] || note C 4049 "a good note"
"""+needle)
        r = self.job()
        self.assertEqual(r.returncode,0,(r.stdout[-400:],r.stderr[-400:]))
        out = json.loads((self.pw/"production.json").read_text())
        self.assertFalse(out["stop_use"])
        rec = out["recorded"]
        self.assertEqual([x["text"][:16] for x in rec["bad_journal_lines"]],['{"stage":"note",']*2)
        self.assertEqual([x["reason"] for x in rec["notes"]],["a good note"])
        self.assertEqual([x["runs"] for x in rec["above_estimate"]],[["4001"]])
        self.assertEqual(rec["runs_without_reading"],[dict(task="4170",unreadable=["retained_KiB"])])
        rows = []
        for text in (self.pw/"wave_resources.jsonl").read_text().splitlines():
            if '"stage": "before"' in text:
                rows.append(json.loads(text)["required"]["rss_KiB"])
        self.assertEqual(rows[1:5],[32*70000]*4)

    def test_waiting_is_limited_in_the_whole_job(self):
        # One failed answer before every wave: six waits, and the seventh failure stops the job.
        (self.bin/"sleep").write_text('#!/bin/bash\n[ "$1" != 20 ] || { echo "waited 20" >> "$CALLS"; exit 0; }\nexec /bin/sleep "$@"\n')
        (self.bin/"sleep").chmod(0o700)
        self.start()
        needle = "  for try in 1 2 3; do\n"
        self.adapt_job(needle,needle+'    export SPACE=; [ "$try" = 1 ] && export SPACE=x\n')
        r = self.job()
        self.assertEqual(r.returncode,6)
        self.assertEqual(self.calls().count("waited 20"),6)
        self.assertIn(b"cannot read free memory or space for wave 4141",r.stdout)

    def test_simultaneous_submissions(self):
        def launch(job):
            body = self.payload.replace(b"$(date -u +%Y%m%dT%H%M%SZ)",f"20270101T0000{job}Z".encode())
            return self.shell(body,"submit",ID=str(job),FIELD=HELD.replace("Id=42",f"Id={job}"))
        with ThreadPoolExecutor(2) as pool:
            a,b = pool.map(launch,[42,43])
        self.assertEqual(sorted([a.returncode,b.returncode]),[0,2])
        self.assertEqual(self.calls().count("/sbatch"),1)
        self.assertEqual(self.calls().count("release "),1)

    def test_sent_drift_stops_before_wave(self):
        self.start()
        (self.pw/"flux_phi_t.json").write_text("changed")
        r = self.job()
        self.assertEqual(r.returncode,2)
        self.assertIn(b"STOP sent files",r.stdout)
        self.assertFalse(list((self.pw/"gen").iterdir()))


if __name__ == "__main__":
    os.chdir(ROOT)
    unittest.main(verbosity=2)
