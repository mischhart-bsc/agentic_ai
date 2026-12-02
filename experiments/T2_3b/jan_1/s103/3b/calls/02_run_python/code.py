import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
flare_data = pd.read_csv(file_path)

# Convert start_UTC and end_UTC to datetime
flare_data['start_UTC'] = pd.to_datetime(flare_data['start_UTC'])
flare_data['end_UTC'] = pd.to_datetime(flare_data['end_UTC'])

# Extract the year and month from start_UTC
flare_data['year'] = pd.to_datetime(flare_data['start_UTC']).dt.year
flare_data['month'] = pd.to_datetime(flare_data['start_UTC']).dt.month

# Define strong flares (GOES class starts with M or X)
flare_data['is_strong'] = flare_data['goes_estimated_mean_class'].str.startswith('M') | flare_data['goes_estimated_mean_class'].str.startswith('X')

# Group by year and month to count flares
monthly_flares = flare_data.groupby(['year', 'month']).size().reset_index(name='count')

# Aggregate flares per year
flares_per_year = flare_data['year'].value_counts().to_dict()
flares_per_year = {year: count for year, count in flares_per_year.items()}

# Calculate strong flares per year
n_strong = flare_data['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flare_data['year'].unique():
    year_data = flare_data[flare_data['year'] == year]
    strong_count = year_data['is_strong'].sum()
    total_count = len(year_data)
    if total_count > 0:
        pct_strong_per_year[year] = (strong_count / total_count) * 100
    else:
        pct_strong_per_year[year] = 0

# Find the busiest month across all years
monthly_flares['total'] = monthly_flares['count']
monthly_flares_sorted = monthly_flares.sort_values(by='total', ascending=False)
# Convert year and month to strings before concatenation
busiest_month = str(monthly_flares_sorted.iloc[0]['year']) + '-' + str(monthly_flares_sorted.iloc[0]['month'])
busiest_month_count = monthly_flares_sorted.iloc[0]['total']

# Check if the share of strong flares is increasing from year to year
strong_share_increasing = True
years_sorted = sorted(pct_strong_per_year.keys())
for i in range(len(years_sorted) - 1):
    if pct_strong_per_year[years_sorted[i]] >= pct_strong_per_year[years_sorted[i+1]]:
        strong_share_increasing = False
        break

# Print findings
print(f"The monthly number of flares has evolved from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.")
print(f"The number of flares per year is: {flares_per_year}")
print(f"The number of strong flares is: {n_strong}")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The share of strong flares is increasing from year to year: {strong_share_increasing}")

# Prepare the results in the required JSON format
results = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Output the results in JSON format
print(f"RESULTS_JSON: {results}")