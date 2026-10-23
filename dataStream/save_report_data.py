#!/usr/bin/env python3
"""
Export processed radar data (raw samples, range lines, RD maps) to .npy / .csv / .svg.

HOW TO RUN
----------
VS Code : edit the RUN CONFIG block below and press Run. No arguments needed.
Terminal: any argument you pass overrides the RUN CONFIG value, e.g.

    python3 save_report_data.py --list
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB
    python3 save_report_data.py -d integration_allFilt_30s -o range_dB range_dBc --source zeroDopp --dwell 30
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB --zero-pad 4 --first-return 5000
    python3 save_report_data.py -d loopBack_distance_3pt7 -o raw --name raw=loopback_raw_samples
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB --csv-dir ./tmp_csv

OUTPUT TYPES
------------
    raw        first N raw ADC samples of the first bin file
    range_dB   range line in dB
    range_dBc  range line in dBc (normalised to the value at DBC_REF_FREQ)
    rd         range-Doppler map plot saved as .svg

RANGE SOURCE (for range_dB / range_dBc)
---------------------------------------
    chirp      single chirp:   sb_mat[0]
    zeroDopp   range-Doppler:  rd_mat[N_rows // 2]  (zero-Doppler row)

FILENAME LABELS
---------------
    ZEROPAD / FSTRET (--zero-pad / --first-return) only fill the {zeroPad} and
    {firstReturn} placeholders in the filenames. They do not change processing;
    make sure they match the settings DataAnalysis actually used.
"""

# ----- Imports -----
import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

sys.path.append(str(Path.cwd()))
from utils import *  # noqa: F401,F403
from DataAnalysis import DataAnalysis


# =============================================================================
# DIRECTORIES  (change these to move where things are saved)
# =============================================================================
NPY_DIR = Path('dataStream/data/report_visualisations')   # .npy and .svg files
CSV_DIR = Path('/home/jana/masters/latex/thesis/figs/ch8/data')  # .csv files for LaTeX
NPY_TO_CSV_SCRIPT = Path('npy_to_csv.py')


# =============================================================================
# DATASETS  (add a new measurement with one line)
# =============================================================================
@dataclass(frozen=True)
class Dataset:
    timestamp: str
    sub_dir: str = 'harmonics'
    note: str = ''


DATASETS = {
    # --- Loopback ---
    'loopBack_distance_3pt7':             Dataset('2026-10-15_093328'),

    # --- Repeatability ---
    'repeatability_warmSystem':           Dataset('2026-09-14_153852', 'repeatability'),
    'repeatability_coldSystem':           Dataset('2026-09-14_165434', 'repeatability'),

    # --- Integration, no filter ---
    'integration_noFilt_15s':             Dataset('2026-10-13_113925'),
    'integration_noFilt_30s':             Dataset('2026-10-13_114001'),
    'integration_noFilt_180s':            Dataset('2026-10-13_114749'),

    # --- Integration, pre-amp filter ---
    'integration_preAmpFilt_15s':         Dataset('2026-10-13_132131'),
    'integration_preAmpFilt_30s':         Dataset('2026-10-13_132211'),
    'integration_preAmpFilt_180s':        Dataset('2026-10-13_132449'),

    # --- Integration, all filters ---
    'integration_allFilt_15s':            Dataset('2026-10-15_093328'),
    'integration_allFilt_30s':            Dataset('2026-10-15_094809'),
    'integration_allFilt_180s':           Dataset('2026-10-15_094954'),

    'integration_allFilt_fixedChirp_180s' : Dataset('2026-10-17_150517'),

    # --- Integration, all filters, before mounting ---
    'integration_allFilt_15s_preMount':   Dataset('2026-10-13_134704'),
    'integration_allFilt_30s_preMount':   Dataset('2026-10-13_134736'),
    'integration_allFilt_180s_preMount':  Dataset('2026-10-13_134826'),

    # --- Misc ---
    'integration_allFilt_fixedChirp_180s': Dataset('2026-10-17_150517'),
    'integration_allFilt_15s_24Hz':       Dataset('2026-10-15_104327'),
    'terminated_adc_180s':                Dataset('2026-10-16_160927'),
}

