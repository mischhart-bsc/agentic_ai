import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the UTC timestamps to datetime
start_UTC_col = 'start_UTC'
end_UTC_col = 'end_UTC'
peak_UTC_col = 'peak_UTC'
df[start_UTC_col] = pd.to_datetime(df[start_UTC_col])
df[end_UTC_col] = pd.to_datetime(df[end_UTC_col])
df[peak_UTC_col] = pd.to_datetime(df[peak_UTC_col])

# Convert the GOES class column to string to ensure consistency
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Add a helper column to identify strong flares (M or X class)
def is_strong_flare(class_str):
    return class_str.startswith('M') or class_str.startswith('X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].apply(is_strong_flare)

# Extract year from the start_UTC to create a year column
df['start_year'] = df[start_UTC_col].dt.year

# Ensure other numeric columns are properly typed
numeric_columns = [
    '4-10 keV', '10-15 keV', '15-25 keV', '25-50 keV', '50-84 keV',
    'bkg 4-10 keV', 'bkg 10-15 keV', 'bkg 15-25 keV', 'bkg 25-50 keV', 'bkg 50-84 keV',
    'bkg_baseline_4-10 keV', 'hpc_x_solo', 'hpc_y_solo', 'hpc_x_earth', 'hpc_y_earth',
    'hgs_lon', 'hgs_lat', 'hgc_lon', 'hgc_lat', 'solo_position_lat', 'solo_position_lon',
    'solo_position_AU_distance', 'EAR_TDEL', 'GOES_flux_time_of_flare',
    'goes_estimated_min_flux', 'goes_estimated_max_flux', 'goes_estimated_mean_flux'
]
for col in numeric_columns:
    if df[col].dtype == 'object':
        df[col] = pd.to_numeric(df[col], errors='coerce')

# Final check and print dtypes and head
print(df.dtypes)
print(df.head())