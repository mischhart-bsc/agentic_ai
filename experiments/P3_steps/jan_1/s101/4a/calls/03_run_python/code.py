import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Inspect the structure of the DataFrame
print("Data structure:")
print(data.dtypes)
print("\nFirst few rows:")
print(data.head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Display the first few rows to verify the parsing
print("Parsed timestamps and month-year extraction:")
print(data[['start_UTC', 'peak_UTC', 'end_UTC', 'month_year']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Display the result
print("Monthly flare counts from February 2021 to February 2026:")
print(filtered_monthly_flares)