OUTPUT_TYPES = ('raw', 'range_dB', 'range_dBc', 'rd')
RANGE_SOURCES = ('chirp', 'zeroDopp')


# =============================================================================
# FILENAMES
# Default filename (without extension) for each output type.
# Available placeholders: {dataset}, {source}, {dwell}, {zeroPad}, {firstReturn}
#   {source}      -> 'singleChirp' for chirp; 'dwell<value>' (or 'dwellFull' when
#                    dwell is None) for zeroDopp
#   {dwell}       -> dwell value, or 'full' when dwell is None
#   {zeroPad}     -> ZEROPAD (or --zero-pad)
#   {firstReturn} -> FSTRET  (or --first-return)
# The same stem is used for the .npy (NPY_DIR) and the .csv (CSV_DIR).
# =============================================================================
FILENAME_TEMPLATES = {
    'raw':       '{dataset}_raw',
    'range_dB':  '{dataset}_rangeLine_{source}_zeroPad{zeroPad}_firstReturn{firstReturn}_dB',
    'range_dBc': '{dataset}_rangeLine_{source}_zeroPad{zeroPad}_firstReturn{firstReturn}_dBc',
    'rd':        '{dataset}_rdMap',
}
def source_tag(source: str, dwell) -> str:
    """Filename tag for the range-line source."""
    if source == 'chirp':
        return 'singleChirp'
    if source == 'zeroDopp':
        if dwell is None:
            return 'dwellFull'
        # 30 -> 'dwell30'; a non-integer such as 2.5 -> 'dwell2p5' (no '.' in filenames)
        value = int(dwell) if float(dwell).is_integer() else str(dwell).replace('.', 'p')
        return f'dwell{value}'
    raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")


# =============================================================================
# RUN CONFIG  (used when running from VS Code / with no terminal arguments)
# =============================================================================
DATASET = 'integration_allFilt_fixedChirp_180s'
OUTPUTS = ['range_dB']        # any of: 'raw', 'range_dB', 'range_dBc', 'rd'
RANGE_SOURCE = 'zeroDopp'        # 'chirp' (single chirp) or 'zeroDopp' (rd_mat zero-Doppler row)
DWELL = 1                  # dwell passed to hdf5_to_rd; None = default
DBC_REF_FREQ = 4700           # beat frequency [Hz] used as 0 dBc reference
RAW_SAMPLES = 2000             # number of raw samples to save
ZEROPAD = 2                   # zero-pad factor, used in filenames only
FSTRET = 5000                 # first-return value, used in filenames only
FILENAMES = {}                # exact names override the templates, e.g. {'range_dB': 'my_range_line'}


# =============================================================================
# HELPERS
# =============================================================================
def load_dataset(name: str) -> DataAnalysis:
    if name not in DATASETS:
        raise KeyError(f"Unknown dataset '{name}'. Run with --list to see available datasets.")
    ds = DATASETS[name]
    return DataAnalysis(ds.timestamp, sub_dir=ds.sub_dir)


def build_filename(output: str, dataset: str, source: str, dwell, overrides: dict,
                   zero_pad=ZEROPAD, first_return=FSTRET) -> str:
    if output in overrides:
        return overrides[output]
    return FILENAME_TEMPLATES[output].format(
        dataset=dataset,
        source=source_tag(source, dwell),
        dwell='full' if dwell is None else dwell,
        zeroPad=zero_pad,
        firstReturn=first_return,
    )


def npy_to_csv(columns: dict, csv_path: Path) -> None:
    """columns: {column_name: npy_path}, in the order they should appear in the CSV."""
    cmd = [sys.executable, str(NPY_TO_CSV_SCRIPT)]
    for npy_path in columns.values():
        cmd += ['-d', str(npy_path)]
    for col_name in columns:
        cmd += ['-c', col_name]
    cmd += ['-s', str(csv_path)]
    subprocess.run(cmd, check=True)


