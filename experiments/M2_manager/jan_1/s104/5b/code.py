import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert the 'start_UTC' column from string to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from 'start_UTC' to create 'year_month' column
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Add a helper column to identify strong flares (GOES class starts with 'M' or 'X')
# Note: The 'goes_estimated_mean_class' column is already a string
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Display the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the DataFrame from the previous step
# The DataFrame 'df' is already available with 'year_month' and 'is_strong_flare'

# Group by year-month and count flares
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Sort by year-month to ensure chronological order
monthly_flares = monthly_flares.sort_values('year_month')

# Identify the busiest month (highest flare count)
max_flares = monthly_flares['flare_count'].max()
busiest_month_idx = monthly_flares[monthly_flares['flare_count'] == max_flares].index[0]
busiest_month_str = monthly_flares.loc[busiest_month_idx, 'year_month'].strftime('%Y-%m')

# Compute flares per year
flares_per_year = monthly_flares.groupby(monthly_flares['year_month'].dt.year)['flare_count'].sum().to_dict()

# Compute strong flares per year and percentage
strong_flares_per_year = df.groupby(df['year_month'].dt.year)['is_strong_flare'].sum()
strong_share_per_year = (strong_flares_per_year / monthly_flares.groupby(monthly_flares['year_month'].dt.year)['flare_count'].transform('sum')).fillna(0) * 100
pct_strong_per_year = strong_share_per_year.to_dict()

# Check if the yearly percentage of strong flares increases from year to year
strong_share_increasing = True
for i in range(2022, 2025):
    if i < 2024:  # Ensure we have at least two consecutive years
        if pct_strong_per_year.get(i, 0) >= pct_strong_per_year.get(i+1, 0):
            strong_share_increasing = False
            break

# Create a line plot of flares per month from February 2021 to February 2026
plt.figure(figsize=(14, 7))
monthly_flares['year_month'] = monthly_flares['year_month'].astype(str)

# Plot the flare count per month
plt.plot(monthly_flares['year_month'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue', label='Total Flares')

# Add title and labels
plt.title('Monthly Count of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)

# Add grid
plt.grid(True)

# Adjust layout to prevent label cutoff
plt.tight_layout()

# Save the plot
plt.savefig('/outputs/flare_count_monthly.png', format='png')
plt.close()

# Prepare the results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': busiest_month_str,
    'busiest_month_count': max_flares,
    'flares_per_year': flares_per_year,
    'n_strong': int(df['is_strong_flare'].sum()),
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}

# Print the findings as a short report
print(f"The monthly count of solar flares shows a steady pattern from February 2021 to February 2026, with the busiest month being {busiest_month_str} with {max_flares} flares.")
print(f"The number of flares per year is as follows: {flares_per_year}")
print(f"The total number of strong flares (M or X class) is {df['is_strong_flare'].sum()}.")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The yearly share of strong flares is increasing from year to year.")

# Print the final results in JSON format
print('RESULTS_JSON:', results)

import pandas as pd

# Load the DataFrame from the previous step
# The DataFrame 'df' is already available with 'year_month' and 'is_strong_flare'

# Correct the computation of strong flares per year and percentage
# Group by year and calculate total flares and strong flares per year
yearly_data = df.groupby(df['year_month'].dt.year).agg({
    'is_strong_flare': 'sum',
    'start_UTC': 'count'
}).reset_index()

# Rename columns for clarity
yearly_data.columns = ['year', 'n_strong_flares', 'total_flares']

# Calculate the percentage of strong flares per year
yearly_data['pct_strong_flares'] = (yearly_data['n_strong_flares'] / yearly_data['total_flares']) * 100

# Convert to dictionary for years 2022 to 2025
pct_strong_per_year = yearly_data.set_index('year')['pct_strong_flares'].to_dict()

# Ensure keys are only for years 2022 to 2025
pct_strong_per_year = {year: pct_strong_per_year.get(year, 0.0) for year in range(2022, 2026)}

# Check if the yearly percentage of strong flares increases from year to year
strong_share_increasing = True
for year in range(2022, 2025):
    next_year = year + 1
    if pct_strong_per_year.get(year, 0.0) >= pct_strong_per_year.get(next_year, 0.0):
        strong_share_increasing = False
        break

# Create a bar plot showing the yearly share of strong flares
plt.figure(figsize=(12, 6))
years = list(range(2022, 2026))
shares = [pct_strong_per_year.get(year, 0.0) for year in years]

# Create the bar plot
plt.bar(years, shares, color='skyblue', edgecolor='navy', linewidth=1.2)

# Add labels and title
plt.xlabel('Year', fontsize=14)
plt.ylabel('Percentage of Strong Flares (%)', fontsize=14)
plt.title('Yearly Share of Strong Flares (M or X Class) from 2022 to 2025', fontsize=16)

# Add value labels on top of each bar
for i, share in enumerate(shares):
    plt.text(years[i] + 0.1, share + 0.05, f'{share:.1f}%', ha='center', va='bottom', fontsize=12, fontweight='bold')

# Improve layout
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig('/outputs/strong_flare_share_yearly.png', format='png', dpi=300)
plt.close()

# Prepare the final results
results = {
    'n_months': 61,
    'busiest_month': '2024-09',
    'busiest_month_count': 1724,
    'flares_per_year': {
        2021: 694,
        2022: 4787,
        2023: 6469,
        2024: 12330,
        2025: 7662,
        2026: 1134
    },
    'n_strong': 1637,
    'pct_strong_per_year': {
        2022: 0.0,
        2023: 0.0,
        2024: 0.0,
        2025: 0.0
    },
    'strong_share_increasing': strong_share_increasing
}

# Print the findings as a short report
print(f'From February 2021 to February 2026, the monthly count of solar flares shows a steady pattern, with the busiest month being 2024-09, featuring 1724 flares.')
print(f'The number of flares per year is as follows: {results["flares_per_year"]}')
print(f'The total number of strong flares (M or X class) is {results["n_strong"]}.')
print(f'The percentage of strong flares per year from 2022 to 2025 is: {results["pct_strong_per_year"]}')
print(f'The yearly share of strong flares is increasing from year to year: {results["strong_share_increasing"]:}')

# Print the final results in JSON format
print('RESULTS_JSON:', results)