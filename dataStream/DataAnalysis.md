# Using the `DataAnalysis` class

`DataAnalysis` (in `dataStream/DataAnalysis.py`) loads one radar capture recorded by the Red Pitaya data stream and turns it into range profiles and range-Doppler maps. This guide explains what it expects on disk, how to process a capture, and the small details that are easy to trip over.

## 1. What the class does

One `DataAnalysis` object represents one capture. When you create it, it:

1. reads the processing settings from `qlp_config.json`,
2. reads the capture's own settings file (`<capture>.json`),
3. works out the radar parameters (sample rate, samples per chirp, range gate, range axis, and so on).

You then call methods on it to read the raw samples and process them.

## 2. Files and folders

### Folder layout

Captures are stored in a `data/` folder next to `DataAnalysis.py`:

```
dataStream/
├── DataAnalysis.py
├── qlp_config.json
└── data/
    └── [<sub_dir>/]                      optional extra folder level
        └── <capture>/                    e.g. 2025-03-14_101530
            ├── <capture>.json            capture settings, written while streaming
            ├── <capture>_0000.bin        raw ADC samples, one file per chunk
            ├── <capture>_0001.bin
            ├── ...
            └── <capture>.hdf5            only if you create it (see section 4)
```

`<capture>` is the name of the capture, `"<date>_<time>"` as written by the client. You pass it to the class as `filename_template`.

### `qlp_config.json` (processing and plotting settings)

| Key | Meaning |
|---|---|
| `range.first_return` | Range (m) of the first expected return. Samples before it are dropped from each chirp (the fast-time range gate). |
| `range.min_view`, `range.max_view` | Range (m) shown in plots and kept by the streaming methods. |
| `doppler.min_view`, `doppler.max_view` | Doppler (Hz) shown in plots and kept by the streaming methods. |
| `plot.dynamic_range_dB` | Plots are scaled so values run from 0 to this many dB. |
| `plot.figsize` | Figure size as `"width, height"` in inches. |
| `plot.num_x_ticks`, `plot.num_y_ticks` | Number of axis ticks on range-Doppler plots. |
| `fft.zero_pad_factor` | Range FFT length = samples per chirp × this factor. |

### `<capture>.json` (capture settings)

This is written automatically during streaming. It holds the ADC and DAC decimation, which channels were on, the chirp bandwidth and sweep time, the streaming time, the chunk length and buffer sizes. You normally don't need to edit it.

## 3. Quick start

Run Python from the `dataStream/` folder.

```python
import matplotlib.pyplot as plt
from DataAnalysis import DataAnalysis

d = DataAnalysis("2025-03-14_101530")                  # capture in data/2025-03-14_101530/
# d = DataAnalysis("2025-03-14_101530", sub_dir="trial1")  # capture in data/trial1/2025-03-14_101530/

# Range-Doppler map of the whole capture, memory-safe
d.stream_to_rd_plot()
plt.show()
```

Some useful values worked out when the object is created:

| Attribute | Meaning |
|---|---|
| `d.fs` | ADC sample rate (Hz) |
| `d.sweep_time`, `d.bandwidth`, `d.chirp_rate` | Chirp settings |
| `d.total_chirp_samples` | Samples in one chirp |
| `d.N_start`, `d.N_stop`, `d.N_data` | Samples kept from each chirp after the range gate |
| `d.range_axis` | Range of every range bin (m), full, not gated |
| `d.f_beat_axis` | Beat frequency of every range bin (Hz) |
| `d.range_res_calc` | Theoretical range resolution (m) |
| `d.range_res` | Range bin spacing (m), smaller than the resolution when zero padding is used |

## 4. Three ways to process data

All three apply the same range gate, Blackman window and zero padding.

### a) One binary file: a quick look

```python
sb_mat, rd = d.bin_to_rd(0)        # file <capture>_0000.bin, channel 1
d.bin_to_rd_plot(0)                # same, gated, in dB, plotted
plt.show()
```

`bin_to_rd` returns two complex matrices, neither of them gated:

- `sb_mat`: the range profile of every chirp (rows are chirps, columns are range bins),
- `rd`: the range-Doppler map (rows are Doppler bins with zero Doppler in the middle, columns are range bins).

`bin_to_rd_plot(..., doppler_processing=False)` plots the per-chirp range profiles instead of the range-Doppler map.

### b) Whole capture through an HDF5 file

```python
d.create_hdf5()                    # combine all .bin files into <capture>.hdf5
sb_mat, rd = d.hdf5_to_rd(dwell=5) # first 5 seconds; dwell=None uses everything
d.hdf5_to_rd_plot()                # whole capture, plotted
```

`read_hdf5()` and `hdf5_to_rd()` create the HDF5 file automatically if it doesn't exist yet. This method loads the **whole capture into memory**, so it only suits short captures. `hdf5_to_rd_plot` has no `dwell` argument and always uses all the data.

### c) Streaming: recommended for long captures

```python
rd, range_ax, dopp_ax, f_beat_ax = d.stream_to_rd(dwell=30)   # first 30 s
d.stream_to_rd_plot(dwell=30)
```

