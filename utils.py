import numpy as np
import os
from datetime import datetime
import matplotlib.pyplot as plt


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