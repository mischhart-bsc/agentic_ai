import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and data types to understand the structure
print("First few rows:\n", df.head())
print("\nData types:\n", df.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Extract the date part and convert to datetime
def parse_timestamp(timestamp_str):
    if pd.isna(timestamp_str):
        return pd.NaT
    try:
        # Parse the string in format 'YYYY-MM-DDTHH:MM:SS.SSS'
        dt = pd.to_datetime(timestamp_str, format='%Y-%m-%dT%H:%M:%S.%f')
        return dt
    except Exception as e:
        print(f'Error parsing timestamp {timestamp_str}: {e}')
        return pd.NaT

# Apply parsing to the start_UTC, peak_UTC, and end_UTC columns
df['start_datetime'] = df['start_UTC'].apply(parse_timestamp)
df['peak_datetime'] = df['peak_UTC'].apply(parse_timestamp)
df['end_datetime'] = df['end_UTC'].apply(parse_timestamp)

# Extract month from the datetime objects (YYYY-MM)
df['start_month'] = df['start_datetime'].dt.to_period('M')
df['peak_month'] = df['peak_datetime'].dt.to_period('M')
df['end_month'] = df['end_datetime'].dt.to_period('M')

# Verify the extraction
print("Sample of extracted months:")
print(df[['start_UTC', 'start_month']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
 df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Extract the date part and convert to datetime
def parse_timestamp(timestamp_str):
    if pd.isna(timestamp_str):
        return pd.NaT
    try:
        # Parse the string in format 'YYYY-MM-DDTHH:MM:SS.SSS'
        dt = pd.to_datetime(timestamp_str, format='%Y-%m-%dT%H:%M:%S.%f')
        return dt
    except Exception as e:
        print(f'Error parsing timestamp {timestamp_str}: {e}')
        return pd.NaT

# Apply parsing to the start_UTC, peak_UTC, and end_UTC columns
df['start_datetime'] = df['start_UTC'].apply(parse_timestamp)
 df['peak_datetime'] = df['peak_UTC'].apply(parse_timestamp)
 df['end_datetime'] = df['end_UTC'].apply(parse_timestamp)

# Extract month from the datetime objects (YYYY-MM)
 df['start_month'] = df['start_datetime'].dt.to_period('M')
 df['peak_month'] = df['peak_datetime'].dt.to_period('M')
 df['end_month'] = df['end_datetime'].dt.to_period('M')

# Group by month to count flares per month
monthly_flares = df.groupby('start_month').size().reset_index(name='flare_count')

# Sort by month to ensure chronological order
monthly_flares = monthly_flares.sort_values('start_month')

# Display the result
print("Monthly flare counts:")
print(monthly_flares)