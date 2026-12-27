import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and data types to understand the structure
print("First few rows:\n", df.head())
print("\nData types:\n", df.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Extract the date part and convert to datetime
def parse_timestamp(timestamp_str):
    if pd.isna(timestamp_str):
        return pd.NaT
    try:
        # Parse the string in format 'YYYY-MM-DDTHH:MM:SS.SSS'
        dt = pd.to_datetime(timestamp_str, format='%Y-%m-%dT%H:%M:%S.%f')
        return dt
    except Exception as e:
        print(f'Error parsing timestamp {timestamp_str}: {e}')
        return pd.NaT

# Apply parsing to the start_UTC, peak_UTC, and end_UTC columns
df['start_datetime'] = df['start_UTC'].apply(parse_timestamp)
df['peak_datetime'] = df['peak_UTC'].apply(parse_timestamp)
df['end_datetime'] = df['end_UTC'].apply(parse_timestamp)

# Extract month from the datetime objects (YYYY-MM)
df['start_month'] = df['start_datetime'].dt.to_period('M')
df['peak_month'] = df['peak_datetime'].dt.to_period('M')
df['end_month'] = df['end_datetime'].dt.to_period('M')

# Verify the extraction
print("Sample of extracted months:")
print(df[['start_UTC', 'start_month']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    raise RuntimeError(f'Failed to load CSV: {e}')

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
def parse_timestamp(timestamp_str):
    if pd.isna(timestamp_str):
        return pd.NaT
    try:
        dt = pd.to_datetime(timestamp_str, format='%Y-%m-%dT%H:%M:%S.%f')
        return dt
    except Exception as e:
        print(f'Error parsing timestamp {timestamp_str}: {e}')
        return pd.NaT

# Apply parsing to the start_UTC, peak_UTC, and end_UTC columns
df['start_datetime'] = df['start_UTC'].apply(parse_timestamp)
df['peak_datetime'] = df['peak_UTC'].apply(parse_timestamp)
df['end_datetime'] = df['end_UTC'].apply(parse_timestamp)

# Extract month from the datetime objects (YYYY-MM)
df['start_month'] = df['start_datetime'].dt.to_period('M')
df['peak_month'] = df['peak_datetime'].dt.to_period('M')
df['end_month'] = df['end_datetime'].dt.to_period('M')

# Count total flares per month
monthly_flares = df['start_month'].value_counts().sort_index()

# Create a monthly time series (from Feb 2021 to Feb 2026) using ME (month-end)
months = pd.date_range('2021-02', '2026-02', freq='ME')
monthly_flares_series = pd.Series(0, index=months, name='flares_per_month')

# Fill in the counts for months with data
for month in monthly_flares.index:
    month_str = str(month)
    monthly_flares_series.loc[month] = monthly_flares[month]

# Plot the monthly flare counts
import matplotlib.pyplot as plt

plt.figure(figsize=(14, 7))
plt.plot(monthly_flares_series.index, monthly_flares_series.values, marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

# Save the plot to /outputs/
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Display the monthly flare counts
monthly_flares_series.to_dict()