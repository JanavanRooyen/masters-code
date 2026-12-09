import psycopg2
import pandas as pd
from datetime import datetime, timezone, timedelta
import pytz
import h5py
import numpy as np

def create_hdf5(hdf5_output_file, df):
    '''
    Saves the AIS information in the dataframe to an HDF5 file, with each MMSI code creating a new subgroup.
    If hdf5 file path exists, information is appended.
    '''

    try:
        f = h5py.File(hdf5_output_file, 'r+')
    except FileNotFoundError:
        f = h5py.File(hdf5_output_file, 'w')
    
    try:
        ais = f.create_group("AIS")
    except ValueError:
        print(f"Error: AIS group already exists in {hdf5_output_file}.")
        return
    
    for mmsi, df_group in df.groupby('mmsi'):
        hdf_group = ais.create_group(str(mmsi))
        hdf_group.create_dataset('lat', data=df_group['lat'].to_numpy())
        hdf_group.create_dataset('lon', data=df_group['lon'].to_numpy())
        hdf_group.create_dataset('speed', data=df_group['speed'].to_numpy())
        hdf_group.create_dataset('course', data=df_group['course'].to_numpy())
        timestamps = df_group['received_at'].to_numpy('O')
        hdf_group.create_dataset('received_at_UTC', data=[x.strftime('%Y-%m-%d %H:%M:%S') for x in timestamps])
        hdf_group.create_dataset('received_at_GMT+2', data=[UTC_to_GMT2(x.strftime('%Y-%m-%d %H:%M:%S')) for x in timestamps])
    
    f.close()
    print(f"{hdf5_output_file[:-4]}[AIS] written.")

def update_live_entries(conn, session_df: pd.DataFrame):
    '''
    Get the new database entries since last entry in the provided dataframe.
    '''

    last_timestamp = session_df['received_at'].max().strftime('%Y-%m-%d %H:%M:%S')
    new_entries = get_session_entries(conn, last_timestamp)
    return pd.concat([session_df, new_entries], ignore_index=True)

def get_session_entries(conn, session_start_datetime: str):
    '''
    Get all database entries, starting from given the UTC date and time
    '''
    df = pd.read_sql(f"""
            SELECT mmsi, lat, lon, speed, heading, course, received_at
            FROM ais_vessel_pos
            WHERE received_at > \'{session_start_datetime}\';
            """, conn)
    
    return df

def get_today_entries(conn):
    '''
    Get all database entries from a streaming session, given the GMT+2 date and time
    '''
    df = pd.read_sql("""
                    SELECT mmsi, lat, lon, speed, heading, course, received_at
                    FROM ais_vessel_pos
                    WHERE received_at > CURRENT_DATE;
                    """, conn)
    
    
    return df

def UTC_to_GMT2(datetime_str: str):
    '''
    Convert UTC time to South Africa, Johannesburg (GMT+2).
    '''

    if [datetime_str.find('-'), datetime_str.find('-', 5), datetime_str.find(' '), datetime_str.find(':'), datetime_str.find(':', 14)] != [4, 7, 10, 13, 16]:
        raise ValueError("Please ensure datetime string is of the format YYYY-mm-dd HH:MM:SS")
    else:
        datetime_object = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
        tz_UTC = pytz.timezone('UTC')
        tz_ZA = pytz.timezone('Africa/Johannesburg')
        datetime_object_aware = tz_UTC.localize(datetime_object)
        converted_datetime_object = datetime_object_aware.astimezone(tz_ZA)

        return converted_datetime_object.strftime('%Y-%m-%d %H:%M:%S')

def GMT2_to_UTC(datetime_str: str):
    '''
    Convert South African (GMT+2) time to UTC (used by AIS-Catcher)
    '''
    if [datetime_str.find('-'), datetime_str.find('-', 5), datetime_str.find(' '), datetime_str.find(':'), datetime_str.find(':', 14)] != [4, 7, 10, 13, 16]:
        raise ValueError("Please ensure datetime string is of the format YYYY-mm-dd HH:MM:SS")
    else:
        datetime_object = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
        tz = pytz.timezone('UTC')
        converted_datetime_object = datetime_object.astimezone(tz)

        return converted_datetime_object.strftime('%Y-%m-%d %H:%M:%S')

def clear_database(conn):
    confirm = input("This will permanently delete all AIS data. Type 'yes' to confirm: ")
    if confirm.lower() != 'yes':
        print("Cancelled.")
        return

    conn.autocommit = True
    cur = conn.cursor()

    cur.execute("TRUNCATE TABLE ais_vessel_pos;")
    cur.execute("TRUNCATE TABLE ais_vessel;")

    cur.close()
    print("Database cleared successfully.")

def delete_entries_between(conn, start_time: str, end_time: str):
    """
    Deletes AIS position entries between two timestamps.
    
    Args:
        start_time: datetime string e.g. '2026-05-18 12:00:00'
        end_time:   datetime string e.g. '2026-05-18 13:00:00'
    """

    confirm = input(f"Delete all entries between {start_time} and {end_time}? Type 'yes' to confirm: ")
    if confirm.lower() != 'yes':
        print("Cancelled.")
        return

    cur = conn.cursor()

    cur.execute("""
        DELETE FROM ais_vessel_pos
        WHERE received_at BETWEEN %s AND %s
    """, (start_time, end_time))

    print(f"Deleted {cur.rowcount} entries.")
    cur.close()

# conn = psycopg2.connect(
#     host="10.42.0.103",  # your Pi's IP
#     dbname="ais",
#     user="ais-pi",
#     password="ais-pi"
# )

# # # ════════════════════════════════════════════════════════════
# # # ----- main -----
# # # ════════════════════════════════════════════════════════════

# # today_utc = datetime.now(timezone.utc).date()
# # now_utc = datetime.now(timezone.utc)
# # today_utc_str = today_utc.strftime("%Y-%m-%d")
# # now_utc_str = now_utc.strftime("%Y-%m-%d %H:%M:%S")
# # yesterday_utc = '2026-05-18 15:00:00'
# # ten_min = now_utc - timedelta(minutes=10)

# df = get_session_entries(conn, '2026-05-18')
# create_hdf5('test.hdf5', df)

# wait = True
