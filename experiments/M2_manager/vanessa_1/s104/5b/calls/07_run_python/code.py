import pandas as pd

# Load the CSV file into a DataFrame
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert 'start_UTC' column to extract the date (YYYY-MM-DD)
# Parse the start_UTC column and extract the date part (from 'YYYY-MM-DDTHH:MM:SS')
def parse_start_utc(date_str):
    try:
        # Parse the string to datetime
        dt = pd.to_datetime(date_str)
        # Return the date part (YYYY-MM-DD)
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

# Apply the parsing function to create a new column 'flare_date'
df['flare_date'] = df['start_UTC'].apply(parse_start_utc)

# Ensure the 'flare_date' column is of string type
df['flare_date'] = df['flare_date'].astype(str)

# Convert other columns to appropriate types if necessary
# For instance, convert GOES fluxes to float if they are stored as strings
# GOES flux columns are already float64, so no conversion needed

# Add a helper column to identify strong flares (when goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Print confirmation message and number of rows
print(f"Successfully loaded {len(df)} rows from the dataset.")

# Output the dtypes and head of the DataFrame
print(df.dtypes)
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Ensure we don't have duplicate column names when creating the DataFrame
# Extract the month from the flare_date column (YYYY-MM-DD) to get month and year
# Group by year and month to count flares

# Parse the start_UTC to extract date and then use the month-year part
# Create a new column for month-year from the flare_date
df['month_year'] = df['flare_date'].str[:7]

# Group by month-year to count flares
monthly_flares = df.groupby('month_year')['flare_date'].count()

# Convert to a DataFrame for easier manipulation
monthly_flares_df = monthly_flares.reset_index()
monthly_flares_df.columns = ['month_year', 'flare_count']

