from datetime import datetime
# from DataStream import *
import numpy as np
import h5py
import time
import os
from StreamConfig import *
import socket
from pathlib import Path
import json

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
        self.output_dir = str((self.dir / 'data' /f"{self.date}_{self.time}").resolve())
        self.output_file_template = str((self.dir / 'data' /f"{self.date}_{self.time}"/f"{self.date}_{self.time}").resolve())
        
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        
        # self.output_file = str((self.dir / 'data' /f"{self.date}_{self.time}_0000.bin").resolve())
        # self.hdf5_output_file = str((self.dir / 'data' /f"{self.date}_{self.time}.hdf5").resolve())
        
        # # binary files header
        # header_values = [(self.config.ADC_channel_status[0], self.config.ADC_channel_status[1],self.config.dec_ADC, self.config.dec_DAC, self.config.chunk_time, self.config.chunk_length, self.config.streaming_time, self.config.packets_to_send, self.config.samples_in_ADC_half_buffer, self.config.samples_in_DAC_buffer)]
        # self.header = np.array(header_values, dtype=[('ch1', np.int8), ('ch2', np.int8), ('dec_ADC', np.int32), ('dec_DAC', np.int32), ('chunk_time', np.float16), ('chunk_length', np.int32), ('streaming_time', np.int16), ('total_packets_sent', np.int32), ('samples_in_ADC_half_buffer', np.int32), ('samples_in_DAC_buffer', np.int32)])

        self._save_config()
    
    def _get_config_dict(self):
        config_dict = {
            "ADC": {
                "adc_decimation": self.config.dec_ADC,
                "channel_state_1": self.config.ADC_channel_status[0],
                "channel_state_2": self.config.ADC_channel_status[1],
                "trigger_level": 0
            },
            "DAC": {
                "dac_decimation": self.config.dec_DAC,
                "channel_state_1": self.config.DAC_channel_status[0],
                "channel_state_2": self.config.DAC_channel_status[1],
                "output_type": self.config.output_type,
                "centre_frequency": self.config.centre_frequency,
                "output_amplitude": self.config.output_amplitude
            },
            "chirp": {
                "bandwidth": self.config.bandwidth,
                "sweep_time": self.config.sweep_time,
                "derive_sweep_time": self.config.derive_sweep_time,
                "blind_range": self.config.blind_range
            },
            "socket": {
                "IP": self.config.hostIP,
                "port": self.config.port
            },
            "memory": {
                "ADC_buffer_size_bytes": self.config.bytes_in_ADC_buffer,
                "ADC_buffer_size_samples": self.config.samples_in_ADC_buffer,
                "ADC_half-buffer_size_bytes": self.config.bytes_in_ADC_half_buffer,
                "ADC_half-buffer_size_samples": self.config.samples_in_ADC_half_buffer,
                "DAC_buffer_size_samples": self.config.samples_in_DAC_buffer
            },
            "file_manager": {
                "chunk_time_seconds": self.config.chunk_time,
                "chunk_time_samples": self.config.chunk_length
            },
            "streaming": {
                "streaming_time_seconds": self.config.streaming_time,
                "streaming_time_packets": self.config.packets_to_send
            },
            "ais":{
                "IP": self.config.aisIP,
                "dbname": self.config.ais_dbname,
                "user": self.config.ais_user,
                "password": self.config.ais_pwrd
            }
        }

        return config_dict

    def _save_config(self):

        filename = self.output_file_template + '.json'
        with open(filename, 'w') as file:
            json.dump(self._get_config_dict(), file, indent=4)

    def get_next_output_file(self,file_counter):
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
        output_file = self.output_file_template + '_' + ''.join(counter_suffix)
        return output_file
    
    def get_next_output_bin(self, file_counter):
        return self.get_next_output_file(file_counter) + '.bin'

    

    # def client(self, client_socket: socket):
    #     '''
    #     Client software for data streaming.
    #     Connects to socket, receives data and writes to the output file.
        
    #     Parameters: None
    #     Returns:    None
    #     '''
        
    #     # Initialise variables
    #     num_of_ADC = sum(self.config.ADC_channel_status)   # streaming channels
    #     written_bytes = 0                           # track bytes in open file
    #     chunk_count = 0                             # chunk num for file name

    #     # open file for writing
    #     file = open(self.get_next_output_bin(chunk_count), 'wb')
    #     # file.write(self.header.tobytes())

    #     s = client_socket

    #     print("Receiving data...")

    #     # receive and write data
    #     while True:
            
    #         # receive data
    #         received_data = s.recv(self.config.bytes_in_ADC_buffer)

    #         # detect closed connection from server
    #         if not received_data:
    #             print("Connection closed by server.")
    #             file.close()
    #             break

    #         # write data
    #         file.write(received_data)
    #         written_bytes += len(received_data)

    #         # roll to next file when chunk limit reached
    #         if written_bytes > num_of_ADC*2*self.config.chunk_length:
    #             file.close()
    #             chunk_count += 1
    #             written_bytes = 0
    #             file = open(self.get_next_output_bin(chunk_count), 'wb')
    #             # file.write(self.header.tobytes())

    def client(self, client_socket: socket):
        '''
        Client software for data streaming.
        Receives data and writes it to chunked output files. Only whole server packets
        (each an integer number of chirps) are written, so every file starts on a chirp boundary.
        '''

        num_of_ADC = sum(self.config.ADC_channel_status)                      # streaming channels
        packet_bytes = num_of_ADC * 2 * self.config.samples_in_ADC_half_buffer  # bytes per server packet
        packets_per_file = int(np.ceil(num_of_ADC * 2 * self.config.chunk_length / packet_bytes))

        chunk_count = 0
        packets_in_file = 0
        buf = bytearray()
        file = None

        s = client_socket
        print("Receiving data...")

        while True:
            received_data = s.recv(65536)

            # detect closed connection from server
            if not received_data:
                print("Connection closed by server.")
                if buf:
                    print(f"Warning: discarding {len(buf)} trailing bytes (incomplete packet).")
                break

            buf += received_data

            # write whole packets only
            while len(buf) >= packet_bytes:
                if file is None:
                    file = open(self.get_next_output_bin(chunk_count), 'wb')

                file.write(buf[:packet_bytes])
                del buf[:packet_bytes]
                packets_in_file += 1

                # roll to next file on a packet (= chirp) boundary
                if packets_in_file == packets_per_file:
                    file.close()
                    file = None
                    chunk_count += 1
                    packets_in_file = 0

        if file is not None:
            file.close()
        