This reads the `.bin` files one at a time, keeps only the range and Doppler bins inside the `qlp_config.json` view limits, and uses `complex64`. No HDF5 file is needed. The returned `rd` and axes are **already gated**. It prints the size of the matrix it is about to fill; pass `verbose=False` to turn that off.

One difference from (a) and (b): the streaming methods remove the mean of each chirp separately, while `data_to_rd` removes one mean over the whole block.

## 5. One map per second: `iter_rd_frames`

To step through a long capture in fixed time slices (coherent processing intervals):

```python
for rd, range_ax, dopp_ax, t0 in d.iter_rd_frames(dwell=1.0):
    rd_dB = d.normalise_dynamic_range(d.convert_to_magnitude(rd))
    print(f"frame starting at {t0:.1f} s, peak {rd_dB.max():.1f}")
```

Memory use depends only on `dwell`, not on the length of the capture. A partial frame at the end is dropped.

For your own chirp-level processing, `iter_chirp_blocks(ch, max_chirps)` yields the raw `int16` samples as arrays of shape `(n_chirps, total_chirp_samples)`, one file at a time.

## 6. Building your own plot

The plotting methods are made from smaller steps that you can call yourself:

```python
_, rd = d.bin_to_rd(3)
rd_dB_norm, range_ax, dopp_ax = d.rd_plot_processing(rd)   # gate + dB + normalise
im, fig, ax = d.view_rd(rd_dB_norm, range_ax, dopp_ax)
```

For a live plot, pass `im, fig, ax` back into `view_rd` and it only updates the image instead of drawing a new figure. `StreamingManager.py` does this while streaming.

## 7. Method reference

**Reading raw data**

| Method | What it does |
|---|---|
| `read_bin(file_counter)` | Read `<capture>_NNNN.bin`; returns `(ch1, ch2)`, with `None` for a channel that was off |
| `view_bin(counter, ch=0)` | Plot the raw samples of one file |
| `create_hdf5()` | Combine all `.bin` files into `<capture>.hdf5` (overwrites it) |
| `read_hdf5()` | Read `(ch1, ch2)` from the HDF5 file, creating it if needed |
| `get_all_data(rp=0, ch=0)` | Read one channel from an existing HDF5 file |
| `get_numbered_filename(n)` / `get_numbered_bin(n)` | Path of file number `n`, without or with `.bin` |

**Processing**

| Method | What it does |
|---|---|
| `data_to_rd(data, dwell=None)` | Raw samples → `(sb_mat, rd)` |
| `bin_to_rd(file_counter, ch=0)` | `data_to_rd` on one file |
| `hdf5_to_rd(ch=0, dwell=None)` | `data_to_rd` on the whole capture via HDF5 |
| `stream_to_rd(ch=0, dwell=None)` | Memory-safe, gated `(rd, range_ax, dopp_ax, f_beat_ax)` |
| `iter_rd_frames(ch=0, dwell=1.0)` | Generator of gated maps, one per `dwell` seconds |
| `iter_chirp_blocks(ch=0, max_chirps=None)` | Generator of raw chirp blocks |
| `get_doppler_axis(N_slow)` | Doppler axis (Hz) for `N_slow` chirps |
| `gate_matrix(rd, range_axis, doppler_axis)` | Crop a map and its axes to the view limits |
| `convert_to_magnitude(rd)` | `20·log10(|rd|)` in dB |
| `normalise_dynamic_range(rd, dB=True)` | Scale to 0 … `dynamic_range_dB`; `dB=True` means the input is already in dB |
| `rd_plot_processing(rd)` | `gate_matrix` + `convert_to_magnitude` + `normalise_dynamic_range` |

**Plotting**

| Method | What it does |
|---|---|
| `view_rd(rd, range_ax, dopp_ax, im=None, fig=None, ax=None)` | Show a processed map; returns `(im, fig, ax)` |
| `bin_to_rd_plot(file_counter, ...)` | Process and plot one file |
| `hdf5_to_rd_plot(...)` | Process and plot the whole capture via HDF5 |
| `stream_to_rd_plot(ch=0, dwell=None, ...)` | Process and plot the whole capture, memory-safe |
| `plot_range(file_counter, ch=0, slowTime=0)` | Plot one chirp's range profile (bins 1 to 49) |

Methods whose names start with `_` are internal helpers.

## 8. Things to watch out for

- **Channels count from 0.** `ch=0` is ADC channel 1 and `ch=1` is ADC channel 2.
- **File numbers** are the four digits in `<capture>_NNNN.bin`. Pass a plain integer, such as `3` for `_0003.bin`.
- **`dwell` is in seconds.** It is turned into a number of chirps by dividing by `sweep_time`.
- **Run from `dataStream/`.** The class looks for `qlp_config.json` and `data/` next to `DataAnalysis.py`, but `plt.style.use('thesis.mplstyle')` looks in the folder you run Python from.
- **Capture name length.** `create_hdf5` currently assumes the standard 17-character `<date>_<time>` capture name.
- **View limits matter.** If `qlp_config.json`'s range or Doppler view limits don't overlap the data, gating raises a `ValueError` that says "Check qlp_config.json".
