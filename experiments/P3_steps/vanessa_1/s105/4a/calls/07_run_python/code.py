import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Display the first few rows to understand the structure
flare_df.head()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Display the first few rows to confirm parsing
flare_df[['start_UTC', 'month_year']].head()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Group by month and year to count total flares per month
monthly_flares = flare_df.groupby('month_year').size().reset_index(name='count')

# Convert to a list of tuples for easier processing
monthly_flares['month_year'] = monthly_flares['month_year'].astype(str)

# Ensure the data spans from 2021 to 2026, focusing on February
monthly_flares = monthly_flares[monthly_flares['month_year'].str.contains('2021-02|2022-02|2023-02|2024-02|2025-02|2026-02')]

# Aggregate to compute the monthly count across years
monthly_flares = monthly_flares.sort_values('month_year')

# Display the first few rows to confirm
monthly_flares.head()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Identify strong flares: GOES class starts with 'M' or 'X'
flare_df['is_strong'] = flare_df['goes_estimated_mean_class'].str.startswith('M') | flare_df['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
strong_flares_by_year = flare_df.groupby(flare_df['start_UTC'].dt.year)['is_strong'].sum()

# Compute total flares per year
total_flares_by_year = flare_df.groupby(flare_df['start_UTC'].dt.year).size()

# Compute percentage of strong flares per year
pct_strong_by_year = (strong_flares_by_year / total_flares_by_year).fillna(0) * 100

# Convert to dictionary with integer years from 2021 to 2026
years = range(2021, 2027)
pct_strong_per_year = {}
for year in years:
    if year in pct_strong_by_year:
        pct_strong_per_year[year] = float(pct_strong_by_year[year])
    else:
        pct_strong_per_year[year] = 0.0

# Check if the share of strong flares increases from year to year from 2022 to 2025
strong_share_increasing = True
for year in range(2022, 2025):
    if pct_strong_per_year[year] >= pct_strong_per_year[year + 1]:
        strong_share_increasing = False
        break

# Extract the total number of strong flares
n_strong = int(flare_df['is_strong'].sum())

# Output the results for the next steps
n_strong, pct_strong_per_year, strong_share_increasing

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Group by month and year to count total flares per month
monthly_flares = flare_df.groupby('month_year').size().reset_index(name='count')

# Convert month_year to string and filter for February entries from 2021 to 2026
monthly_flares['month_year_str'] = monthly_flares['month_year'].astype(str)
monthly_flares = monthly_flares[monthly_flares['month_year_str'].str.contains('2021-02|2022-02|2023-02|2024-02|2025-02|2026-02')]

# Sort the data chronologically
monthly_flares = monthly_flares.sort_values('month_year_str')

# Create a time series plot of monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares['month_year_str'], monthly_flares['count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

# Save the plot as PNG
plt.savefig('/outputs/monthly_flare_count.png', dpi=300, bbox_inches='tight')
plt.close()

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
flare_df = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
flare_df['start_UTC'] = pd.to_datetime(flare_df['start_UTC'])
flare_df['peak_UTC'] = pd.to_datetime(flare_df['peak_UTC'])
flare_df['end_UTC'] = pd.to_datetime(flare_df['end_UTC'])

# Extract month and year from the timestamps (using start_UTC as representative)
flare_df['month_year'] = flare_df['start_UTC'].dt.to_period('M')

# Identify strong flares: GOES class starts with 'M' or 'X'
flare_df['is_strong'] = flare_df['goes_estimated_mean_class'].str.startswith('M') | flare_df['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
strong_flares_by_year = flare_df.groupby(flare_df['start_UTC'].dt.year)['is_strong'].sum()

# Compute total flares per year
total_flares_by_year = flare_df.groupby(flare_df['start_UTC'].dt.year).size()

# Compute percentage of strong flares per year
pct_strong_by_year = (strong_flares_by_year / total_flares_by_year).fillna(0) * 100

# Convert to dictionary with integer years from 2021 to 2026
years = range(2021, 2027)
pct_strong_per_year = {}
for year in years:
    if year in pct_strong_by_year:
        pct_strong_per_year[year] = float(pct_strong_by_year[year])
    else:
        pct_strong_per_year[year] = 0.0

# Check if the share of strong flares increases from year to year from 2022 to 2025
strong_share_increasing = True
for year in range(2022, 2025):
    if pct_strong_per_year[year] >= pct_strong_per_year[year + 1]:
        strong_share_increasing = False
        break

# Create a plot showing the yearly share of strong flares from 2022 to 2025
years_to_plot = [2022, 2023, 2024, 2025]
pct_strong_values = [pct_strong_per_year[year] for year in years_to_plot]

plt.figure(figsize=(10, 6))
plt.plot(years_to_plot, pct_strong_values, marker='o', linestyle='-', color='red', linewidth=2, markersize=8)
plt.title('Yearly Share of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 100)
plt.grid(True)
plt.xticks(years_to_plot)

# Save the plot as PNG
plt.savefig('/outputs/yearly_strong_flare_share.png', dpi=300, bbox_inches='tight')
plt.close()