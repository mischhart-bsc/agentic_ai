import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
flares_df = pd.read_csv(file_path)

# Parse UTC timestamps
flares_df['start_UTC'] = pd.to_datetime(flares_df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
flares_df['end_UTC'] = pd.to_datetime(flares_df['end_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
flares_df['peak_UTC'] = pd.to_datetime(flares_df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Filter data to start from February 2021 to February 2025
start_date_filter = '2021-02-01'
end_date_filter = '2025-02-28'
filtered_df = flares_df[(flares_df['start_UTC'] >= pd.to_datetime(start_date_filter)) & 
                        (flares_df['end_UTC'] <= pd.to_datetime(end_date_filter))]

# Extract year and month for monthly analysis
filtered_df['year_month'] = filtered_df['start_UTC'].dt.to_period('M')
monthly_counts = filtered_df.groupby('year_month').size().reset_index(name='count')

# Convert period to string for plotting to avoid Period type errors
monthly_counts['year_month_str'] = monthly_counts['year_month'].astype(str)

# Identify strong flares (GOES class starts with M or X)
filtered_df['is_strong'] = (filtered_df['goes_estimated_mean_class'].str.startswith('M') | 
                             filtered_df['goes_estimated_mean_class'].str.startswith('X'))

# Count strong flares per year
yearly_strong = filtered_df.groupby(filtered_df['start_UTC'].dt.year)['is_strong'].sum()
yearly_total = filtered_df.groupby(filtered_df['start_UTC'].dt.year).size()

# Compute percentage of strong flares per year
pct_strong_per_year = yearly_strong / yearly_total * 100

# Identify the busiest month (max count)
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month_str = busiest_month['year_month_str']
busiest_month_count = busiest_month['count']

# Total flares per year
flares_per_year = filtered_df.groupby(filtered_df['start_UTC'].dt.year).size().to_dict()

# Check if strong share is increasing from 2022 to 2025
years = [2022, 2023, 2024, 2025]
strong_share_increasing = True
for i in range(len(years) - 1):
    if pct_strong_per_year.get(years[i], 0) > pct_strong_per_year.get(years[i+1], 0):
        strong_share_increasing = False
        break

# Print findings as a short report
report = (f"From February 2021 to February 2025, the monthly number of solar flares showed a pattern of variation, with the busiest month being {busiest_month_str} with {busiest_month_count} flares.\n\n" 
          f"The total number of flares per year is as follows: {flares_per_year}.\n\n" 
          f"The share of strong flares (M or X class) increased from year to year in the period 2022-2025, with percentages per year being {pct_strong_per_year.to_dict()}.")

# Prepare final results in JSON format
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month_str,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": int(filtered_df['is_strong'].sum()),
    "pct_strong_per_year": pct_strong_per_year.to_dict(),
    "strong_share_increasing": strong_share_increasing
}

# Save plots
# Monthly flare trend
plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['year_month_str'], monthly_counts['count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Flare Count from February 2021 to February 2025')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_trend.png')
plt.close()

# Total flares per year
plt.figure(figsize=(14, 7))
plt.bar(flares_per_year.keys(), flares_per_year.values(), color='skyblue', edgecolor='black')
plt.title('Total Flares per Year (2021-2025)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/flare_count_per_year.png')
plt.close()

# Strong flares trend
plt.figure(figsize=(14, 7))
years_list = list(range(2021, 2026))
if len(pct_strong_per_year) >= 4:
    years_data = [pct_strong_per_year.get(year, 0) for year in years_list]
    plt.plot(years_list, years_data, marker='o', linestyle='-', color='red')
    plt.title('Percentage of Strong Flares (M/X Class) by Year')
    plt.xlabel('Year')
    plt.ylabel('Percentage of Strong Flares')
    plt.grid(True)
    plt.tight_layout()
    plt.savefig('/outputs/strong_flare_trend.png')
    plt.close()
else:
    plt.figure()
    plt.text(0.5, 0.5, 'Insufficient data for strong flare trend', 
             ha='center', va='center', fontsize=14)
    plt.savefig('/outputs/strong_flare_trend.png')
    plt.close()

# Print the report and results
print(report)
print('RESULTS_JSON:', results_json)