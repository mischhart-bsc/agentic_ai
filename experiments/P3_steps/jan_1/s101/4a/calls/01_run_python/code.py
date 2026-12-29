import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Inspect the structure of the DataFrame
print("Data structure:")
print(data.dtypes)
print("\nFirst few rows:")
print(data.head())