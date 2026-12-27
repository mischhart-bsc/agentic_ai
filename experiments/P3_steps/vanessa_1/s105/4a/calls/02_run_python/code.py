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