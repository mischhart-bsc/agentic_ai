import pandas as pd

# Load the CSV file
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert specific columns to appropriate types
# Convert GOES class to string (already string in the dataset)
# Convert GOES flux columns to float
df['goes_estimated_min_flux'] = pd.to_numeric(df['goes_estimated_min_flux'], errors='coerce')
df['goes_estimated_max_flux'] = pd.to_numeric(df['goes_estimated_max_flux'], errors='coerce')
df['goes_estimated_mean_flux'] = pd.to_numeric(df['goes_estimated_mean_flux'], errors='coerce')

# Convert other integer columns to int (already integers)
integer_columns = ['4-10 keV', '10-15 keV', '15-25 keV', '25-50 keV', '50-84 keV']
for col in integer_columns:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Convert background and baseline columns to float
background_columns = ['bkg 4-10 keV', 'bkg 10-15 keV', 'bkg 15-25 keV', 'bkg 25-50 keV', 'bkg 50-84 keV', 'bkg_baseline_4-10 keV']
for col in background_columns:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Convert hpc coordinates and solo position to float (already float)
float_columns = ['hpc_x_solo', 'hpc_y_solo', 'hpc_x_earth', 'hpc_y_earth', 'hgs_lon', 'hgs_lat', 'hgc_lon', 'hgc_lat', 'solo_position_lat', 'solo_position_lon', 'solo_position_AU_distance', 'EAR_TDEL']
for col in float_columns:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Create a new column 'start_date' from the 'start_UTC' column
# Parse the start_UTC string to extract YYYY-MM-DD
from datetime import datetime

def parse_start_date(start_utc):
    try:
        dt = datetime.strptime(start_utc, '%Y-%m-%dT%H:%M:%S.%f')
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

df['start_date'] = df['start_UTC'].apply(parse_start_date)

# Ensure that 'goes_estimated_mean_class' is string type
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Save the prepared DataFrame to the interim file
df.to_csv('/interim/stix_flarelist_prepared.csv', index=False)

# Print the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())