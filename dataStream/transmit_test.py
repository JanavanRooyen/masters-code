#!/usr/bin/python3

from Server import *

serv = Server()
serv.start_DMG()
print("Transmitting...")

def main():
    while True:
        print(f"\nCurrent frequency: {serv.output_frequency}")
        print(f"Current amplitude: {serv.output_amplitude}\n")
        command = input('Commands: \n F to change the frequency\n A to change the output amplitude\n X to stop transmit \n')

        if command.lower() == 'x':
            serv.stop_DMG()
            serv.release_resources()
            print("Closing program")
            break
        elif command.lower() == 'f':
            freq = float(input("New frequency (MHz):\n"))
            serv.stop_DMG()
            serv.output_frequency = freq*1000000
            serv.enable_DMG()
            serv.config_DAC_output()
            serv.start_DMG()
        elif command.lower() == 'a':
            amp = float(input("New amplitude (V):\n"))
            serv.stop_DMG()
            serv.output_amplitude = amp
            serv.enable_DMG()
            serv.config_DAC_output()
            serv.start_DMG()


try:
    main()
except KeyboardInterrupt:
    serv.stop_DMG()
    serv.release_resources()
    print("Stopping program")
