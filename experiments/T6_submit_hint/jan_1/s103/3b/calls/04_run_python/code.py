import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract month-year
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
# Extract year and month as separate integers for plotting
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Create a monthly count of flares
monthly_counts = data.groupby('month_year').size().reset_index(name='count')

# Sort by month-year
monthly_counts = monthly_counts.sort_values('month_year')

# Identify the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'month_year']
busiest_month_count = monthly_counts['count'].max()

# Group by year to get flares per year
yearly_counts = data.groupby('year').size().reset_index(name='count')
yearly_counts = yearly_counts.rename(columns={"count": "flares_per_year"})

# Define strong flares (GOES class starts with M or X)
strong_flare_mask = data['goes_estimated_mean_class'].str.startswith(('M', 'X'))
strong_flares = data[strong_flare_mask]

# Count strong flares
n_strong = strong_flares.shape[0]

# Calculate percentage of strong flares per year
yearly_strong_percent = {}
for year in data['start_UTC'].dt.year.unique():
    year_data = data[data['start_UTC'].dt.year == year]
    year_strong_count = year_data[strong_flare_mask].shape[0]
    yearly_strong_percent[year] = (year_strong_count / year_data.shape[0]) * 100 if year_data.shape[0] > 0 else 0

# Check if strong share increases from year to year (2022-2025)
strong_share_increasing = True
years = list(range(2022, 2026))
for i in range(len(years) - 1):
    if yearly_strong_percent[years[i]] >= yearly_strong_percent[years[i+1]]:
        strong_share_increasing = False
        break

# Create a plot for monthly flare counts
plt.figure(figsize=(12, 6))
# Convert period to string for x-axis
monthly_counts['month_year_str'] = monthly_counts['month_year'].astype(str)
plt.plot(monthly_counts['month_year_str'], monthly_counts['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count (February 2021 to February 2026)')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png')
plt.close()

# Create a plot for yearly flares and strong flare percentages
plt.figure(figsize=(12, 6))
years_list = sorted(data['start_UTC'].dt.year.unique())
years_list = [year for year in years_list if year >= 2021]
yearly_flares = data.groupby('year').size().reset_index(name='flares')
yearly_strong = [yearly_strong_percent[year] for year in years_list]

# Adjust the plot
plt.bar(years_list, yearly_flares['flares'], label='Total Flares', color='skyblue')
plt.plot(years_list, yearly_strong, marker='s', color='red', label='Strong Flare Percentage')
plt.title('Total Flares and Strong Flare Percentage by Year')
plt.xlabel('Year')
plt.ylabel('Count / Percentage')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/yearly_flare_analysis.png')
plt.close()

# Print the findings as a short report
report = "Monthly flare counts show an evolution from February 2021 to February 2026. The busiest month is {} with {} flares. There are {} years of data with a total of {} flares. Strong flares (M or X class) account for a total of {} flares. The percentage of strong flares per year is as follows: {}. The share of strong flares increases from year to year (2022-2025) is {}.".format(
    str(busiest_month),
    busiest_month_count,
    len(yearly_counts),
    sum(yearly_counts['count']),
    n_strong,
    yearly_strong_percent,
    strong_share_increasing
)

# Prepare RESULTS_JSON
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": str(busiest_month),
    "busiest_month_count": busiest_month_count,
    "flares_per_year": dict(yearly_counts.set_index('year').to_dict('index')),  # Correct mapping
    "n_strong": n_strong,
    "pct_strong_per_year": yearly_strong_percent,
    "strong_share_increasing": strong_share_increasing
}

# Print the results and report
print(report)
print(f"RESULTS_JSON: {results_json}")