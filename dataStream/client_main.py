##################
# Preamble
##################
# ----- Imports -----
import sys
from pathlib import Path
sys.path.append(str(Path.cwd()))
import time
import traceback

from Client import *
from StreamingManager import *
from StreamConfig import *
from utils import *
from DataAnalysis import *
from client_tests import *

# ----- Functions -----
def main():
      global client_test, server_test
      cli_test_to_run = CLIENT_TESTS[client_test]
      cli_test_to_run(sman=sman, server_test=server_test)

########################n
# Main
########################

# Update remote files
# subprocess.run(['dataStream/send_files.sh'])

# ----- Instantiation -----
config = StreamConfig.from_json()
sman = StreamingManager(config)

# ----- Variables -----
client_test = 'quick_look_processor'
server_test = 'stream'
redpitaya_print = False

CLIENT_TESTS = {
    'stream':   stream,
    'view':     stream_and_view,
    'transmit': transmit,
    'stream_with_ais': stream_with_ais,
    'quick_look_processor' : quick_look_processor
}

SERVER_TESTS = [
    'stream',
    'loopback',
    'transmit'
]

# ----- Run Main -----
try:
    # sman.create_socket_server(verbose=redpitaya_print)
    # main()
    # sman.close_socket_server()
    pass
except KeyboardInterrupt:
    sman.close_socket_server()
    sman.disconnect_ais()
except Exception as e:
    print(f"Unexpected error: {e}")
    print(traceback.print_exc())
    sman.close_socket_server() 
    sman.disconnect_ais()

# f_control = '2026-08-28_155939'
# d_control = DataAnalysis(f_control)
# # d_control.hdf5_to_rd_plot()

# f_exp = '2026-08-28_162053'
# d_exp = DataAnalysis(f_exp)
# # d_exp.hdf5_to_rd_plot()

# d = d_exp

wait = True