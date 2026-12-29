import pandas as pd

# Load the CSV file into a DataFrame
 df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the 'start_UTC' column from string to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Display the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())