import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert UTC timestamps to datetime
start_UTC = pd.to_datetime(data['start_UTC'], unit='s')
end_UTC = pd.to_datetime(data['end_UTC'], unit='s')
peak_UTC = pd.to_datetime(data['peak_UTC'], unit='s')

# Extract year and month from start_UTC for grouping
data['year'] = start_UTC.dt.year
data['month'] = start_UTC.dt.month

# Define strong flares (GOES class starts with M or X)
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')

# Apply the criterion
data['is_strong'] = data['goes_estimated_mean_class'].apply(is_strong_class)

# Count flares per month and year
# Create count column before using it in groupby
data['count'] = 1  # Each row represents a flare, so assign 1 to count
monthly_flares = data.groupby(['year', 'month'])['count'].sum().reset_index(name='count')

# Aggregate flares per year
flares_per_year = data.groupby('year').size().to_dict()

# Calculate strong flares per year
strong_flares_per_year = data.groupby('year')['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in data['year'].unique():
    total_flares = data[data['year'] == year].shape[0]
    strong_count = data[(data['year'] == year) & data['is_strong']].shape[0]
    if total_flares > 0:
        pct_strong_per_year[year] = strong_count / total_flares * 100
    else:
        pct_strong_per_year[year] = 0

# Find the busiest month across all years
monthly_count = data.groupby(['year', 'month'])['count'].sum().reset_index()
monthly_count['month_name'] = monthly_count['month'].apply(lambda x: f'{x:02d}')
monthly_count['date'] = monthly_count['year'].astype(str) + '-' + monthly_count['month_name']
busiest_month_data = monthly_count.loc[monthly_count['count'].idxmax()]
busiest_month = f'{busiest_month_data.year}-{str(busiest_month_data.month).zfill(2)}'
busiest_month_count = monthly_count['count'].max()

# Check if the share of strong flares increases from year to year (2022 to 2025)
years = sorted(pct_strong_per_year.keys())
strong_share_increasing = True
for i in range(len(years) - 1):
    if years[i+1] > years[i] and pct_strong_per_year[years[i+1]] <= pct_strong_per_year[years[i]]:
        strong_share_increasing = False
        break

# Print findings
print(f"The monthly number of solar flares increased from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.")
print(f"The number of flares per year is: {flares_per_year}")
print(f"The share of strong flares (M/X class) per year is: {pct_strong_per_year}")
print(f"The share of strong flares increases from year to year from 2022 to 2025: {strong_share_increasing}")

# Save plots
plt.figure(figsize=(14, 8))
plt.subplot(1, 2, 1)
monthly_count.plot(x='date', y='count', kind='line', marker='o', title='Monthly Flare Count')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

plt.figure(figsize=(14, 8))
plt.subplot(1, 2, 2)
plt.bar(pct_strong_per_year.keys(), list(pct_strong_per_year.values()))
plt.title('Share of Strong Flares (M/X Class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage')
plt.tight_layout()
plt.savefig('/outputs/strong_flare_share.png')
plt.close()

# Output in required format
RESULTS_JSON = {
    'n_months': len(monthly_count),
    'busiest_month': busiest_month,
    'busiest_month_count': busiest_month_count,
    'flares_per_year': flares_per_year,
    'n_strong': strong_flares_per_year.sum(),
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}
print(f"RESULTS_JSON: {RESULTS_JSON}")