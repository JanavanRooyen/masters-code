import subprocess
from pathlib import Path
import socket
from StreamConfig import *
from Client import *

class StreamingManager():

    def __init__(self, config: StreamConfig):
        '''
        Initialise a StreamingManager object. Creates a client and server thread for streaming in parallel.

        Parameters:
        clientObj (obj)     Instance of Client class being used for streaming.

        Returns: None
        '''

        self.config = config

        self.dir = Path(__file__).parent


    def create_socket_server(self):
        print("Creating socket server...")
        subprocess.run(["ssh","-f", f"root@{self.config.hostIP}", "PYTHONPATH=/opt/redpitaya/lib/python/ nohup python3 /root/stream_server.py > server.log 2>&1 &"])

    def connect_socket_client(self):
        # connect to socket
        print("Connecting client...")
        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((self.config.hostIP, self.config.port))
                print("Connected to socket")
                return s
            except (ConnectionRefusedError, socket.error):
                s.close()

    def close_socket_server(self):
        print("Closing socket server...")
        subprocess.run(['ssh', f"root@{self.config.hostIP}", "pkill -SIGTERM -f 'stream_server.py'"])

    def start_stream(self, test=''):
        '''
        Create a client for streaming and receive data.
        
        Parameters: None
        Returns:    None
        '''

        cli = Client(self.config)
        client_socket = self.connect_socket_client()

        # send test selection before process begins
        client_socket.sendall(f"{test}\n".encode())

        cli.client(client_socket)

    def start_transmit(self, test='transmit'):
        '''
        Prompt server to start transmitting, without creating a client.
        '''
        client_socket = self.connect_socket_client()
        # send test selection before process begins
        client_socket.sendall(f"{test}\n".encode())
