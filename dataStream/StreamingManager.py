import subprocess
from pathlib import Path
import socket
from StreamConfig import *
from Client import *
import threading
import ais
from DataAnalysis import *
import psycopg2
import pandas as pd
from datetime import datetime, timezone, timedelta
import pytz
import h5py
import time
import threading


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

        self.ais_conn: psycopg2 = None

    def create_socket_server(self, verbose = False):
        print("Creating socket server...")
        if verbose:
            proc = subprocess.Popen(
                ["ssh", f"root@{self.config.hostIP}",
                "PYTHONPATH=/opt/redpitaya/lib/python/ python3 -u /root/server_main.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT
            )
            def _print_output(p):
                for line in p.stdout:
                    print(f"[RP] {line.decode().rstrip()}")
            threading.Thread(target=_print_output, args=(proc,), daemon=True).start()
        else:
            subprocess.run(["ssh","-f", f"root@{self.config.hostIP}", "PYTHONPATH=/opt/redpitaya/lib/python/ nohup python3 /root/server_main.py > server.log 2>&1 &"])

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
        subprocess.run(['ssh', f"root@{self.config.hostIP}", "pkill -SIGTERM -f 'server_main.py'"])

    def start_stream(self, server_test='stream', hdf5=False, aisData=False):
        '''
        Create a client for streaming and receive data.
        
        Parameters: None
        Returns:    None
        '''

        cli = Client(self.config)
        client_socket = self.connect_socket_client()
        client_socket.sendall(f"{server_test}\n".encode())
        cli.client(client_socket)

        if hdf5:
            data = DataAnalysis(f"{cli.date}_{cli.time}")
            data.create_hd5f()
            if aisData:
                self.connect_ais()
                datetime_str = ais.GMT2_to_UTC(f"{cli.date} {cli.time[:2] + ':' + cli.time[2:4] + ':' + cli.time[4:]}")
                ais.create_hdf5(f"{cli.output_file_template}.hdf5", ais.get_session_entries(self.ais_conn, datetime_str))
                self.disconnect_ais()

    def start_transmit(self, server_test='transmit'):
        '''
        Prompt server to start transmitting, without creating a client.
        '''
        client_socket = self.connect_socket_client()
        # send test selection before process begins
        client_socket.sendall(f"{server_test}\n".encode())

    def quick_look_processor(self, server_test='stream', hdf5=False, aisData = False):
        '''
        Run stream and visualisation in parallel threads.
        '''
        #TODO bring AIS into this (at least at end)
        
        # client streaming
        def stream():
            client_socket = self.connect_socket_client()
            client_socket.sendall(f"{server_test}\n".encode())
            cli.client(client_socket)
            stop_flag.set()            

        # thread setup
        cli = Client(self.config)
        stop_flag = threading.Event()
        stream_thread = threading.Thread(target=stream)
        stream_thread.start()

        # main: data visualisation
        tmpl = f"{cli.date}_{cli.time}"
        dataA = DataAnalysis(tmpl)
        plt.ion()
        counter = 0
        fig, ax = plt.subplots(figsize=(12, 5))
        im = None

        # continously plot range-doppler images throughout streaming
        while not stop_flag.is_set():
            while not Path(cli.get_next_output_bin(counter+1)).is_file():
                if stop_flag.is_set():
                    break
            
            if stop_flag.is_set():
                break
            
            im = dataA.view_rd(counter, fig=fig, ax=ax, im=im)
            counter += 1
            
        # Close
        print("Streaming flag raised.")
        print("Close figure to continue.")
        stream_thread.join()
        plt.ioff()
        plt.show()

        #TODO figure out why stop_flag isn't being set, and thereby stopping my main visualisation thread


    def view_latest_file(self):
        '''
        View RD map of the most recent file in the streaming session.
        '''

        sessionData = DataAnalysis()

        pass

    def get_next_file(self):
        '''
        Return next file in output directory for quick look processor
        '''
        pass

    def connect_ais(self):
        try:
            self.ais_conn = psycopg2.connect(
                host=self.config.aisIP,  # your Pi's IP
                dbname=self.config.ais_dbname,
                user=self.config.ais_user,
                password=self.config.ais_pwrd
            )
            print("AIS connected.")
        except psycopg2.OperationalError:
            print("Error: Could not connect to AIS.")
    
    def disconnect_ais(self):
        self.ais_conn.close()
