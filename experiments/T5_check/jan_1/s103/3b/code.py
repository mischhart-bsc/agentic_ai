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

# Create month_year string with proper formatting
month_str = data['month'].apply(lambda x: f'{x:02d}')
data['month_year'] = data['year'].astype(str) + '-' + month_str

# Define strong flares (GOES class starts with M or X)
strong_flare_mask = data['goes_estimated_mean_class'].str.startswith(('M', 'X'))
data['is_strong'] = strong_flare_mask

# Monthly flare count
monthly_flares = data.groupby('month_year').size().reset_index(name='count')

# Yearly flare count
yearly_flares = data.groupby('year').size().reset_index(name='count')

# Strong flares per year
strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum())).reset_index(name='strong_count')

# Percentage of strong flares per year
pct_strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum() / len(x)) * 100).reset_index(name='pct_strong')

# Ensure years are in 2022-2025
pct_strong_per_year = pct_strong_per_year[pct_strong_per_year['year'].between(2022, 2025)]

# Check if the strong share is increasing from year to year
strong_share_increasing = False
if len(pct_strong_per_year) >= 1:
    pct_values = pct_strong_per_year['pct_strong'].values
    if len(pct_values) >= 2:
        strong_share_increasing = np.all(np.diff(pct_values) > 0)

# Find the busiest month
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month_count = monthly_flares['count'].max()

# Prepare results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': busiest_month['month_year'],
    'busiest_month_count': busiest_month_count,
    'flares_per_year': dict(yearly_flares.set_index('year')['count'].to_dict()),
    'n_strong': strong_per_year['strong_count'].sum(),
    'pct_strong_per_year': {
        2022: float(pct_strong_per_year.loc[pct_strong_per_year['year'] == 2022, 'pct_strong'].values[0]) if len(pct_strong_per_year[pct_strong_per_year['year'] == 2022]) > 0 else 0,
        2023: float(pct_strong_per_year.loc[pct_strong_per_year['year'] == 2023, 'pct_strong'].values[0]) if len(pct_strong_per_year[pct_strong_per_year['year'] == 2023]) > 0 else 0,
        2024: float(pct_strong_per_year.loc[pct_strong_per_year['year'] == 2024, 'pct_strong'].values[0]) if len(pct_strong_per_year[pct_strong_per_year['year'] == 2024]) > 0 else 0,
        2025: float(pct_strong_per_year.loc[pct_strong_per_year['year'] == 2025, 'pct_strong'].values[0]) if len(pct_strong_per_year[pct_strong_per_year['year'] == 2025]) > 0 else 0
    },
    'strong_share_increasing': strong_share_increasing
}

# Print report
print("\nReport:\n")
print(f"From February 2021 to February 2026, the number of solar flares varied monthly, with the busiest month being {results['busiest_month']}, which recorded {results['busiest_month_count']} flares.\n")
print(f"The total number of flares per year is as follows: {results['flares_per_year']}.\n")
print(f"The number of strong flares (class M or X) across the period is {results['n_strong']}.\n")
print(f"The percentage of strong flares per year is: {results['pct_strong_per_year']}.\n")
print(f"The share of strong flares increased from year to year from 2022 to 2025: {results['strong_share_increasing']}.\n")

# Print RESULTS_JSON
print(f"RESULTS_JSON: {results}")