#!/usr/bin/env bash
set -euo pipefail

dir="tests/radarRange/transmit1W"

filenames=(
	24p525MHZ_ext38DB_rcs10DBSM
	24p525MHZ_ext38DB_rcs30DBSM
	24p525MHZ_ext38DB_rcs55DBSM
	24p525MHZ_ext45DB_rcs10DBSM
	24p525MHZ_ext45DB_rcs30DBSM
	24p525MHZ_ext45DB_rcs55DBSM
)

for filename in "${filenames[@]}"; do
  echo "Processing ${filename}..."
  python3 npy_to_csv.py \
    -d "${dir}/SNRvRange_${filename}.npy" \
    -d "${dir}/SNRvRange_${filename}_rangeKM.npy" \
    -c dB \
    -c km \
    -s "/home/jana/masters/latex/thesis/figs/ch6/SNRvRange/SNRvRange_${filename}.csv"
done
