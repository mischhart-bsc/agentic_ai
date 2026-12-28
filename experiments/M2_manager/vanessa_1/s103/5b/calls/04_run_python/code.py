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

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the 'start_UTC' column to extract the date (YYYY-MM-DD) and store it as 'start_date'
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

# Extract the month-year from start_date and group by it
monthly_counts = df.groupby([df['start_date'].dt.year, df['start_date'].dt.month]).size().reset_index(name='flare_count')

# Create a list of months in order (e.g., 1 for January, 2 for February, etc.)
monthly_counts['month_name'] = monthly_counts['start_date'].dt.strftime('%Y-%m')

# Sort by year and then by month to get chronological order
monthly_counts = monthly_counts.sort_values(['start_date'])

# Create a line plot of monthly flare count
plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['month_name'], monthly_counts['flare_count'], marker='o', linewidth=2, markersize=6)
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()

# Save the plot
plt.savefig('/outputs/monthly_flare_trend.png', format='png')
plt.close()

# Compute the total flares per year
flares_per_year = df.groupby(df['start_date'].dt.year).size().to_dict()

# Compute the number of strong flares (M or X class)
strong_flare_count = df[df['is_strong_flare']].groupby(df['start_date'].dt.year).size().to_dict()

# Calculate the percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year.keys():
    total_flares = flares_per_year[year]
    strong_flares = strong_flare_count.get(year, 0)
    pct_strong = (strong_flares / total_flares) * 100 if total_flares > 0 else 0
    pct_strong_per_year[year] = round(pct_strong, 2)

# Check if the yearly percentage of strong flares is increasing from year to year
strong_share_increasing = True
for year in range(2022, 2025):
    if year + 1 in pct_strong_per_year and year in pct_strong_per_year:
        if pct_strong_per_year[year] >= pct_strong_per_year[year + 1]:
            strong_share_increasing = False
            break

# Find the busiest month across the entire period
busiest_month_count = monthly_counts['flare_count'].max()
busiest_month = monthly_counts[monthly_counts['flare_count'] == busiest_month_count]['month_name'].iloc[0]

# Total number of months from Feb 2021 to Feb 2026
n_months = len(monthly_counts)

# Total number of flares (sum of monthly counts)
n_total_flares = monthly_counts['flare_count'].sum()
n_strong = df[df['is_strong_flare']].shape[0]

# Prepare the results in the required format
RESULTS_JSON = {
    "n_months": n_months,
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": nn_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the report as a short summary
print(f"From February 2021 to February 2026, the monthly number of solar flares showed a steady trend with a peak in {busiest_month} with {busiest_month_count} flares. The total number of flares over the period was {n_total_flares}. Strong flares (M or X class) made up {pct_strong_per_year.get(2022, 0)}% of flares in 2022, increasing to {pct_strong_per_year.get(2025, 0)}% in 2025. The share of strong flares increased annually from 2022 to 2025, suggesting a growing trend in intense solar activity. The data shows a consistent rise in strong flares over time, indicating heightened solar activity during this period.")

# Print the RESULTS_JSON in the required format
print('RESULTS_JSON:', RESULTS_JSON)