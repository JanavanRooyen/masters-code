import subprocess
import threading
import time
from DataStream import *

class StreamingManager():

    def __init__(self, clientObj):
        '''
        Initialise a StreamingManager object. Creates a client and server thread for streaming in parallel.

        Parameters:
        clientObj (obj)     Instance of Client class being used for streaming.

        Returns: None
        '''

        self.server_thread = threading.Thread(target=self.start_remote_server)
        self.client_thread = threading.Thread(target=clientObj.client)
        self.dir = Path(__file__).parent

        self.remote_programs = {
            'stream':   'stream_server.py',
            'loop-back':    'loopBack_server.py'
        }

        print("Select a remote program:")
        while True:
            for x in list(self.remote_programs.keys()):
                print(x)
            program = input("> ")
            if program in self.remote_programs.keys():
                self.program = self.remote_programs[program]
                break
            print("Not available. Please select one of the following programs:")



    def start_stream(self):
        '''
        Start the server and client processes in separate threads for streaming.

        Parameters: None
        Returns:    None
        '''

        # start remote server
        self.server_thread.start()

        # wait for server to start
        time.sleep(10)

        # start client
        self.client_thread.start()

    def close_stream_threads(self):
        '''
        Join the server and client threads from streaming.

        Parameters: None
        Returns:    None
        '''
        self.server_thread.join()
        self.client_thread.join()

    def start_remote_server(self):
        '''
        Start the server code on the Red Pitaya, from the client.

        Parameters: None
        Returns:    None
        '''

        subprocess.run(['ssh', '-t', 'root@10.42.0.42', f"bash -l -c 'python3 {self.program}'"], text=True)

# ssh -t root@10.42.0.42 'bash -l -c "python3 {file}"'