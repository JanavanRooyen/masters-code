import subprocess
import threading
import time
from datetime import datetime
from DataStream import *
import h5py

class Client(DataStream):
    
    def __init__(self):
        super().__init__()

        #####################
        # Data Output Config
        #####################

        # output file
        start_time = datetime.now()
        date = start_time.date().strftime("%Y-%m-%d")
        time = start_time.time().strftime("%H%M%S")
        self.output_file = str((self.dir / 'data' /f"{date}_{time}_0000.bin").resolve())
        
        # binary files header
        self.header = np.array([self.ADC_channel_status[0], self.ADC_channel_status[1], self.chunk_length], dtype=np.int32)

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


    def start_remote_server(self):
        '''
        Start the server code on the Red Pitaya, from the client.

        Parameters: None
        Returns:    None
        '''

        subprocess.run([(self.dir / "start_remote_server.sh").resolve()])

    # def create_hd5f(self):
    #     with h5py.File(self.output_file, 'w') as f:
    #         raw_data = f.create_group("raw_data")
    #         raw_data.attrs['date'] = self.date
    #         raw_data.attrs['time'] = self.time
    #         # create a group for each red pitaya
    #         rp1 = raw_data.create_group("rp1")
    #         rp1.create_group("ch1")
    #         rp1.create_group("ch2")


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
            received_data = s.recv(self.bytes_in_buffer)

            # detect closed connection from server
            if not received_data:
                print("Connection closed by server.")
                file.close()
                break

            # write data
            file.write(received_data)
            written_bytes += len(received_data)

            # roll to next file when chunk limit reached
            if written_bytes == num_of_ADC*2*self.chunk_length:
                file.close()
                chunk_count += 1
                written_bytes = 0
                file = open(self.update_output_file(chunk_count), 'wb')
                file.write(self.header.tobytes())

    def start_stream(self):
        '''
        Start the server and client processes in separate threads for streaming.

        Parameters: None
        Returns:    None
        '''
        # start remote server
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