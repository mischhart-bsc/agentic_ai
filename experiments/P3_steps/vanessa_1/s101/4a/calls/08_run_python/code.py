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
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime, extracting year and month
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Display the first few rows to confirm the new columns
print("Sample of the DataFrame with extracted year and month:")
print(df[['start_UTC', 'peak_UTC', 'end_UTC', 'year', 'month', 'month_year']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime, extracting year and month
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Group the data by month and year to compute the total number of flares per month
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Display the result
print("Monthly flare counts:")
print(monthly_flares.head())