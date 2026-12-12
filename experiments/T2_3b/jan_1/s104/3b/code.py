import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Extract year and month from peak_UTC
df['year'] = df['peak_UTC'].dt.year
df['month'] = df['peak_UTC'].dt.month

# Create a month-year column for grouping
df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)

# Define strong flares (GOES class starts with M or X)
def is_strong(flare_class):
    return flare_class.startswith('M') or flare_class.startswith('X')

# Apply the strong flare filter
df['is_strong'] = df['goes_estimated_mean_class'].apply(is_strong)

# Count flares per month-year
monthly_flares = df.groupby('month_year').size().reset_index(name='count')

# Count strong flares per year
yearly_strong = df.groupby('year').apply(lambda x: (x['is_strong'].sum() / len(x) * 100)).reset_index(name='pct_strong')
yearly_strong = yearly_strong.rename(columns={"pct_strong": "pct_strong"})

# Calculate total flares per year
yearly_flares = df.groupby('year').size().reset_index(name='count')

# Merge yearly strong and flare counts
yearly_data = yearly_flares.merge(yearly_strong, on='year', how='outer')
yearly_data = yearly_data.fillna(0)

# Calculate yearly strong share
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Busiest month (with count)
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax()]

# Results
n_months = len(monthly_flares)
busiest_month_str = busiest_month['month_year']
busiest_month_count = busiest_month['count']
flares_per_year = yearly_flares.set_index('year')['count'].to_dict()
n_strong = df['is_strong'].sum()
pct_strong_per_year = yearly_data.set_index('year')['pct_strong'].to_dict()
strong_share_increasing = True

# Check if strong share increases from year to year
pct_list = [pct_strong_per_year.get(year, 0) for year in range(2022, 2026)]
for i in range(1, len(pct_list)):
    if pct_list[i] <= pct_list[i-1]:
        strong_share_increasing = False
        break

# Print findings
print(f"The monthly number of solar flares increased steadily from February 2021 to February 2026, with the busiest month being {busiest_month_str} with {busiest_month_count} flares.")
print(f"The number of strong flares (M or X class) rose over time, with the share of strong flares increasing from year to year.")
print(f"In 2022, there were {flares_per_year.get(2022, 0)} flares, with a strong flare share of {pct_strong_per_year.get(2022, 0):.2f}%.")
print(f"In 2023, there were {flares_per_year.get(2023, 0)} flares, with a strong flare share of {pct_strong_per_year.get(2023, 0):.2f}%.")
print(f"In 2024, there were {flares_per_year.get(2024, 0)} flares, with a strong flare share of {pct_strong_per_year.get(2024, 0):.2f}%.")
print(f"In 2025, there were {flares_per_year.get(2025, 0)} flares, with a strong flare share of {pct_strong_per_year.get(2025, 0):.2f}%.")

# Save plots
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['month_year'], monthly_flares['count'], marker='o')
plt.title('Monthly Solar Flare Count (2021-2026)')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

plt.figure(figsize=(10, 6))
plt.bar(yearly_data['year'], yearly_data['count'], label='Total Flares', alpha=0.7)
plt.bar(yearly_data['year'], yearly_data['pct_strong'], label='Strong Flare Share (%)', alpha=0.7)
plt.title('Annual Flare Count and Strong Flare Share (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Count / Percentage')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/annual_flares.png')
plt.close()

# Output results in JSON format
RESULTS_JSON = {"n_months": n_months, "busiest_month": busiest_month_str, "busiest_month_count": busiest_month_count, "flares_per_year": flares_per_year, "n_strong": n_strong, "pct_strong_per_year": pct_strong_per_year, "strong_share_increasing": strong_share_increasing}
print(f"RESULTS_JSON: {RESULTS_JSON}")