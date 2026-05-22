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
    return parser.parse_args()


def load_array(file):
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
    


def main():

    args = parse_args()
    allData = np.array([])
    for file in args.data:
        data = load_array(file)
        allData = np.append(allData, data)
    print(np.shape(allData))
    columns = len(args.data)
    print(args.data)
    print(columns)
    allData = np.reshape(allData, (len(data), columns))
    print(np.shape(allData))
    print(allData[1000:1010, 0])
    print(allData[1000:1010, 1])
    plt.plot(allData[:, 1])
    plt.show()
    


if __name__ == "__main__":
    
    main()