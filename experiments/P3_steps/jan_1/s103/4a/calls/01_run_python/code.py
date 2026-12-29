import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the data structure
print(data.head())

# Display basic information about the DataFrame
display_info = data.info()
print(display_info)