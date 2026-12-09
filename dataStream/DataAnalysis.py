import numpy as np
import h5py
import os
from pathlib import Path
import matplotlib.pyplot as plt
plt.style.use('thesis.mplstyle')
import json
import scipy
import scipy.fft

class DataAnalysis():

    def __init__(self, filename_template, sub_dir = None):
        self.dir = Path(__file__).parent
        self.filename_template = filename_template

        if sub_dir is not None:
            self.filepath_template = str((self.dir/'data'/sub_dir/filename_template/filename_template).resolve())
            self.hdf5_filename = str((self.dir/'data'/sub_dir/self.filename_template/f"{self.filename_template}.hdf5").resolve())
        else:
            self.filepath_template = str((self.dir/'data'/filename_template/filename_template).resolve())
            self.hdf5_filename = str((self.dir/'data'/self.filename_template/f"{self.filename_template}.hdf5").resolve())

        self._load_qlp_config()
        self._load_data_config()

        # ────────────────────────────────────────────────────────────
        # ----- Radar Parameters -----
        # ────────────────────────────────────────────────────────────
        self.chirp_rate = self.bandwidth/self.sweep_time
        self.fs = 125e6/self.dec_ADC
        self.total_chirp_samples = int(self.sweep_time * self.fs)

        self.max_range_unamb = self.fs * 3e8/(4*self.chirp_rate)
        self.R_sweep = 3e8*self.sweep_time/2

        self.N_start = int(2*self.range_first_return*125e6/(3e8*self.dec_ADC))
        self.N_stop = self.total_chirp_samples
        self.N_data = self.N_stop - self.N_start

        self.t_start = self.N_start * (self.sweep_time/self.total_chirp_samples)
        self.t_stop = self.N_stop * (self.sweep_time/self.total_chirp_samples)
        self.data_time = self.t_stop - self.t_start

        self.range_res_calc = 3e8/(2*self.bandwidth) * self.sweep_time/self.data_time
        
        # ────────────────────────────────────────────────────────────
        # ----- Plotting Parameters -----
        # ────────────────────────────────────────────────────────────
        self.f_beat_axis = np.fft.rfftfreq(self.N_data*self.zero_pad_factor, d=1.0/self.fs)
        self.range_axis = self.f_beat_axis * 3e8 / (2*self.chirp_rate)
        self.range_res = self.range_axis[1] - self.range_axis[0]


    def _load_data_config(self):
        filename = self.filepath_template + '.json'
        with open(filename) as f:
            v = json.load(f)
        
        # ADC
        self.dec_ADC = v['ADC']['adc_decimation']
        self.ADC_channel_status = [v['ADC']['channel_state_1'], v['ADC']['channel_state_2']]
        self.trig_lvl = v['ADC']['trigger_level']
        
        # DAC
        self.dec_DAC = v['DAC']['dac_decimation']
        self.DAC_channel_status = [v['DAC']['channel_state_1'], v['DAC']['channel_state_2']]
        self.centre_frequency = v['DAC']['centre_frequency']
        self.output_amplitude = v['DAC']['output_amplitude']
        self.output_type = v['DAC']['output_type']
        
        # chirp
        self.bandwidth = v['chirp']['bandwidth']
        self.sweep_time = v['chirp']['sweep_time']

        # streaming
        self.streaming_time = v['streaming']['streaming_time_seconds']
        self.total_packets_sent = v['streaming']['streaming_time_packets']
        self.channel_layout = v['streaming'].get('channel_layout', 'interleaved')

        # file manager
        self.chunk_time = v['file_manager']['chunk_time_seconds']
        self.chunk_length = (125e6 / self.dec_ADC) * self.chunk_time

        # memory
        self.samples_in_ADC_half_buffer = v['memory']['ADC_half-buffer_size_samples']
        self.samples_in_DAC_buffer = v['memory']['DAC_buffer_size_samples']
        

    def _load_qlp_config(self):
        filename = str((self.dir/'qlp_config.json').resolve())
        with open(filename) as f:
            v = json.load(f)

        self.range_first_return = v['range']['first_return']
        self.range_min_view = v['range']['min_view']
        self.range_max_view = v['range']['max_view']

        self.doppler_min_view = v['doppler']['min_view']
        self.doppler_max_view = v['doppler']['max_view']

        self.plot_dynamic_range_dB = v['plot']['dynamic_range_dB']
        self.plot_figsize = [int(x) for x in v['plot']['figsize'].replace(" ", "").split(",")]
        self.num_x_ticks = v['plot']['num_x_ticks']
        self.num_y_ticks = v['plot']['num_y_ticks']

        self.zero_pad_factor = v['fft']['zero_pad_factor']

    def get_time_axis(self):
        pass

    def get_frequency_axis(self):
        pass

    def create_hd5f(self):
        # os.listdir returns files in arbitrary order: sort by file counter so the
        # chunks are concatenated in the order they were captured
        binary_files = sorted((x for x in os.listdir(self.filepath_template[:-18]) if 'bin' in x),
                              key=lambda x: int(x[-8:-4]))

        ch1_data = np.zeros(int(self.total_packets_sent*self.samples_in_ADC_half_buffer))
        ch2_data = np.zeros(int(self.total_packets_sent*self.samples_in_ADC_half_buffer))
        pointer = 0

        for file in binary_files:
            data1, data2 = self.read_bin(int(file[-8:-4]))
            if data1 is not None and data2 is not None:
                ch1_data[pointer:pointer+len(data1)] = data1
                ch2_data[pointer:pointer+len(data2)] = data2
                pointer += len(data1)
            elif data1 is not None:
                ch1_data[pointer:pointer+len(data1)] = data1
                pointer += len(data1)
            else:
                ch2_data[pointer:pointer+len(data2)] = data2
                pointer += len(data2)
        

        with h5py.File(self.hdf5_filename, 'w') as f:
            raw_data = f.create_group("raw_data")
            # create a group for each red pitaya
            rp1 = raw_data.create_group("rp1")

            # create dataset for each ADC channel
            rp1.create_dataset("ch1", data=ch1_data)
            rp1.create_dataset("ch2", data=ch2_data)

            config = f.create_group("config")
            config.attrs["CH1_status"] = self.ADC_channel_status[0]
            config.attrs["CH2_status"] = self.ADC_channel_status[1]
            config.attrs["chunk_time"] = self.chunk_time
            config.attrs["samples_per_chunk"] = self.chunk_length
            config.attrs["total_streaming_time"] = self.streaming_time
            config.attrs["total_packets_sent"] = self.total_packets_sent
            config.attrs["samples_in_ADC_half_buffer"] = self.samples_in_ADC_half_buffer

    def get_all_data(self, rp=0, ch=0):
        redpitayas = ['rp1']
        channels = ['ch1', 'ch2']

        with h5py.File(self.hdf5_filename, 'r') as f:
            data = f['raw_data'][redpitayas[rp]][channels[ch]][()]

        return data

    def view_bin(self, counter, ch=0):
        if ch==0:
            data, _ = self.read_bin(counter)
        else:
            _, data = self.read_bin(counter)
        
        plt.figure()
        plt.plot(data)
        plt.show()

    def get_numbered_filename(self,file_counter):
        '''
        get the self.output_file name with the updated numerical value, without updating self.output_file

        Parameters:
        file_counter (int)      Number to update the value to

        Returns:
        self.output_file (str)  Updated file name
        '''
        file_counter_str = str(file_counter)
        counter_suffix = ['0', '0', '0', '0']
        counter_suffix[-len(file_counter_str):] = file_counter_str
        output_file = self.filepath_template + '_' + ''.join(counter_suffix)
        return output_file

    def get_numbered_bin(self, file_counter):
        return self.get_numbered_filename(file_counter) + '.bin'

    def read_bin(self, file_counter):
        '''
        Read output binary files from data streaming.

        Parameters:
        filename (str)   binary file with data

        Returns:
        ch1_data (np.arr)   data from channel 1
        ch2_data (np.arr)   data from channel 2
        '''

        filename = self.get_numbered_bin(file_counter)

        # read data from file
        with open(filename, "rb") as f:
            data = np.fromfile(f, dtype='<i2')

        # split data according to ADC channel states
        if self.ADC_channel_status[0] and self.ADC_channel_status[1]:
            if self.channel_layout == 'blocked':
                # packets are [CH1 x H][CH2 x H]; files contain whole packets only
                H = int(self.samples_in_ADC_half_buffer)
                blocks = data[:len(data) // (2*H) * 2*H].reshape(-1, 2, H)
                ch1_data = blocks[:, 0, :].ravel()
                ch2_data = blocks[:, 1, :].ravel()
            else:
                ch1_data = data[0::2]
                ch2_data = data[1::2]
        elif self.ADC_channel_status[0]:
            ch1_data = data
            ch2_data = None
        else:
            ch1_data = None
            ch2_data = data
            
        return ch1_data, ch2_data

    def read_hdf5(self):
        '''
        Read all channel data from hdf5 file, return a np array
        '''
        try:
            f = h5py.File(self.hdf5_filename, 'r')
        except FileNotFoundError:
            self.create_hd5f()
            f = h5py.File(self.hdf5_filename, 'r')
        
        ch1_data = f['raw_data']['rp1']['ch1'][:]
        ch2_data = f['raw_data']['rp1']['ch2'][:]

        f.close()

        return ch1_data, ch2_data
    
    ###############################
    # Range Doppler Maps
    ###############################

    def data_to_rd(self, data, dwell=None):
        '''
        convert np array to range doppler map
        '''
        if dwell is None or (dwell//self.sweep_time*self.total_chirp_samples) > len(data):
            N_slow = np.size(data)//self.total_chirp_samples
        else:
            N_slow = int(dwell//self.sweep_time)
            data = data[:np.min([N_slow*self.total_chirp_samples, len(data)])]

        sf_mat = np.resize(data, (N_slow, self.total_chirp_samples))
        sf_mat_rg = sf_mat[:, self.N_start:self.N_stop] # range gate

        w = np.blackman(self.N_data)
        sb_mat = np.fft.rfft((sf_mat_rg - np.mean(sf_mat_rg))*w, axis=1, n=self.N_data*self.zero_pad_factor) #TODO if apply window, do *np.blackman(self.N_data) inside fft function (i.e. window in time domain)
        doppBeat_mat = np.fft.fftshift(np.fft.fft(sb_mat, axis=0), axes=(0,))
    
        return sb_mat, doppBeat_mat


    def bin_to_rd(self, file_counter, ch=0):

        if ch==0:
            data, _ = self.read_bin(file_counter)
        else:
            _, data = self.read_bin(file_counter)
        
        # data = data.astype(np.float32)

        sb_mat, doppBeat_mat = self.data_to_rd(data)
    
        return sb_mat, doppBeat_mat

    def hdf5_to_rd(self, ch=0, dwell=None):

        if ch==0:
            data, _ = self.read_hdf5()
        else:
            _, data = self.read_hdf5()
        
        # data = data.astype(np.float32)

        sb_mat, doppBeat_mat = self.data_to_rd(data, dwell=dwell)
    
        return sb_mat, doppBeat_mat
        

    def get_doppler_axis(self, N_slow):
        '''
        Return the doppler frequency axis, given the number of slow-time samples
        '''
        return np.fft.fftshift(np.fft.fftfreq(N_slow, d=self.sweep_time))
        
    def gate_matrix(self, rd, range_axis, doppler_axis):

        if self.range_max_view > range_axis[-1] and not getattr(self, '_range_warned', False):
            print(f"Warning: range max_view ({self.range_max_view/1e3:.0f} km) exceeds "
              f"max range ({range_axis[-1]/1e3:.0f} km). Clipping.")
            self._range_warned = True

        Nr_start = np.searchsorted(range_axis, self.range_min_view, side='left')
        Nr_end   = np.searchsorted(range_axis, self.range_max_view, side='left')
        
        Nd_start = np.searchsorted(doppler_axis, self.doppler_min_view, side='left')
        Nd_end   = np.searchsorted(doppler_axis, self.doppler_max_view, side='left')

        if Nr_end <= Nr_start or Nd_end <= Nd_start:
            raise ValueError(f"Empty gate: range idx [{Nr_start}:{Nr_end}], "
                         f"doppler idx [{Nd_start}:{Nd_end}]. Check qlp_config.json.")


        range_axis_gated = range_axis[Nr_start:Nr_end]
        doppler_axis_gated = doppler_axis[Nd_start:Nd_end]
        rd_rg = rd[Nd_start:Nd_end, Nr_start:Nr_end]

        return rd_rg, range_axis_gated, doppler_axis_gated

    def convert_to_magnitude(self, rd):
        epsilon = 1e-10
        return 20*np.log10(abs(rd) + epsilon)

    def normalise_dynamic_range(self, rd, dB = True):
        if dB:
            rd_offset = rd + (-1*np.min(rd))
        else:
            rd_dB = self.convert_to_magnitude(rd)
            rd_offset = rd_dB + (-1*np.min(rd_dB))

        return rd_offset/np.max(rd_offset)*self.plot_dynamic_range_dB

    def rd_plot_processing(self, rd):
        '''
        Perform range and doppler gating, as well as dB normalisation for plotting
        '''
        rd_rg, range_axis_gated, doppler_axis_gated = self.gate_matrix(rd, self.range_axis, self.get_doppler_axis(np.shape(rd)[0]))
       
        rd_dB = self.convert_to_magnitude(rd_rg)
        rd_dB_norm = self.normalise_dynamic_range(rd_dB)
        return rd_dB_norm, range_axis_gated, doppler_axis_gated

    def view_rd(self, rd, range_ax, dopp_ax, im=None, fig=None, ax=None):
        '''
        Plot the range-doppler map with the provided matrix and axes. Returns the matplotlib objects.
        '''

        if fig is None and ax is None:
            fig, ax = plt.subplots(figsize=(self.plot_figsize[0], self.plot_figsize[1]))

        if im is None:
            im = ax.imshow(rd, aspect='auto', vmin = rd.min(), vmax = rd.max())

            x_tick_positions = np.linspace(0, len(range_ax), self.num_x_ticks, endpoint=False)
            ax.set_xticks(x_tick_positions)
            ax.set_xticklabels([f"{range_ax[int(x)]/1000:.1f}" for x in x_tick_positions], rotation=45)

            tick_positions = np.linspace(0, len(dopp_ax), self.num_y_ticks, endpoint=False)
            ax.set_yticks(tick_positions)
            ax.set_yticklabels([f"{dopp_ax[int(i)]:.1f}" for i in tick_positions])

            ax.set_xlabel("Range (km)")
            ax.set_ylabel("Doppler Shift (Hz)")

            cbar = plt.colorbar(im, ax=ax, label='dB', orientation = 'vertical')
            plt.tight_layout()
        else:
            # Subsequent calls: just update the data and color limits
            im.set_data(rd)
            im.set_clim(vmin=rd.min(), vmax=rd.max())
        
        fig.canvas.draw()
        fig.canvas.flush_events()
    
        return im, fig, ax

    def bin_to_rd_plot(self, file_counter, im=None, fig=None, ax=None, ch=0, doppler_processing=True):
        '''
        Convert binary file to a range doppler matrix, perform gating and normalisation, and plot.
        Returns matplotlib objects.
        '''

        if doppler_processing:
            _, rd = self.bin_to_rd(file_counter, ch)
        else:
            rd, _ = self.bin_to_rd(file_counter, ch)

        rd_dB_norm, range_axis_gated, doppler_axis_gated = self.rd_plot_processing(rd)

        im, fig, ax = self.view_rd(rd_dB_norm, range_axis_gated, doppler_axis_gated, im=im, fig=fig, ax=ax)
    
        return im, fig, ax

    def hdf5_to_rd_plot(self, im=None, fig=None, ax=None, ch=0, doppler_processing=True):

        if doppler_processing:
            _, rd = self.hdf5_to_rd(ch)
        else:
            rd, _ = self.hdf5_to_rd(ch)
        
        rd_dB_norm, range_axis_gated, doppler_axis_gated = self.rd_plot_processing(rd)

        im, fig, ax = self.view_rd(rd_dB_norm, range_axis_gated, doppler_axis_gated, im=im, fig=fig, ax=ax)
    
        return im, fig, ax

    def plot_range(self, file_counter, ch=0, slowTime=0):
        mat, _ = self.bin_to_rd(file_counter, ch=ch)
        plt.plot(self.range_axis[1:50], 20*np.log10(abs(mat[slowTime, 1:50])))

    ###############################
    # Streaming (memory-bounded) processing
    ###############################

    def _sorted_bin_files(self):
        '''
        Return all binary files for this capture, sorted by file counter.
        (os.listdir returns files in arbitrary order, so they must be sorted.)
        '''
        folder = Path(self.filepath_template).parent
        stem = Path(self.filepath_template).name
        files = sorted(folder.glob(f"{stem}_*.bin"), key=lambda p: int(p.stem[-4:]))
        if not files:
            raise FileNotFoundError(f"No binary files matching {stem}_*.bin in {folder}")
        return files

    def _estimate_total_chirps(self, files):
        '''Upper bound on the number of chirps per channel, from file sizes.'''
        n_ch = int(bool(self.ADC_channel_status[0])) + int(bool(self.ADC_channel_status[1]))
        total_bytes = sum(p.stat().st_size for p in files)
        samples_per_ch = total_bytes // 2 // n_ch          # int16 = 2 bytes
        return samples_per_ch // self.total_chirp_samples

    def _range_gate_indices(self):
        r0 = np.searchsorted(self.range_axis, self.range_min_view, side='left')
        r1 = np.searchsorted(self.range_axis, self.range_max_view, side='left')
        r1 = max(r1, r0 + 1)
        return int(r0), int(min(r1, len(self.range_axis)))

    def _doppler_gate_indices(self, doppler_axis):
        d0 = np.searchsorted(doppler_axis, self.doppler_min_view, side='left')
        d1 = np.searchsorted(doppler_axis, self.doppler_max_view, side='left')
        if d1 <= d0:
            raise ValueError(f"Empty Doppler gate [{d0}:{d1}]. Check qlp_config.json.")
        return int(d0), int(d1)

    def iter_chirp_blocks(self, ch=0, max_chirps=None):
        '''
        Generator: read the binary files one at a time, in order, and yield
        int16 arrays of shape (n_chirps, total_chirp_samples).

        Samples left over at the end of a file (a partial chirp) are carried
        into the next file, so chirp alignment matches the concatenated data.
        '''
        L = self.total_chirp_samples
        leftover = np.empty(0, dtype=np.int16)
        n_out = 0

        for path in self._sorted_bin_files():
            ch1, ch2 = self.read_bin(int(path.stem[-4:]))
            data = ch1 if ch == 0 else ch2
            if data is None:
                raise ValueError(f"Channel {ch+1} is disabled in this capture.")

            if leftover.size:
                data = np.concatenate((leftover, data))

            n = data.size // L
            if max_chirps is not None:
                n = min(n, max_chirps - n_out)
            if n > 0:
                yield data[:n*L].reshape(n, L)
                n_out += n
            if max_chirps is not None and n_out >= max_chirps:
                return

            leftover = data[n*L:].copy()

    def _range_fft_block(self, block, window, r0, r1):
        '''
        Range-gate (fast time), remove DC, window and FFT a block of chirps.
        Returns complex64 (n_chirps, r1-r0), keeping only the range bins in view.
        '''
        x = block[:, self.N_start:self.N_stop].astype(np.float32)
        x -= x.mean(axis=1, keepdims=True)     # per-chirp DC removal
        x *= window
        spec = scipy.fft.rfft(x, n=self.N_data*self.zero_pad_factor, axis=1, workers=-1)
        return spec[:, r0:r1]

    def stream_to_rd(self, ch=0, dwell=None, row_chunk=256, verbose=True):
        '''
        Range-Doppler map over ALL the data (or the first `dwell` seconds),
        read straight from the binary files. No HDF5 file is needed.

        Memory is kept down by:
          * reading one binary file at a time (int16),
          * keeping only range bins within [range_min_view, range_max_view],
          * using complex64 instead of complex128,
          * doing the Doppler FFT a few range bins at a time and keeping only
            the Doppler bins within [doppler_min_view, doppler_max_view].

        Returns
        -------
        rd            complex64 (N_doppler_gated, N_range_gated)   (already gated)
        range_axis    gated range axis (m)
        doppler_axis  gated Doppler axis (Hz)
        '''
        files = self._sorted_bin_files()
        N_max = self._estimate_total_chirps(files)
        if dwell is not None:
            N_max = min(N_max, int(dwell // self.sweep_time))

        r0, r1 = self._range_gate_indices()
        Nr = r1 - r0

        # Slow-time matrix stored transposed (range, slow time) so each range
        # bin's slow-time series is contiguous for the Doppler FFT.
        if verbose:
            print(f"Chirps: {N_max}, range bins kept: {Nr}, "
                  f"slow-time matrix: {Nr*N_max*8/1e9:.2f} GB (complex64)")
        mat = np.empty((Nr, N_max), dtype=np.complex64)

        window = np.blackman(self.N_data).astype(np.float32)
        n_filled = 0
        for block in self.iter_chirp_blocks(ch, max_chirps=N_max):
            n = block.shape[0]
            mat[:, n_filled:n_filled+n] = self._range_fft_block(block, window, r0, r1).T
            n_filled += n

        N_slow = n_filled
        doppler_axis = self.get_doppler_axis(N_slow)
        d0, d1 = self._doppler_gate_indices(doppler_axis)

        rd = np.empty((d1 - d0, Nr), dtype=np.complex64)
        for i in range(0, Nr, row_chunk):
            s = scipy.fft.fft(mat[i:i+row_chunk, :N_slow], axis=1, workers=-1)
            s = np.fft.fftshift(s, axes=1)
            rd[:, i:i+row_chunk] = s[:, d0:d1].T
        del mat

        return rd, self.range_axis[r0:r1], doppler_axis[d0:d1], self.f_beat_axis[r0:r1]

    def stream_to_rd_plot(self, ch=0, dwell=None, im=None, fig=None, ax=None):
        '''
        stream_to_rd + dB normalisation + plot. Replacement for hdf5_to_rd_plot.
        '''
        rd, range_ax, dopp_ax, _ = self.stream_to_rd(ch=ch, dwell=dwell)
        rd_dB_norm = self.normalise_dynamic_range(self.convert_to_magnitude(rd))
        return self.view_rd(rd_dB_norm, range_ax, dopp_ax, im=im, fig=fig, ax=ax)

    def iter_rd_frames(self, ch=0, dwell=1.0):
        '''
        Generator: yield one gated range-Doppler map per `dwell` seconds of data
        (coherent processing intervals), streaming through all the files.
        Memory use depends only on `dwell`, not on the total capture length.

        Yields (rd, range_axis_gated, doppler_axis_gated, t_start_seconds)
        '''
        N = int(round(dwell / self.sweep_time))
        r0, r1 = self._range_gate_indices()
        doppler_axis = self.get_doppler_axis(N)
        d0, d1 = self._doppler_gate_indices(doppler_axis)
        range_ax, dopp_ax = self.range_axis[r0:r1], doppler_axis[d0:d1]

        window = np.blackman(self.N_data).astype(np.float32)
        buf = np.empty((N, r1 - r0), dtype=np.complex64)
        fill, frame = 0, 0

        for block in self.iter_chirp_blocks(ch):
            spec = self._range_fft_block(block, window, r0, r1)
            pos = 0
            while pos < spec.shape[0]:
                take = min(N - fill, spec.shape[0] - pos)
                buf[fill:fill+take] = spec[pos:pos+take]
                fill += take
                pos += take
                if fill == N:
                    rd = np.fft.fftshift(scipy.fft.fft(buf, axis=0, workers=-1), axes=0)[d0:d1]
                    yield rd, range_ax, dopp_ax, frame * N * self.sweep_time
                    fill = 0
                    frame += 1
   

