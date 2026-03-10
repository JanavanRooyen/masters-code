import numpy as np
import os
from datetime import datetime
import matplotlib.pyplot as plt
import subprocess
import threading
import socket


def startSocket(IP, port):
    # create socket
    try: 
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM) 
        print ("Socket successfully created")
    except socket.error as err: 
        print ("socket creation failed with error %s" %(err))

    # allow reuse of addresses
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # bind socket to network interface
    s.bind((IP, port))

    # listen for connections
    s.listen()
    print("Socket is listening...")

    # accept connection from client
    conn, addr = s.accept()
    print(f"Connected by {addr}")


def mostRecentFile(srcDir):
    '''
    Returns filename for most recent binary file in source directory.
    
    :param srcDir: source directory path string
    '''

    filesInDir = [file for file in os.listdir(srcDir) if file[-3:] == 'bin']

    ip = '10.42.0.42'
    ipLen = len(ip)
    ipIdx = filesInDir[0].find(ip)
    dateIdx = ipIdx + ipLen+1
    dateTimeFormat = '%Y-%m-%d_%H-%M-%S'

    dateTimeObjects = []

    for file in filesInDir:
        dateTimeStr = file[dateIdx:len(file)-4]
        dateTimeObjects.append(datetime.strptime(dateTimeStr, dateTimeFormat))

    return filesInDir[np.argmax(dateTimeObjects)]


def quickPlot(data):
    '''
    Plot y-data with no more information, using matplotlib.
    
    :param data: array of data values to be plotted
    '''

    plt.figure()
    plt.plot(data)
    plt.pause(0.1)


def readStreamedBin(filename):
    '''read the streamed binary file with the appropriate reading of the header and footers of tcp packets.
    '''

    raw = open(filename, "rb")
    fileSize = os.path.getsize(filename) # file size in bytes
    data = [[], [], [], []]

    while raw.tell() < fileSize:
        # Read header
        dataFormatSize = np.fromfile(raw, dtype='<u1', count=4)
        sizeCh = np.fromfile(raw, dtype='<u4', count=4)
        sampleCh = np.fromfile(raw, dtype='<u4', count=4)
        lostCount = np.fromfile(raw, dtype='<u8', count=4, offset=4)
        oscRate = np.fromfile(raw, dtype='<u8', count=4)
        segmentLength = np.fromfile(raw, dtype='<u4', count=1)

        # Read data
        raw.seek(4, 1)
        for channel in range(4):
            if sampleCh[channel] > 0:
                data[channel] = data[channel]+(np.fromfile(raw, dtype='<i2', count=sampleCh[channel]).tolist())
        raw.seek(12, 1)
        
    return data


def find_flat_regions(data, center=-1000, tolerance=100, min_length=5):
    """
    Find flat regions in data where values stay within [center-tolerance, center+tolerance].
    
    Parameters:
        data       : 1D numpy array of int16 samples
        center     : expected flat value (default -1000)
        tolerance  : how far from center counts as flat (default 100)
        min_length : minimum number of consecutive samples to count as a region (default 5)
    
    Returns:
        list of (start_index, end_index, length) tuples
    """
    # Boolean mask: True where sample is within band
    in_band = (data >= center - tolerance) & (data <= center + tolerance)
    
    regions = []
    i = 0
    while i < len(in_band):
        if in_band[i]:
            # Found start of a flat region - find where it ends
            j = i
            while j < len(in_band) and in_band[j]:
                j += 1
            length = j - i
            if length >= min_length:
                regions.append((i, j-1, length))
            i = j
        else:
            i += 1
    
    return regions

def streamADC():
    stop_event = threading.Event()
    client_thread = threading.Thread(target=run_client, args=(stop_event,))
    client_thread.start()
    return stop_event

def run_client(stop_event):
    subprocess.run([
        './rpsa_client_v1',
        '-s',
        '-h', '10.42.0.42',
        '-f', 'bin',
        '-d', 'data',
        '-l', '3000000',
        '-n', '600000'
    ])
    stop_event.set()