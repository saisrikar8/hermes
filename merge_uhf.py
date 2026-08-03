import pandas as pd
from datetime import datetime, timedelta
import re
import glob
import os

def parse_sis_txt(sis_file):
    with open(sis_file, 'r') as f:
        lines = f.readlines()

    # Find the line where data starts (year at line start)
    data_start_idx = 0
    for i, line in enumerate(lines):
        if re.match(r'^\d{4}\s+\d+\s+\d+', line):
            data_start_idx = i
            break

    data_str = ''.join(lines[data_start_idx:])
    from io import StringIO
    sis_df = pd.read_csv(StringIO(data_str), delim_whitespace=True, header=None)

    # Assign column names (adjust as needed for full SIS columns)
    sis_df.columns = ['Year', 'DOY', 'Hr', 'Min', 'Sec'] + [f'flux_{i}' for i in range(sis_df.shape[1] - 5)]

    # Convert Year, DOY, Hr, Min, Sec to datetime
    def ydhms_to_datetime(row):
        dt = datetime(int(row['Year']), 1, 1) + timedelta(days=row['DOY'] - 1,
                                                     hours=row['Hr'],
                                                     minutes=row['Min'],
                                                     seconds=row['Sec'])
        return dt

    sis_df['Timestamp'] = sis_df.apply(ydhms_to_datetime, axis=1)

    return sis_df

def load_uhf_csv(uhf_file):
    # No header, fixed columns: TIME, LO FLAG, DATA QUALITY, FREQUENCY
    colnames = ['TIME', 'LO_FLAG', 'DATA_QUALITY', 'FREQUENCY']
    df = pd.read_csv(uhf_file, header=None, names=colnames)

    # Convert TIME (seconds since J2000) to datetime (J2000 epoch is 2000-01-01 12:00:00 UTC)
    j2000_epoch = datetime(2000, 1, 1, 12, 0, 0)
    df['timestamp'] = df['TIME'].apply(lambda x: j2000_epoch + timedelta(seconds=x))

    return df

def merge_sis_uhf(sis_df, uhf_df, time_tolerance_seconds=300):
    sis_df = sis_df.sort_values('Timestamp').reset_index(drop=True)
    uhf_df = uhf_df.sort_values('timestamp').reset_index(drop=True)

    merged_df = pd.merge_asof(
        uhf_df,
        sis_df,
        left_on='timestamp',
        right_on='Timestamp',
        direction='nearest',
        tolerance=pd.Timedelta(seconds=time_tolerance_seconds)
    )
    return merged_df

if __name__ == "__main__":
    sis_file = "sis_data/2004.txt"  # Your SIS txt file path
    uhf_dir = "mars_data/uhf/"  # Directory containing multiple UHF CSVs

    print("Parsing SIS file...")
    sis_df = parse_sis_txt(sis_file)

    all_merged = []
    uhf_files = glob.glob(os.path.join(uhf_dir, "*.csv"))
    print(f"Found {len(uhf_files)} UHF CSV files to process...")

    for uhf_file in uhf_files:
        print(f"Processing {uhf_file} ...")
        uhf_df = load_uhf_csv(uhf_file)
        merged_df = merge_sis_uhf(sis_df, uhf_df)
        merged_df['source_file'] = os.path.basename(uhf_file)  # Optional: track source file
        all_merged.append(merged_df)

    combined_df = pd.concat(all_merged, ignore_index=True)
    combined_df.to_csv("merged_sis_uhf_all.csv", index=False)
    print("Merged data saved to merged_sis_uhf_all.csv")
