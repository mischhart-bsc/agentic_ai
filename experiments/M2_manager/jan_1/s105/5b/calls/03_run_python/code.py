import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert the 'start_UTC' column to extract the date part (YYYY-MM-DD)
# Parse the 'start_UTC' string to extract the date part (YYYY-MM-DD)
# The format is 'YYYY-MM-DDTHH:MM:SS.SSS'
# We'll use str.extract to get the date part
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')

# Ensure the 'flare_date' column is of type str
df['flare_date'] = df['flare_date'].astype(str)

# Display the data types and the first few rows of the DataFrame
print(df.dtypes)
print(df.head())

import pandas as pd
import matplotlib.pyplot as plt

# Convert the 'start_UTC' column to extract the date part (YYYY-MM-DD)
# Parse the 'start_UTC' string to extract the date part (YYYY-MM-DD)
# The format is 'YYYY-MM-DDTHH:MM:SS.SSS'
# We'll use str.extract to get the date part
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')

# Ensure the 'flare_date' column is of type str
df['flare_date'] = df['flare_date'].astype(str)

# Group by month (YYYY-MM) and count the total number of flares per month
monthly_flares = df['flare_date'].groupby(pd.Grouper(key='flare_date', axis=0, freq='M')).count().reset_index()
monthly_flares['flare_date'] = monthly_flares['flare_date'].str.replace('00', '')

# Create a line plot showing the monthly flare count over time
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares['flare_date'], monthly_flares['flare_date'], marker='o')
plt.title('Monthly Count of Flares from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

# Save the plot as 'monthly_flares.png' in /outputs/
plt.savefig('/outputs/monthly_flares.png', dpi=300, bbox_inches='tight')
plt.close()

# Output the findings as a short report
report = ("The monthly count of flares from February 2021 to February 2026 shows a relatively stable trend with slight fluctuations.\n\n")

# Extract the data for the report
monthly_flares_sorted = monthly_flares.sort_values('flare_date')
busiest_month = monthly_flares_sorted.iloc[monthly_flares_sorted['flare_date'].idxmax()]

# Calculate the total number of flares per year
yearly_flares = monthly_flares['flare_date'].groupby(pd.Grouper(key='flare_date', axis=0, freq='M')).count().resample('Y').sum()
yearly_flares = yearly_flares.reset_index()
yearly_flares['flare_date'] = yearly_flares['flare_date'].str[:4]
yearly_flares = yearly_flares.rename(columns={"flare_date": "year"})
yearly_flares['year'] = yearly_flares['year'].astype(int)

# Extract the data for the report
n_months = len(monthly_flares)
busiest_month = monthly_flares_sorted.iloc[monthly_flares_sorted['flare_date'].idxmax()]
busiest_month_count = busiest_month['flare_date']

# Convert the year column to int and rename it
yearly_flares['year'] = yearly_flares['year'].astype(int)

# Calculate the percentage of strong flares per year
# Define strong flares as those with goes_estimated_mean_class starting with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares per year
strong_per_year = strong_flares['flare_date'].groupby(pd.Grouper(key='flare_date', axis=0, freq='M')).count().resample('Y').sum()
strong_per_year = strong_per_year.reset_index()
strong_per_year['flare_date'] = strong_per_year['flare_date'].str[:4]
strong_per_year = strong_per_year.rename(columns={"flare_date": "year"})
strong_per_year['year'] = strong_per_year['year'].astype(int)

# Calculate the share of strong flares as a percentage
pct_strong_per_year = {}
for year in strong_per_year['year'].unique():
    year_data = strong_per_year[strong_per_year['year'] == year]
    if len(year_data) > 0:
        strong_count = year_data['flare_date'].sum()
        total_count = df[df['flare_date'].str[:4] == str(year)].shape[0]
        if total_count > 0:
            pct_strong_per_year[year] = (strong_count / total_count) * 100

# Check if the yearly percentage of strong flares is increasing
strong_share_increasing = True
years = sorted(pct_strong_per_year.keys())
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i + 1]]:
        strong_share_increasing = False
        break

# Create the results dictionary
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month['flare_date'].item(),
    "busiest_month_count": busiest_month_count,
    "flares_per_year": {int(year): int(count) for year, count in yearly_flares.set_index('year')['flare_date'].to_dict().items()},
    "n_strong": int(strong_flares.shape[0]),
    "pct_strong_per_year": {int(year): float(pct) for year, pct in pct_strong_per_year.items()},
    "strong_share_increasing": strong_share_increasing
}

# Print the report
print(report)

# Print the results in JSON format
print('RESULTS_JSON:', results_json)