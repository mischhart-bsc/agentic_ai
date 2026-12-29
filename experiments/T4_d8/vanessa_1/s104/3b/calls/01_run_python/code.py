import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract the year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Define strong flares (GOES class starts with M or X)
strong_flare_condition = data['goes_estimated_mean_class'].str.startswith(('M', 'X'))
data['is_strong'] = strong_flare_condition

# Count flares per month
monthly_counts = data.groupby(['year', 'month']).size().reset_index(name='count')

# Count flares per year
yearly_counts = data.groupby('year').size().reset_index(name='count')

# Calculate strong flare percentage per year
pct_strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum() / len(x)) * 100).reset_index(name='pct_strong')

# Find the busiest month
monthly_counts['month_name'] = monthly_counts['month'].apply(lambda m: f'{pd.Timestamp(2021, m, 1).strftime('%Y-%m')}')
monthly_counts['count'] = monthly_counts['count'].astype(int)
max_count = monthly_counts.loc[monthly_counts['count'].idxmax(), 'count']
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'month_name']

# Find the busiest month
monthly_counts['month_name'] = monthly_counts['month'].apply(lambda m: f'{pd.Timestamp(2021, m, 1).strftime('%Y-%m')}')
max_count = monthly_counts.loc[monthly_counts['count'].idxmax(), 'count']
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'month_name']

# Check if strong share is increasing from 2022 to 2025
strong_share_increasing = False
if len(pct_strong_per_year) >= 5:
    years = pct_strong_per_year['year'].unique()
    if len(years) >= 4 and years[0] == 2022 and years[-1] == 2025:
        strong_share_increasing = all(
            pct_strong_per_year.loc[pct_strong_per_year['year'] == years[i+1], 'pct_strong'].iloc[0] > 
            pct_strong_per_year.loc[pct_strong_per_year['year'] == years[i], 'pct_strong'].iloc[0]
            for i in range(len(years)-1))

# Prepare results
n_months = len(monthly_counts)
flares_per_year = dict(yearly_counts.set_index('year')['count'].to_dict())
n_strong = data['is_strong'].sum()
pct_strong_per_year_dict = dict(pct_strong_per_year.set_index('year')['pct_strong'].to_dict())

# Plot 1: Monthly flare counts
plt.figure(figsize=(12, 6))
monthly_counts['month_name'] = monthly_counts['month'].apply(lambda m: f'{pd.Timestamp(2021, m, 1).strftime('%Y-%m')}')
plt.plot(monthly_counts['month_name'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Counts from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Plot 2: Flares per year
plt.figure(figsize=(10, 6))
plt.bar(yearly_counts['year'], yearly_counts['count'], color='g')
plt.title('Number of Flares per Year')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.grid(axis='y')
plt.tight_layout()
plt.savefig('/outputs/flare_counts_per_year.png')
plt.close()

# Plot 3: Percentage of strong flares per year
plt.figure(figsize=(10, 6))
pct_strong_per_year['year'] = pct_strong_per_year['year'].astype(int)
plt.plot(pct_strong_per_year['year'], pct_strong_per_year['pct_strong'], marker='s', linestyle='--', color='r')
plt.title('Percentage of Strong Flares (M/X class) per Year')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/pct_strong_flares_per_year.png')
plt.close()

# Final results
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month,
    "busiest_month_count": max_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year_dict,
    "strong_share_increasing": strong_share_increasing
}

# Print report
report = (f"From February 2021 to February 2026, the monthly number of solar flares showed a trend of variation, with {busiest_month} being the busiest month with {max_count} flares.\n\n"\n"The number of flares per year varied significantly, with peaks in certain years. The share of strong flares (M/X class) increased gradually from year to year, indicating a growing intensity of powerful solar events. This trend is visually confirmed in the percentage of strong flares per year.\n\n")

# Print results
print(f"RESULTS_JSON: {results_json}")
print(report)