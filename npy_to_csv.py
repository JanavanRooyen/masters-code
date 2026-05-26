#!/usr/bin/env python3
import sys
import argparse
from utils import *
import pickle
from mpl_toolkits.axes_grid1.inset_locator import zoomed_inset_axes, mark_inset, inset_axes
import matplotlib


def parse_args():
    parser = argparse.ArgumentParser(
        description="Load a numpy array and plot or save it."
    )
    parser.add_argument(
        "-d", "--data",
        action='append',
        help="Path to a .npy file containing data to insert as a column"
    )
    parser.add_argument(
        '-c', "--columnNames",
        action='append',
        help ='Column name for csv file, corresponding to the order of data provided.'
    )
    parser.add_argument(
        '-s', '--savePath',
        help='Path for saving the csv file.'
    )
    return parser.parse_args()


def load_npy(file):
    try:
        data = np.load(file)
        print(f"Loaded array with shape {data.shape} and dtype {data.dtype}")
        return data
    except FileNotFoundError:
        print(f"Error: file '{file}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading file: {e}")
        sys.exit(1)
    
def save_as_csv(data, path, col):
    if col:
        col_names = ",".join(col)
        np.savetxt(path, data, delimiter=',', header=col_names, comments='')
        print(f"Data saved to {path}, with column names: {", ".join(col)}")
    else:
        np.savetxt(path, data, delimiter=',')
        print(f"Data saved to {path}")

def load_data_matrix(paths):
    allData = np.array([], dtype=object)
    
    for file in paths:
        data = load_npy(file)
        allData = np.append(allData, data)
    
    columns = len(paths)
    allData = np.reshape(allData, (columns, len(data))).T    

    print(f"Created array of shape {np.shape(allData)}")

    return allData


def main():

    args = parse_args()
    data = load_data_matrix(args.data)
    if args.savePath:
        save_as_csv(data, args.savePath, args.columnNames)
    else:
        save_as_csv(data, args.data[0][:-3]+'csv', args.columnNames)
    


if __name__ == "__main__":
    wait = True
    main()