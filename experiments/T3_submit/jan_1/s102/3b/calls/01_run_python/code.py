import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract month-year from start_UTC
df['month_year'] = df['start_UTC'].dt.to_period('M')

# Define strong flares: GOES class starts with M or X
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by month-year to count flares
monthly_counts = df.groupby('month_year').size()

# Find busiest month
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Group by year to get flares per year
yearly_counts = df.groupby(df['start_UTC'].dt.year).size()

# Calculate percentage of strong flares per year
yearly_strong_pct = df.groupby(df['start_UTC'].dt.year).apply(lambda x: (x['is_strong'].sum() / len(x)) * 100)
yearly_strong_pct = yearly_strong_pct.to_dict()

# Total number of strong flares
n_strong = df['is_strong'].sum()

# Check if the share of strong flares is increasing from year to year (2022-2025)
years = list(range(2022, 2026))
strong_share_increasing = True
for i in range(len(years) - 1):
    if yearly_strong_pct.get(years[i], 0) < yearly_strong_pct.get(years[i+1], 0):
        strong_share_increasing = True
    else:
        strong_share_increasing = False
        break

# Prepare results
results = {
    'n_months': len(monthly_counts),
    'busiest_month': str(busiest_month),
    'busiest_month_count': busiest_month_count,
    'flares_per_year': yearly_counts.to_dict(),
    'n_strong': n_strong,
    'pct_strong_per_year': yearly_strong_pct,
    'strong_share_increasing': strong_share_increasing
}

# Create plots
# 1. Monthly flare counts
plt.figure(figsize=(12, 6))
monthly_counts.plot(kind='line', marker='o', color='blue')
plt.title('Monthly Flare Count (2021-2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# 2. Flares per year
plt.figure(figsize=(10, 6))
yearly_counts.plot(kind='bar', color='skyblue')
plt.title('Number of Flares per Year')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/flares_per_year.png')
plt.close()

# 3. Percentage of strong flares per year
plt.figure(figsize=(10, 6))
years_list = list(yearly_strong_pct.keys())
values = [yearly_strong_pct[year] for year in years_list]
plt.bar(years_list, values, color='orange')
plt.title('Percentage of Strong Flares per Year (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(years_list)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

results