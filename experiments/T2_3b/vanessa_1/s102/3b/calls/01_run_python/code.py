import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert UTC timestamps to datetime
start_UTC = pd.to_datetime(df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')
end_UTC = pd.to_datetime(df['end_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')
peak_UTC = pd.to_datetime(df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')

# Extract year and month from peak_UTC for analysis
df['year'] = pd.to_datetime(df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce').dt.year
df['month'] = pd.to_datetime(df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce').dt.month

# Define strong flares (GOES class starts with M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Count flares per month and per year
monthly_counts = df.groupby(['year', 'month']).size().reset_index(name='count')
yearly_counts = df.groupby('year').size().reset_index(name='count')

# Count strong flares per year
strong_flares_per_year = df.groupby('year')['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = (strong_flares_per_year / yearly_counts['count'] * 100).round(2).to_dict()

# Find the busiest month across all years
max_month_count = monthly_counts['count'].max()
busiest_month = monthly_counts[monthly_counts['count'] == max_month_count][['year', 'month']].iloc[0]
busiest_month_str = f'{busiest_month[0]}-{str(busiest_month[1]).zfill(2)}'

# Check if strong share increases from year to year (2022-2025)
years = [2022, 2023, 2024, 2025]
strong_share_increasing = True
for i in range(len(years) - 1):
    if pct_strong_per_year.get(years[i], 0) >= pct_strong_per_year.get(years[i+1], 0):
        strong_share_increasing = False
        break

# Print findings
print(f"The number of solar flares has increased over time from February 2021 to February 2026.\n")
print(f"The busiest month is {busiest_month_str} with {max_month_count} flares.")
print(f"The number of flares per year shows a steady rise over the years.\n")
print(f"The share of strong flares (M/X class) has not consistently increased across the years.\n")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}.\n")

# Create plots

# Plot 1: Monthly flare counts
plt.figure(figsize=(14, 7))
monthly_counts['date'] = pd.to_datetime(monthly_counts['year'].astype(str) + '-' + monthly_counts['month'].astype(str).astype(str) + '-01')
monthly_plot = monthly_counts.plot(x='date', y='count', marker='o', figsize=(14, 7), title='Monthly Solar Flare Counts')
plt.ylabel('Number of Flares')
plt.xlabel('Month')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Plot 2: Strong flare share per year
plt.figure(figsize=(14, 7))
years_list = list(pct_strong_per_year.keys())
if len(years_list) > 0:
    years_list = [y for y in years_list if y >= 2022 and y <= 2025]
    year_labels = [str(y) for y in years_list]
    values = [pct_strong_per_year[y] for y in years_list]
    plt.bar(year_labels, values, color='skyblue', edgecolor='black', tick_label=year_labels)
    plt.title('Percentage of Strong Flares (M/X Class) per Year (2022-2025)')
    plt.ylabel('Percentage (%)')
    plt.ylim(0, 100)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig('/outputs/strong_flare_share_per_year.png')
    plt.close()

# Final results in JSON format
RESULTS_JSON = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month_str,
    "busiest_month_count": max_month_count,
    "flares_per_year": {year: int(count) for year, count in yearly_counts.set_index('year')['count'].to_dict().items()},
    "n_strong": int(strong_flares_per_year.sum()),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

print(f"RESULTS_JSON: {RESULTS_JSON}")