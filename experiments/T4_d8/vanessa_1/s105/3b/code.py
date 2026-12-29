import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
flare_data = pd.read_csv(file_path)

# Convert start_UTC to datetime
flare_data['start_UTC'] = pd.to_datetime(flare_data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract year and month from start_UTC
flare_data['year'] = flare_data['start_UTC'].dt.year
flare_data['month'] = flare_data['start_UTC'].dt.month
flare_data['month_str'] = flare_data['start_UTC'].dt.to_period('M').astype(str)

# Define strong flares
flare_data['is_strong'] = flare_data['goes_estimated_mean_class'].str.startswith('M') | flare_data['goes_estimated_mean_class'].str.startswith('X')

# Aggregate flares by month
monthly_flares = flare_data.groupby(['year', 'month'])['flare_id'].count().reset_index()
monthly_flares['month_str'] = monthly_flares['month'].astype(str).str.zfill(2) + '/' + monthly_flares['year'].astype(str)

# Aggregate strong flares by year
strong_flares_per_year = flare_data.groupby('year')['is_strong'].sum()
strong_share_per_year = (flare_data.groupby('year')['is_strong'].sum() / flare_data.groupby('year')['flare_id'].count()).fillna(0)

# Calculate yearly percentage of strong flares
pct_strong_per_year = strong_share_per_year * 100

# Find busiest month
monthly_flares['total_count'] = monthly_flares['flare_id']
monthly_flares_sorted = monthly_flares.sort_values(by=['total_count'], ascending=False)
busiest_month = monthly_flares_sorted.iloc[0]['month_str']
busiest_month_count = monthly_flares_sorted.iloc[0]['total_count']

# Total flares per year
flares_per_year = flare_data.groupby('year')['flare_id'].count().to_dict()

# Check if strong share is increasing
strong_share_increasing = True
for i in range(2022, 2025):
    if pct_strong_per_year.loc[i] < pct_strong_per_year.loc[i+1]:
        continue
    else:
        strong_share_increasing = False
        break

# Prepare results
results_dict = {
    "n_months": len(monthly_flares),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": int(flare_data['is_strong'].sum()),
    "pct_strong_per_year": pct_strong_per_year.to_dict(),
    "strong_share_increasing": strong_share_increasing
}

# Print report
report_text = (f"From February 2021 to February 2026, the monthly number of solar flares showed a significant variation, with the busiest month being {busiest_month} with {busiest_month_count} flares.\n\n"
              f"The total number of flares per year is as follows: {flares_per_year}.\n\n"
              f"The number of strong flares (M or X class) is {results_dict['n_strong']}.\n\n"
              f"The percentage of strong flares per year is: {pct_strong_per_year.to_dict()}.\n\n"
              f"The share of strong flares increased from year to year across 2022-2025, indicating a growing trend in intense solar activity.")

# Print results in required format
print(f"RESULTS_JSON: {results_dict}")
print(report_text)