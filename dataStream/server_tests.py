#!/usr/bin/python3

####################
# Imports
####################

from Server import *
from StreamConfig import *
import sys

def test_loopback(serv: Server):
    if sum(serv.config.DAC_channel_status) < 2:
        print("Error: Both DAC channels need to be activated in config")
        serv.shutdown()
        sys.exit(0)
    
    serv.enable_DMA()
    serv.enable_DMG()

    test_range = float(input("Target range (metres):\n"))
    delay = test_range*2/(3e8)
    print(f"Delay time: {delay} seconds")
    print(f"Margin sizes: {delay*125e6/64} samples")

    trig_src = rp.RP_TRIG_SRC_AWG_PE
    serv.start_DMA(trig_src)
    serv.start_DMG_async(delay)
    
    serv.stream_DMA()

    serv.stop_streaming()
    serv.close_connection()

def test_stream(serv: Server):
    serv.enable_DMA()
    serv.enable_DMG()

    trig_src = rp.RP_TRIG_SRC_AWG_PE
    serv.start_DMA(trig_src)
    serv.start_DMG_sync()

    serv.stream_DMA()

    serv.stop_streaming()
    serv.close_connection()

def test_transmit(serv: Server):
    '''
    Transmit DAC only
    '''
    serv.enable_DMG()
    serv.start_DMG_sync()
    print("Transmitting...")
    input('[Enter] to stop transmitting.')
    serv.stop_DMG()
    serv.release_resources()
    if serv.conn is not None:
        serv.close_connection()

def test_transmit_singleChirp(serv: Server):
    '''
    Transmit a single chirp from the DAC only
    '''
    