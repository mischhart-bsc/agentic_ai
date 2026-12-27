import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Display the first few rows to understand the structure
flare_df.head()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Display the first few rows to confirm parsing
flare_df[['start_UTC', 'month_year']].head()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Group by month and year to count total flares per month
monthly_flares = flare_df.groupby('month_year').size().reset_index(name='count')

# Convert to a list of tuples for easier processing
monthly_flares['month_year'] = monthly_flares['month_year'].astype(str)

# Ensure the data spans from 2021 to 2026, focusing on February
monthly_flares = monthly_flares[monthly_flares['month_year'].str.contains('2021-02|2022-02|2023-02|2024-02|2025-02|2026-02')]

# Aggregate to compute the monthly count across years
monthly_flares = monthly_flares.sort_values('month_year')

# Display the first few rows to confirm
monthly_flares.head()