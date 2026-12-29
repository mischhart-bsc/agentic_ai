import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the 'start_UTC' column from string to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from 'start_UTC' to create 'year_month' column
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Add a helper column to identify strong flares (GOES class starts with 'M' or 'X')
# Note: The 'goes_estimated_mean_class' column is already a string
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Display the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())