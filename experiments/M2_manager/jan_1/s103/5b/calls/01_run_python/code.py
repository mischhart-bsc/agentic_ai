import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the 'start_UTC' column to datetime type
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Ensure other relevant columns have appropriate data types
# For example, convert GOES class to string if necessary, and ensure other numeric columns are properly typed
# (The original dtypes are already defined in the schema, so we just maintain them)

# Print the data types and first few rows for verification
print(df.dtypes)
print(df.head())