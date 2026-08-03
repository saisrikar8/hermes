#!/usr/bin/env python3
"""
Mars ODF (Orbit Data File) Data Extractor
Reads .lbl files to determine structure, then processes corresponding .dat files
"""

import os
import struct
import pandas as pd
from datetime import datetime, timedelta
import glob
from pathlib import Path
import re


class ODFReader:
    def __init__(self):
        # Reference epoch: January 1, 1950, 00:00:00 UTC
        self.reference_epoch = datetime(1950, 1, 1)

    def parse_label_file(self, lbl_path):
        """Parse a PDS label file to extract file structure information"""
        with open(lbl_path, 'r') as f:
            content = f.read()

        # Extract basic file info
        file_info = {}

        # Get file records and record bytes
        file_records_match = re.search(r'FILE_RECORDS\s*=\s*(\d+)', content)
        record_bytes_match = re.search(r'RECORD_BYTES\s*=\s*(\d+)', content)

        if file_records_match:
            file_info['file_records'] = int(file_records_match.group(1))
        if record_bytes_match:
            file_info['record_bytes'] = int(record_bytes_match.group(1))

        # Extract table pointers and their row counts
        tables = {}

        # Find all table pointers (^TABLE_NAME = ("filename", start_record))
        table_pattern = r'\^(\w+)\s*=\s*\("([^"]+)",\s*(\d+)\)'
        table_matches = re.findall(table_pattern, content)

        for table_name, filename, start_record in table_matches:
            tables[table_name] = {
                'filename': filename,
                'start_record': int(start_record),
                'table_name': table_name
            }

        # Find table definitions and their row counts
        table_def_pattern = r'OBJECT\s*=\s*(\w+).*?ROWS\s*=\s*(\d+).*?END_OBJECT\s*=\s*\1'
        table_def_matches = re.findall(table_def_pattern, content, re.DOTALL)

        for table_name, rows in table_def_matches:
            if table_name in tables:
                tables[table_name]['rows'] = int(rows)

        # Extract metadata
        metadata_patterns = {
            'data_set_id': r'DATA_SET_ID\s*=\s*"([^"]*)"',
            'target_name': r'TARGET_NAME\s*=\s*"([^"]*)"',
            'instrument_host_name': r'INSTRUMENT_HOST_NAME\s*=\s*"([^"]*)"',
            'instrument_name': r'INSTRUMENT_NAME\s*=\s*"([^"]*)"',
            'start_time': r'START_TIME\s*=\s*([^\s]+)',
            'stop_time': r'STOP_TIME\s*=\s*([^\s]+)',
            'dsn_station_number': r'DSN_STATION_NUMBER\s*=\s*(\d+)',
            'product_id': r'PRODUCT_ID\s*=\s*"([^"]*)"'
        }

        for key, pattern in metadata_patterns.items():
            match = re.search(pattern, content)
            if match:
                file_info[key] = match.group(1)

        return file_info, tables

    def convert_time_tag(self, integer_part, fractional_part=0):
        """Convert ODF time tag to datetime"""
        # Integer part is seconds since 1950-01-01 00:00:00 UTC
        # Fractional part handling depends on the units specified
        total_seconds = integer_part + (fractional_part / 1000.0 if fractional_part < 2000 else fractional_part / 1e9)
        return self.reference_epoch + timedelta(seconds=total_seconds)

    def read_binary_record(self, file_handle, format_string):
        """Read a binary record with the given format string"""
        try:
            size = struct.calcsize(format_string)
            data = file_handle.read(size)
            if len(data) < size:
                return None
            return struct.unpack(format_string, data)
        except struct.error as e:
            print(f"Struct error: {e}")
            return None

    def decode_bit_field(self, value, start_bit, num_bits, total_bits=32):
        """Extract bits from a value (1-indexed as per ODF spec)"""
        if value is None:
            return 0

        # Handle signed integers
        if value < 0 and total_bits == 32:
            value = value & 0xFFFFFFFF

        # Convert to 0-indexed
        start_bit_0 = start_bit - 1

        # Calculate shift amount
        shift_amount = total_bits - start_bit_0 - num_bits

        if shift_amount < 0:
            return 0

        mask = (1 << num_bits) - 1
        return (value >> shift_amount) & mask

    def process_orbit_data_group(self, file_handle, table_info, file_info):
        """Process orbit data group records"""
        records = []
        rows = table_info.get('rows', 0)
        valid_records = 0
        skipped_records = 0

        print(f"Processing {rows} orbit data records...")

        for i in range(rows):
            # Read 36-byte record: time(4) + time_frac_delay(4) + obs_int(4) + obs_frac(4) + items_6_19(12) + items_20_22(8)
            data = self.read_binary_record(file_handle, '>IIii12s8s')
            if data is None:
                break

            time_int, items_2_3, obs_int, obs_frac, items_6_19_bytes, items_20_22_bytes = data

            # Decode time fractional part and downlink delay from items_2_3
            time_frac = self.decode_bit_field(items_2_3, 1, 10)
            downlink_delay = self.decode_bit_field(items_2_3, 11, 22)

            # Skip invalid timestamps
            if time_int == 0:
                skipped_records += 1
                continue

            timestamp = self.convert_time_tag(time_int, time_frac)

            # Skip clearly invalid dates
            if timestamp.year < 2000:
                skipped_records += 1
                continue

            valid_records += 1

            # Decode items 6-19 (12 bytes = 96 bits)
            items_6_19_int = int.from_bytes(items_6_19_bytes, byteorder='big')

            # Extract bit fields from the 96-bit field
            format_id = self.decode_bit_field(items_6_19_int, 1, 3, 96)
            primary_station = self.decode_bit_field(items_6_19_int, 4, 7, 96)
            transmit_station = self.decode_bit_field(items_6_19_int, 11, 7, 96)
            network_id = self.decode_bit_field(items_6_19_int, 18, 2, 96)
            data_type_id = self.decode_bit_field(items_6_19_int, 20, 6, 96)
            downlink_band = self.decode_bit_field(items_6_19_int, 26, 2, 96)
            uplink_band = self.decode_bit_field(items_6_19_int, 28, 2, 96)
            exciter_band = self.decode_bit_field(items_6_19_int, 30, 2, 96)
            validity_flag = self.decode_bit_field(items_6_19_int, 32, 1, 96)
            item_15 = self.decode_bit_field(items_6_19_int, 33, 7, 96)
            item_16 = self.decode_bit_field(items_6_19_int, 40, 10, 96)
            item_17 = self.decode_bit_field(items_6_19_int, 50, 1, 96)
            ref_freq_high = self.decode_bit_field(items_6_19_int, 51, 22, 96)
            ref_freq_low = self.decode_bit_field(items_6_19_int, 73, 24, 96)

            # Calculate full observable
            observable = obs_int + (obs_frac / 1e9)

            record = {
                'timestamp': timestamp,
                'time_tag_integer': time_int,
                'time_tag_fractional': time_frac,
                'observable': observable,
                'observable_integer': obs_int,
                'observable_fractional': obs_frac,
                'downlink_delay': downlink_delay,
                'format_id': format_id,
                'primary_station_id': primary_station,
                'transmitting_station_id': transmit_station,
                'network_id': network_id,
                'data_type_id': data_type_id,
                'downlink_band_id': downlink_band,
                'uplink_band_id': uplink_band,
                'exciter_band_id': exciter_band,
                'data_validity': validity_flag,
                'item_15': item_15,
                'item_16': item_16,
                'item_17': item_17,
                'reference_frequency_high': ref_freq_high,
                'reference_frequency_low': ref_freq_low
            }

            # Add file metadata
            record.update(file_info)
            records.append(record)

        print(f"Ramp records - Valid: {valid_records}, Skipped: {skipped_records}")
        return records

    def process_ramp_data_group(self, file_handle, table_info, file_info):
        """Process ramp data group records"""
        records = []
        rows = table_info.get('rows', 0)

        print(f"Processing {rows} ramp data records...")

        valid_records = 0
        skipped_records = 0

        for i in range(rows):
            # Read 36-byte ramp record
            data = self.read_binary_record(file_handle, '>IIIIIIIIII')
            if data is None:
                break

            (start_time_int, start_time_frac, rate_int, rate_frac, items_5_6,
             freq_int, freq_frac, end_time_int, end_time_frac, spare) = data

            if start_time_int == 0:
                continue

            # Skip records with invalid time values
            if start_time_int == 0 or end_time_int == 0:
                continue

            # Convert timestamps (fractional part is in nanoseconds for ramp data)
            start_timestamp = self.convert_time_tag(start_time_int, start_time_frac / 1e9)
            end_timestamp = self.convert_time_tag(end_time_int, end_time_frac / 1e9)

            # Skip records with clearly invalid dates
            if start_timestamp.year < 2000 or end_timestamp.year < 2000:
                skipped_records += 1
                if skipped_records <= 3:  # Show first few invalid records for debugging
                    print(f"Skipping ramp record with invalid time: start_int={start_time_int}, end_int={end_time_int}")
                continue

            valid_records += 1

            # Decode frequency and station ID
            freq_ghz = self.decode_bit_field(items_5_6, 1, 22)
            station_id_field = self.decode_bit_field(items_5_6, 23, 10)

            record = {
                'ramp_start_time': start_timestamp,
                'ramp_end_time': end_timestamp,
                'ramp_rate': rate_int + (rate_frac / 1e9),
                'start_frequency_ghz': freq_ghz,
                'start_frequency_hz': freq_int + (freq_frac / 1e9),
                'station_id': station_id_field
            }

            record.update(file_info)
            records.append(record)

        return records

    def process_odf_file(self, lbl_path, dat_path):
        """Process a single ODF file using its label file"""
        print(f"\nProcessing {os.path.basename(lbl_path)}")

        # Parse the label file
        file_info, tables = self.parse_label_file(lbl_path)

        orbit_records = []
        ramp_records = []

        try:
            with open(dat_path, 'rb') as f:
                # Process each table defined in the label
                for table_name, table_info in tables.items():
                    print(f"Found table: {table_name} starting at record {table_info['start_record']}")

                    # Seek to the correct position
                    record_size = file_info.get('record_bytes', 36)
                    start_byte = (table_info['start_record'] - 1) * record_size
                    f.seek(start_byte)

                    # Process based on table type
                    if 'ODF3C' in table_name or 'ORBIT_DATA_GROUP_DATA' in table_name:
                        orbit_records.extend(self.process_orbit_data_group(f, table_info, file_info))
                    elif 'ODF4B' in table_name or 'RAMP_GROUP' in table_name and 'DATA' in table_name:
                        ramp_records.extend(self.process_ramp_data_group(f, table_info, file_info))
                    elif 'ODF1A' in table_name or 'ODF1B' in table_name:
                        # Skip header records for now
                        continue
                    elif 'ODF2A' in table_name or 'ODF2B' in table_name:
                        # Skip identifier records for now
                        continue
                    elif 'ODF8A' in table_name or 'ODF8B' in table_name:
                        # Skip end-of-file records
                        continue
                    else:
                        print(f"Skipping unknown table type: {table_name}")

        except Exception as e:
            print(f"Error processing {dat_path}: {e}")

        return orbit_records, ramp_records, file_info


