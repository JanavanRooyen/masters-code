#!/usr/bin/python3

##################
# Preamble
##################

# ----- Imports -----

from Server import *
from StreamConfig import *
import signal
import sys
import time
import traceback
from server_tests import *

# ----- Functions -----
def cleanup(signum, frame):
    print("Shutting down...")
    serv.shutdown()
    sys.exit(0)

def main():
    while True:
        if len(sys.argv) > 1:
            test_fn = TESTS.get(sys.argv[1])
            print(f"Running: {test_fn.__name__}")
            test_fn(serv)
            break
        else:
            serv.accept_client_connection()
            # receive test selection from client
            command = serv.conn.recv(64).decode().strip()
            if command == '':
                test_stream(serv)
            else:
                test_fn = TESTS.get(command)
                print(f"Running: {test_fn.__name__}")
                test_fn(serv)

######################
# Main
######################

# ----- Instantiation -----
config = StreamConfig.from_json('/root/streaming_config.json')
serv = Server(config)

# ----- Variables -----
TESTS = {
    'stream':   test_stream,
    'loopback': test_loopback,
    'transmit': test_transmit
}

# ----- Run Main -----
serv.create_socket()

# register a cleanup signal
signal.signal(signal.SIGTERM, cleanup)

try: 
    main()
except KeyboardInterrupt:
    print("Shutting down...")
    serv.shutdown()
    sys.exit(0)
except Exception as e:
    print(f"Unexpected error: {e}")
    print(traceback.print_exc())
    print("Shutting down...")
    serv.shutdown()
    sys.exit(0)