#!/bin/bash
#SBATCH --account=bhvk-delta-cpu
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
# --array, --time, --job-name and --output come from delta_launch.sh's sbatch line.
# args: <RUN> <LISTFILE>
exec bash "$1/task.sh" "$1" "$2"
