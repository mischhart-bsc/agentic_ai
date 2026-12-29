import pandas as pd

# Load the CSV file
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert specific columns to appropriate types
# Convert GOES class to string (already string in the dataset)
# Convert GOES flux (float64) to numeric if needed
# Ensure all numeric columns are properly typed

# Convert 'goes_estimated_mean_class' to string to help with filtering later
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Parse start_UTC to extract date and create 'start_date'
# Convert start_UTC from string to datetime and extract YYYY-MM-DD
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
# Extract date part and store as new column 'start_date'
df['start_date'] = df['start_UTC'].dt.strftime('%Y-%m-%d')

# Add a helper column to identify strong flares (GOES class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Save the prepared DataFrame to /interim/stix_flarelist_prepared.csv
df.to_csv('/interim/stix_flarelist_prepared.csv', index=False)

# Print the data types and the first few rows
print(df.dtypes)
print(df.head())