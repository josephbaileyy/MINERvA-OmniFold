"""One immutable schedule per signed bundle. Pilot measurements live in settings.json."""
from pathlib import Path
import hashlib
import json
import math
import re
import sys

from hc_flux import require

HERE = Path(__file__).resolve().parent
WINDOW_READING_SHA256 = "f9c3d2e47f58f6444e978fbc166266eb2cde8c75db4fd151d019ae7fbe034e88"
LIMITS_SHA256 = '88d1341eb10cdc507d206e01ea7354b386ce840c88e0a0f60a1247b80c82fc80'


def settings(folder=HERE):
    data = json.loads((folder/"settings.json").read_text())
    require(data["schema"] == "gibuu-ch-production/1", "settings schema")
    targets = data["production"]["targets"]
    require(list(targets) == ["C", "H"], "target order")
    layout = [(t["first"], t["last"], t["ensembles"], t["parallel"], t["threads"], t["timeout_s"])
              for t in targets.values()]
    require(layout == [(4001, 4080, 4000, 16, 16, 840), (4101, 4180, 48000, 40, 1, 240)],
            "production schedule")
    seeds = [seed(data, n) for n in run_ids(data)]
    require(len(set(seeds)) == 160 and not set(seeds) & set(data["pilot"]["tasks"].values()),
            "duplicate or pilot seed")
    require(data["production"]["seed"] == {"factor": 7919, "offset": 12345}, "seed rule")
    require("limits" not in data["production"], "fixed limits belong in limits.json")
    raw = (folder/"limits.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == LIMITS_SHA256, "fixed acceptance limits changed")
    data["production"]["limits"] = json.loads(raw)
    require(data["production"]["site"] == dict(job="gibuuchprod", account="m5425", qos="regular"),
            "production site")
    return data


def target(data, n):
    for name, spec in data["production"]["targets"].items():
        if spec["first"] <= n <= spec["last"]:
            return name, spec
    raise ValueError(f"unexpected task number {n}")


def run_ids(data):
    return [n for spec in data["production"]["targets"].values()
            for n in range(spec["first"], spec["last"]+1)]


def waves(data):
    for spec in data["production"]["targets"].values():
        for first in range(spec["first"], spec["last"]+1, spec["parallel"]):
            yield spec, range(first, first+spec["parallel"])


def seed(data, n):
    rule = data["production"]["seed"]
    return rule["factor"]*n+rule["offset"]


def step(data):
    selected = data["pilot"]["selected_step_GeV"]
    require(selected == "fine, if step 1 passes", "pilot choice must be fine, if step 1 passes")
    return 1


def resources(data):
    p = data["pilot"]
    step(data)
    for key in ("result_sha256", "judgment_sha256", "window_reading_sha256"):
        require(isinstance(p[key], str) and re.fullmatch(r"[0-9a-f]{64}", p[key]), f"missing pilot {key}")
    require(p["judgment_sha256"] == "51dd1f3f79bfd3d6b8f067355be9d4b1f9011d6bdbb6b0d002d9533cb91252df",
            "pilot judgment does not match the bound conditional decision")
    require(p["window_reading_sha256"] == WINDOW_READING_SHA256,
            "window reading pin does not match the recorded receipt")
    fine = p["fine_input"]
    require(Path(fine["folder"]).is_absolute() and list(fine["runs"]) == ["3001","3101"]
            and [r["target"] for r in fine["runs"].values()] == ["C","H"]
            and all(re.fullmatch(r"[0-9a-f]{64}",r[k]) for r in fine["runs"].values() for k in ("sha256","log_sha256")),
            "fine pilot input settings")
    card = data["production"]["card"]
    require(type(card["numTimeSteps"]) is int and card["numTimeSteps"] > 0
            and math.isfinite(card["delta_T"]) and card["delta_T"] > 0, "simulation time settings")
    cap = data["production"]["limits"]
    measurements = p["measurements"]
    estimates = data["production"]["estimates"]

    def positive(v):
        return type(v) in (int,float) and math.isfinite(v) and v > 0

    require(set(measurements) == {"C_seconds","H_seconds","input_KiB"}
            and all(positive(v) for v in measurements.values()), "missing measured pilot resources")
    expected_keys = {"overhead_seconds"} | {f"{t}_{key}" for t in ("C","H")
                                            for key in ("peak_KiB","node_KiB","retained_KiB")}
    require(set(estimates) == expected_keys
            and all(positive(q["estimate"]) and q["basis"].strip() for q in estimates.values()),
            "missing labeled resource estimate")
    overhead = estimates["overhead_seconds"]["estimate"]
    require(2*overhead <= cap["overhead_s"], "twice the overhead estimate exceeds the overhead budget")
    task_seconds, scratch = 0, measurements["input_KiB"]
    for name,t in data["production"]["targets"].items():
        n = t["last"]-t["first"]+1
        sec = measurements[f"{name}_seconds"]
        require(2*sec <= t["timeout_s"], f"twice the {name} upper bound exceeds the wave limit")
        task_seconds += (n//t["parallel"])*sec
        scratch += n*estimates[f"{name}_retained_KiB"]["estimate"]
    total = task_seconds+overhead
    worst = sum(spec["timeout_s"] for spec,_ in waves(data))+cap["overhead_s"]
    require(worst <= cap["wall_s"], "wave limits and overhead exceed the allocation")
    require(2*total <= cap["wall_s"], "twice the expected runtime exceeds the allocation")
    return dict(task_seconds=task_seconds, expected_seconds=total, maximum_seconds=worst,
                scratch_KiB=math.ceil(2*scratch))


def wave_budget(data, name, measured=None):
    """Twice the larger of the estimate and the largest value measured so far on this target."""
    t = data["production"]["targets"][name]
    each = {k:max(data["production"]["estimates"][f"{name}_{k}"]["estimate"],(measured or {}).get(k,0))
            for k in ("peak_KiB","node_KiB","retained_KiB")}
    memory = math.ceil(2*t["parallel"]*each["peak_KiB"])
    node = math.ceil(2*t["parallel"]*each["node_KiB"])
    return dict(memory_KiB=memory+node, rss_KiB=memory, node_KiB=node,
                target_KiB=math.ceil(2*t["parallel"]*each["retained_KiB"]))


def directory_ids(root, data):
    actual = sorted(p.name for p in root.iterdir())
    require(actual == [str(n) for n in run_ids(data)], "missing or unexpected task directory")
    require(all(p.is_dir() and not p.is_symlink() for p in root.iterdir()), "nonplain task directory")


def main():
    cmd, = sys.argv[1:]
    data = settings()
    needs = resources(data)
    if cmd == "waves":
        for spec, names in waves(data):
            print(target(data,names[0])[0], spec["timeout_s"], spec["threads"], *names)
    elif cmd in ("room-C","room-H"):
        budget = wave_budget(data,cmd[-1])
        print(budget["node_KiB"],budget["memory_KiB"],budget["target_KiB"])
    elif cmd == "ready":
        print(needs["scratch_KiB"])
    else:
        raise ValueError(cmd)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"STOP {exc}")
