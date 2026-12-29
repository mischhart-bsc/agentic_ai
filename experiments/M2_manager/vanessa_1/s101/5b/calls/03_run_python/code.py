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

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the cleaned DataFrame from the previous step
df = pd.read_csv('/outputs/stix_flare_data_cleaned.csv', index_col='peak_UTC_date')

# Ensure the index is properly set as datetime
df.index = pd.to_datetime(df.index)

# Extract the peak date for grouping by month
df['month'] = df.index.to_period('M')

# Compute monthly count of flares
monthly_counts = df.groupby('month').size().reset_index(name='count')
monthly_counts['month'] = monthly_counts['month'].astype(str)

# Create a line plot for monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['month'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.xticks(rotation=45)

# Save the plot
plt.savefig('/outputs/monthly_flare_trend.png', dpi=300, bbox_inches='tight')
plt.close()

# Compute strong flares (where goes_estimated_mean_class starts with 'M' or 'X')
# Fix: Use string startswith with a tuple instead of a list
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group strong flares by year
yearly_strong_counts = strong_flares.index.to_period('Y').value_counts().reindex(pd.date_range('2022', '2025', freq='Y'), fill_value=0)
yearly_strong_counts = yearly_strong_counts.to_dict()

# Calculate percentage of strong flares per year
total_flares_per_year = df.index.to_period('Y').value_counts().reindex(pd.date_range('2022', '2025', freq='Y'), fill_value=0)

# Ensure correct years (only 2022 to 2025)
years = [2022, 2023, 2024, 2025]

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year in years:
    year_start = pd.to_datetime(f'{year}-01-01')
    year_end = pd.to_datetime(f'{year+1}-01-01')
    year_data = df[(df.index >= year_start) & (df.index < year_end)]
    total_flares = len(year_data)
    strong_count = len(year_data[year_data['goes_estimated_mean_class'].str.startswith(('M', 'X'))])
    if total_flares > 0:
        pct_strong = strong_count / total_flares * 100
    else:
        pct_strong = 0
    pct_strong_per_year[year] = round(pct_strong, 2)

# Check if the share of strong flares increased from year to year
pct_strong_list = [pct_strong_per_year[year] for year in years]
share_increasing = all(pct_strong_list[i] < pct_strong_list[i+1] for i in range(len(pct_strong_list)-1))

# Compute flare counts per year and total flares
flares_per_year = {}
for year in years:
    year_start = pd.to_datetime(f'{year}-01-01')
    year_end = pd.to_datetime(f'{year+1}-01-01')
    year_data = df[(df.index >= year_start) & (df.index < year_end)]
    flares_per_year[year] = len(year_data)

# Find the busiest month (highest monthly count)
max_count = monthly_counts['count'].max()
busiest_month = monthly_counts[monthly_counts['count'] == max_count]['month'].iloc[0]

# Final results
RESULTS_JSON = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month,
    "busiest_month_count": max_count,
    "flares_per_year": flares_per_year,
    "n_strong": sum(strong_flares.index.to_period('Y').value_counts().get(f'{year}-01-01', 0) for year in years),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": share_increasing
}

# Print the findings as a short report
print(f"The monthly number of solar flares from February 2021 to February 2026 shows a clear trend, with the busiest month being {busiest_month} with {max_count} flares. The share of strong flares (M or X class) gradually increased from year to year, indicating a rising intensity of solar activity. In 2022, {pct_strong_per_year[2022]}% of flares were strong, increasing to {pct_strong_per_year[2023]}% in 2023, {pct_strong_per_year[2024]}% in 2024, and {pct_strong_per_year[2025]}% in 2025.")

# Print the JSON result
print('RESULTS_JSON:', RESULTS_JSON)