def main():
    # Directory containing ODF files
    odf_directory = "./mars_data/odf"
    output_directory = "./mars_data/csv"

    # Create output directory if it doesn't exist
    Path(output_directory).mkdir(parents=True, exist_ok=True)

    # Initialize reader
    reader = ODFReader()

    # Find all .lbl files
    lbl_files = glob.glob(os.path.join(odf_directory, "*.lbl"))
    print(f"Found {len(lbl_files)} label files to process")

    all_orbit_data = []
    all_ramp_data = []
    file_summary = []

    for lbl_file in sorted(lbl_files):
        # Find corresponding .dat file
        base_name = os.path.splitext(os.path.basename(lbl_file))[0]
        dat_file = os.path.join(odf_directory, base_name + ".dat")

        if not os.path.exists(dat_file):
            print(f"Warning: No corresponding .dat file found for {lbl_file}")
            continue

        print(f"\n{'=' * 60}")
        orbit_records, ramp_records, file_info = reader.process_odf_file(lbl_file, dat_file)

        if orbit_records:
            all_orbit_data.extend(orbit_records)
            print(f"Extracted {len(orbit_records)} orbit data records")

        if ramp_records:
            all_ramp_data.extend(ramp_records)
            print(f"Extracted {len(ramp_records)} ramp data records")

        # Add to file summary
        file_info['filename'] = os.path.basename(dat_file)
        file_info['label_file'] = os.path.basename(lbl_file)
        file_info['orbit_records'] = len(orbit_records)
        file_info['ramp_records'] = len(ramp_records)
        file_summary.append(file_info)

    # Save to CSV files
    if all_orbit_data:
        orbit_df = pd.DataFrame(all_orbit_data)
        orbit_output = os.path.join(output_directory, "mars_orbit_data.csv")
        orbit_df.to_csv(orbit_output, index=False)
        print(f"\nSaved {len(all_orbit_data)} orbit records to {orbit_output}")

        # Create data type summary
        if 'data_type_id' in orbit_df.columns:
            data_type_summary = orbit_df['data_type_id'].value_counts()
            print("\nData Type Summary:")
            data_type_map = {
                11: "One-way Doppler (Hz)",
                12: "Two-way Doppler (Hz)",
                13: "Three-way Doppler (Hz)",
                21: "One-way total-count phase (cycles)",
                22: "Two-way total-count phase (cycles)",
                23: "Three-way total-count phase (cycles)",
                51: "Azimuth angle (degrees)",
                52: "Elevation angle (degrees)"
            }
            for dtype_id, count in data_type_summary.items():
                dtype_name = data_type_map.get(dtype_id, f"Unknown type {dtype_id}")
                print(f"  {dtype_name}: {count} records")

        # Show time range
        if 'timestamp' in orbit_df.columns:
            print(f"\nTime range: {orbit_df['timestamp'].min()} to {orbit_df['timestamp'].max()}")

    if all_ramp_data:
        ramp_df = pd.DataFrame(all_ramp_data)
        ramp_output = os.path.join(output_directory, "mars_ramp_data.csv")
        ramp_df.to_csv(ramp_output, index=False)
        print(f"Saved {len(all_ramp_data)} ramp records to {ramp_output}")

    if file_summary:
        summary_df = pd.DataFrame(file_summary)
        summary_output = os.path.join(output_directory, "mars_files_summary.csv")
        summary_df.to_csv(summary_output, index=False)
        print(f"Saved file summary to {summary_output}")

    print(f"\n{'=' * 60}")
    print("Processing complete!")
    print(f"Total orbit data records: {len(all_orbit_data)}")
    print(f"Total ramp data records: {len(all_ramp_data)}")
    print(f"Files processed: {len(lbl_files)}")


if __name__ == "__main__":
    main()