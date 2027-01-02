"""Record resource readings and compare each completed wave with its estimates."""
import json
import math
from pathlib import Path
import sys

from hc_flux import require
import production


def remaining_work(node, ids):
    return [str(n) for n in ids if (node/str(n)).exists() or (node/str(n)).is_symlink()]


def finish(name, ids, node, root=Path("gen")):
    data = production.settings()
    estimates = data["production"]["estimates"]
    keys = ("peak_KiB","node_KiB","retained_KiB")
    by_task = {}
    for n in ids:
        raw = (root/str(n)/"resources.txt").read_text().split()
        require(len(raw)==4,"missing or malformed task resource observation")
        rss,peak_tmp,kept,seconds = raw
        values = [int(v) for v in (rss,peak_tmp,kept)]
        elapsed = float(seconds)
        require(all(v > 0 for v in values) and math.isfinite(elapsed) and elapsed >= 0,
                "invalid task resource observation")
        folder = root/str(n)
        rc = int((folder/"rc").read_text())
        event = folder/"FinalEvents.dat"
        present = event.is_file() and not event.is_symlink() and event.stat().st_size > 0
        by_task[str(n)] = dict(zip(keys,values),seconds=elapsed,exit_code=rc,
                               events_copied=present)
    estimates_for_target = {k:estimates[f"{name}_{k}"]["estimate"] for k in keys}
    maximum = {k:max(m[k] for m in by_task.values()) for k in keys}
    over = [k for k in keys if maximum[k] > estimates_for_target[k]]
    missing = [n for n,m in by_task.items() if m["exit_code"] == 0 and not m["events_copied"]]
    leftover = remaining_work(node,ids)
    return dict(stage="after",target=name,first=ids[0],tasks=by_task,
                max_observed=maximum,per_task_estimate=estimates_for_target,above_estimate=over,
                missing_successful_copies=missing,node_work_remaining=leftover,ok=not over and not missing)


def main():
    mode,name,first,scratch,*rest = sys.argv[1:]
    node = Path(scratch)
    try:
        if mode in ("before","final"):
            data = production.settings()
            leftover = remaining_work(node,production.run_ids(data))
            if mode == "final":
                out = dict(stage=mode,node_work_remaining=leftover,ok=not leftover)
            else:
                tmp_free,memory,target,quota = map(int,rest)
                available = dict(node_KiB=tmp_free,memory_KiB=memory,target_KiB=min(target,quota))
                required = production.wave_budget(data,name)
                out = dict(stage=mode,target=name,first=first,available=available,
                           target_fs_KiB=target,target_quota_KiB=quota,required=required,
                           node_work_remaining=leftover,
                           ok=not leftover and all(available[k]>=required[k] for k in available))
        else:
            require(mode=="after","wave observation mode")
            out = finish(name,[first,*rest],node)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        out = dict(stage=mode,target=name,first=first,ok=False,error=str(exc))
    print(json.dumps(out,allow_nan=False))
    return 0 if out["ok"] else 6


if __name__ == "__main__":
    sys.exit(main())
