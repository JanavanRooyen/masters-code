import matplotlib.pyplot as plt
import numpy as np
import xml.etree.ElementTree as ET
import os
import matplot2tikz

# def return_list_file_names_in_dir

def round_up_to_mul(num, div):
    if num%div==0:
        return num
    else:
        return num + div-(num%div)

def files_in_dir(folder):
    '''
    Return list of filenames in the provided directory
    '''
    return os.listdir(folder)

def xml_to_npy(filename):
    '''
    Convert xml file to a saved np array
    '''
    data = read_spectrumAnalyser_XML(filename)
    np.save(f"{filename[:-3]}npy", data)
    print(f"{filename} saved")

def quickPlot(data, x_axis=np.zeros(1)):
    '''
    Plot data using matplotlib. An x-axis is only included if a x_axis array is provided.

    Parameters:
    data (np.arr)   y-data
    x_axis (np.arr) x-data; default empty
    '''

    plt.figure()

    if x_axis.any():
        plt.plot(x_axis, data)
    else:
        plt.plot(data)
    plt.show()
    # plt.pause(0.1)

def read_bin(output_file):
    '''
    Read output binary files from data streaming.

    Parameters:
    output_file (str)   binary file with data

    Returns:
    ch1_data (np.arr)   data from channel 1
    ch2_data (np.arr)   data from channel 2
    header (np.arr)     binary file header (ADC CH1 state, ADC CH2 state, chunk time in seconds, chunk sample size, 
                        streaming time in seconds, total packets sent])
    '''

    # read data from file
    with open(output_file, "rb") as f:
        header = np.fromfile(f, dtype=np.int32, count=6)
        data = np.fromfile(f, dtype='<i2')

    # split data according to ADC channel states in header
    if header[1] and header[2]:
        ch1_data = data[0::2]
        ch2_data = data[1::2]
    elif header[1]:
        ch1_data == data
        ch2_data = None
    else:
        ch1_data = None
        ch2_data = data
        
    return ch1_data, ch2_data, header

def read_spectrumAnalyser_XML(filename):
    '''
    Reads the Field Fox's XML Trace data, returned as a numpy array.

    Parameters:
    filename (str)  XML filename

    Returns:
    data (np arr)   Trade data
    '''
    tree = ET.parse(filename)
    root = tree.getroot()

    data_str = root.find('Data').text
    data = np.array([float(x) for x in data_str.split(',')])

    return data

# used for quick calculations for field fox analysis of chirps
def req_video_sweep_time(tsweep, B, k=5):
    return f"{(1*(10**6)/k)*(tsweep*(10**(-3))/(B*10**3))*10**3} ms"

def calc_fchirp(B, tsweep, points=401):
    return f"{points*(B*10**3)/(1*10**6*tsweep*10**(-3))*10**(-3)} kHz"

def calc_fvid(t, points=401):
    return f"{points/t} kHz"


def find_jumps(data):
    jump_idx = []
    for i in range(0, len(data), 2):
        if abs(data[i]-data[i+1]) > 100:
            jump_idx.append(i)