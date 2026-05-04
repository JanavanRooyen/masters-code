import numpy as np
import h5py
import os
from pathlib import Path
import matplotlib.pyplot as plt
plt.style.use('thesis.mplstyle')
import json

class DataAnalysis():

    def __init__(self, filename_template):
        self.dir = Path(__file__).parent
        self.filename_template = str((self.dir/'data'/filename_template/filename_template).resolve())
        self.hdf5_filename = str((self.dir/'data'/f"{self.filename_template}.hdf5").resolve())

        self._load_config()
        time_axis_chunk = None
        frequency_axis_chunk = None

        self.max_range_interest = 50e3
        self.N_min = int((2*self.max_range_interest/3e8)*(125e6/self.dec_ADC))
        self.N_max = int(0.9*self.sweep_time*125e6/self.dec_ADC)
        self.range_res = 3e8/(2*self.bandwidth) * (self.N_max)/(self.N_max - self.N_min)


    def _load_config(self):
        filename = self.filename_template + '.json'
        with open(filename) as f:
            v = json.load(f)
        self.dec_ADC = v['dec_ADC']
        self.ADC_channel_status = v['ADC_channel_status']
        self.trig_lvl = v['trig_lvl']
        self.dec_DAC = v['dec_DAC']
        self.DAC_channel_status = v['DAC_channel_status']
        self.centre_frequency = v['centre_frequency']
        self.output_amplitude = v['output_amplitude']
        self.output_type = v['output_type']
        self.streaming_time = v['streaming_time']
        self.chunk_time = v['chunk_time']
        self.samples_in_ADC_half_buffer = v['samples_in_ADC_half_buffer']
        self.bandwidth = v['bandwidth']
        self.sweep_time = v['sweep_time']
        self.chunk_length = v['chunk_length']
        self.samples_in_DAC_buffer = v['samples_in_DAC_buffer']
        self.total_packets_sent = v['packets_to_send']

    def get_time_axis(self):
        pass

    def get_frequency_axis(self):
        pass

    def create_hd5f(self):
        binary_files = [x for x in os.listdir((self.dir / 'data').resolve()) if self.filename_template in x]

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
        

        with h5py.File(self.hdf5_output_file, 'w') as f:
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
        output_file = self.filename_template + '_' + ''.join(counter_suffix)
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
            ch1_data = data[0::2]
            ch2_data = data[1::2]
        elif self.ADC_channel_status[0]:
            ch1_data = data
            ch2_data = None
        else:
            ch1_data = None
            ch2_data = data
            
        return ch1_data, ch2_data
    
    ###############################
    # Range Doppler Maps
    ###############################
    def bin_to_rd_movie(self, ch=0):
        pass

    def bin_to_rd(self, file_counter, ch=0):
        filename = self.get_numbered_bin(file_counter)

        if ch==0:
            data, _ = self.read_bin(file_counter)
        else:
            _, data = self.read_bin(file_counter)
        
        data = data.astype(np.float32)

        N_fast = self.samples_in_DAC_buffer//self.dec_ADC
        N_slow = np.size(data)//N_fast

        sf_mat = np.resize(data, (N_slow, N_fast))
        sf_mat_rg = sf_mat[:, self.N_min:self.N_max] # range gate
        
        # Add this before the range FFT:
        # sf_mat_rg -= sf_mat_rg.mean(axis=1, keepdims=True)
        
        sb_mat = np.fft.fft(sf_mat_rg, axis=1)
        doppBeat_mat = np.fft.fft(sb_mat, axis=0)
        rd = sb_mat[:, 0:np.shape(sb_mat)[1]//2] # isolate first half
    
        return rd

    def view_rd(self, file_counter, ch=0):
        rd = self.bin_to_rd(file_counter, ch)
        rd_dB = 10*np.log10(abs(rd))
        minVal = np.min(rd_dB)
        maxVal = np.max(rd_dB)
        img_obj = plt.imshow(rd_dB, interpolation='nearest', vmin=minVal, vmax = maxVal, aspect='auto')
        plt.colorbar()
        plt.show()      
        return img_obj 
