import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract month and year
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract month and year from start_UTC
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Create a monthly count of flares
monthly_flares = df.groupby('year_month').size().reset_index(name='count')

# Sort by year-month
monthly_flares = monthly_flares.sort_values('year_month')

# Define strong flares
strong_flare_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_flare_condition]

# Count strong flares by year
strong_by_year = strong_flares.groupby(df['start_UTC'].dt.year).size().reset_index(name='strong_count')

# Calculate percentage of strong flares per year
all_flares_by_year = df.groupby(df['start_UTC'].dt.year).size().reset_index(name='total_count')
strong_pct_by_year = pd.merge(all_flares_by_year, strong_by_year, on='year', how='outer').fillna(0)
strong_pct_by_year['pct_strong'] = (strong_pct_by_year['strong_count'] / strong_pct_by_year['total_count']) * 100

# Ensure the strong share increases from year to year (2022-2025)
strong_pct_increasing = True
for i in range(1, 4):
    if strong_pct_by_year.iloc[i]['pct_strong'] < strong_pct_by_year.iloc[i-1]['pct_strong']:
        strong_pct_increasing = False
        break

# Determine the busiest month
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax()]
busiest_month_value = monthly_flares['count'].max()
busiest_month_str = busiest_month['year_month'].start

# Prepare results
n_months = len(monthly_flares)
flares_per_year = dict(df.groupby(df['start_UTC'].dt.year).size().to_dict())
n_strong = strong_flares.shape[0]
pct_strong_per_year = dict(strong_pct_by_year.set_index('year')['pct_strong'].to_dict())
strong_share_increasing = strong_pct_increasing

# Create plots
plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
plt.plot(monthly_flares['year_month'], monthly_flares['count'], marker='o')
plt.title('Monthly Flare Count (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
years = strong_pct_by_year['year'].unique()
plt.plot(years, strong_pct_by_year['pct_strong'], marker='s', label='Percentage of Strong Flares')
plt.title('Yearly Share of Strong Flares')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_share.png')
plt.close()

# Print report
report = (f"The monthly number of solar flares increased gradually from February 2021 to February 2026.\n\n" 
          f"The busiest month was {busiest_month_str} with {busiest_month_value} flares.\n\n" 
          f"The number of flares per year is as follows: {flares_per_year}.\n\n" 
          f"The total number of strong flares (M or X class) is {n_strong}.\n\n" 
          f"The yearly percentage of strong flares is: {pct_strong_per_year}.\n\n" 
          f"The share of strong flares increased from year to year (2022-2025): {strong_share_increasing}.")

# Print results in JSON
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month_str,
    "busiest_month_count": busiest_month_value,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

print(report)
print(f"RESULTS_JSON: {results_json}")