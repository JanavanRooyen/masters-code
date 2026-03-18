import subprocess
import threading
import time
from DataStream import *

class Client(DataStream):
    
    def __init__(self):
        super().__init__()

        # Data Output Config
        self.output_file = (self.dir / "data.bin").resolve()

    def start_remote_server(self):
        '''
        Start the server code on the Red Pitaya, from the client.

        Parameters: None
        Returns:    None
        '''

        subprocess.run([(self.dir / "start_remote_server.sh").resolve()])

    def client(self):
        '''
        Client software for data streaming.
        Connects to socket, listens to data and writes to the output file.
        
        Parameters: None
        Returns:    None
        '''

        # open file for writing data
        file = open(self.output_file, 'wb')

        # connect to socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((self.hostIP, self.port))

        # receive and write data
        while True:
            data = s.recv(self.bytes_in_buffer*2) # buffer size to allow for two channels data to be sent in one packet

            if not data:
                print("Connection closed by server.")
                break

            file.write(data)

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

    def read_bin_multiChannel(self):
        with open(self.output_file, "rb") as f:
            data = np.fromfile(f, dtype='<i2')
        
        ch1_data = []
        ch2_data = []

        for i in range(int(len(data)/self.samples_in_half_buffer)):
            start = i*self.samples_in_half_buffer
            end = start + self.samples_in_half_buffer
            if i%2 == 0:
                ch1_data.extend(data[start:end])
            else:
                ch2_data.extend(data[start:end])
        
        return ch1_data, ch2_data
    
    def read_bin_singleChannel(self):
        with open(self.output_file, "rb") as f:
            data = np.fromfile(f, dtype='<i2')
        
        return data