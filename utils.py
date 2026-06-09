import matplotlib.pyplot as plt
import numpy as np
import xml.etree.ElementTree as ET
import os
# import matplot2tikz
import json
plt.style.use('thesis.mplstyle')

# def return_list_file_names_in_dir

def round_up_to_mul(num, div):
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

# def read_bin(output_file):
#     '''
#     Read output binary files from data streaming.

#     Parameters:
#     output_file (str)   binary file with data

#     Returns:
#     ch1_data (np.arr)   data from channel 1
#     ch2_data (np.arr)   data from channel 2
#     header (np.arr)     binary file header (ADC CH1 state, ADC CH2 state, chunk time in seconds, chunk sample size, 
#                         streaming time in seconds, total packets sent])
#     '''

#     # read data from file
#     with open(output_file, "rb") as f:
#         header = np.fromfile(f, dtype=np.int32, count=6)
#         data = np.fromfile(f, dtype='<i2')

#     # split data according to ADC channel states in header
#     if header[1] and header[2]:
#         ch1_data = data[0::2]
#         ch2_data = data[1::2]
#     elif header[1]:
#         ch1_data == data
#         ch2_data = None
#     else:
#         ch1_data = None
#         ch2_data = data
        
#     return ch1_data, ch2_data, header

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
    for i in range(0, len(data)-1):
        if abs(data[i]-data[i+1]) > 800:
            jump_idx.append(i)
    return jump_idx

def check_json(json_file):
    with open(json_file, 'r') as file:
        # Load the JSON data from the file object
        variables = json.load(file)

    changes = False

    ##################
    # DAC
    ##################
    dac_decimation = variables['DAC']['dac_decimation']
    if dac_decimation & (dac_decimation - 1) != 0:
        print("Warning: DAC decimation should be a power of 2. Changing...")
        variables['DAC']['dac_decimation'] = 1 << (dac_decimation-1).bit_length()
        changes = True

    output_amplitude = variables['DAC']['output_amplitude']
    if output_amplitude > 1:
        print("Warning: Output amplitude limited to 1V. Changing...")
        variables['DAC']['output_amplitude'] = 1
        changes = True

    ##################
    # ADC
    ##################

    adc_decimation = variables['ADC']['adc_decimation']
    if adc_decimation & (adc_decimation - 1) != 0:
        print("Warning: ADC decimation should be a power of 2. Changing...")
        variables['ADC']['adc_decimation'] = max([1 << (adc_decimation-1).bit_length(), 64])
        changes = True
    elif adc_decimation < 64:
        print("Warning: Minimum ADC decimation is 64. Changing...")
        variables['ADC']['adc_decimation'] = 64
        changes = True
    
    ##################
    # Chirp
    ##################
    sweep_time = variables["chirp"]["sweep_time"]
    if sweep_time < 0.00033 or sweep_time > 0.0622:
        print("Warning: sweep time outside of recommended bounds (0.33ms to 62.5ms). Setting...")
        times = [0.00033, 0.0622]
        variables["chirp"]["sweep_time"] = times[round(sweep_time*10)]
        changes = True

    ##################
    # Memory
    ##################
    bytes_in_ADC_buffer = variables['memory']['ADC_buffer_size_bytes'] 

    if bytes_in_ADC_buffer & (bytes_in_ADC_buffer - 1) != 0:
        print("Warning: ADC buffer size must be a power of 2. Rounding...")
        variables['memory']['ADC_buffer_size_bytes'] = max([1 << (bytes_in_ADC_buffer-1).bit_length(), 4096])
        changes = True
    elif bytes_in_ADC_buffer < 4096:
        print("Warning: ADC buffer size must be at least 4096 bytes. Rounding...")
        variables['memory']['ADC_buffer_size_bytes'] = 4096
        changes = True
    elif bytes_in_ADC_buffer%128 != 0:
        print("Warning: ADC buffer size must be a multiple of 128 bytes. Rounding...")
        variables['memory']['ADC_buffer_size_bytes'] = int(bytes_in_ADC_buffer + 128-(bytes_in_ADC_buffer%128))
        print(f"New ADC buffer size: {bytes_in_ADC_buffer} bytes")
        changes = True
    
    ##################
    # Time
    ##################
    chunk_time_seconds = variables['file_manager']['chunk_time_seconds']
    streaming_time_seconds = variables['streaming']['streaming_time_seconds']
    if chunk_time_seconds > streaming_time_seconds:
        print("Warning: chunk time cannot be more than streaming time. Fixing...")
        variables['streaming']['streaming_time_seconds'] = chunk_time_seconds

    ##################
    # Update Values
    ##################
    if changes:
        with open(json_file, 'w') as file:
            json.dump(variables, file)
    else:
        print("No issues with json file")

wait = True