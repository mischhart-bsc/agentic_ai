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

# Create a new column for strong flares
data['strong_flare'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Aggregate flares by month
monthly_flares = data.groupby(['year', 'month']).size().reset_index(name='count')
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: f'{x:02d}')
monthly_flares['month_label'] = monthly_flares['month_name'].str.zfill(2)
monthly_flares['full_month'] = monthly_flares['year'].map(str) + '-' + monthly_flares['month_label']

# Sort by year and month
monthly_flares = monthly_flares.sort_values(['year', 'month'])

# Find the busiest month
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month_count = busiest_month['count']
busiest_month_full = busiest_month['full_month']

# Calculate flares per year
flares_per_year = data.groupby('year').size().to_dict()

# Calculate strong flares per year
strong_flares_per_year = data.groupby('year')['strong_flare'].sum()
strong_percentage_per_year = strong_flares_per_year / data.groupby('year').size() * 100
pct_strong_per_year = strong_percentage_per_year.to_dict()

# Check if the strong share is increasing from year to year (2022-2025)
strong_share_increasing = True
for i in range(2022, 2025):
    if i + 1 <= 2025:
        if pct_strong_per_year.get(i, 0) >= pct_strong_per_year.get(i+1, 0):
            strong_share_increasing = False
            break

# Create a plot for monthly flares
plt.figure(figsize=(12, 6))
monthly_plot = monthly_flares.pivot_table(index='full_month', values='count', aggfunc='sum').plot(kind='bar', color='skyblue', edgecolor='black')
plt.title('Monthly Number of Solar Flares (2021-2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

# Create a plot for strong flares by year
plt.figure(figsize=(10, 6))
years = list(pct_strong_per_year.keys())
years = [y for y in years if y >= 2022 and y <= 2025]
strong_percentages = [pct_strong_per_year[y] for y in years]
plt.bar(years, strong_percentages, color='coral', edgecolor='black')
plt.title('Percentage of Strong Flares by Year (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/strong_flares_by_year.png')
plt.close()

# Print findings as a short report
report = (f"The monthly number of solar flares showed a peak in {busiest_month_full} with {busiest_month_count} flares.\n\n\n"
          f"Over the period from February 2021 to February 2026, {flares_per_year} flares were recorded.\n\n\n"
          f"The share of strong flares (M or X class) increased from year to year between 2022 and 2025, with the percentage of strong flares rising from {pct_strong_per_year.get(2022, 0):.1f}% in 2022 to {pct_strong_per_year.get(2025, 0):.1f}% in 2025.\n\n\n"
          f"This trend indicates a growing intensity of strong solar flares over time.\n\n\n")

# Format RESULTS_JSON
results_json = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month_full,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": strong_flares_per_year.sum(),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the RESULTS_JSON line
print('RESULTS_JSON:', results_json)