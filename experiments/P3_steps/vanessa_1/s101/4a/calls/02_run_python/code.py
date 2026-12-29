import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and the data types of columns to understand the structure
print("Data structure and sample values:")
print(df.head())
print('\nData types:')
print(df.dtypes)