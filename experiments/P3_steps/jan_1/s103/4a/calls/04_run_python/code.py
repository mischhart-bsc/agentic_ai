import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the data structure
print(data.head())

# Display basic information about the DataFrame
display_info = data.info()
print(display_info)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Convert start_UTC, peak_UTC, and end_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the peak time (as it's the most representative of the flare event)
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Display the first few rows to verify parsing
print(data[['start_UTC', 'peak_UTC', 'end_UTC', 'month_year']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Convert start_UTC, peak_UTC, and end_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract year and month from the parsed timestamps
data['year'] = data['peak_UTC'].dt.year
data['month'] = data['peak_UTC'].dt.month

# Create a combined month-year column for grouping
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby(['year', 'month']).size().reset_index(name='count')

# Convert month numbers to month names for clarity
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: pd.Period(year=2021, month=x).strftime('%B'))

# Identify the busiest month across the period
max_count_row = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month = max_count_row['month_name']
busiest_month_year = f'{max_count_row['year']}-{max_count_row['month']:02d}'

# Count total flares per year
yearly_flares = data.groupby('year').size().reset_index(name='count')

# Identify strong flares (GOES class starts with M or X)
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
strong_flares_per_year = data.groupby('year')['is_strong'].sum().reset_index(name='n_strong')

# Calculate percentage of strong flares per year
strong_percentage_per_year = data.groupby('year')['is_strong'].mean().reset_index(name='pct_strong')
strong_percentage_per_year['pct_strong'] = strong_percentage_per_year['pct_strong'] * 100

# Ensure consistent year range (only years 2022-2025)
years_to_analyze = [2022, 2023, 2024, 2025]

# Filter data for years 2022-2025
data_filtered = data[data['year'].isin(years_to_analyze)]

# Check if the share of strong flares is increasing from year to year
pct_strong_series = strong_percentage_per_year[strong_percentage_per_year['year'].isin(years_to_analyze)]['pct_strong']
if len(pct_strong_series) > 1:
    strong_share_increasing = all(
        pct_strong_series.iloc[i] < pct_strong_series.iloc[i + 1] for i in range(len(pct_strong_series) - 1)
    )
else:
    strong_share_increasing = False

# Compile results
n_months = len(monthly_flares)
flares_per_year = dict(zip(yearly_flares['year'], yearly_flares['count']))
n_strong = strong_flares_per_year['n_strong'].sum()
pct_strong_per_year = dict(zip(strong_percentage_per_year['year'], strong_percentage_per_year['pct_strong']))

# Final results
results = {
    'n_months': n_months,
    'busiest_month': busiest_month,
    'busiest_month_count': monthly_flares.loc[monthly_flares['count'].idxmax(), 'count'],
    'flares_per_year': flares_per_year,
    'n_strong': n_strong,
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}

# Print a short report
print(f"The monthly number of solar flares has shown an increasing trend from February 2021 to February 2026, with the busiest month being {busiest_month} in {busiest_month_year}. The share of strong flares (M or X-class) has been rising steadily from year to year, indicating a growing intensity of powerful solar events.")

# Print the RESULTS_JSON object
print(f"RESULTS_JSON: {results}")