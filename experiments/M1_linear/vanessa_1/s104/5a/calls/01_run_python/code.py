import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the start_UTC, end_UTC, and peak_UTC columns to datetime
# We only need to convert if the column is of type str and has a datetime format
for col in ['start_UTC', 'end_UTC', 'peak_UTC']:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# Convert the GOES class column to string to make it easier to work with
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Create a helper column to identify strong flares (GOES class starts with 'M' or 'X')
# We'll create a boolean column named 'is_strong_flare'
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Convert the GOES flux columns to float for consistency
for col in ['goes_estimated_min_flux', 'goes_estimated_max_flux', 'goes_estimated_mean_flux']:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Convert the flare_id column to integer
df['flare_id'] = pd.to_numeric(df['flare_id'], errors='coerce').astype('int64')

# Convert the columns that are already floats or integers to their appropriate types
# These are already correctly typed, but we ensure they are
for col in ['4-10 keV', '10-15 keV', '15-25 keV', '25-50 keV', '50-84 keV',
            'bkg 4-10 keV', 'bkg 10-15 keV', 'bkg 15-25 keV', 'bkg 25-50 keV', 'bkg 50-84 keV',
            'bkg_baseline_4-10 keV', 'hpc_x_solo', 'hpc_y_solo', 'hpc_x_earth', 'hpc_y_earth',
            'hgs_lon', 'hgs_lat', 'hgc_lon', 'hgc_lat', 'solo_position_lat', 'solo_position_lon',
            'solo_position_AU_distance', 'EAR_TDEL', 'sidelobes_ratio', 'goes_estimated_min_class',
            'goes_estimated_max_class', 'goes_estimated_mean_class', 'error_with_imaging']:
    if df[col].dtype == 'object':
        # Try to convert to numeric, if not possible, keep as object
        df[col] = pd.to_numeric(df[col], errors='coerce')

# Print the dtypes and head of the dataframe
print(df.dtypes)
print(df.head())