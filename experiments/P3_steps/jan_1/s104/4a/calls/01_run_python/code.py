import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and data types to understand the structure
print("First few rows:")
print(df.head())

print("\nData types:")
print(df.dtypes)}