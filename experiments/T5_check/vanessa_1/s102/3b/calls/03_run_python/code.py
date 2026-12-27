import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract year and month
# We'll create a new column for month-year
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['year_month'] = data['start_UTC'].dt.to_period('M')

# Filter data from February 2021 to February 2026
start_date = pd.to_datetime('2021-02-01')
end_date = pd.to_datetime('2026-02-29')
filtered_data = data[(data['start_UTC'] >= start_date) & (data['start_UTC'] <= end_date)]

# Create a monthly count of flares
monthly_counts = filtered_data.groupby('year_month').size().reset_index(name='count')
monthly_counts['year_month'] = monthly_counts['year_month'].astype(str)

# Sort by year-month to get chronological order
monthly_counts = monthly_counts.sort_values('year_month')

# Find the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month_count = busiest_month['count']
busiest_month_str = busiest_month['year_month']

# Count flares per year
flares_per_year = filtered_data.groupby(filtered_data['start_UTC'].dt.year).size().to_dict()

# Define strong flares: goes_estimated_mean_class starts with M or X
strong_flares = filtered_data[filtered_data['goes_estimated_mean_class'].str.startswith('M') | filtered_data['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares
n_strong = len(strong_flares)

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in filtered_data['start_UTC'].dt.year.unique():
    year_data = filtered_data[filtered_data['start_UTC'].dt.year == year]
    strong_count = len(year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')])
    total_count = len(year_data)
    if total_count > 0:
        pct_strong_per_year[year] = (strong_count / total_count) * 100
    else:
        pct_strong_per_year[year] = 0

# Check if the share of strong flares increases from year to year (2022-2025)
strong_share_increasing = True
years = list(pct_strong_per_year.keys())
years.sort()
for i in range(len(years) - 1):
    if years[i+1] > years[i] and pct_strong_per_year[years[i+1]] <= pct_strong_per_year[years[i]]:
        strong_share_increasing = False
        break

# Print the findings as a short report
report = ("From February 2021 to February 2026, the monthly number of solar flares showed a peak in " + 
          f'{busiest_month_str} with {busiest_month_count} flares. ' + 
          f'The total number of flares per year is as follows: {flares_per_year}. ' + 
          f'A total of {n_strong} flares were strong (classified as M or X in GOES). ' + 
          f'The percentage of strong flares per year was {pct_strong_per_year}. ' + 
          f'The share of strong flares increased from year to year across 2022-2025: {strong_share_increasing}.")

# Create a plot for monthly flare counts
plt.figure(figsize=(14, 8))
plt.plot(monthly_counts['year_month'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Solar Flare Count (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Create a plot for yearly strong flare share
years_list = sorted(pct_strong_per_year.keys())
years_list = [year for year in years_list if year >= 2022 and year <= 2025]
yearly_share_data = [pct_strong_per_year[year] for year in years_list]

plt.figure(figsize=(10, 6))
plt.plot(years_list, yearly_share_data, marker='s', linestyle='--', color='r')
plt.title('Yearly Share of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_share.png')
plt.close()

# Prepare the final results
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month_str,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the report and the results
print(report)
print('RESULTS_JSON:', results_json)