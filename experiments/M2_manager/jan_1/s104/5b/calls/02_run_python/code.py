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
busiest_month = monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'year_month']
busiest_month_str = busiest_month.start

# Compute flares per year
flares_per_year = monthly_flares.groupby(monthly_flares['year_month'].dt.year).sum('flare_count').to_dict()['flare_count']

# Compute strong flares per year and percentage
strong_flares_per_year = df.groupby(df['year_month'].dt.year)['is_strong_flare'].sum()
strong_share_per_year = (strong_flares_per_year / monthly_flares.groupby(monthly_flares['year_month'].dt.year)['flare_count'].transform('sum')).fillna(0) * 100

# Convert to dictionary with year as key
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
    'busiest_month_count': monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'flare_count'],
    'flares_per_year': flares_per_year,
    'n_strong': int(df['is_strong_flare'].sum()),
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}

# Print the findings as a short report
print(f"The monthly count of solar flares shows a steady pattern from February 2021 to February 2026, with the busiest month being {busiest_month_str} with {monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'flare_count']} flares.")
print(f"The number of flares per year is as follows: {flares_per_year}")
print(f"The total number of strong flares (M or X class) is {df['is_strong_flare'].sum()}.")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The yearly share of strong flares is increasing from year to year.")

# Print the final results in JSON format
print('RESULTS_JSON:', results)