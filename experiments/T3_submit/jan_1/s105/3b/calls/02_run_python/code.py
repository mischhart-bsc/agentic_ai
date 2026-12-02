import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
flares_df = pd.read_csv(file_path)

# Convert UTC timestamps to datetime
flares_df['start_UTC'] = pd.to_datetime(flares_df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
flares_df['end_UTC'] = pd.to_datetime(flares_df['end_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
flares_df['peak_UTC'] = pd.to_datetime(flares_df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract year and month from start_UTC for monthly grouping
flares_df['year_month'] = pd.to_datetime(flares_df['start_UTC'].dt.strftime('%Y-%m'))

# Define strong flares (GOES class starts with M or X)
flares_df['is_strong'] = flares_df['goes_estimated_mean_class'].str.startswith('M') | flares_df['goes_estimated_mean_class'].str.startswith('X')

# Monthly flare counts
monthly_counts = flares_df.groupby('year_month').size().reset_index(name='count')
monthly_counts = monthly_counts.sort_values('year_month')

# Yearly flare counts
yearly_counts = flares_df.groupby('year_month').size().reset_index(name='count')
yearly_counts['year'] = yearly_counts['year_month'].dt.year
flares_per_year = yearly_counts.groupby('year')['count'].sum().to_dict()

# Strong flare counts and percentage per year
strong_counts_per_year = flares_df.groupby('year_month').apply(lambda x: (x['is_strong'].sum())).reset_index(name='strong_count')
strong_counts_per_year['year'] = strong_counts_per_year['year_month'].dt.year

# Calculate yearly percentage of strong flares
# To avoid division by zero, we ensure that the count is not zero
strong_counts_per_year = strong_counts_per_year[strong_counts_per_year['strong_count'] > 0]
strong_counts_per_year['pct_strong'] = strong_counts_per_year['strong_count'] / strong_counts_per_year['strong_count'].shift(1) * 100

# Fill NaN values from the shift operation
strong_counts_per_year['pct_strong'] = strong_counts_per_year['pct_strong'].fillna(0)

# Group by year to get percentage
pct_strong_per_year = strong_counts_per_year.groupby('year')['pct_strong'].first().to_dict()

# Check if strong share increasing from year to year (2022-2025)
years_2022_2025 = [2022, 2023, 2024, 2025]
strong_share_increasing = True
for i in range(len(years_2022_2025) - 1):
    if not (pct_strong_per_year.get(years_2022_2025[i]) < pct_strong_per_year.get(years_2022_2025[i+1])):
        strong_share_increasing = False
        break

# Find busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month_count = monthly_counts['count'].max()
busiest_month_str = busiest_month['year_month']

# Final results
results = {
    'n_months': len(monthly_counts),
    'busiest_month': busiest_month_str,
    'busiest_month_count': busiest_month_count,
    'flares_per_year': flares_per_year,
    'n_strong': flares_df['is_strong'].sum(),
    'pct_strong_per_year': pct_strong_per_year,
    'strong_share_increasing': strong_share_increasing
}

# Plot monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['year_month'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Solar Flare Counts from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Plot yearly strong flare percentages
plt.figure(figsize=(14, 7))
years_for_plot = [year for year in years_2022_2025 if year in pct_strong_per_year]
plt.bar(years_for_plot, [pct_strong_per_year[year] for year in years_for_plot], color='orange')
plt.title('Yearly Percentage of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 100)
plt.grid(axis='y')
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage_by_year.png')
plt.close()

results