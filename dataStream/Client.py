from datetime import datetime
from DataStream import *
import h5py
import time
import os

class Client(DataStream):
    
    def __init__(self):
        super().__init__()

        #####################
        # Data Output Config
        #####################

        # output file
        start_time = datetime.now()
        self.date = start_time.date().strftime("%Y-%m-%d")
        self.time = start_time.time().strftime("%H%M%S")
        self.output_file = str((self.dir / 'data' /f"{self.date}_{self.time}_0000.bin").resolve())
        self.hdf5_output_file = str((self.dir / 'data' /f"{self.date}_{self.time}.hdf5").resolve())
        
        # binary files header
        self.header = np.array([self.ADC_channel_status[0], self.ADC_channel_status[1], self.chunk_time, self.chunk_length, self.streaming_time, self.packets_to_send], dtype=np.int32)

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

    def create_hd5f(self):

        files = [x for x in str(os.listdir(((self.dir / 'data').resolve()))) if f"{self.date}_{self.time}" in x]
        # read bin data and append into one array per channel

        # with h5py.File(self.hdf5_output_file, 'w') as f:
        #     raw_data = f.create_group("raw_data")
        #     # create a group for each red pitaya
        #     rp1 = raw_data.create_group("rp1")

        #     # create dataset for each ADC channel
        #     rp1.create_dataset("ch1", data=)
        #     rp1.create_group("ch2")

        #     config = f.create_group("config")
        #     config.attrs["CH1_status"] = self.ADC_channel_status[0]
        #     config.attrs["CH2_status"] = self.ADC_channel_status[1]
        #     config.attrs["chunk_time"] = self.chunk_time
        #     config.attrs["samples_per_chunk"] = self.chunk_length
        #     config.attrs["total_streaming_time"] = self.streaming_time
        #     config.attrs["total_packets_sent"] = self.packets_to_send


    def client(self):
        '''
        Client software for data streaming.
        Connects to socket, receives data and writes to the output file.
        
        Parameters: None
        Returns:    None
        '''
        
        # Initialise variables
        num_of_ADC = sum(self.ADC_channel_status)   # streaming channels
        written_bytes = 0                           # track bytes in open file
        chunk_count = 0                             # chunk num for file name

        # open file for writing
        file = open(self.output_file, 'wb')
        file.write(self.header.tobytes())

        # connect to socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((self.hostIP, self.port))

        # receive and write data
        while True:
            
            # receive data
            received_data = s.recv(self.bytes_in_ADC_buffer)

            # detect closed connection from server
            if not received_data:
                print("Connection closed by server.")
                file.close()
                break

            # write data
            file.write(received_data)
            written_bytes += len(received_data)

            # roll to next file when chunk limit reached
            if written_bytes >= num_of_ADC*2*self.chunk_length:
                file.close()
                chunk_count += 1
                written_bytes = 0
                file = open(self.update_output_file(chunk_count), 'wb')
                file.write(self.header.tobytes())
        
        wait = True