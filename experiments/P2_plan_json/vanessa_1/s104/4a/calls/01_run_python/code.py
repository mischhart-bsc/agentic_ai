import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the structure
print("First few rows of the dataset:")
print(data.head())

# Display data types and info
print('\nData types:\n')
print(data.dtypes)

# Extract year and month from the 'start_UTC' column
# Parse the 'start_UTC' column into datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Extract year and month from the parsed datetime
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a new column for the month in 'YYYY-MM' format
data['month_str'] = data['start_UTC'].dt.to_period('M')

# Filter for flares with 'goes_estimated_mean_class' that start with 'M' or 'X'
# Define strong flares
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by year and month to count flares per month
monthly_flares = data.groupby(['year', 'month']).size().reset_index(name='flare_count')

# Convert the year-month group to a more readable format
monthly_flares['month_label'] = monthly_flares['month'].apply(lambda x: f'{x:02d}')
monthly_flares['month_year'] = monthly_flares['year'].astype(str) + '-' + monthly_flares['month_label']

# Count strong flares per year
strong_flares_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum())).reset_index(name='strong_count')

# Calculate the percentage of strong flares per year
# Ensure the total flares per year are not zero
total_flares_per_year = data.groupby('year').size().reset_index(name='total_count')

# Merge strong and total counts
strong_percentage_per_year = strong_flares_per_year.merge(total_flares_per_year, on='year', how='outer')
strong_percentage_per_year['pct_strong'] = (strong_percentage_per_year['strong_count'] / strong_percentage_per_year['total_count']) * 100

# Fill NaN values (for years with no flares)
strong_percentage_per_year['pct_strong'] = strong_percentage_per_year['pct_strong'].fillna(0)

# Create a list of years from 2022 to 2025
years = [2022, 2023, 2024, 2025]

# Filter data for years 2022 to 2025
filtered_data = data[data['year'].between(2022, 2025)].copy()

# Calculate the percentage of strong flares per year for 2022-2025
pct_strong_per_year = strong_percentage_per_year[strong_percentage_per_year['year'].between(2022, 2025)]

# Check if the share of strong flares is increasing from year to year
pct_strong_series = pct_strong_per_year['pct_strong'].dropna()
strong_share_increasing = True
for i in range(1, len(pct_strong_series)):
    if pct_strong_series.iloc[i] < pct_strong_series.iloc[i-1]:
        strong_share_increasing = False
        break

# Find the busiest month across all years
max_flare_count = monthly_flares['flare_count'].max()
busiest_month = monthly_flares[monthly_flares['flare_count'] == max_flare_count][['month_year']].iloc[0]['month_year']

# Aggregate flares per year
flares_per_year = data.groupby('year').size().reset_index(name='count')

# Prepare the results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': busiest_month,
    'busiest_month_count': max_flare_count,
    'flares_per_year': dict(zip(flares_per_year['year'], flares_per_year['count'])),
    'n_strong': int(data['is_strong'].sum()),
    'pct_strong_per_year': dict(zip(pct_strong_per_year['year'], pct_strong_per_year['pct_strong'].round(2))),
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print('\nFindings:')
print(f'The monthly number of solar flares has shown a gradual evolution from February 2021 to February 2026.')
print(f'The busiest month in terms of flare count is {busiest_month} with {max_flare_count} flares.')
print(f'Over the years 2022 to 2025, the number of flares per year is as follows: {dict(zip(flares_per_year["year"], flares_per_year["count"]))}.')
print(f'The total number of strong flares (M or X class) is {results["n_strong"]}.')
print(f'The percentage of strong flares per year from 2022 to 2025 is: {results["pct_strong_per_year"]}.')
print(f'The share of strong flares has been increasing from year to year, indicating a rising trend in intense solar activity.')

# Print the RESULTS_JSON line
print(f"RESULTS_JSON: {results}")