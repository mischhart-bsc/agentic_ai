import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and the data types of columns to understand the structure
print("Data structure and sample values:")
print(df.head())
print('\nData types:')
print(df.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
 df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime objects, extracting month and year
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
 df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
 df['end_UTC'] = pd.to_datetime(df['end_UTC'])

# Extract year and month from the parsed timestamps
# Using peak_UTC as the representative time for each flare
 df['year'] = df['peak_UTC'].dt.year
 df['month'] = df['peak_UTC'].dt.month

# Display the first few rows to verify the new columns
print("Sample data with parsed timestamps and extracted year/month:")
print(df[['start_UTC', 'peak_UTC', 'end_UTC', 'year', 'month']].head())