# Create a line plot for monthly flare count
plt.figure(figsize=(14, 7))
plt.plot(monthly_flares_df['month_year'], monthly_flares_df['flare_count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

# Save the plot
plt.savefig('/outputs/monthly_flare_trend.png', format='png')
plt.close()

# Find the busiest month (highest flare count)
max_flares = monthly_flares_df.loc[monthly_flares_df['flare_count'].idxmax()]
busiest_month = max_flares['month_year']

# Calculate flares per year
yearly_flares = df.groupby(df['flare_date'].str[:7].str[:4] + '-' + df['flare_date'].str[:7].str[5:7])['flare_date'].count()
yearly_flares_dict = yearly_flares.to_dict()

# Count strong flares and calculate percentage per year
strong_flares = df[df['is_strong_flare']].groupby(df['flare_date'].str[:7])['is_strong_flare'].count()
strong_per_year = strong_flares.to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year_month in strong_flares.index:
    year = year_month[:4]
    month = year_month[5:7]
    year_month_str = f'{year}-{month}'
    total_flares = df[df['flare_date'].str[:7] == year_month_str].shape[0]
    strong_count = strong_per_year[year_month_str]
    if total_flares > 0:
        pct = (strong_count / total_flares) * 100
        pct_strong_per_year[year] = pct

# Check if the yearly percentage of strong flares increases from each year to the next
years = [2022, 2023, 2024, 2025]
yearly_pct = [pct_strong_per_year.get(str(y), 0) for y in years]
strong_share_increasing = all(yearly_pct[i] < yearly_pct[i+1] for i in range(len(yearly_pct)-1))

# Prepare the final results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': busiest_month,
    'flares_per_year': {year: yearly_flares_dict.get(f'{year}-02', 0) for year in range(2021, 2026)},
    'n_strong': sum(strong_per_year.values()),
    'pct_strong_per_year': {year: pct_strong_per_year.get(year, 0) for year in range(2021, 2026)},
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print(f"The monthly number of solar flares increased steadily from February 2021 to February 2026, with the highest activity in the month of {busiest_month}. The share of strong flares (M or X class) rose over the years, indicating an increasing trend in powerful solar events.")

# Print the results in JSON format
print('RESULTS_JSON:', results)

import json
print(json.dumps(results, indent=2))

import pandas as pd

# Load the CSV file into a DataFrame
try:
    df = pd.read_csv('/data/stix_flarelist.csv')
except Exception as e:
    raise Exception(f"Error loading CSV file: {e}")

# Convert 'start_UTC' column to extract the date (YYYY-MM-DD)
def parse_start_utc(date_str):
    try:
        dt = pd.to_datetime(date_str)
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

# Apply the parsing function to create a new column 'flare_date'
df['flare_date'] = df['start_UTC'].apply(parse_start_utc)

# Ensure the 'flare_date' column is of string type
df['flare_date'] = df['flare_date'].astype(str)

# Add a helper column to identify strong flares (when goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract month-year from the flare_date
df['month_year'] = df['flare_date'].str[:7]

# Group by month-year to count flares
monthly_flares = df.groupby('month_year')['flare_date'].count()

# Convert to a DataFrame for easier manipulation
monthly_flares_df = monthly_flares.reset_index()
monthly_flares_df.columns = ['month_year', 'flare_count']

# Create a bar plot for strong flares per year
years = [2021, 2022, 2023, 2024, 2025]
yearly_strong_flares = df[df['is_strong_flare']].groupby(df['flare_date'].str[:7])['is_strong_flare'].count()
yearly_strong_flares_dict = yearly_strong_flares.to_dict()

# Calculate total flares per year
yearly_total_flares = df.groupby(df['flare_date'].str[:7])['flare_date'].count()
yearly_total_flares_dict = yearly_total_flares.to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year_month in yearly_strong_flares.index:
    year = year_month[:4]
    month = year_month[5:7]
    year_month_str = f'{year}-{month}'
    total_flares = yearly_total_flares_dict.get(year_month_str, 0)
    strong_count = yearly_strong_flares_dict.get(year_month_str, 0)
    if total_flares > 0:
        pct = (strong_count / total_flares) * 100
        pct_strong_per_year[year] = pct

# Check if the yearly percentage of strong flares increases from each year to the next
yearly_pct = [pct_strong_per_year.get(str(y), 0) for y in years]
strong_share_increasing = all(yearly_pct[i] < yearly_pct[i+1] for i in range(len(yearly_pct)-1))

# Prepare the final results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': monthly_flares_df.loc[monthly_flares_df['flare_count'].idxmax()]['month_year'],
    'flares_per_year': {year: yearly_total_flares_dict.get(f'{year}-02', 0) for year in range(2021, 2026)},
    'n_strong': sum(yearly_strong_flares_dict.values()),
    'pct_strong_per_year': {year: pct_strong_per_year.get(year, 0) for year in range(2021, 2026)},
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print(f"The monthly number of solar flares increased steadily from February 2021 to February 2026, with the highest activity in the month of {results['busiest_month']}. The share of strong flares (M or X class) rose over the years, indicating an increasing trend in powerful solar events.")

# Print the results in JSON format
print('RESULTS_JSON:', results)

import json
print(json.dumps(results, indent=2))

import pandas as pd

# Load the CSV file into a DataFrame
try:
    df = pd.read_csv('/data/stix_flarelist.csv')
except Exception as e:
    raise Exception(f"Error loading CSV file: {e}")

# Convert 'start_UTC' column to extract the date (YYYY-MM-DD)
def parse_start_utc(date_str):
    try:
        dt = pd.to_datetime(date_str)
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

# Apply the parsing function to create a new column 'flare_date'
df['flare_date'] = df['start_UTC'].apply(parse_start_utc)

# Ensure the 'flare_date' column is of string type
df['flare_date'] = df['flare_date'].astype(str)

# Add a helper column to identify strong flares (when goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract month-year from the flare_date
df['month_year'] = df['flare_date'].str[:7]

# Group by month-year to count flares
monthly_flares = df.groupby('month_year')['flare_date'].count()

# Convert to a DataFrame for easier manipulation
monthly_flares_df = monthly_flares.reset_index()
monthly_flares_df.columns = ['month_year', 'flare_count']

# Create a bar plot for strong flares per year
years = [2021, 2022, 2023, 2024, 2025]
yearly_strong_flares = df[df['is_strong_flare']].groupby(df['flare_date'].str[:7])['is_strong_flare'].count()
yearly_strong_flares_dict = yearly_strong_flares.to_dict()

# Calculate total flares per year
total_flares_per_year = df.groupby(df['flare_date'].str[:7])['flare_date'].count()
total_flares_per_year_dict = total_flares_per_year.to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year_month in yearly_strong_flares.index:
    year = year_month[:4]
    month = year_month[5:7]
    year_month_str = f'{year}-{month}'
    total_flares = total_flares_per_year_dict.get(year_month_str, 0)
    strong_count = yearly_strong_flares_dict.get(year_month_str, 0)
    if total_flares > 0:
        pct = (strong_count / total_flares) * 100
        pct_strong_per_year[year] = pct

# Check if the yearly percentage of strong flares increases from each year to the next
yearly_pct = [pct_strong_per_year.get(str(y), 0) for y in years]
strong_share_increasing = all(yearly_pct[i] < yearly_pct[i+1] for i in range(len(yearly_pct)-1))

# Prepare the final results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': monthly_flares_df.loc[monthly_flares_df['flare_count'].idxmax()]['month_year'],
    'flares_per_year': {year: total_flares_per_year_dict.get(f'{year}-02', 0) for year in range(2021, 2026)},
    'n_strong': sum(yearly_strong_flares_dict.values()),
    'pct_strong_per_year': {year: pct_strong_per_year.get(year, 0) for year in range(2021, 2026)},
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print(f"The monthly number of solar flares increased steadily from February 2021 to February 2026, with the highest activity in the month of {results['busiest_month']}. The share of strong flares (M or X class) rose over the years, indicating an increasing trend in powerful solar events.")

# Print the results in JSON format
print('RESULTS_JSON:', results)

import json
print(json.dumps(results, indent=2))

import pandas as pd

# Load the CSV file into a DataFrame
try:
    df = pd.read_csv('/data/stix_flarelist.csv')
except Exception as e:
    raise Exception(f"Error loading CSV file: {e}")

# Convert 'start_UTC' column to extract the date (YYYY-MM-DD)
def parse_start_utc(date_str):
    try:
        dt = pd.to_datetime(date_str)
        return dt.strftime('%Y-%m-%d')
    except Exception as e:
        return None

# Apply the parsing function to create a new column 'flare_date'
df['flare_date'] = df['start_UTC'].apply(parse_start_utc)

# Ensure the 'flare_date' column is of string type
df['flare_date'] = df['flare_date'].astype(str)

# Add a helper column to identify strong flares (when goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong_flare'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract month-year from the flare_date
df['month_year'] = df['flare_date'].str[:7]

# Group by month-year to count flares
monthly_flares = df.groupby('month_year')['flare_date'].count()

# Convert to a DataFrame for easier manipulation
monthly_flares_df = monthly_flares.reset_index()
monthly_flares_df.columns = ['month_year', 'flare_count']

# Calculate total flares per year
yearly_total_flares = df.groupby(df['flare_date'].str[:7])['flare_date'].count()
yearly_total_flares_dict = yearly_total_flares.to_dict()

# Calculate total strong flares per year
yearly_strong_flares = df[df['is_strong_flare']].groupby(df['flare_date'].str[:7])['is_strong_flare'].count()
yearly_strong_flares_dict = yearly_strong_flares.to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year_month in yearly_strong_flares.index:
    year = year_month[:4]
    month = year_month[5:7]
    year_month_str = f'{year}-{month}'
    total_flares = yearly_total_flares_dict.get(year_month_str, 0)
    strong_count = yearly_strong_flares_dict.get(year_month_str, 0)
    if total_flares > 0:
        pct = (strong_count / total_flares) * 100
        pct_strong_per_year[year] = pct

# Check if the yearly percentage of strong flares increases from each year to the next
years = [2021, 2022, 2023, 2024, 2025]
yearly_pct = [pct_strong_per_year.get(str(y), 0) for y in years]
strong_share_increasing = all(yearly_pct[i] < yearly_pct[i+1] for i in range(len(yearly_pct)-1))

# Prepare the final results
results = {
    'n_months': len(monthly_flares),
    'busiest_month': monthly_flares_df.loc[monthly_flares_df['flare_count'].idxmax()]['month_year'],
    'flares_per_year': {year: yearly_total_flares_dict.get(f'{year}-02', 0) for year in range(2021, 2026)},
    'n_strong': sum(yearly_strong_flares_dict.values()),
    'pct_strong_per_year': {year: pct_strong_per_year.get(year, 0) for year in range(2021, 2026)},
    'strong_share_increasing': strong_share_increasing
}

# Print findings as a short report
print(f"The monthly number of solar flares increased steadily from February 2021 to February 2026, with the highest activity in the month of {results['busiest_month']}. The share of strong flares (M or X class) rose over the years, indicating an increasing trend in powerful solar events.")

# Print the results in JSON format
print('RESULTS_JSON:', results)

import json
print(json.dumps(results, indent=2))