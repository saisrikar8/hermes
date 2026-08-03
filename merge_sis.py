import pandas as pd
from datetime import datetime, timedelta
import numpy as np
from pathlib import Path

def parse_ace_sis_line(line):
    # The ACE SIS data columns start with year, day_of_year, hour, min, sec
    parts = line.strip().split()
    year = int(parts[0])
    day_of_year = int(parts[1])
    hour = int(parts[2])
    minute = int(parts[3])
    sec = float(parts[4])  # seconds can be fractional

    # Construct a datetime object for this timestamp (UTC)
    dt = datetime(year, 1, 1) + timedelta(days=day_of_year-1, hours=hour, minutes=minute, seconds=sec)

    # The rest are floating point ACE SIS flux and count measurements + solar flag
    values = parts[5:]
    # Convert to float where possible, else NaN
    floats = []
    for v in values:
        try:
            floats.append(float(v))
        except:
            floats.append(np.nan)

    return dt, floats

def load_rover_data(rover_csv_path):
    # Load rover data CSV, ensure timestamp parsed to datetime
    df_rover = pd.read_csv(rover_csv_path)
    df_rover['timestamp'] = pd.to_datetime(df_rover['timestamp'], format='mixed')
    return df_rover

def find_closest_rover_row(df_rover, target_dt):
    # Find the closest rover timestamp to target_dt, returns that row
    # Assumes df_rover['timestamp'] sorted ascending
    # Use searchsorted for fast approximate lookup
    timestamps = df_rover['timestamp'].values
    pos = np.searchsorted(timestamps, np.datetime64(target_dt))
    if pos == 0:
        closest = df_rover.iloc[0]
    elif pos == len(df_rover):
        closest = df_rover.iloc[-1]
    else:
        before = df_rover.iloc[pos-1]
        after = df_rover.iloc[pos]
        if abs(after['timestamp'] - target_dt) < abs(target_dt - before['timestamp']):
            closest = after
        else:
            closest = before
    return closest

def process_ace_sis_and_merge(ace_sis_path, rover_csv_path, output_csv_path):
    # Load rover data
    df_rover = load_rover_data(rover_csv_path)
    df_rover = df_rover.sort_values('timestamp').reset_index(drop=True)

    merged_rows = []

    in_data_section = False

    with open(ace_sis_path, 'r') as f:
        for line in f:
            if line.startswith("BEGIN DATA"):
                in_data_section = True
                continue
            if not in_data_section:
                continue
            if not line.strip():
                continue

            dt, ace_values = parse_ace_sis_line(line)

            # Filter timestamps from Jan 1 2004 to Mar 31 2004 inclusive
            if dt < datetime(2004, 1, 1) or dt > datetime(2004, 3, 31, 23, 59, 59):
                continue

            # Find closest rover data row by timestamp
            rover_row = find_closest_rover_row(df_rover, dt)

            # Create combined dictionary / row:
            combined = {
                'ace_timestamp': dt,
            }

            # Add ACE SIS values with proper column names (simplified)
            # You may want to adjust column names for ACE flux/count columns
            # For example, flux_He1, flux_He2, ... , cnt_He1, ...
            for i, val in enumerate(ace_values):
                combined[f'ace_value_{i}'] = val

            # Add rover columns (except timestamp to avoid duplication)
            for col in df_rover.columns:
                if col != 'timestamp':
                    combined[f'rover_{col}'] = rover_row[col]

            merged_rows.append(combined)

    # Convert list of dicts to DataFrame
    df_merged = pd.DataFrame(merged_rows)

    # Save to CSV
    df_merged.to_csv(output_csv_path, index=False)
    print(f"Saved merged ACE+rover data to {output_csv_path}")

if __name__ == "__main__":
    # Example usage
    ace_sis_path = "sis_data/2004.txt"  # path to your ACE SIS data file
    rover_csv_path = "mars_data/csv/mars_link_margin_location.csv"  # output from your rover lat/lon script
    output_csv_path = "mars_data/csv/merged_sis.csv"

    process_ace_sis_and_merge(ace_sis_path, rover_csv_path, output_csv_path)
