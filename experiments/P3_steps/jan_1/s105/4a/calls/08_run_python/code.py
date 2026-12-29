import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows to understand the data
print(df.head())

# Display the data types of the columns
print('\nData types:\n', df.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Use peak_UTC as the representative time of the flare
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Extract year and month from the peak_UTC timestamp
df['year'] = df['peak_UTC'].dt.year
df['month'] = df['peak_UTC'].dt.month

# Create a 'month_year' column combining year and month
df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)

# Display the first few rows to see the new columns
print(df[['peak_UTC', 'year', 'month', 'month_year']].head())

# Display the data types of the new columns
print('\nData types of new columns:\n', df[['year', 'month', 'month_year']].dtypes)

df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)

df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')