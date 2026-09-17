#!/usr/bin/env bash
set -euo pipefail

dir="dataStream/data/PSU_noiseComparisons"

filenames=(
  allBuck
  control
  impMatch
  noBuck_LM317
  noBuck_LM317_noCap
  noBuck_LM317_noCo
)

for filename in "${filenames[@]}"; do
  echo "Processing ${filename}..."
  python3 npy_to_csv.py \
    -d "${dir}/${filename}_rangeLine.npy" \
    -d "${dir}/${filename}_freqAxis.npy" \
    -c magnitude \
    -c frequency \
    -s "/home/jana/masters/latex/thesis/figs/ch8/data/${filename}_rangeLine.csv"
done
