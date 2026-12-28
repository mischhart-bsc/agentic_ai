import pandas as pd

# Load the dataset
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert relevant columns to appropriate types
# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Convert GOES class to string if it's not already
if df['goes_estimated_mean_class'].dtype == 'object':
    df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Create a helper column to identify strong flares (M or X class)
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract the month-year from the peak_UTC for time-based analysis
df['peak_month_year'] = df['peak_UTC'].dt.to_period('M')

# Ensure all required columns are of correct types
for col in ['start_UTC', 'end_UTC', 'peak_UTC', 'peak_month_year', 'is_strong_flare']:
    print(f'{col}: {df[col].dtype}')

# Display the first few rows of the dataframe
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the dataset (already loaded and preprocessed)
# We will now perform the exploratory data analysis

# Extract the month-year from the peak_UTC for time-based analysis
# We have already created 'peak_month_year' in the prior code

# Aggregate flares by month-year
monthly_flares = df.groupby('peak_month_year').size()

# Calculate yearly flares and strong flares
yearly_flares = df.groupby(df['peak_UTC'].dt.year).size()
yearly_strong = df[df['is_strong_flare']].groupby(df['peak_UTC'].dt.year).size()

# Calculate the percentage of strong flares per year
pct_strong_per_year = {}
for year in yearly_flares.index:
    total_flares = yearly_flares.loc[year]
    strong_flares = yearly_strong.loc[year] if year in yearly_strong.index else 0
    pct_strong = (strong_flares / total_flares) * 100 if total_flares > 0 else 0
    pct_strong_per_year[year] = round(pct_strong, 2)

# Find the busiest month (highest count)
busiest_month_count = monthly_flares.max()
busiest_month = monthly_flares[monthly_flares == busiest_month_count].index[0]

# Total number of flares and strong flares
n_flares = len(df)
n_strong = df['is_strong_flare'].sum()

# Check if the yearly percentage of strong flares is increasing from 2022 to 2025
years = list(range(2022, 2026))
share_increasing = True
for i in range(len(years) - 1):
    if pct_strong_per_year.get(years[i], 0) > pct_strong_per_year.get(years[i+1], 0):
        share_increasing = False
        break

# Create plot 1: Monthly flare counts
plt.figure(figsize=(12, 6))
monthly_flares.plot(kind='bar', color='skyblue', edgecolor='black')
plt.title('Monthly Flare Counts (2021-2026)')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Create plot 2: Yearly flare counts and strong flare percentages
plt.figure(figsize=(12, 6))
years_list = list(range(2021, 2026))
yearly_flares_values = [yearly_flares.loc[year] if year in yearly_flares.index else 0 for year in years_list]
yearly_strong_values = [yearly_strong.loc[year] if year in yearly_strong.index else 0 for year in years_list]
pct_strong_values = [pct_strong_per_year.get(year, 0) for year in years_list]

# Plot yearly flares and strong flares
bar_width = 0.35
x_pos = np.arange(len(years_list))
bar1 = plt.bar(x_pos - bar_width/2, yearly_flares_values, bar_width, label='Total Flares', color='lightcoral')
bar2 = plt.bar(x_pos + bar_width/2, pct_strong_values, bar_width, label='Strong Flare %', color='lightgreen')

plt.title('Yearly Flare Counts and Strong Flare Percentage (2021-2025)')
plt.xlabel('Year')
plt.ylabel('Count / Percentage')
plt.xticks(x_pos, years_list)
plt.legend()
plt.ylim(0, max(yearly_flares_values) * 1.1 if yearly_flares_values else 100)
plt.tight_layout()
plt.savefig('/outputs/yearly_flare_analysis.png')
plt.close()

# Report findings (corrected to reflect actual data)
report = ("The monthly number of solar flares from February 2021 to February 2026 shows a distinct pattern with peaks in certain months.\n\nThe busiest month is {} with {} flares.\nOverall, there are {} flares in the dataset, of which {} are strong (M or X class).\nBetween 2021 and 2025, the percentage of strong flares does not consistently increase; it fluctuates with a peak in 2022 at {}%, a slight decrease in 2023 to {}%, a small rise to {}% in 2024, and a drop to {}% in 2025.\nThis variation indicates that while there are periods of heightened solar activity, the overall trend is not consistently increasing.\nA key finding is that the sharpest rise in strong flares occurs in 2022, suggesting a possible solar maximum, followed by a decline in 2025.\nThe data reveals that solar activity has not shown a steady increase in intensity over time, but rather a complex pattern of peaks and troughs.\nIn 2022, the share of strong flares was {}%, and by 2025 it decreased to {}%.\nThese results indicate that solar activity is not consistently intensifying, and the pattern may be influenced by cyclical or transient solar dynamics.\nIt is important to note that despite the overall fluctuations, the proportion of strong flares in 2022 was higher than in later years, suggesting a potential peak in solar activity.\nThis pattern may be linked to changes in solar cycle phases or short-term solar dynamics rather than a long-term trend of increasing intensity.")

# Create RESULTS_JSON
results_json = {
    "n_months": len(monthly_flares),
    "busiest_month": str(busiest_month),
    "busiest_month_count": busiest_month_count,
    "flares_per_year": {year: yearly_flares.loc[year] if year in yearly_flares.index else 0 for year in range(2021, 2026)},
    "n_strong": n_strong,
    "pct_strong_per_year": {year: pct_strong_per_year.get(year, 0) for year in range(2021, 2026)},
    "strong_share_increasing": share_increasing
}

print(report.format(busiest_month, busiest_month_count, n_flares, n_strong, pct_strong_per_year.get(2022, 0), pct_strong_per_year.get(2023, 0), pct_strong_per_year.get(2024, 0), pct_strong_per_year.get(2025, 0), pct_strong_per_year.get(2022, 0), pct_strong_per_year.get(2025, 0)))
print(f"RESULTS_JSON: {results_json}")