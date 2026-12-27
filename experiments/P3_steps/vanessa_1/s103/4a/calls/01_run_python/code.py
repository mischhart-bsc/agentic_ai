import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the structure
print(data.head())

# Display the data types of each column
print(data.dtypes)