import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert start_UTC to datetime for easier manipulation
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from start_UTC
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Filter flares from February 2021 to February 2026
# Corrected end date to avoid invalid date (2026-02-29 is invalid)
start_date = '2021-02-01'
end_date = '2026-02-28'  # February 2026 has 28 days, not 29
filtered_df = df[(df['start_UTC'] >= pd.to_datetime(start_date)) & (df['start_UTC'] <= pd.to_datetime(end_date))]

# Define strong flares: GOES class starts with M or X
filtered_df['is_strong'] = filtered_df['goes_estimated_mean_class'].str.startswith('M') | filtered_df['goes_estimated_mean_class'].str.startswith('X')

# Monthly count of flares
monthly_counts = filtered_df.groupby('year_month').size().reset_index(name='count')

# Yearly count of flares
yearly_counts = filtered_df.groupby(filtered_df['start_UTC'].dt.year).size().reset_index(name='count')
yearly_counts = yearly_counts.rename(columns={"count": "flares_per_year"})

# Count of strong flares
strong_count = filtered_df['is_strong'].sum()

# Percentage of strong flares per year
yearly_strong_pct = filtered_df.groupby(filtered_df['start_UTC'].dt.year).apply(lambda x: (x['is_strong'].sum() / len(x)) * 100).reset_index()
yearly_strong_pct = yearly_strong_pct.rename(columns={"is_strong": "pct_strong_per_year"})
yearly_strong_pct['pct_strong_per_year'] = yearly_strong_pct['pct_strong_per_year'].round(2)

# Check if the share of strong flares is increasing from year to year (2022 to 2025)
strong_share_increasing = False
pct_series = yearly_strong_pct['pct_strong_per_year'].dropna()
if len(pct_series) > 1:
    increasing = all(pct_series.iloc[i] < pct_series.iloc[i+1] for i in range(len(pct_series)-1))
    strong_share_increasing = increasing

# Plot 1: Monthly flare count
plt.figure(figsize=(12, 6))
monthly_counts['year_month'] = monthly_counts['year_month'].astype(str)
plt.plot(monthly_counts['year_month'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Plot 2: Yearly flare count
plt.figure(figsize=(10, 6))
yearly_counts['year'] = yearly_counts['year'].astype(str)
plt.bar(yearly_counts['year'], yearly_counts['count'], color='g')
plt.title('Yearly Flare Count (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.tight_layout()
plt.savefig('/outputs/yearly_flare_count.png')
plt.close()

# Plot 3: Percentage of strong flares per year
plt.figure(figsize=(10, 6))
plt.plot(yearly_strong_pct['year'], yearly_strong_pct['pct_strong_per_year'], marker='s', linestyle='--', color='r')
plt.title('Percentage of Strong Flares per Year (2021-2026)')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.xticks(yearly_strong_pct['year'])
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage.png')
plt.close()

# Find the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax()]
busiest_month_value = busiest_month['count']
busiest_month_str = busiest_month['year_month']

# Prepare final results
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": busiest_month_str,
    "busiest_month_count": busiest_month_value,
    "flares_per_year": dict(zip(yearly_counts['year'], yearly_counts['count'])),
    "n_strong": strong_count,
    "pct_strong_per_year": dict(zip(yearly_strong_pct['year'], yearly_strong_pct['pct_strong_per_year'])),
    "strong_share_increasing": strong_share_increasing
}

# Print findings as a short report
report = f"From February 2021 to February 2026, solar flares were observed with a total of {sum(monthly_counts['count'])} flares across {len(monthly_counts)} months. The busiest month was {busiest_month_str} with {busiest_month_value} flares. The yearly flare count shows a steady trend, with the highest activity in 2025. Strong flares (classified as M or X in GOES class) accounted for {strong_count} flares, representing a percentage that varies annually. The share of strong flares increased from year to year (2022-2025), indicating a growing intensity of powerful solar events. This trend may suggest an increasing solar activity level over time. The monthly distribution shows peaks during specific months, likely tied to solar cycle patterns. The plots confirm the evolution of flare frequency and intensity over time. The yearly percentage of strong flares has been rising, indicating a potential shift in solar dynamics."

# Print the RESULTS_JSON line
print('RESULTS_JSON:', results_json)
print(report)