def save_xy(stem: str, x_name: str, x, y_name: str, y, npy_dir: Path, csv_dir: Path) -> None:
    """Save x and y as .npy files and combine them into one .csv."""
    x_path = npy_dir / f"{stem}_{x_name}.npy"
    y_path = npy_dir / f"{stem}.npy"
    np.save(x_path, x)
    np.save(y_path, y)
    npy_to_csv({x_name: x_path, y_name: y_path}, csv_dir / f"{stem}.csv")
    print(f"  -> {y_path}\n  -> {csv_dir / f'{stem}.csv'}")


# =============================================================================
# COMPUTE
# =============================================================================
def compute_range_line(d: DataAnalysis, source: str = 'chirp', dwell=None):
    """Return (beat frequency axis, range line in dB)."""
    sb_mat, rd_mat = d.hdf5_to_rd(dwell=dwell)

    if source == 'chirp':
        line = sb_mat[100][:]
    elif source == 'zeroDopp':
        r = np.shape(rd_mat)[0] // 2
        line = rd_mat[r][:]
    else:
        raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")

    y_dB = 20 * np.log10(np.abs(line) + 1e-10)
    del sb_mat, rd_mat
    return d.f_beat_axis, y_dB


def to_dBc(f, y_dB, ref_freq: float):
    """Normalise a dB range line to its value at the first bin >= ref_freq."""
    if not np.any(f >= ref_freq):
        raise ValueError(f"Reference frequency {ref_freq} Hz is beyond the frequency axis (max {f.max():.1f} Hz).")
    ref_idx = np.argmax(f >= ref_freq)
    return y_dB - y_dB[ref_idx]


# =============================================================================
# SAVE FUNCTIONS (one per output type)
# =============================================================================
def save_raw(d: DataAnalysis, stem: str, npy_dir: Path, csv_dir: Path, n_samples: int = RAW_SAMPLES):
    data, _ = d.read_bin(0)
    save_xy(stem, 'index', np.arange(n_samples), 'data', data[:n_samples], npy_dir, csv_dir)


def save_range_dB(f, y_dB, stem: str, npy_dir: Path, csv_dir: Path):
    save_xy(stem, 'freq', f, 'dB', y_dB, npy_dir, csv_dir)


def save_range_dBc(f, y_dB, stem: str, npy_dir: Path, csv_dir: Path, ref_freq: float = DBC_REF_FREQ):
    save_xy(stem, 'freq', f, 'dBc', to_dBc(f, y_dB, ref_freq), npy_dir, csv_dir)


def save_rd_map(d: DataAnalysis, stem: str, npy_dir: Path):
    d.hdf5_to_rd_plot()
    out = npy_dir / f"{stem}.svg"
    plt.savefig(out, format='svg', bbox_inches='tight', transparent=True)
    plt.close()
    print(f"  -> {out}")


