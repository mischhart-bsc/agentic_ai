import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the data structure
print(data.head())

# Display basic information about the DataFrame
display_info = data.info()
print(display_info)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Convert start_UTC, peak_UTC, and end_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the peak time (as it's the most representative of the flare event)
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Display the first few rows to verify parsing
print(data[['start_UTC', 'peak_UTC', 'end_UTC', 'month_year']].head())