import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows to understand the data
print(df.head())

# Display the data types of the columns
print('\nData types:\n', df.dtypes)