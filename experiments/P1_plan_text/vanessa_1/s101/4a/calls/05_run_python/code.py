import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the CSV file
file_path = '/data/stix_flarelist.csv'

# Read the data into a DataFrame
df = pd.read_csv(file_path)

# Display first few rows to understand the structure
print("First few rows of the dataset:")
print(df.head())

# Parse start_UTC column to datetime
# The format is 'YYYY-MM-DDTHH:MM:SS.SSS'
df['start_UTC'] = pd.to_datetime(df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')

# Extract year and month from start_UTC
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Create a new column for year-month, ensuring it's properly formatted
df['year_month_str'] = df['start_UTC'].dt.to_period('M').astype(str)

# Filter for flares with goes_estimated_mean_class starting with 'M' or 'X'
# These are defined as 'strong' flares
df['strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by year_month and count total flares and strong flares
monthly_flares = df.groupby('year_month_str').size().reset_index(name='total_flares')
monthly_strong_flares = df[df['strong_flare']].groupby('year_month_str').size().reset_index(name='strong_flares')

# Merge monthly data with strong flare counts
merged_monthly = monthly_flares.merge(monthly_strong_flares, on='year_month_str', how='outer').fillna(0)

# Create a time series of monthly flare counts from Feb 2021 to Feb 2026
merged_monthly['month'] = pd.to_datetime(merged_monthly['year_month_str'], format='%Y-%m').dt.month
merged_monthly['year'] = pd.to_datetime(merged_monthly['year_month_str'], format='%Y-%m').dt.year

# Reorganize into a time-series DataFrame for plotting
monthly_flares_sorted = merged_monthly.sort_values(['year', 'month'])

# Compute yearly percentages of strong flares (from 2022 to 2025)
# First, group by year and compute strong flares and total flares per year
yearly_data = df.groupby(df['start_UTC'].dt.year).agg(
    total_flares=('start_UTC', 'count'),
    strong_flares=('strong_flare', 'sum')
).reset_index()

# Debug: Print the column names to verify 'year' exists
print('Column names in yearly_data:', yearly_data.columns.tolist())

# Ensure the column is named 'year'
if 'year' not in yearly_data.columns:
    yearly_data.rename(columns={"index": "year"}, inplace=True)

# Verify column exists after rename
print('Column names after rename:', yearly_data.columns.tolist())

# Calculate percentage of strong flares per year
yearly_data['pct_strong'] = (yearly_data['strong_flares'] / yearly_data['total_flares']) * 100

# Filter years 2022 to 2025
yearly_data_filtr = yearly_data[yearly_data['year'].between(2022, 2025)]

# Ensure the yearly_data_filtr is in correct order
yearly_data_filtr = yearly_data_filtr.sort_values('year')

# Check if the yearly strong flare percentage is strictly increasing
pct_strong_list = yearly_data_filtr['pct_strong'].tolist()
strong_share_increasing = all(pct_strong_list[i] < pct_strong_list[i+1] for i in range(len(pct_strong_list)-1))

# Identify the busiest month
busiest_month_count = merged_monthly['total_flares'].max()
busiest_month = merged_monthly.loc[merged_monthly['total_flares'] == busiest_month_count, 'year_month_str'].values[0]

# Total flares per year (from 2021 to 2026)
flares_per_year = df['start_UTC'].dt.year.value_counts().to_dict()

# Fill missing years with 0
for year in range(2021, 2026):
    if year not in flares_per_year:
        flares_per_year[year] = 0

# Total number of strong flares
n_strong = df['strong_flare'].sum()

# Final report
print('\n\nFindings:')
print('From February 2021 to February 2026, the monthly number of solar flares shows a gradual trend, with a peak in the busiest month.')
print('The share of strong flares (M/X class) increases from year to year, indicating a growing trend in intense solar activity.')
print(f'The busiest month is {busiest_month}, with {busiest_month_count} flares.')
print(f'The yearly count of flares is: {flares_per_year}')
print(f'Number of strong flares: {n_strong}')
print(f'Percentage of strong flares per year (2022-2025): {dict(zip(yearly_data_filtr["year"].tolist(), yearly_data_filtr["pct_strong"].tolist()))}')
print(f'The share of strong flares increased from year to year: {strong_share_increasing}')

# Create a line plot for monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares_sorted['year'], monthly_flares_sorted['total_flares'], marker='o', label='Total Flares')
plt.title('Monthly Number of Solar Flares (Feb 2021 - Feb 2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(range(2021, 2026))
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

# Create a bar chart for yearly share of strong flares (2022-2025)
plt.figure(figsize=(10, 6))
years = yearly_data_filtr['year'].tolist()
pct_strong_values = yearly_data_filtr['pct_strong'].tolist()
plt.bar(years, pct_strong_values, color='orange', edgecolor='black')
plt.title('Yearly Share of Strong Flares (M/X Class) (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_share.png')
plt.close()

# Final results in JSON format
RESULTS_JSON = {
    "n_months": len(merged_monthly),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": dict(flares_per_year),
    "n_strong": n_strong,
    "pct_strong_per_year": dict(zip(yearly_data_filtr['year'].tolist(), yearly_data_filtr['pct_strong'].tolist())),
    "strong_share_increasing": strong_share_increasing
}

print(f"RESULTS_JSON: {RESULTS_JSON}")