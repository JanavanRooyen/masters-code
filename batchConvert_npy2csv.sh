#!/usr/bin/env bash
set -euo pipefail

dir="tests/radarRange"

filenames=(
	16pt15MHZ
	24pt525MHZ
)

for filename in "${filenames[@]}"; do
  echo "Processing ${filename}..."
  python3 npy_to_csv.py \
    -d "${dir}/SNRvRange_oneWayField_${filename}.npy" \
    -d "${dir}/SNRvRange_oneWayField_${filename}_rangeKM.npy" \
    -c fieldStrength \
    -c range \
    -s "/home/jana/masters/latex/thesis/figs/ch6/data/oneWayField_${filename}.csv"
done
