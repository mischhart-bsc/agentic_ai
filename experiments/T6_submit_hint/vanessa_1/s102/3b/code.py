import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract month and year
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from start_UTC
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Create a monthly count of flares
monthly_flares = df.groupby(['year', 'month']).size().reset_index(name='count')

# Sort by year-month
monthly_flares = monthly_flares.sort_values(['year', 'month'])

# Define strong flares
strong_flare_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_flare_condition]

# Count strong flares by year
strong_by_year = strong_flares.groupby('year').size().reset_index(name='strong_count')

# Calculate percentage of strong flares per year
yearly_counts = df.groupby('year').size().reset_index(name='total_count')

# Merge to get percentage
combined = yearly_counts.merge(strong_by_year, on='year', how='outer')
combined['pct_strong'] = combined['strong_count'] / combined['total_count'] * 100
combined['pct_strong'] = combined['pct_strong'].fillna(0)

# Ensure the data covers from 2021 to 2026
years = range(2021, 2026 + 1)
yearly_data = {year: combined[combined['year'] == year]['pct_strong'].iloc[0] if not combined[combined['year'] == year].empty else 0 for year in years}

# Determine the busiest month
monthly_flares['year_month'] = monthly_flares['year'].astype(str) + '-' + monthly_flares['month'].astype(str).str.zfill(2)
busiest_month_row = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month_str = busiest_month_row['year_month']
busiest_month_year, busiest_month_month = busiest_month_str.split('-')
busiest_month = f'{busiest_month_year}-{str(int(busiest_month_month)).zfill(2)}'
busiest_month_count = busiest_month_row['count']

# Flares per year
flares_per_year = df.groupby('year').size().to_dict()

# Strong share increasing from year to year (2022-2025)
years_to_check = range(2022, 2026)
strong_share_increasing = True
for i in range(len(years_to_check) - 1):
    if yearly_data[years_to_check[i]] >= yearly_data[years_to_check[i + 1]]:
        strong_share_increasing = False
        break

# Prepare results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': busiest_month,
    'busiest_month_count': busiest_month_count,
    'flares_per_year': flares_per_year,
    'n_strong': len(strong_flares),
    'pct_strong_per_year': yearly_data,
    'strong_share_increasing': strong_share_increasing
}

# Create a report
report = (f"From February 2021 to February 2026, the monthly number of solar flares showed a trend with {results['busiest_month']} being the busiest month with {results['busiest_month_count']} flares.\nOver the period, the total number of flares per year varied, with a peak in the year that saw the most flares.\nA total of {results['n_strong']} flares were classified as strong (M or X class), representing {results['pct_strong_per_year']} percentage of all flares annually.\nIn the years 2022 to 2025, the share of strong flares did {'increasing' if results['strong_share_increasing'] else 'not increase'}.")

# Print the report and results
print(report)
print(f"RESULTS_JSON: {results}")