import subprocess
import threading
import time
from datetime import datetime
from DataStream import *
import h5py

class Client(DataStream):
    
    def __init__(self):
        super().__init__()

        # Data Output Config
        start_time = datetime.now()
        self.date = start_time.date().strftime("%Y-%m-%d")
        self.time = start_time.time().strftime("%H%M%S")
        self.output_file = (self.dir / 'data' /f"{self.date}_{self.time}_Data.hdf5").resolve()
        self.chunk_length = 5*self.samples_in_half_buffer # number of samples per bin chunk

    def start_remote_server(self):
        '''
        Start the server code on the Red Pitaya, from the client.

        Parameters: None
        Returns:    None
        '''

        subprocess.run([(self.dir / "start_remote_server.sh").resolve()])

    def create_hd5f(self):
        with h5py.File(self.output_file, 'w') as f:
            raw_data = f.create_group("raw_data")
            raw_data.attrs['date'] = self.date
            raw_data.attrs['time'] = self.time
            # create a group for each red pitaya
            rp1 = raw_data.create_group("rp1")
            rp1.create_group("ch1")
            rp1.create_group("ch2")


    def client(self):
        '''
        Client software for data streaming.
        Connects to socket, listens to data and writes to the output file.
        
        Parameters: None
        Returns:    None
        '''
        self.timeValues = [] # record time values

        self.create_hd5f()

        # open file for writing data
        file = h5py.File(self.output_file, 'a')

        if sum(self.ADC_channel_status) == 1:
            channels = ['ch1', 'ch2']
            channel = channels[self.ADC_channel_status.index(1)]

            grp = file['raw_data']['rp1'][channel]

            # connect to socket
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((self.hostIP, self.port))

            written_samples = 0
            data_samples = np.zeros(self.chunk_length)
            chunk_count = 0
            
            # receive and write data
            while True:
                
                received_data = s.recv(self.bytes_in_buffer*2) # buffer size to allow for two channels data to be sent in one packet

                if not received_data:
                    print("Connection closed by server.")

                    if written_samples != 0:
                        grp.create_dataset(f"data_{chunk_count}", data=data_samples[0:chunk_count*self.samples_in_half_buffer])
                
                    break

                data_samples[written_samples:written_samples + self.samples_in_half_buffer] = np.frombuffer(received_data, dtype='<i2')
                written_samples += self.samples_in_half_buffer

                if written_samples == self.chunk_length:
                    written_samples = 0
                    grp.create_dataset(f"data_{chunk_count}", data=data_samples)
                    chunk_count += 1

            # close file
            file.close()
        
        else:
            grp = file['raw_data']['rp1']

            # connect to socket
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((self.hostIP, self.port))

            written_samples = 0
            data_samples = np.zeros(self.chunk_length*2)
            chunk_count = 0
            
            # receive and write data
            while True:
                received_data = s.recv(self.bytes_in_buffer*2) # buffer size to allow for two channels data to be sent in one packet

                if not received_data:
                    print("Connection closed by server.")

                    if written_samples != 0:
                        grp['ch1'].create_dataset(f"data_{chunk_count}", data=data_samples[0:chunk_count*self.samples_in_half_buffer*2:2])
                        grp['ch2'].create_dataset(f"data_{chunk_count}", data=data_samples[1:chunk_count*self.samples_in_half_buffer*2:2])

                        t1 = time.perf_counter() # time recording insert
                        self.timeValues.append(t1 - t0) # time recording insert
                    break

                data_samples[written_samples:written_samples + self.samples_in_half_buffer*2] = np.frombuffer(received_data, dtype='<i2')
                written_samples += self.samples_in_half_buffer*2

                t0 = time.perf_counter() # time recording insert
                if written_samples == self.chunk_length*2: 
                    grp['ch1'].create_dataset(f"data_{chunk_count}", data=data_samples[0::2])
                    grp['ch2'].create_dataset(f"data_{chunk_count}", data=data_samples[1::2])
                    
                    written_samples = 0
                    chunk_count += 1

                t1 = time.perf_counter() # time recording insert
                self.timeValues.append(t1 - t0) # time recording insert

            # close file
            file.close()
        

    def start_stream(self):
        '''
        Start the server and client processes in separate threads for streaming.

        Parameters: None
        Returns:    None
        '''
        # start server
        self.server_thread = threading.Thread(target=self.start_remote_server)
        self.server_thread.start()

        time.sleep(5) # wait for server to start

        # start client
        self.client_thread = threading.Thread(target=self.client)
        self.client_thread.start()
    
    def close_stream_threads(self):
        '''
        Join the server and client threads from streaming.

        Parameters: None
        Returns:    None
        '''
        self.server_thread.join()
        self.client_thread.join()

    # def read_bin_multiChannel(self):
    # REDUNDANT WITH INTERLEAVED DATA + HDF5
    #     with open(self.output_file, "rb") as f:
    #         data = np.fromfile(f, dtype='<i2')
        
    #     ch1_data = []
    #     ch2_data = []

    #     for i in range(int(len(data)/self.samples_in_half_buffer)):
    #         start = i*self.samples_in_half_buffer
    #         end = start + self.samples_in_half_buffer
    #         if i%2 == 0:
    #             ch1_data.extend(data[start:end])
    #         else:
    #             ch2_data.extend(data[start:end])
        
    #     return ch1_data, ch2_data
    
    def read_bin_singleChannel(self):
        with open(self.output_file, "rb") as f:
            data = np.fromfile(f, dtype='<i2')
        
        return data