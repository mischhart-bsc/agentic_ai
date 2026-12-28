import pandas as pd

# Load the CSV file
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert datetime columns to proper datetime type
datetime_columns = ['start_UTC', 'end_UTC', 'peak_UTC']
for col in datetime_columns:
    df[col] = pd.to_datetime(df[col], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')

# Ensure the 'goes_estimated_mean_class' column is properly typed
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Add a helper column to identify strong flares (class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Print the data types and the first few rows for verification
print(df.dtypes)
print(df.head())