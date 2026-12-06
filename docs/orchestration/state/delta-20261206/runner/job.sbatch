#!/bin/bash
#SBATCH --account=bhvk-delta-cpu
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=1900M   # billing = max(1000/cpu, 512/GB): 1900M -> 950 < 1000, so 1 core (director's choice A, 12-06); pilot MaxRSS 0.55 GiB
# --array, --time, --job-name and --output come from delta_launch.sh's sbatch line.
# args: <RUN> <LISTFILE>
exec bash "$1/task.sh" "$1" "$2"