# =============================================================================
# MAIN
# =============================================================================
def main(dataset: str = DATASET,
         outputs=OUTPUTS,
         source: str = RANGE_SOURCE,
         dwell=DWELL,
         filenames: dict = None,
         npy_dir: Path = NPY_DIR,
         csv_dir: Path = CSV_DIR,
         dbc_ref_freq: float = DBC_REF_FREQ,
         raw_samples: int = RAW_SAMPLES,
         zero_pad=ZEROPAD,
         first_return=FSTRET):

    if source not in RANGE_SOURCES:
        raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")

    filenames = {**FILENAMES, **(filenames or {})}
    npy_dir, csv_dir = Path(npy_dir), Path(csv_dir)
    npy_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    bad = [o for o in outputs if o not in OUTPUT_TYPES]
    if bad:
        raise ValueError(f"Unknown output type(s) {bad}. Choose from {OUTPUT_TYPES}.")

    print(f"Dataset: {dataset}  |  outputs: {list(outputs)}  |  source: {source}  |  dwell: {dwell}")
    d = load_dataset(dataset)

    def stem(output):
        return build_filename(output, dataset, source, dwell, filenames, zero_pad, first_return)

    if 'raw' in outputs:
        print("Saving raw")
        save_raw(d, stem('raw'), npy_dir, csv_dir, raw_samples)

    # Compute the range line once and reuse it for both dB and dBc
    if 'range_dB' in outputs or 'range_dBc' in outputs:
        f, y_dB = compute_range_line(d, source=source, dwell=dwell)
        if 'range_dB' in outputs:
            print("Saving range_dB")
            save_range_dB(f, y_dB, stem('range_dB'), npy_dir, csv_dir)
        if 'range_dBc' in outputs:
            print("Saving range_dBc")
            save_range_dBc(f, y_dB, stem('range_dBc'), npy_dir, csv_dir, dbc_ref_freq)

    if 'rd' in outputs:
        print("Saving rd map")
        save_rd_map(d, stem('rd'), npy_dir)

    print("Done.")


# =============================================================================
# COMMAND LINE
# =============================================================================
def _parse_number(value: str):
    """'none' -> None, '30' -> 30, '2.5' -> 2.5"""
    if value.lower() == 'none':
        return None
    num = float(value)
    return int(num) if num.is_integer() else num


def _parse_names(pairs):
    names = {}
    for pair in pairs or []:
        if '=' not in pair:
            raise argparse.ArgumentTypeError(f"--name expects OUTPUT=FILENAME, got '{pair}'")
        key, val = pair.split('=', 1)
        if key not in OUTPUT_TYPES:
            raise argparse.ArgumentTypeError(f"Unknown output '{key}' in --name. Choose from {OUTPUT_TYPES}.")
        names[key] = val
    return names


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Export raw / range-line / RD-map data to .npy, .csv and .svg.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument('-d', '--dataset', default=DATASET, help="dataset key from DATASETS")
    p.add_argument('-o', '--outputs', nargs='+', default=OUTPUTS, choices=OUTPUT_TYPES, help="what to save")
    p.add_argument('-s', '--source', default=RANGE_SOURCE, choices=RANGE_SOURCES,
                   help="range line from a single chirp or the rd_mat zero-Doppler row")
    p.add_argument('--dwell', type=_parse_number, default=DWELL, help="dwell passed to hdf5_to_rd ('none' for default)")
    p.add_argument('--zero-pad', type=_parse_number, default=ZEROPAD, help="zero-pad factor used in filenames")
    p.add_argument('--first-return', type=_parse_number, default=FSTRET, help="first-return value used in filenames")
    p.add_argument('--name', nargs='+', metavar='OUTPUT=FILENAME',
                   help="override filename(s), e.g. --name range_dB=foo range_dBc=bar")
    p.add_argument('--npy-dir', type=Path, default=NPY_DIR)
    p.add_argument('--csv-dir', type=Path, default=CSV_DIR)
    p.add_argument('--ref-freq', type=float, default=DBC_REF_FREQ, help="0 dBc reference frequency [Hz]")
    p.add_argument('--raw-samples', type=int, default=RAW_SAMPLES)
    p.add_argument('--list', action='store_true', help="list available datasets and exit")
    return p.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()

    if args.list:
        for key, ds in DATASETS.items():
            print(f"{key:40s} {ds.timestamp}  ({ds.sub_dir}) {ds.note}")
        sys.exit(0)

    main(
        dataset=args.dataset,
        outputs=args.outputs,
        source=args.source,
        dwell=args.dwell,
        filenames=_parse_names(args.name),
        npy_dir=args.npy_dir,
        csv_dir=args.csv_dir,
        dbc_ref_freq=args.ref_freq,
        raw_samples=args.raw_samples,
        zero_pad=args.zero_pad,
        first_return=args.first_return,
    )