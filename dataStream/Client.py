from datetime import datetime
# from DataStream import *
import numpy as np
import h5py
import time
import os
import StreamConfig
import socket
from pathlib import Path

class Client():
    
    def __init__(self, config: StreamConfig):

        self.config = config

        #####################
        # Data Output Config
        #####################

        # output file
        self.dir = Path(__file__).parent
        start_time = datetime.now()
        self.date = start_time.date().strftime("%Y-%m-%d")
        self.time = start_time.time().strftime("%H%M%S")
        self.output_file_template = str((self.dir / 'data' /f"{self.date}_{self.time}").resolve())
        self.output_file = str((self.dir / 'data' /f"{self.date}_{self.time}_0000.bin").resolve())
        self.hdf5_output_file = str((self.dir / 'data' /f"{self.date}_{self.time}.hdf5").resolve())
        
        # binary files header
        header_values = [(self.config.ADC_channel_status[0], self.config.ADC_channel_status[1], self.config.chunk_time, self.config.
        chunk_length, self.config.streaming_time, self.config.packets_to_send)]
        self.header = np.array(header_values, dtype=[('ch1', np.int8), ('ch2', np.int8), ('chunk_time', np.float16), ('chunk_length', np.int32), ('streaming_time', np.int16), ('packets_to_send', np.int32)])

    def update_output_file(self, file_counter):
        '''
        update the numerical value in self.output_file

        Parameters:
        file_counter (int)      Number to update the value to

        Returns:
        self.output_file (str)  Updated file name
        '''
        file_counter_str = str(file_counter)
        counter_suffix = [i for i in self.output_file[-8:-4]]
        counter_suffix[-len(file_counter_str):] = file_counter_str
        self.output_file = self.output_file[:-8] + ''.join(counter_suffix) + self.output_file[-4:]
        return self.output_file
    
    def get_next_output_file(self,file_counter, filename):
        '''
        get the self.output_file name with the updated numerical value, without updating self.output_file

        Parameters:
        file_counter (int)      Number to update the value to

        Returns:
        self.output_file (str)  Updated file name
        '''
        file_counter_str = str(file_counter)
        counter_suffix = [i for i in filename[-8:-4]]
        counter_suffix[-len(file_counter_str):] = file_counter_str
        output_file = filename[:-8] + ''.join(counter_suffix) + filename[-4:]
        return output_file

    def create_hd5f(self, fileDate = None, fileTime = None):

        if fileDate is None and fileTime is None:
            binary_files = [x for x in os.listdir((self.dir / 'data').resolve()) if f"{self.date}_{self.time}" in x]
        else:
            binary_files = [x for x in os.listdir((self.dir / 'data').resolve()) if f"{fileDate}_{fileTime}" in x]

        ch1_data = np.zeros(int(self.packets_to_send*self.samples_in_ADC_half_buffer))
        ch2_data = np.zeros(int(self.packets_to_send*self.samples_in_ADC_half_buffer))
        pointer = 0

        for file in binary_files:
            data1, data2, header = self.read_bin(str((self.dir/'data'/file).resolve()))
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
            config.attrs["CH1_status"] = self.header[0][0]
            config.attrs["CH2_status"] = self.header[0][1]
            config.attrs["chunk_time"] = self.header[0][2]
            config.attrs["samples_per_chunk"] = self.header[0][3]
            config.attrs["total_streaming_time"] = self.header[0][4]
            config.attrs["total_packets_sent"] = self.header[0][5]
        

    def client(self):
        '''
        Client software for data streaming.
        Connects to socket, receives data and writes to the output file.
        
        Parameters: None
        Returns:    None
        '''
        
        # Initialise variables
        num_of_ADC = sum(self.config.ADC_channel_status)   # streaming channels
        written_bytes = 0                           # track bytes in open file
        chunk_count = 0                             # chunk num for file name

        # open file for writing
        file = open(self.output_file, 'wb')
        file.write(self.header.tobytes())

        # connect to socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((self.config.hostIP, self.config.port))

        # receive and write data
        while True:
            
            # receive data
            received_data = s.recv(self.config.bytes_in_ADC_buffer)

            # detect closed connection from server
            if not received_data:
                print("Connection closed by server.")
                file.close()
                break

            # write data
            file.write(received_data)
            written_bytes += len(received_data)

            # roll to next file when chunk limit reached
            if written_bytes >= num_of_ADC*2*self.config.chunk_length:
                file.close()
                chunk_count += 1
                written_bytes = 0
                file = open(self.update_output_file(chunk_count), 'wb')
                file.write(self.header.tobytes())
        
        wait = True

    def read_hd5f_dataset(self, rp=0, ch=0, file=None):
        redpitayas = ['rp1']
        channels = ['ch1', 'ch2']

        if file is None:
            hdf5_file = self.hdf5_output_file
        else:
            hdf5_file = file

        with h5py.File(hdf5_file, 'r') as f:
            data = f['raw_data'][redpitayas[rp]][channels[ch]][()]

        return data

    def read_bin(self, output_file):
        '''
        Read output binary files from data streaming.

        Parameters:
        output_file (str)   binary file with data

        Returns:
        ch1_data (np.arr)   data from channel 1
        ch2_data (np.arr)   data from channel 2
        header (np.arr)     binary file header (ADC CH1 state, ADC CH2 state, chunk time in seconds, chunk sample size, 
                            streaming time in seconds, total packets sent])
        '''


        # read data from file
        with open(output_file, "rb") as f:
            header = np.array([(0, 0, 0, 0, 0, 0)], dtype=[('ch1', np.int8), ('ch2', np.int8), ('chunk_time', np.float16), ('chunk_length', np.int32), ('streaming_time', np.int16), ('packets_to_send', np.int32)])
            header[0][0] = np.fromfile(f, dtype=np.int8, count=1)[0]
            header[0][1] = np.fromfile(f, dtype=np.int8, count=1)[0]
            header[0][2] = np.fromfile(f, dtype=np.float16, count=1)[0]
            header[0][3] = np.fromfile(f, dtype=np.int32, count=1)[0]
            header[0][4] = np.fromfile(f, dtype=np.int16, count=1)[0]
            header[0][5] = np.fromfile(f, dtype=np.int32, count=1)[0]
            data = np.fromfile(f, dtype='<i2')

        # split data according to ADC channel states in header
        if header[0][0] and header[0][1]:
            ch1_data = data[0::2]
            ch2_data = data[1::2]
        elif header[0][0]:
            ch1_data = data
            ch2_data = None
        else:
            ch1_data = None
            ch2_data = data
            
        return ch1_data, ch2_data, header