import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract year and month from start_UTC for grouping
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create month-year string with proper formatting
# Use f-string formatting to ensure correct integer formatting
data['month_year'] = data['year'].astype(str) + '-' + data['month'].astype(str).str.zfill(2)

# Define strong flares (GOES class starts with M or X)
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Monthly flare count
monthly_counts = data.groupby('month_year').size().reset_index(name='count')

# Yearly flare counts
yearly_counts = data.groupby('year').size().reset_index(name='count')

# Strong flare counts per year
strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum())).reset_index(name='strong_count')

# Percentage of strong flares per year
pct_strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum() / len(x)) * 100).reset_index(name='pct_strong')

# Create a dictionary of yearly percentages
pct_strong_dict = dict(zip(pct_strong_per_year['year'], pct_strong_per_year['pct_strong']))

# Find the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month_str = busiest_month['month_year']
busiest_month_count = busiest_month['count']

# Check if the share of strong flares is increasing from year to year (2022-2025)
years = [2022, 2023, 2024, 2025]
strong_share_increasing = True

for i in range(len(years) - 1):
    year1, year2 = years[i], years[i + 1]
    if pct_strong_dict.get(year1, 0) < pct_strong_dict.get(year2, 0):
        continue
    else:
        strong_share_increasing = False
        break

# Prepare results
results = {
    'n_months': len(monthly_counts),
    'busiest_month': busiest_month_str,
    'busiest_month_count': busiest_month_count,
    'flares_per_year': dict(yearly_counts.set_index('year')['count'].to_dict()),
    'n_strong': int(strong_per_year['strong_count'].sum()),
    'pct_strong_per_year': pct_strong_dict,
    'strong_share_increasing': strong_share_increasing
}

# Plot monthly flare counts
plt.figure(figsize=(12, 6))
monthly_counts_plot = monthly_counts.sort_values('month_year')
plt.plot(monthly_counts_plot['month_year'], monthly_counts_plot['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count (February 2021 - February 2026)')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Plot yearly flare counts
plt.figure(figsize=(10, 6))
yearly_counts_plot = yearly_counts.set_index('year')
plt.bar(yearly_counts_plot.index, yearly_counts_plot['count'], color='skyblue')
plt.title('Annual Flare Count (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/annual_flare_count.png')
plt.close()

# Plot percentage of strong flares per year
plt.figure(figsize=(10, 6))
years_list = sorted(pct_strong_dict.keys())
percentages = [pct_strong_dict[year] for year in years_list]
plt.plot(years_list, percentages, marker='s', linestyle='--', color='red')
plt.title('Percentage of Strong Flares by Year (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

results