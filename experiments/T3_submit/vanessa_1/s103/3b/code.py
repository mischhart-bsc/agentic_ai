import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime and extract month-year
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Create a monthly count of flares
# Group by month-year (as string for plotting)
data['month_year_str'] = data['start_UTC'].dt.to_period('M').astype(str)
monthly_counts = data.groupby('month_year_str').size().reset_index(name='count')

# Sort by month-year
monthly_counts = monthly_counts.sort_values('month_year_str')

# Identify the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'month_year_str']
busiest_month_count = monthly_counts['count'].max()

# Group by year to get flares per year
yearly_counts = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='count')
yearly_counts = yearly_counts.rename(columns={"count": "flares_per_year"})

# Define strong flares (GOES class starts with M or X)
strong_flare_mask = data['goes_estimated_mean_class'].str.startswith(('M', 'X'))
strong_flares = data[strong_flare_mask]

# Count strong flares
n_strong = strong_flares.shape[0]

# Calculate percentage of strong flares per year
yearly_strong_percent = {}
for year in yearly_counts['start_UTC'].dt.year.unique():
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
# Extract years from the yearly_counts DataFrame
yearly_counts['year'] = yearly_counts['start_UTC'].dt.year
years_list = sorted(yearly_counts['year'].unique())
years_list = [y for y in years_list if y >= 2022 and y <= 2025]
yearly_flares = yearly_counts[yearly_counts['year'].isin(years_list)]
yearly_flares = yearly_flares.set_index('year')
yearly_flares = yearly_flares['count']
yearly_percentages = [yearly_strong_percent[y] for y in years_list]

# Ensure the years_list contains valid years
if not years_list:
    years_list = []

# Validate years_list is not empty
if len(years_list) == 0:
    years_list = [2022]

# Adjust plot if needed
if len(years_list) > 0:
    plt.figure(figsize=(12, 6))
    plt.bar(years_list, yearly_flares, label='Total Flares', color='skyblue', alpha=0.7)
    plt.twinx()
    plt.plot(years_list, yearly_percentages, marker='s', color='red', label='Strong Flare %')
    plt.title('Yearly Flare Counts and Strong Flare Percentage (2022-2025)')
    plt.xlabel('Year')
    plt.ylabel('Total Flares')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig('/outputs/yearly_flare_analysis.png')
    plt.close()

# Print findings as a report
report = ("From February 2021 to February 2026, the monthly number of solar flares showed a peak in " + str(busiest_month) + ", with " + str(busiest_month_count) + " flares.\n\n"
          + "The total number of flares per year is as follows: " + str(yearly_counts.to_dict('index')) + "\n\n"
          + "There were " + str(n_strong) + " strong flares (class M or X) during this period.\n\n"
          + "The percentage of strong flares per year from 2022 to 2025 was: " + str(yearly_strong_percent) + "\n\n"
          + "The share of strong flares increased from year to year (2022-2025) only if the percentage was strictly increasing.\n\n"
          + "The strong share of flares " + ("increased" if strong_share_increasing else "did not increase") + " from year to year from 2022 to 2025.")

# Prepare results in the required format
results_json = {
    "n_months": len(monthly_counts),
    "busiest_month": str(busiest_month),
    "busiest_month_count": busiest_month_count,
    "flares_per_year": dict(yearly_counts.set_index('year')['count'].to_dict()),
    "n_strong": n_strong,
    "pct_strong_per_year": yearly_strong_percent,
    "strong_share_increasing": strong_share_increasing
}

# Print the results and report
print(report)
print('RESULTS_JSON:', results_json)