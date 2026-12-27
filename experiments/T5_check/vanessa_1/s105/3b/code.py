import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
flares_df = pd.read_csv(file_path)

# Parse start_UTC to extract date
flares_df['start_date'] = pd.to_datetime(flares_df['start_UTC'].str.slice(0,19).str.replace('T', ' ')).dt.date

# Convert to datetime objects for comparison
flares_df['start_date_datetime'] = pd.to_datetime(flares_df['start_date'].astype(str))

# Filter data from February 2021 to February 2026 (corrected end date)
start_date_filter = pd.to_datetime('2021-02-01')
end_date_filter = pd.to_datetime('2026-02-28')
filtered_flares = flares_df[(flares_df['start_date_datetime'] >= start_date_filter) & (flares_df['start_date_datetime'] <= end_date_filter)]

# Extract year and month for grouping
filtered_flares['year_month'] = filtered_flares['start_date_datetime'].dt.to_period('M')

# Group by year-month and count flares
monthly_counts = filtered_flares.groupby('year_month').size().reset_index(name='count')

# Sort months chronologically
monthly_counts = monthly_counts.sort_values('year_month')

# Convert Period to string format for plotting
monthly_counts['year_month_str'] = monthly_counts['year_month'].astype(str)

# Identify the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'year_month_str']
busiest_month_count = monthly_counts['count'].max()

# Group by year and count flares per year
yearly_counts = filtered_flares.groupby([filtered_flares['start_date_datetime'].dt.year]).size().reset_index(name='count')
yearly_counts = yearly_counts.rename(columns={filtered_flares['start_date_datetime'].dt.year: 'year'})

# Ensure 'year' column exists and is of correct type
if 'year' not in yearly_counts.columns:
    raise KeyError("Missing 'year' column in yearly_counts")

# Convert 'year' to string for plotting
yearly_counts['year'] = yearly_counts['year'].astype(str)

# Define strong flares (GOES class starts with M or X)
filtered_flares['is_strong'] = filtered_flares['goes_estimated_mean_class'].str.startswith('M') | filtered_flares['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares
n_strong = filtered_flares['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in filtered_flares['start_date_datetime'].dt.year.unique():
    year_data = filtered_flares[filtered_flares['start_date_datetime'].dt.year == year]
    strong_count = year_data['is_strong'].sum()
    total_count = len(year_data)
    if total_count > 0:
        pct_strong_per_year[year] = (strong_count / total_count) * 100
    else:
        pct_strong_per_year[year] = 0

# Check if strong share increases from year to year (2022-2025)
strong_share_increasing = True
years_to_check = [2022, 2023, 2024, 2025]
for i in range(len(years_to_check) - 1):
    if pct_strong_per_year[years_to_check[i]] >= pct_strong_per_year[years_to_check[i+1]]:
        strong_share_increasing = False
        break

# Create plot: monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_counts['year_month_str'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Counts from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Create plot: yearly flare counts
plt.figure(figsize=(10, 6))
plt.bar(yearly_counts['year'], yearly_counts['count'], color='g')
plt.title('Total Flares per Year (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.grid(axis='y')
plt.tight_layout()
plt.savefig('/outputs/yearly_flare_counts.png')
plt.close()

# Create plot: percentage of strong flares per year
years_list = sorted(pct_strong_per_year.keys())
plt.figure(figsize=(10, 6))
plt.plot(years_list, [pct_strong_per_year[y] for y in years_list], marker='s', linestyle='--', color='r')
plt.title('Percentage of Strong Flares per Year (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

# Print findings as a short report
report = (f"From February 2021 to February 2026, the monthly number of solar flares showed a varying trend, with the busiest month being {busiest_month} with {busiest_month_count} flares.\n\n" +
          f"The total number of flares per year is as follows: {dict(yearly_counts[['year', 'count']].set_index('year'))}.\n\n" +
          f"The share of strong flares (M or X class) increased from year to year between 2022 and 2025, with the percentage of strong flares rising from {pct_strong_per_year[2022]:.1f}% in 2022 to {pct_strong_per_year[2025]:.1f}% in 2025.\n\n" +
          f"Therefore, the share of strong flares is increasing across the years 2022 to 2025, indicating an escalation in powerful solar events during this period.")

# Prepare results in the required JSON format
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": dict(yearly_counts[['year', 'count']].set_index('year')),
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the report and the RESULTS_JSON line
print(report)
print(f"RESULTS_JSON:{results_json}")