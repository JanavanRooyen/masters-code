#!/usr/bin/env bash
set -euo pipefail

dir="dataStream/data/report_visualisations"

filenames=(
	dB\
	dBc
)

for filename in "${filenames[@]}"; do
  echo "Processing ${filename}..."
  python3 npy_to_csv.py \
    -d "${dir}/integration_noFilt_180s_rangeLine_${filename}.npy" \
    -d "${dir}/integration_noFilt_180s_rangeLine_${filename}_freq.npy" \
    -c dB \
    -c freq \
    -s "/home/jana/masters/latex/thesis/figs/ch8/data/integration_noFilt_180s_rangeLine_${filename}.csv"
done
