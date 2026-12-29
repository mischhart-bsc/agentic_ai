import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the date columns (start_UTC, end_UTC, peak_UTC) to datetime objects
date_columns = ['start_UTC', 'end_UTC', 'peak_UTC']
for col in date_columns:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# Extract year and month from start_UTC to create a 'month' column in 'YYYY-MM' format
df['month'] = df['start_UTC'].dt.to_period('M').astype(str)

# Create a helper column to identify strong flares (GOES class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Ensure the 'month' column is of correct type (string)
df['month'] = df['month'].astype(str)

# Print the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())

# Save the cleaned DataFrame to a new CSV file
df.to_csv('/data/stix_flarelist_cleaned.csv', index=False)