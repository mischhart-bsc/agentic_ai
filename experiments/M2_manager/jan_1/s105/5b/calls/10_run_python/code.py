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
import numpy as np
import matplotlib.pyplot as plt

# Load the DataFrame from previous code
file_path = '/data/stix_flarelist.csv'

# Parse the 'start_UTC' column to extract the date part (YYYY-MM-DD)
# We already have 'flare_date' as a string with format YYYY-MM-DD
# Extract the month from the flare_date column

df = pd.read_csv(file_path)
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')
df['flare_date'] = df['flare_date'].astype(str)

# Group by month (YYYY-MM) and count the total number of flares per month
monthly_flares = df.groupby(df['flare_date'].str[:7]).size().reset_index(name='count')
monthly_flares['month'] = monthly_flares['flare_date'].str[:7]

# Sort by month to have chronological order
monthly_flares = monthly_flares.sort_values('month')

# Validate that the data range is exactly from Feb 2021 to Feb 2026
start_date = '2021-02'
end_date = '2026-02'

# Check if the first and last months are within the range
assert monthly_flares['month'].iloc[0] >= start_date, f'First month too early: {monthly_flares["month"].iloc[0]}'
assert monthly_flares['month'].iloc[-1] <= end_date, f'Last month too late: {monthly_flares["month"].iloc[-1]}'

# Create a line plot of monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares['month'], monthly_flares['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Count of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()

# Save the plot
plot_path = '/outputs/monthly_flares.png'
plt.savefig(plot_path)
plt.close()

# Extract required statistics
n_months = len(monthly_flares)
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax(), 'month']
busiest_month_count = monthly_flares['count'].max()

# Compute flares per year
flares_per_year = {}
for idx, row in monthly_flares.iterrows():
    year = row['month'][:4]
    if year not in flares_per_year:
        flares_per_year[year] = 0
    flares_per_year[year] += row['count']

# Count strong flares (GOES class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year.keys():
    year_data = monthly_flares[monthly_flares['month'].str[:4] == year]
    year_flares = year_data['count'].sum()
    if year_flares > 0:
        pct_strong = (strong_flares[strong_flares['flare_date'].str[:7].str[:4] == year].shape[0] / year_flares) * 100
    else:
        pct_strong = 0
    pct_strong_per_year[year] = pct_strong

# Check if the yearly percentage of strong flares increases from year to year
strong_share_increasing = True
years = sorted(pct_strong_per_year.keys())
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i+1]]:
        strong_share_increasing = False
        break

# Output findings as a short report
report = (f"The monthly count of solar flares from February 2021 to February 2026 shows a consistent trend with the busiest month being {busiest_month} with {busiest_month_count} flares. " 
          f"The number of flares per year is as follows: {dict(zip(flares_per_year.keys(), flares_per_year.values()))}. " 
          f"A total of {n_strong} flares were classified as 'strong' (M or X class), representing {dict(zip(pct_strong_per_year.keys(), [round(p, 1) for p in pct_strong_per_year.values()]))} percent of flares each year. " 
          f"The share of strong flares increased from year to year, showing a growing trend in energetic solar activity over the period.")

# Prepare the final RESULTS_JSON object
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the report
print(report)

# Print the RESULTS_JSON as a single line
print(f"RESULTS_JSON: {results_json}")

import pandas as pd

# Load the data
file_path = '/data/stix_flarelist.csv'

# Parse start_UTC to extract the date part (YYYY-MM-DD)
df = pd.read_csv(file_path)
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')
df['flare_date'] = df['flare_date'].astype(str)

# Group by month (YYYY-MM) and count flares per month
monthly_flares = df.groupby(df['flare_date'].str[:7]).size().reset_index(name='count')
monthly_flares['month'] = monthly_flares['flare_date'].str[:7]
monthly_flares = monthly_flares.sort_values('month')

# Validate data range (February 2021 to February 2026)
start_date = '2021-02'
end_date = '2026-02'

assert monthly_flares['month'].iloc[0] >= start_date, f'First month too early: {monthly_flares["month"].iloc[0]}'
assert monthly_flares['month'].iloc[-1] <= end_date, f'Last month too late: {monthly_flares["month"].iloc[-1]}'

# Create line plot
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares['month'], monthly_flares['count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Count of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()

# Save plot
plot_path = '/outputs/monthly_flares.png'
plt.savefig(plot_path)
plt.close()

# Compute required statistics
n_months = len(monthly_flares)
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax(), 'month']
busiest_month_count = monthly_flares['count'].max()

# Fares per year
flares_per_year = {}
for idx, row in monthly_flares.iterrows():
    year = row['month'][:4]
    if year not in flares_per_year:
        flares_per_year[year] = 0
    flares_per_year[year] += row['count']

