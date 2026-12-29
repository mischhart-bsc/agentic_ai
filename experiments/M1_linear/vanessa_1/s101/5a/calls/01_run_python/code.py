import pandas as pd

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert necessary columns to appropriate types
# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Convert numeric columns to appropriate types (already correct types)
# Convert GOES class to string and create a helper column for strong flares
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Create a helper column indicating if the flare is strong (starts with 'M' or 'X')
# Note: The column 'goes_estimated_mean_class' is already a string
mask_strong = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
df['is_strong_flare'] = mask_strong

# Ensure other numeric columns are float or int as required
# For example, ensure GOES flux is float
df['goes_estimated_mean_flux'] = pd.to_numeric(df['goes_estimated_mean_flux'], errors='coerce')

# Final inspection of dtypes and head
print(df.dtypes)
print(df.head())