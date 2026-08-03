#!/usr/bin/env python3
"""
Mars Rover Link Margin and Position Analyzer
Calculates transmission link margin and estimates rover position from ODF data
"""

import pandas as pd
import numpy as np
from datetime import datetime
import math
import os


class MarsLinkAnalyzer:
    def __init__(self):
        # DSN Station Coordinates (approximate, in degrees)
        self.dsn_stations = {
            14: {'name': 'Goldstone', 'lat': 35.247, 'lon': -116.798, 'elevation': 1036},
            43: {'name': 'Canberra', 'lat': -35.398, 'lon': 148.982, 'elevation': 688},
            63: {'name': 'Madrid', 'lat': 40.427, 'lon': -4.251, 'elevation': 834}
        }

        # Radio frequency bands (approximate center frequencies in Hz)
        self.frequency_bands = {
            1: 2.3e9,  # S-band
            2: 8.4e9,  # X-band
            3: 32e9  # Ka-band
        }

        # Physical constants
        self.c = 299792458  # Speed of light (m/s)
        self.earth_radius = 6371000  # Earth radius (m)
        self.mars_radius = 3389500  # Mars radius (m)

        # Typical Mars mission parameters (approximate)
        self.typical_mars_distance = 225e9  # Average Earth-Mars distance (m)

    def calculate_path_loss(self, frequency_hz, distance_m):
        """Calculate free space path loss in dB"""
        if distance_m <= 0 or frequency_hz <= 0:
            return np.nan

        # Free space path loss: FSPL = 20*log10(4*pi*d*f/c)
        fspl_db = 20 * np.log10(4 * np.pi * distance_m * frequency_hz / self.c)
        return fspl_db

    def estimate_signal_strength(self, observable, data_type_id, band_id):
        """Estimate received signal strength from observable data"""
        if pd.isna(observable) or data_type_id not in [11, 12, 13]:
            return np.nan

        # For Doppler data, higher precision typically means stronger signal
        # This is a simplified model - actual relationship is more complex

        # Normalize observable to get a signal quality metric
        abs_doppler = abs(observable)

        # Typical Doppler ranges for different signal strengths
        if abs_doppler < 1:  # Very low Doppler - strong signal
            snr_estimate = 25  # dB
        elif abs_doppler < 10:  # Low Doppler
            snr_estimate = 20
        elif abs_doppler < 100:  # Medium Doppler
            snr_estimate = 15
        elif abs_doppler < 1000:  # High Doppler
            snr_estimate = 10
        else:  # Very high Doppler - weak signal
            snr_estimate = 5

        # Adjust for frequency band (higher bands typically have more loss)
        band_factor = {1: 0, 2: -3, 3: -6}.get(band_id, 0)

        return snr_estimate + band_factor

    def calculate_link_margin(self, received_power_dbm, path_loss_db, transmit_power_dbm=20):
        """Calculate link margin in dB"""
        if pd.isna(received_power_dbm) or pd.isna(path_loss_db):
            return np.nan

        # Link margin = Received Power - Minimum Required Power
        # Assuming minimum required power is -120 dBm for data reception
        min_required_power = -120  # dBm

        # Simplified link budget: Tx Power - Path Loss - System Losses + Antenna Gains
        # Assuming typical system parameters
        antenna_gain_tx = 60  # dB (DSN 70m dish)
        antenna_gain_rx = 25  # dB (rover antenna)
        system_losses = 10  # dB (cables, atmosphere, etc.)

        received_power = (transmit_power_dbm + antenna_gain_tx + antenna_gain_rx
                          - path_loss_db - system_losses)

        link_margin = received_power - min_required_power
        return link_margin

    def estimate_distance_from_delay(self, downlink_delay_ns):
        """Estimate distance from signal delay"""
        if pd.isna(downlink_delay_ns) or downlink_delay_ns <= 0:
            return np.nan

        # Convert nanoseconds to seconds and calculate distance
        delay_seconds = downlink_delay_ns * 1e-9
        # Two-way distance (Earth to Mars and back)
        distance_m = (delay_seconds * self.c) / 2

        return distance_m

    def estimate_rover_position_simple(self, timestamp, station_id, azimuth=None, elevation=None, distance=None):
        """Simple rover position estimation (requires external ephemeris for accuracy)"""

        if station_id not in self.dsn_stations:
            return np.nan, np.nan

        station = self.dsn_stations[station_id]

        # This is a VERY simplified model - real positioning needs Mars ephemeris
        # For demonstration purposes only

        if azimuth is not None and elevation is not None:
            # Convert to rough Mars surface coordinates
            # This is extremely simplified and not accurate!

            # Rough estimate assuming Mars is at opposition
            mars_lat = station['lat'] + (elevation - 0) * 0.1  # Very rough approximation
            mars_lon = station['lon'] + (azimuth - 180) * 0.1  # Very rough approximation

            # Clamp to reasonable Mars coordinates
            mars_lat = max(-90, min(90, mars_lat))
            mars_lon = mars_lon % 360
            if mars_lon > 180:
                mars_lon -= 360

            return mars_lat, mars_lon

        # If no angle data, return NaN - cannot estimate position
        return np.nan, np.nan

    def process_orbit_data(self, orbit_df):
        """Process orbit data to calculate link margins and estimate positions"""

        results = []

        print("Processing orbit data for link analysis...")

        for idx, row in orbit_df.iterrows():
            if idx % 1000 == 0:
                print(f"Processing record {idx}/{len(orbit_df)}")

            timestamp = row['timestamp']
            data_type_id = row.get('data_type_id', 0)
            observable = row.get('observable', np.nan)
            station_id = row.get('primary_station_id', 0)
            downlink_band = row.get('downlink_band_id', 2)  # Default to X-band
            downlink_delay = row.get('downlink_delay', np.nan)
            instrument_host_name = row.get('instrument_host_name', '')
            validity = row.get('data_validity', 1)

            # Skip invalid data
            if validity != 0:
                continue

            # Get frequency for path loss calculation
            frequency = self.frequency_bands.get(downlink_band, self.frequency_bands[2])

            # Estimate distance
            if not pd.isna(downlink_delay) and downlink_delay > 0:
                distance = self.estimate_distance_from_delay(downlink_delay)
            else:
                # Use typical Mars distance if no delay data
                distance = self.typical_mars_distance

            # Calculate path loss
            path_loss = self.calculate_path_loss(frequency, distance)

            # Estimate signal strength
            signal_strength = self.estimate_signal_strength(observable, data_type_id, downlink_band)

            # Calculate link margin
            link_margin = self.calculate_link_margin(signal_strength, path_loss)

            # Estimate rover position (very simplified)
            # For angle data, we could use the observable as angle
            rover_lat, rover_lon = np.nan, np.nan

            if data_type_id in [51, 52]:  # Angle data
                if data_type_id == 51:  # Azimuth
                    azimuth = observable
                    rover_lat, rover_lon = self.estimate_rover_position_simple(
                        timestamp, station_id, azimuth=azimuth)
                elif data_type_id == 52:  # Elevation
                    elevation = observable
                    rover_lat, rover_lon = self.estimate_rover_position_simple(
                        timestamp, station_id, elevation=elevation)

            result = {
                'timestamp': timestamp,
                'latitude_of_rover': rover_lat,
                'longitude_of_rover': rover_lon,
                'transmission_link_margin': link_margin,
                'estimated_distance_km': distance / 1000 if not pd.isna(distance) else np.nan,
                'path_loss_db': path_loss,
                'signal_strength_estimate_db': signal_strength,
                'data_type_id': data_type_id,
                'station_id': station_id,
                'frequency_band': downlink_band,
                'instrument_host_name': instrument_host_name,
                'station_name': self.dsn_stations.get(station_id, {}).get('name', 'Unknown')
            }

            results.append(result)

        return pd.DataFrame(results)


