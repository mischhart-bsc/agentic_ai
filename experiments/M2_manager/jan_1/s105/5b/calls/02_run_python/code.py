import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the 'start_UTC' column to extract the date part (YYYY-MM-DD)
# Parse the 'start_UTC' string to extract the date part (YYYY-MM-DD)
# The format is 'YYYY-MM-DDTHH:MM:SS.SSS'
# We'll use str.extract to get the date part
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')

# Ensure the 'flare_date' column is of type str
df['flare_date'] = df['flare_date'].astype(str)

# Display the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())