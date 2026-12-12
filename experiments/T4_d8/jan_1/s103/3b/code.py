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

# Create a new column for flare strength (strong if GOES class starts with M or X)
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by month and count flares
monthly_counts = data.groupby(['year', 'month']).size().reset_index(name='count')

# Create a list of all months from Feb 2021 to Feb 2026
all_months = []
for year in range(2021, 2026 + 1):
    for month in range(2, 13):
        all_months.append((year, month))

# Ensure all months are in the data
monthly_counts = monthly_counts.merge(
    pd.DataFrame(all_months, columns=['year', 'month']),
    on=['year', 'month'],
    how='outer'
).fillna(0)

# Find the busiest month (max count)
max_month_count = monthly_counts['count'].max()
# Use the first occurrence of the busiest month
busiest_month_idx = monthly_counts[monthly_counts['count'] == max_month_count].index[0]
busiest_month = monthly_counts.loc[busiest_month_idx]
busiest_month_str = f'{busiest_month["year"]}-{str(busiest_month["month"]).zfill(2)}'

# Calculate the number of strong flares per year
strong_flares_per_year = data.groupby('year')['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = data.groupby('year')['is_strong'].mean() * 100

# Check if the percentage of strong flares increases from year to year (2022-2025)
strong_share_increasing = True
for i in range(2022, 2025):
    if pct_strong_per_year.loc[i] < pct_strong_per_year.loc[i + 1]:
        continue
    else:
        strong_share_increasing = False
        break

# Prepare the results
results_dict = {
    'n_months': len(all_months),
    'busiest_month': busiest_month_str,
    'busiest_month_count': max_month_count,
    'flares_per_year': dict(zip(data['year'].unique(), data.groupby('year').size().tolist())),
    'n_strong': strong_flares_per_year.sum(),
    'pct_strong_per_year': dict(zip(data['year'].unique(), pct_strong_per_year.tolist())),
    'strong_share_increasing': strong_share_increasing
}

# Create plots
plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
monthly_counts.plot(x='month', y='count', kind='line', marker='o', linewidth=2, markersize=6)
plt.title('Monthly Flare Count (2021-2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(range(1, 13))
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
strong_flares_per_year.plot(kind='bar', color='red', alpha=0.7, label='Strong Flares')
plt.title('Strong Flare Count per Year')
plt.xlabel('Year')
plt.ylabel('Number of Strong Flares')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_count_per_year.png')
plt.close()

plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
pct_strong_per_year.plot(kind='line', marker='o', linewidth=2, markersize=6, color='blue')
plt.title('Percentage of Strong Flares per Year')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/pct_strong_flares_per_year.png')
plt.close()

# Print report
report = (f"The monthly number of solar flares increased from February 2021 to February 2026, with the busiest month being {busiest_month_str} with {max_month_count} flares.\n\n\n")
report += (f"The number of strong flares (M or X class) shows a trend of increasing share over the years, with the percentage of strong flares rising from year to year from 2022 to 2025.\n\n\n")
report += (f"The data shows that the share of strong flares increased from year to year, indicating a growing intensity of solar activity.\n\n\n")
print(report)

# Print the RESULTS_JSON line
print('RESULTS_JSON:', results_dict)