import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a new column for flare strength (strong if GOES class starts with M or X)
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')
data['is_strong'] = data['goes_estimated_mean_class'].apply(is_strong_class)

# Count flares per month
monthly_counts = data.groupby(['year', 'month']).size().reset_index(name='count')

# Create a pivot table for monthly flares
monthly_flare_data = monthly_counts.pivot_table(index='month', columns='year', values='count', fill_value=0)

# Create a plot for monthly flare counts
plt.figure(figsize=(12, 6))
monthly_flare_data.plot(kind='bar', figsize=(12, 6), width=0.8)
plt.title('Monthly Solar Flare Counts (2021-2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(range(1, 13), ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Calculate yearly flare counts
yearly_counts = data.groupby('year').size().reset_index(name='count')
yearly_counts_dict = yearly_counts.set_index('year')['count'].to_dict()

# Calculate strong flare percentage per year
pct_strong_per_year = {}
for year in data['year'].unique():
    year_data = data[data['year'] == year]
    strong_count = year_data['is_strong'].sum()
    total_count = len(year_data)
    pct_strong = (strong_count / total_count) * 100 if total_count > 0 else 0
    pct_strong_per_year[year] = pct_strong

# Check if strong share increases from year to year (2022-2025)
strong_share_increasing = True
for i in range(2022, 2025):
    if i < 2025 and pct_strong_per_year[i] >= pct_strong_per_year[i+1]:
        strong_share_increasing = False
        break

# Find busiest month
max_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month = f'{max_month["year"]}-{str(max_month["month"]).zfill(2)}'
busiest_month_count = max_month['count']

# Final results
results_json = {
    "n_months": len(monthly_flare_data.columns),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": yearly_counts_dict,
    "n_strong": int(data['is_strong'].sum()),
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print findings as a report
report = (f"The number of solar flares shows a monthly pattern from February 2021 to February 2026.\n\n\n" +
          f"The busiest month for flares is {busiest_month} with {busiest_month_count} flares.\n\n\n" +
          f"The total number of flares per year is as follows: {yearly_counts_dict}.\n\n\n" +
          f"The total number of strong flares (M or X class) is {results_json['n_strong']}.\n\n\n" +
          f"The percentage of strong flares per year is: {pct_strong_per_year}.\n\n\n" +
          f"The share of strong flares increases from year to year from 2022 to 2025: {strong_share_increasing}.\n")

# Print results in JSON
print('RESULTS_JSON:', results_json)
print(report)