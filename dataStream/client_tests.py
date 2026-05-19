#################
# Imports
#################

from Client import *
from StreamingManager import *
from StreamConfig import *
from utils import *
from DataAnalysis import *
import ais

def stream_with_qlp(sman: StreamingManager, server_test: str):
    '''
    Run stream in one thread, and QLP in second thread.
    '''

    pass

def stream_with_ais(sman: StreamingManager, server_test: str):
    '''
    Instantiate streaming sessions continuously, and save HDF5, including AIS data, at the end of each session.
    '''

    socket_open = True
    while socket_open:
        sman.start_stream(server_test=server_test, hdf5=True, aisData=True)

        c = (input("Connect another client? [Y/n]\n")).lower()
        while c not in ['y', 'n']:
            c = (input("Input not understood.\nConnect another client? [Y/n]\n")).lower()
        if c == "n":
            socket_open = False

def stream_and_view(sman: StreamingManager, server_test: str):
    '''
    Instantiate streaming sessions continuously, and view files after each session.
    '''
    socket_open = True
    while socket_open:
        sman.start_stream(test=server_test)

        temp = input('File template ([X] to skip):\n')
        while temp.lower() != 'x':
            try:
                d = DataAnalysis(temp)
                img_obj = d.view_rd(0)
                temp = input('File template ([X] to skip):\n')
            except FileNotFoundError:
                temp = input('Error: Incorrect naming convention.\nFile template ([X] to skip):\n')

        c = (input("Connect another client? [Y/n]\n")).lower()
        while c not in ['y', 'n']:
            c = (input("Input not understood.\nConnect another client? [Y/n]\n")).lower()
        if c == "n":
            socket_open = False

def stream(sman: StreamingManager, server_test: str):
    '''
    Instantiate streaming sessions continuously.
    '''
    socket_open = True
    while socket_open:
        sman.start_stream(server_test=server_test)

        c = (input("Connect another client? [Y/n]\n")).lower()
        while c not in ['y', 'n']:
            c = (input("Input not understood.\nConnect another client? [Y/n]\n")).lower()
        if c == "n":
            socket_open = False

def transmit(sman: StreamingManager, server_test: str):
    '''
    Start DAC transmission only.
    '''

    sman.start_transmit(server_test=server_test)
    print("DAC transmitting")
    comm = input('[Enter] to stop DAC transmission\n')

def quick_look_processor(sman: StreamingManager, server_test: str):
    '''
    Test the StreamingManager Quick Look Processor function, allowing for consecutive sessions.
    '''
    socket_open = True
    while socket_open:
        sman.quick_look_processor(server_test=server_test)

        c = (input("Connect another client? [Y/n]\n")).lower()
        while c not in ['y', 'n']:
            c = (input("Input not understood.\nConnect another client? [Y/n]\n")).lower()
        if c == "n":
            socket_open = False