import numpy as np
import os
from datetime import datetime
import matplotlib.pyplot as plt
import time
import glob

class ADCHeader:
    # def __init__(self, ID_PACK, bufferSize, packID, lostFPGA, sizeOfAllChannels, baseRateOSC, baseOSCBits, channel, bitBySample, adcMode):
    #     self.ID_PACK = ID_PACK
    #     self.bufferSize = bufferSize
    #     self.packID = packID
    #     self.lostFPGA = lostFPGA
    #     self.sizeOfAllChannels = sizeOfAllChannels
    #     self.baseRateOSC = baseRateOSC
    #     self.baseOSCBits = baseOSCBits
    #     self.channel = channel
    #     self.bitBySample = bitBySample
    #     self.adcMode = adcMode

    def __init__(self, dataFormatSize, sizeCh, sampleCh, lostCount, oscRate, segmentLength):
        self.dataFormatSize = dataFormatSize
        self.sizeCh = sizeCh
        self.sampleCh = sampleCh
        self.lostCount = lostCount
        self.oscRate = oscRate
        self.segmentLength = segmentLength

def readBinData(filename):
    '''
    Reads a specified binary file, and returns data as 
    an array of signed int16. Assumes binary data is
    little endian.
    
    :param filename: path to binary file
    '''

    with open(filename, 'rb') as file:
        data_bin = file.read()

    data_int16 = np.fromfile(data_bin, dtype='<i2')
    return data_int16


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

    plt.plot(data)
    plt.show()


def readStreamedBin(filename):
    # read the streamed binary file with the appropriate reading of the header and footers of tcp packets.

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
    
    print(f"End of file: {raw.tell() == fileSize}")
        
    return data




def readStreamedBinMultiplePackets(filename, block_size):
    # read the streamed binary file with the appropriate reading of the header and footers of tcp packets.

    raw = open(filename, "rb")

    fileSize = os.path.getsize(filename)
    
    numFullPackets = fileSize//(block_size+124)
    lastPacketSize = fileSize%(block_size+124)

    header = np.empty(shape=numFullPackets+bool(lastPacketSize), dtype=object)
    data = np.zeros(shape=(block_size//2*numFullPackets+lastPacketSize))

    for i in range(numFullPackets+bool(lastPacketSize)):
        dataFormatSize = np.fromfile(raw, dtype='<u1', count=4)
        sizeCh = np.fromfile(raw, dtype='<u4', count=4)
        sampleCh = np.fromfile(raw, dtype='<u4', count=4)
        lostCount = np.fromfile(raw, dtype='<u8', count=4, offset=4)
        oscRate = np.fromfile(raw, dtype='<u8', count=4)
        segmentLength = np.fromfile(raw, dtype='<u4', count=1)

        header[i] = ADCHeader(dataFormatSize, sizeCh, sampleCh, lostCount, oscRate, segmentLength)

        if i == numFullPackets and lastPacketSize:
            data[i*block_size:i*block_size+lastPacketSize] = np.fromfile(raw, dtype='<i2', count=(lastPacketSize-124)//2, offset=4)
        else:
            data[i*block_size//2:(i+1)*block_size//2] = np.fromfile(raw, dtype='<i2', count=block_size//2, offset=4)
            raw.seek(12, 1)

        a = 1

    return data, header


import numpy as np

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


def wait_for_new_file(directory, extension):
    # identify new files, with a specified extension, within a given directory.

    print(f"[*] Watching {directory} for a new {extension} file...")
    existing_files = set(glob.glob(os.path.join(directory, extension)))         # set of .bin files in directory
    
    while True:
        current_files = set(glob.glob(os.path.join(directory, extension)))      # set for finding new .bin files in directory
        new_files = current_files - existing_files                              # new .bin files
        if new_files:
            target = list(new_files)[0]                                         # path for first new file
            print(f"[+] Detected new stream file: {target}")
            return target
        time.sleep(0.2)