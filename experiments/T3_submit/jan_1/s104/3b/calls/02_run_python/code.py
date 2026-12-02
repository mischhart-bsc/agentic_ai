import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert UTC timestamps to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Extract year and month from the start_UTC column
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Create a month-year column for grouping
# Fix the formatting error: use .astype(str) correctly
df['month_str'] = df['month'].astype(str).str.zfill(2)
df['month_year'] = df['year'].astype(str) + '-' + df['month_str']

# Define strong flares (GOES class starts with M or X)
def is_strong(flare_class):
    return flare_class.startswith('M') or flare_class.startswith('X')

# Apply the strong flare filter
df['is_strong'] = df['goes_estimated_mean_class'].apply(is_strong)

# Count flares per month
monthly_flares = df.groupby('month_year').size().reset_index(name='count')

# Sort by month-year to ensure chronological order
monthly_flares = monthly_flares.sort_values('month_year')

# Find the busiest month
busiest_month_row = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month = busiest_month_row['month_year']
busiest_month_count = busiest_month_row['count']

# Count flares per year
yearly_flares = df.groupby('year').size().reset_index(name='count')
flares_per_year = dict(yearly_flares.set_index('year')['count'])

# Count strong flares per year
strong_flares_per_year = df.groupby('year').apply(lambda x: (x['is_strong']).sum()).reset_index(name='strong_count')

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in strong_flares_per_year['year'].unique():
    year_data = strong_flares_per_year[strong_flares_per_year['year'] == year]
    strong_count = year_data['strong_count'].iloc[0]
    total_count = df[df['year'] == year].shape[0]
    pct_strong_per_year[year] = (strong_count / total_count) * 100 if total_count > 0 else 0

# Check if the share of strong flares is increasing from 2022 to 2025
years = list(range(2022, 2026))
strong_share_increasing = True
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i + 1]]:
        strong_share_increasing = False
        break

# Plot monthly flares
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares['month_year'], monthly_flares['count'], marker='o', linewidth=2, markersize=6)
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Plot yearly flares
plt.figure(figsize=(14, 7))
plt.bar(yearly_flares['year'], yearly_flares['count'], color='skyblue', edgecolor='navy', linewidth=1.5)
plt.title('Total Flares per Year (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(yearly_flares['year'])
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/yearly_flare_count.png')
plt.close()

# Plot percentage of strong flares per year
years_list = sorted(pct_strong_per_year.keys())
years_list = [year for year in years_list if year >= 2022 and year <= 2025]
plt.figure(figsize=(14, 7))
plt.plot(years_list, [pct_strong_per_year[year] for year in years_list], marker='s', linewidth=2, markersize=8, color='red')
plt.title('Percentage of Strong Flares (M/X Class) by Year (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (\%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

# Prepare final results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": int(df['is_strong'].sum()),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

results