#!/usr/bin/python3

from Server import *

serv = Server()
serv.start_DMG_sync()
print("Transmitting...")

def main():
    while True:
        print(f"\nCurrent frequency: {serv.centre_frequency/10**6} MHz")
        print(f"Current amplitude: {serv.output_amplitude} V")
        print(f"Current bandwidth: {serv.bandwidth/1000} kHz")
        print(f"Current sweep time: {serv.sweep_time*1000} ms\n")
        
        command = input('Commands:\n F to change the centre frequency\n A to change the output amplitude\n B to change the bandwidth\n X to stop transmit \n')

        if command.lower() == 'x':
            serv.stop_DMG()
            serv.release_resources()
            print("Closing program")
            break
        elif command.lower() == 'f':
            freq = float(input("New frequency (MHz):\n"))
            serv.stop_DMG()
            serv.centre_frequency = freq*1000000
            serv.enable_DMG()
            serv.define_chirp()
            serv.config_DAC_output()
            serv.start_DMG()
        elif command.lower() == 'b':
            b = float(input("New bandwidth (kHz):\n"))
            serv.stop_DMG()
            serv.bandwidth = b*1000
            serv.enable_DMG()
            serv.define_chirp()
            serv.config_DAC_output()
            serv.start_DMG()
        elif command.lower() == 'a':
            amp = float(input("New amplitude (V):\n"))
            serv.stop_DMG()
            serv.output_amplitude = amp
            serv.enable_DMG()
            serv.define_chirp()
            serv.config_DAC_output()
            serv.start_DMG()


try:
    main()
except KeyboardInterrupt:
    serv.stop_DMG()
    serv.release_resources()
    print("Stopping program")
