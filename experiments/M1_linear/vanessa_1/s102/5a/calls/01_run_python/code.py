import pandas as pd

# Load the CSV file
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert relevant columns to appropriate types
# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Convert numeric columns to appropriate types (already correct, but ensuring no issues)
numeric_columns = [
    '4-10 keV', '10-15 keV', '15-25 keV', '25-50 keV', '50-84 keV',
    'bkg 4-10 keV', 'bkg 10-15 keV', 'bkg 15-25 keV', 'bkg 25-50 keV', 'bkg 50-84 keV',
    'bkg_baseline_4-10 keV',
    'hpc_x_solo', 'hpc_y_solo', 'hpc_x_earth', 'hpc_y_earth',
    'hgs_lon', 'hgs_lat', 'hgc_lon', 'hgc_lat',
    'solo_position_lat', 'solo_position_lon',
    'solo_position_AU_distance',
    'EAR_TDEL',
    'GOES_flux_time_of_flare',
    'goes_estimated_min_flux',
    'goes_estimated_max_flux',
    'goes_estimated_mean_flux'
]

for col in numeric_columns:
    if df[col].dtype == 'object':
        df[col] = pd.to_numeric(df[col], errors='coerce')

# Convert boolean columns to boolean
boolean_columns = [
    'att_in', 'error_with_imaging'
]
for col in boolean_columns:
    df[col] = df[col].astype('bool')

# Create helper columns for analysis
# Extract year and month from peak_UTC for time evolution
df['year'] = df['peak_UTC'].dt.year
df['month'] = df['peak_UTC'].dt.month

# Create a 'strong_flare' flag based on goes_estimated_mean_class
# Flares are strong if the GOES class starts with M or X
df['strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Display the data types and head of the dataframe
print(df.dtypes)
print(df.head())