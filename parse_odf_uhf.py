import os
import struct
import pandas as pd

# Constants for J2000 epoch if needed for time conversion
from datetime import datetime, timedelta
J2000_EPOCH = datetime(2000, 1, 1, 12)  # UTC

def parse_uhfd_csv(filepath):
    """
    Parse UHF Doppler Frequency CSV file.
    Expected columns:
    TIME, LO FLAG, DATA QUALITY, FREQUENCY
    """
    df = pd.read_csv(filepath, header=None, names=['TIME', 'LO_FLAG', 'DATA_QUALITY', 'FREQUENCY'])
    # Convert TIME from seconds since J2000 to datetime
    df['DATETIME'] = df['TIME'].apply(lambda t: J2000_EPOCH + timedelta(seconds=t))
    return df

def parse_odf_ramp_group14(filepath):
    """
    Parse ODF DAT binary file to extract Ramp Group 14 Data (ODF4B14_TABLE)
    Each record is 36 bytes with 9 fields as per label file:
    Fields (byte offsets):
      0-3   : Ramp Start Time - Integer Part (unsigned int)
      4-7   : Ramp Start Time - Fractional Part (unsigned int)
      8-11  : Ramp Rate - Integer Part (signed int)
      12-15 : Ramp Rate - Fractional Part (signed int)
      16-19 : Items 5-6 (bit string, contains Ramp Start Frequency GHz and Station ID)
      20-23 : Ramp Start Frequency - Integer Part (unsigned int)
      24-27 : Ramp Start Frequency - Fractional Part (unsigned int)
      28-31 : Ramp End Time - Integer Part (unsigned int)
      32-35 : Ramp End Time - Fractional Part (unsigned int)
    """
    records = []
    record_size = 36
    with open(filepath, 'rb') as f:
        f.seek(7590 * record_size)  # Start of ODF4B14_TABLE in the file (from label: 7590)
        for _ in range(40):  # 40 records
            data = f.read(record_size)
            if len(data) < record_size:
                break

            # Unpack fields
            (ramp_start_time_int,
             ramp_start_time_frac,
             ramp_rate_int,
             ramp_rate_frac,
             items_5_6,
             ramp_start_freq_int,
             ramp_start_freq_frac,
             ramp_end_time_int,
             ramp_end_time_frac) = struct.unpack('>IIiiI I I I I', data[:36])

            # Items 5-6: parse bitfields
            # items_5_6 is 4 bytes, interpret bits:
            # Bits 1-22: Ramp Start Frequency GHz
            # Bits 23-32: Station ID

            # Extract Ramp Start Frequency GHz (22 bits)
            ramp_start_freq_ghz = (items_5_6 >> 10) & ((1 << 22) -1)
            # Extract Station ID (10 bits)
            station_id = items_5_6 & ((1 << 10) -1)

            record = {
                'Ramp Start Time Integer': ramp_start_time_int,
                'Ramp Start Time Fractional': ramp_start_time_frac,
                'Ramp Rate Integer': ramp_rate_int,
                'Ramp Rate Fractional': ramp_rate_frac,
                'Ramp Start Frequency GHz': ramp_start_freq_ghz,
                'Station ID': station_id,
                'Ramp Start Frequency Integer': ramp_start_freq_int,
                'Ramp Start Frequency Fractional': ramp_start_freq_frac,
                'Ramp End Time Integer': ramp_end_time_int,
                'Ramp End Time Fractional': ramp_end_time_frac,
            }
            records.append(record)

    df = pd.DataFrame(records)
    return df

def parse_all_uhfd(udf_folder):
    """Parse all .CSV UHF Doppler files in folder."""
    dfs = []
    for filename in os.listdir(udf_folder):
        if filename.lower().endswith('.csv'):
            path = os.path.join(udf_folder, filename)
            df = parse_uhfd_csv(path)
            df['source_file'] = filename
            dfs.append(df)
    return pd.concat(dfs, ignore_index=True)

def parse_all_odf(odf_folder):
    """Parse all ODF DAT files in folder, extracting Ramp Group 14 Data."""
    dfs = []
    for filename in os.listdir(odf_folder):
        if filename.lower().endswith('.dat'):
            path = os.path.join(odf_folder, filename)
            df = parse_odf_ramp_group14(path)
            df['source_file'] = filename
            dfs.append(df)
    return pd.concat(dfs, ignore_index=True)


if __name__ == "__main__":
    # Example usage - replace these paths with your actual folder paths
    udf_path = 'mars_data/uhf'
    odf_path = 'mars_data/odf'

    uhfd_df = parse_all_uhfd(udf_path)
    print("Parsed UHFD data:")
    print(uhfd_df.head())

    odf_df = parse_all_odf(odf_path)
    print("Parsed ODF Ramp Group 14 data:")
    print(odf_df.head())

    # You can export data if you want
    uhfd_df.to_csv('uhfd_combined.csv', index=False)
    odf_df.to_csv('odf_ramp_group14_combined.csv', index=False)
