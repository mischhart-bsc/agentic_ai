import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert 'start_UTC' column to extract the date (YYYY-MM-DD)
# Parse the start_UTC column and extract the date part (from 'YYYY-MM-DDTHH:MM:SS')
def parse_start_utc(date_str):
    try:
        # Parse the string to datetime
        dt = pd.to_datetime(date_str)
        # Return the date part (YYYY-MM-DD)
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

# Apply the parsing function to create a new column 'flare_date'
df['flare_date'] = df['start_UTC'].apply(parse_start_utc)

# Ensure the 'flare_date' column is of string type
df['flare_date'] = df['flare_date'].astype(str)

# Convert other columns to appropriate types if necessary
# For instance, convert GOES fluxes to float if they are stored as strings
# GOES flux columns are already float64, so no conversion needed

# Add a helper column to identify strong flares (when goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Print confirmation message and number of rows
print(f"Successfully loaded {len(df)} rows from the dataset.")

# Output the dtypes and head of the DataFrame
print(df.dtypes)
print(df.head())