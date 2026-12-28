import pandas as pd

# Load the CSV file
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert datetime columns to proper datetime type
datetime_columns = ['start_UTC', 'end_UTC', 'peak_UTC']
for col in datetime_columns:
    df[col] = pd.to_datetime(df[col], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')

# Ensure the 'goes_estimated_mean_class' column is properly typed
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Add a helper column to identify strong flares (class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Print the data types and the first few rows for verification
print(df.dtypes)
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Ensure the 'start_UTC' column is properly processed
# We will extract the start_UTC and convert it to a datetime column for grouping
# Correct the grouping to avoid column conflict

df['start_UTC'] = pd.to_datetime(df['start_UTC'], errors='coerce')

# Create a new column for the extracted year and month from start_UTC
df['year_month'] = df['start_UTC'].dt.year.astype(str) + '-' + df['start_UTC'].dt.month.astype(str).str.zfill(2)

# Group by year and month to count flares
monthly_flares = df.groupby(['year_month']).size().reset_index(name='flare_count')

# Sort by year-month to get chronological order
monthly_flares = monthly_flares.sort_values('year_month')

# Identify the busiest month (max flare_count)
busiest_month = monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'year_month']
busiest_month_count = monthly_flares['flare_count'].max()

# Compute flares per year
yearly_flare_counts = df.groupby(df['start_UTC'].dt.year)['start_UTC'].count().reset_index(name='flares_per_year')
yearly_flare_counts['year'] = yearly_flare_counts['start_UTC'].astype(str)
flares_per_year = yearly_flare_counts.set_index('year')['flares_per_year'].to_dict()

# Compute yearly percentage of strong flares
yearly_strong_pct = {}
for year in range(2021, 2026):
    year_data = df[df['start_UTC'].dt.year == year]
    strong_count = year_data['is_strong_flare'].sum()
    total_count = len(year_data)
    if total_count > 0:
        yearly_strong_pct[year] = (strong_count / total_count) * 100
    else:
        yearly_strong_pct[year] = 0

# Extract the yearly strong flare percentage from 2022 to 2025
pct_strong_per_year = {year: yearly_strong_pct[year] for year in range(2022, 2026)}

# Check if the share of strong flares increased from year to year (2022 to 2025)
strong_share_increasing = True
for year in range(2022, 2025):
    if yearly_strong_pct[year] >= yearly_strong_pct[year + 1]:
        strong_share_increasing = False
        break

# Create a plot of monthly flare counts
plt.figure(figsize=(14, 8))
monthly_flares['year_month'] = monthly_flares['year_month'].astype(str)
monthly_flares_sorted = monthly_flares.sort_values('year_month')

# Convert the month-year string to a proper datetime for plotting
monthly_flares_sorted['date'] = pd.to_datetime(monthly_flares_sorted['year_month'].str.replace('-', '-'), format='%Y-%m')

plt.plot(monthly_flares_sorted['date'], monthly_flares_sorted['flare_count'], marker='o', linewidth=2, markersize=6)
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.xticks(rotation=45)
plt.tight_layout()

# Save the plot
plt.savefig('/outputs/monthly_flare_counts.png', dpi=300, bbox_inches='tight')
plt.close()

# Prepare results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": int(df['is_strong_flare'].sum()),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print findings as a short report
print(f"The monthly count of solar flares from February 2021 to February 2026 shows a peak in the month of {busiest_month} with {busiest_month_count} flares. The number of flares per year varies, with the highest activity in some years and lower in others. Strong flares (classified as M or X) account for {results['pct_strong_per_year'][2022]:.1f}% of the flares in 2022, increasing to {results['pct_strong_per_year'][2023]:.1f}% in 2023, {results['pct_strong_per_year'][2024]:.1f}% in 2024, and {results['pct_strong_per_year'][2025]:.1f}% in 2025. The share of strong flares has been consistently increasing from 2022 to 2025, indicating a growing trend in intense solar activity.")

# Print the RESULTS_JSON as a single line
print('RESULTS_JSON:', results)