def main():
    # Input and output paths
    input_file = "mars_data/csv/mars_orbit_data.csv"
    output_file = "mars_data/csv/mars_link_margin_analysis.csv"

    # Check if input file exists
    if not os.path.exists(input_file):
        print(f"Error: Input file {input_file} not found!")
        print("Please run the ODF extractor first to generate the orbit data CSV.")
        return

    # Load the orbit data
    print("Loading orbit data...")
    orbit_df = pd.read_csv(input_file)
    print(f"Loaded {len(orbit_df)} orbit records")

    # Convert timestamp column to datetime if it's not already
    if 'timestamp' in orbit_df.columns:
        orbit_df['timestamp'] = pd.to_datetime(orbit_df['timestamp'], format='mixed')

    # Initialize analyzer
    analyzer = MarsLinkAnalyzer()

    # Process the data
    results_df = analyzer.process_orbit_data(orbit_df)

    # Save results
    results_df.to_csv(output_file, index=False)
    print(f"\nSaved {len(results_df)} link analysis records to {output_file}")

    # Print summary statistics
    print("\n" + "=" * 60)
    print("LINK ANALYSIS SUMMARY")
    print("=" * 60)

    if len(results_df) > 0:
        print(f"Time range: {results_df['timestamp'].min()} to {results_df['timestamp'].max()}")

        # Link margin statistics
        valid_margins = results_df['transmission_link_margin'].dropna()
        if len(valid_margins) > 0:
            print(f"\nLink Margin Statistics:")
            print(f"  Mean: {valid_margins.mean():.1f} dB")
            print(f"  Min:  {valid_margins.min():.1f} dB")
            print(f"  Max:  {valid_margins.max():.1f} dB")
            print(f"  Std:  {valid_margins.std():.1f} dB")

        # Distance statistics
        valid_distances = results_df['estimated_distance_km'].dropna()
        if len(valid_distances) > 0:
            print(f"\nDistance Statistics:")
            print(f"  Mean: {valid_distances.mean():.0f} km")
            print(f"  Min:  {valid_distances.min():.0f} km")
            print(f"  Max:  {valid_distances.max():.0f} km")

        # Station breakdown
        station_counts = results_df['station_name'].value_counts()
        print(f"\nData by DSN Station:")
        for station, count in station_counts.items():
            print(f"  {station}: {count} records")

        # Position data availability
        position_data = results_df[['latitude_of_rover', 'longitude_of_rover']].dropna()
        print(f"\nPosition estimates available: {len(position_data)} records")

        if len(position_data) > 0:
            print("WARNING: Position estimates are very approximate!")
            print("For accurate rover coordinates, you need:")
            print("  - Mars ephemeris data (JPL DE files)")
            print("  - Precise DSN station coordinates")
            print("  - Atmospheric correction models")
            print("  - Professional orbit determination software")

    print(f"\nProcessing complete! Results saved to {output_file}")


if __name__ == "__main__":
    main()