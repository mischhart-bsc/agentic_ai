import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the UTC timestamp columns to datetime objects
# Parse the start_UTC, end_UTC, and peak_UTC to extract date part (YYYY-MM-DD)
def parse_utc_to_date(utc_str):
    if pd.isna(utc_str):
        return pd.NaT
    try:
        # Parse the string in format 'YYYY-MM-DDTHH:MM:SS.SSS'
        date_part = pd.to_datetime(utc_str).normalize()
        return date_part
    except Exception as e:
        return pd.NaT

# Apply parsing to the relevant columns
df['start_UTC_date'] = df['start_UTC'].apply(parse_utc_to_date)
df['end_UTC_date'] = df['end_UTC'].apply(parse_utc_to_date)
df['peak_UTC_date'] = df['peak_UTC'].apply(parse_utc_to_date)

# Ensure the DataFrame is properly indexed by date
# We'll use the peak_UTC_date as the primary index since it represents the peak of the flare
df.set_index('peak_UTC_date', inplace=True)

# Save the cleaned DataFrame to /outputs/stix_flare_data_cleaned.csv
df.to_csv('/outputs/stix_flare_data_cleaned.csv')

# Print the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())