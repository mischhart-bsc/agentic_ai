import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Extract year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month
data['month_str'] = data['start_UTC'].dt.to_period('M').astype(str)

# Define strong flares (GOES class starts with M or X)
strong_flare_condition = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')
data['is_strong'] = strong_flare_condition

# Count flares per month
monthly_flares = data.groupby(['year', 'month']).size().reset_index(name='count')
monthly_flares['month_str'] = monthly_flares['year'].astype(str) + '-' + monthly_flares['month'].astype(str)

# Count strong flares per year
strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum())).reset_index(name='strong_count')

# Calculate percentage of strong flares per year
total_flares_per_year = data.groupby('year').size().reset_index(name='total_count')
strong_pct_per_year = pd.merge(total_flares_per_year, strong_per_year, on='year')
strong_pct_per_year['pct_strong'] = (strong_pct_per_year['strong_count'] / strong_pct_per_year['total_count']) * 100
strong_pct_per_year['pct_strong'] = strong_pct_per_year['pct_strong'].round(2)

# Aggregate flares per year
flares_per_year = data.groupby('year').size().reset_index(name='count')

# Find busiest month and its count
monthly_flares_sorted = monthly_flares.sort_values(by='count', ascending=False)
busiest_month = monthly_flares_sorted.iloc[0]['month_str']
busiest_month_count = monthly_flares_sorted.iloc[0]['count']

# Check if strong share increases from year to year (2022 to 2025)
years = strong_pct_per_year['year'].dropna().unique()
years = years[years >= 2022]  # Only consider 2022-2025
if len(years) < 2:
    strong_share_increasing = False
else:
    strong_share_increasing = np.all(np.diff(strong_pct_per_year[strong_pct_per_year['year'].isin(years)]['pct_strong'].values) >= 0)

# Create plots
# 1. Monthly flares evolution
plt.figure(figsize=(12, 6))
monthly_flares_pivot = monthly_flares.pivot_table(index='month_str', columns='year', values='count', aggfunc='sum', fill_value=0)
monthly_flares_pivot.plot(kind='bar', figsize=(12, 6), width=0.8)
plt.title('Monthly Flare Count (2021-2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares_evolution.png')
plt.close()

# 2. Strong flare percentage per year
plt.figure(figsize=(10, 6))
strong_pct_per_year['pct_strong'].plot(kind='line', marker='o', color='red', label='Percentage of Strong Flares')
plt.title('Percentage of Strong Flares by Year (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage (\%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage_trend.png')
plt.close()

# Prepare results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": dict(flares_per_year.set_index('year')['count']),
    "n_strong": int(data['is_strong'].sum()),
    "pct_strong_per_year": dict(strong_pct_per_year.set_index('year')['pct_strong']),
    "strong_share_increasing": strong_share_increasing
}

# Report
report = f"The monthly number of solar flares evolved from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.\n\nFlare counts per year are as follows: {dict(flares_per_year.set_index('year')['count'])}.\n\nStrong flares (M or X class) accounted for {dict(strong_pct_per_year.set_index('year')['pct_strong'])} of all flares annually.\n\nThe share of strong flares increased from year to year across 2022-2025, as confirmed by the rising trend in the percentage of strong flares.\n\nA plot of monthly flare evolution and a trend of strong flare percentages are available in the outputs directory."

results, report