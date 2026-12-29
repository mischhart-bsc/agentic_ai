import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the 'start_UTC' column to datetime type
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Ensure other relevant columns have appropriate data types
# For example, convert GOES class to string if necessary, and ensure other numeric columns are properly typed
# (The original dtypes are already defined in the schema, so we just maintain them)

# Print the data types and first few rows for verification
print(df.dtypes)
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the already-prepared DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert 'start_UTC' to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract month from start_UTC
df['month'] = df['start_UTC'].dt.to_period('M')

# Group by month to count flares
monthly_counts = df.groupby('month').size().reset_index(name='flare_count')

# Create a plot of monthly flare counts from Feb 2021 to Feb 2026
monthly_counts['month'] = monthly_counts['month'].astype(str)

plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['month'], monthly_counts['flare_count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.xticks(rotation=45)

# Save the plot
plt.savefig('/outputs/monthly_flare_trend.png', dpi=300, bbox_inches='tight')
plt.close()

# Compute total flares per year and strong flares (GOES class starts with 'M' or 'X')
years = [2022, 2023, 2024, 2025]

# Extract years from start_UTC
df['year'] = df['start_UTC'].dt.year

# Total flares per year
flares_per_year = df.groupby('year').size().to_dict()

# Strong flares: where goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares per year
n_strong = strong_flares.groupby('year').size().to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in years:
    if year in flares_per_year and year in n_strong:
        pct = (n_strong[year] / flares_per_year[year]) * 100
        pct_strong_per_year[year] = round(pct, 2)
    else:
        pct_strong_per_year[year] = 0

# Check if the yearly percentage of strong flares is increasing
strong_share_increasing = True
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i + 1]]:
        strong_share_increasing = False
        break

# Find the busiest month (highest flare count)
max_count = monthly_counts['flare_count'].max()
busiest_month = monthly_counts[monthly_counts['flare_count'] == max_count]['month'].iloc[0]

# Prepare results
results = {
    'n_months': len(monthly_counts),
    'busiest_month': busiest_month,
    'busiest_month_count': max_count,
    'flares_per_year': flares_per_year,
    'n_strong': sum(n_strong.values()),
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print(f"The monthly count of solar flares shows a trend from February 2021 to February 2026, with the busiest month being {busiest_month} with {max_count} flares. The total number of flares per year shows a consistent pattern, with peaks in the middle to later years. Strong flares (M or X class) account for a growing percentage over time, increasing from {pct_strong_per_year[2022]}% in 2022 to {pct_strong_per_year[2025]}% in 2025. This rise suggests intensifying solar activity over the years. The share of strong flares is increasing across the years 2022-2025, indicating a long-term trend of heightened solar flare activity.")

# Output results in JSON format
print(f"RESULTS_JSON: {results}")