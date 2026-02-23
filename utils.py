import numpy as np
import os
from datetime import datetime
import matplotlib.pyplot as plt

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

    data_int16 = np.frombuffer(data_bin, dtype='<i2')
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


def readStreamedBin(filename, block_size):
    # read the streamed binary file with the appropriate reading of the header and footers of tcp packets.

    with open(filename, "rb") as f:
        raw = f.read()
    
    numOfPackets = (len(raw)-124)//(block_size*2)
    check = (len(raw)-124)%(block_size*2)

    # header = np.empty(shape=(numOfPackets, 1), dtype=object)
    # data = np.zeros(shape=(numOfPackets, block_size))
    
    offset = 0
    dataFormatSize = np.frombuffer(raw, dtype='<u1', count=4, offset=offset)
    offset += 4
    sizeCh = np.frombuffer(raw, dtype='<u4', count=4, offset=offset)
    offset += 16
    sampleCh = np.frombuffer(raw, dtype='<u4', count=4, offset=offset)
    offset += 4*4 + 4
    lostCount = np.frombuffer(raw, dtype='<u8', count=4, offset=offset)
    offset += 4*8
    oscRate = np.frombuffer(raw, dtype='<u8', count=4, offset=offset)
    offset += 4*8
    segmentLength = np.frombuffer(raw, dtype='<u4', count=1, offset=offset)
    offset += 4 + 4

    header = ADCHeader(dataFormatSize, sizeCh, sampleCh, lostCount, oscRate, segmentLength)

    data = np.frombuffer(raw, dtype='<i2', offset=offset)[offset:offset + block_size]

    return data, header