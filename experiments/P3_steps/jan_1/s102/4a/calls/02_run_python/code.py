import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    print("First few rows of the DataFrame:")
    print(df.head())
    
    print("\nData types of each column:")
    print(df.dtypes)
except Exception as e:
    print(f"Error loading the CSV file: {e}")