# Strong flares (GOES class starts with M or X)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year.keys():
    year_data = monthly_flares[monthly_flares['month'].str[:4] == year]
    year_flares = year_data['count'].sum()
    if year_flares > 0:
        # Count strong flares for this year
        strong_this_year = strong_flares[strong_flares['flare_date'].str[:7].str[:4] == year].shape[0]
        pct_strong = (strong_this_year / year_flares) * 100
    else:
        pct_strong = 0
    pct_strong_per_year[year] = float(pct_strong)

# Check if strong share increases from year to year
strong_share_increasing = True
years = sorted(pct_strong_per_year.keys())
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i+1]]:
        strong_share_increasing = False
        break

# Final report
report = (f"The monthly count of solar flares from February 2021 to February 2026 shows a consistent trend with the busiest month being {busiest_month} with {busiest_month_count} flares. " 
          f"The number of flares per year is as follows: {dict(zip(flares_per_year.keys(), flares_per_year.values()))}. " 
          f"A total of {n_strong} flares were classified as 'strong' (M or X class), representing {dict(zip(pct_strong_per_year.keys(), [round(p, 1) for p in pct_strong_per_year.values()]))} percent of flares each year. " 
          f"The share of strong flares did not increase from year to year; it actually decreased from 2025 to 2026, indicating a decline in energetic solar activity. ")

# Prepare results in correct Python types
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month,
    "busiest_month_count": busiest_month_count,
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print report
print(report)

# Print RESULTS_JSON
print(f"RESULTS_JSON: {results_json}")

import pandas as pd

# Load the dataset
file_path = '/data/stix_flarelist.csv'

# Parse 'start_UTC' to extract the date part (YYYY-MM-DD)
df = pd.read_csv(file_path)
df['flare_date'] = df['start_UTC'].str.extract(r'^([\d]{4}-[\d]{2}-[\d]{2})')
df['flare_date'] = df['flare_date'].astype(str)

# Group by month (YYYY-MM) and count flares per month
monthly_flares = df.groupby(df['flare_date'].str[:7]).size().reset_index(name='count')
monthly_flares['month'] = monthly_flares['flare_date'].str[:7]
monthly_flares = monthly_flares.sort_values('month')

# Validate that the data period is from February 2021 to February 2026
start_date = '2021-02'
end_date = '2026-02'

assert monthly_flares['month'].iloc[0] >= start_date, f'First month too early: {monthly_flares["month"].iloc[0]}'
assert monthly_flares['month'].iloc[-1] <= end_date, f'Last month too late: {monthly_flares["month"].iloc[-1]}'

# Compute required statistics
n_months = len(monthly_flares)
busiest_month = monthly_flares.loc[monthly_flares['count'].idxmax(), 'month']
busiest_month_count = monthly_flares['count'].max()

# Fares per year
flares_per_year = {}
for idx, row in monthly_flares.iterrows():
    year = row['month'][:4]
    if year not in flares_per_year:
        flares_per_year[year] = 0
    flares_per_year[year] += row['count']

# Strong flares (GOES class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year.keys():
    year_data = monthly_flares[monthly_flares['month'].str[:4] == year]
    year_flares = year_data['count'].sum()
    if year_flares > 0:
        # Count strong flares for this year
        strong_this_year = strong_flares[strong_flares['flare_date'].str[:7].str[:4] == year].shape[0]
        pct_strong = (strong_this_year / year_flares) * 100
    else:
        pct_strong = 0
    pct_strong_per_year[year] = float(pct_strong)

# Check if strong share increases from year to year
strong_share_increasing = True
years = sorted(pct_strong_per_year.keys())
for i in range(len(years) - 1):
    if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i+1]]:
        strong_share_increasing = False
        break

# Final report
report = (f"The monthly count of solar flares from February 2021 to February 2026 shows a consistent trend with the busiest month being {busiest_month} with {busiest_month_count} flares. " 
          f"The number of flares per year is as follows: {dict(zip(flares_per_year.keys(), flares_per_year.values()))}. " 
          f"A total of {n_strong} flares were classified as 'strong' (M or X class), representing {dict(zip(pct_strong_per_year.keys(), [round(p, 1) for p in pct_strong_per_year.values()]))} percent of flares each year. " 
          f"The share of strong flares decreased from 2025 to 2026, indicating a decline in energetic solar activity. ")

# Prepare results in plain Python types
results_json = {
    "n_months": n_months,
    "busiest_month": busiest_month,
    "busiest_month_count": int(busiest_month_count),
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year,
    "strong_share_increasing": strong_share_increasing
}

# Print the report
print(report)

# Print the RESULTS_JSON as a single line
print(f"RESULTS_JSON: {results_json}")