# cov2d read-only probe (director ask 2026-12-13 ~05:22Z): squeue --all for josephrb, sacct since 05:10Z, stage0fetch submit lock state.
# No writes, no readdir, no reads under any protected path. Runs on a login node over one ssh.
unset PYTHONPATH
for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_); do unset "$v"; done
echo "probe host=$(hostname) utc=$(date -u +%FT%TZ)"
echo "== squeue --all --me -t all"; squeue --all --me -h -t all -o '%i|%j|%P|%q|%T|%r|%S|%M|%l' 2>&1; echo "== rc $?"
echo "== sacct -X -S 05:10Z"; TZ=UTC sacct -X -P -u josephrb -S 2026-12-13T05:10:00 -o JobID,JobName,State,Submit,Start,End 2>&1; echo "== rc $?"
L=/pscratch/sd/j/josephrb/ensemble-stage0fetch-submit.lock
echo "== lock $L"
if [ -L "$L" ]; then echo "lock: LINK (not followed)"
elif [ -d "$L" ]; then echo "lock: PRESENT dir mtime_epoch=$(stat -c %Y "$L") mode=$(stat -c %a "$L")"
  O=$L/owner
  if [ -L "$O" ]; then echo "owner: LINK (not followed)"
  elif [ -f "$O" ]; then echo "owner: file bytes=$(stat -c %s "$O")"; echo "owner content: [$(head -c 512 "$O" | tr '\n' ';')]"
  elif [ -e "$O" ]; then echo "owner: exists, not a regular file"
  else echo "owner: absent"; fi
elif [ -e "$L" ]; then echo "lock: exists, not a directory"
else echo "lock: ABSENT"; fi
echo "== end utc=$(date -u +%FT%TZ)"
