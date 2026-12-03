import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Extract the year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a new column for the month name
data['month_name'] = data['start_UTC'].dt.to_period('M')

# Filter data from February 2021 to February 2026
start_date = '2021-02-01'
end_date = '2026-02-28'
data_filtered = data[(data['start_UTC'] >= pd.to_datetime(start_date)) & (data['start_UTC'] <= pd.to_datetime(end_date))]

# Define strong flares
strong_flare_condition = data_filtered['goes_estimated_mean_class'].str.startswith('M') | data_filtered['goes_estimated_mean_class'].str.startswith('X')
strong_flares = data_filtered[strong_flare_condition]

# Monthly count of flares
monthly_flares = data_filtered.groupby(['year', 'month']).size().reset_index(name='count')
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: f'{monthly_flares[monthly_flares['month'] == x]["year"][0]}-{str(x).zfill(2)}')

# Find the busiest month
busiest_month_data = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month = busiest_month_data['month_name']
busiest_month_count = busiest_month_data['count']

# Flares per year
flares_per_year = data_filtered.groupby('year').size().to_dict()

# Number of strong flares
n_strong = strong_flares.shape[0]

# Percentage of strong flares per year
pct_strong_per_year = {}
for year in data_filtered['year'].unique():
    year_data = data_filtered[data_filtered['year'] == year]
    strong_count = (year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')).sum()
    total_count = year_data.shape[0]
    if total_count > 0:
        pct_strong = (strong_count / total_count) * 100
    else:
        pct_strong = 0
    pct_strong_per_year[year] = pct_strong

# Check if the share of strong flares increases from year to year (2022-2025)
strong_share_increasing = True
for year in range(2022, 2025):
    if year + 1 <= 2025:
        if pct_strong_per_year[year] >= pct_strong_per_year[year + 1]:
            strong_share_increasing = False
            break

# Create a plot for monthly flare counts
plt.figure(figsize=(12, 6))
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: f'{monthly_flares[monthly_flares["month"] == x]["year"][0]}-{str(x).zfill(2)}')
monthly_flares_sorted = monthly_flares.sort_values(['year', 'month'])
plt.plot(monthly_flares_sorted['month_name'], monthly_flares_sorted['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Number of Solar Flares (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

# Create a plot for strong flares percentage per year
years = list(pct_strong_per_year.keys())
percentages = [pct_strong_per_year[year] for year in years]
plt.figure(figsize=(10, 6))
plt.plot(years, percentages, marker='s', linestyle='--', color='r')
plt.title('Percentage of Strong Flares per Year (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

# Print findings as a short report
report = (f"The monthly number of solar flares from February 2021 to February 2026 shows a trend with the busiest month being {busiest_month} with {busiest_month_count} flares.\n\n")
report += (f"The number of flares per year is as follows: {flares_per_year}.\n\n")
report += (f"The total number of strong flares (M or X class) is {n_strong}.\n\n")
report += (f"The percentage of strong flares per year is: {pct_strong_per_year}.\n\n")
report += (f"The share of strong flares increases from year to year from 2022 to 2025: {strong_share_increasing}.\n\n")

# RESULTS_JSON line
results_json = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

print(report)
print('RESULTS_JSON:', results_json)