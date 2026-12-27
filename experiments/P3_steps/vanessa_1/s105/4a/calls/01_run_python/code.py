import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Display the first few rows to understand the structure
flare_df.head()