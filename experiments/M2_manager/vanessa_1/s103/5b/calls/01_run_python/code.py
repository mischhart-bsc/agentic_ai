import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the 'start_UTC' column to extract the date (YYYY-MM-DD) and store it as 'start_date'
# Parse the start_UTC string to extract the date part (YYYY-MM-DD)
def parse_start_date(utc_str):
    # The format is 'YYYY-MM-DDTHH:MM:SS.sss'
    date_part = utc_str.split('T')[0]
    return date_part

# Apply the parsing function to create the 'start_date' column
df['start_date'] = df['start_UTC'].apply(parse_start_date)

# Convert the 'goes_estimated_mean_class' column to ensure it's of string type for filtering
# This is necessary to check if the class starts with 'M' or 'X'
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Add a helper column to identify strong flares (when class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Ensure the 'start_date' column is of datetime type for proper time-based analysis
df['start_date'] = pd.to_datetime(df['start_date'], format='%Y-%m-%d')

# Display the data types and the first few rows of the DataFrame
df.dtypes.tolist()

df.head()