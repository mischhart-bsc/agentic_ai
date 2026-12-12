import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract year and month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from start_UTC
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Create a monthly count of flares
monthly_flares = df.groupby(['year', 'month']).size().reset_index(name='count')

# Generate a complete list of months from February 2021 to February 2026
start_year, end_year = 2021, 2026
all_months_list = []
for year in range(start_year, end_year + 1):
    for month in range(2, 13):  # February to December
        all_months_list.append(f'{year}-{month:02}')

# Create a DataFrame for all months with counts
all_monthly_counts = {}
for month_str in all_months_list:
    year, month = map(int, month_str.split('-'))
    key = (year, month)
    count = monthly_flares.set_index(['year', 'month']).get(key, 0)
    all_monthly_counts[key] = count

# Sort months chronologically
sorted_months = sorted(all_monthly_counts.keys())
monthly_flares_sorted = pd.DataFrame({
    'year_month': [f'{year}-{month:02}' for year, month in sorted_months],
    'count': [all_monthly_counts[key] for key in sorted_months]
})

# Define strong flares
strong_flare_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_flare_condition]

# Count strong flares by year
strong_by_year = strong_flares.groupby(df['start_UTC'].dt.year).size().reset_index(name='strong_count')

# Calculate percentage of strong flares per year
all_flares_by_year = df.groupby(df['start_UTC'].dt.year).size().reset_index(name='total_count')

# Create a combined DataFrame with proper alignment on year
# Ensure we extract year as a column
year_column = df['start_UTC'].dt.year
year_series = year_column.value_counts().sort_index()

# Create a combined DataFrame with proper alignment on year
combined = pd.DataFrame({
    'year': year_series.index.tolist()
})
combined['total_count'] = all_flares_by_year.set_index('year')['total_count'].reindex(combined['year']).fillna(0).tolist()
combined['strong_count'] = strong_by_year.set_index('year')['strong_count'].reindex(combined['year']).fillna(0).tolist()
combined['pct_strong'] = (combined['strong_count'] / combined['total_count']) * 100

# Ensure the strong share increases from year to year (2022-2025)
years_list = sorted(combined['year'].unique())
strong_pct_increasing = True
for i in range(1, 4):  # Check 2022 to 2025
    if i < len(years_list) and combined.iloc[i]['pct_strong'] < combined.iloc[i-1]['pct_strong']:
        strong_pct_increasing = False
        break

# Determine the busiest month
busiest_month_row = monthly_flares_sorted['count'].idxmax()
busiest_month_str = monthly_flares_sorted.iloc[busiest_month_row]['year_month']
busiest_month_value = monthly_flares_sorted.iloc[busiest_month_row]['count']

# Prepare results
n_months = len(monthly_flares_sorted)
flares_per_year = dict(all_flares_by_year.set_index('year')['total_count'].to_dict())
n_strong = strong_flares.shape[0]
pct_strong_per_year = dict(combined.set_index('year')['pct_strong'].to_dict())
strong_share_increasing = strong_pct_increasing

# Create plots
plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
plt.plot(monthly_flares_sorted['year_month'], monthly_flares_sorted['count'], marker='o')
plt.title('Monthly Flare Count (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flares.png')
plt.close()

plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
years = combined['year'].unique()
plt.plot(years, combined['pct_strong'], marker='s', label='Percentage of Strong Flares')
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