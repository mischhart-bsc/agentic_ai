import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and the data types to understand the structure
print("First few rows of the DataFrame:")
print(df.head())

print("\nData types of each column:")
print(df.dtypes)}