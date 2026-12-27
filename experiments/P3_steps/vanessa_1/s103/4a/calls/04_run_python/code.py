import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the structure
print(data.head())

# Display the data types of each column
print(data.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract month and year from the peak_UTC datetime
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Display the first few rows to verify the parsing
print(data[['peak_UTC', 'month_year']].head())

data['month_year'] = data['peak_UTC'].dt.to_period('M')

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by 'month_year' to count the total number of flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Sort by month_year to ensure chronological order
monthly_flares = monthly_flares.sort_values('month_year')

# Display the first few rows to verify
print(monthly_flares.head())