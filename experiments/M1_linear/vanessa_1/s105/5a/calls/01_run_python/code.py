import pandas as pd

# Load the dataset
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert relevant columns to appropriate types
# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Convert GOES class to string if it's not already
if df['goes_estimated_mean_class'].dtype == 'object':
    df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Create a helper column to identify strong flares (M or X class)
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract the month-year from the peak_UTC for time-based analysis
df['peak_month_year'] = df['peak_UTC'].dt.to_period('M')

# Ensure all required columns are of correct types
for col in ['start_UTC', 'end_UTC', 'peak_UTC', 'peak_month_year', 'is_strong_flare']:
    print(f'{col}: {df[col].dtype}')

# Display the first few rows of the dataframe
print(df.head())