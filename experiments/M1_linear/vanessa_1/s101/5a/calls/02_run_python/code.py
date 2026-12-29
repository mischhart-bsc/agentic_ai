import pandas as pd

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Convert necessary columns to appropriate types
# Convert start_UTC, end_UTC, peak_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Convert numeric columns to appropriate types (already correct types)
# Convert GOES class to string and create a helper column for strong flares
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)

# Create a helper column indicating if the flare is strong (starts with 'M' or 'X')
# Note: The column 'goes_estimated_mean_class' is already a string
mask_strong = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
df['is_strong_flare'] = mask_strong

# Ensure other numeric columns are float or int as required
# For example, ensure GOES flux is float
df['goes_estimated_mean_flux'] = pd.to_numeric(df['goes_estimated_mean_flux'], errors='coerce')

# Final inspection of dtypes and head
print(df.dtypes)
print(df.head())

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data (already loaded and processed)
df = pd.read_csv('/data/stix_flarelist.csv')

# Convert necessary columns to appropriate types
# Already done in the prior code

# Convert start_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['end_UTC'] = pd.to_datetime(df['end_UTC'])
df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])

# Create a helper column indicating if the flare is strong (starts with 'M' or 'X')
mask_strong = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
df['is_strong_flare'] = mask_strong

# Extract year and month from start_UTC for grouping
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Create a monthly count of flares
monthly_flares = df.groupby(['year', 'month']).size().reset_index(name='count')

# Create a yearly breakdown of flares
yearly_flares = df.groupby('year').size().reset_index(name='count')

# Calculate strong flares per year
strong_by_year = df.groupby('year').apply(lambda x: (x['is_strong_flare'].sum())).reset_index(name='n_strong')

# Calculate percentage of strong flares per year
strong_share_per_year = {}
for year in df['year'].unique():
    total_flares = df[df['year'] == year].shape[0]
    strong_count = df[(df['year'] == year) & df['is_strong_flare']].shape[0]
    if total_flares > 0:
        strong_share_per_year[year] = strong_count / total_flares * 100
    else:
        strong_share_per_year[year] = 0

# Create a plot for monthly flare counts
plt.figure(figsize=(14, 8))
monthly_plot = plt.plot(monthly_flares['year'], monthly_flares['count'], marker='o')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(monthly_flares['year'].unique())
plt.grid(True)
plt.savefig('/outputs/monthly_flares.png')
plt.close()

# Create a plot for yearly strong flare share
years = sorted(strong_share_per_year.keys())
shares = [strong_share_per_year[year] for year in years]

plt.figure(figsize=(12, 6))
plt.plot(years, shares, marker='s', label='Share of Strong Flares (M/X)')
plt.title('Yearly Share of Strong Flares (M/X)')
plt.xlabel('Year')
plt.ylabel('Percentage (%)')
plt.grid(True)
plt.ylim(0, 100)
plt.savefig('/outputs/strong_flares_share.png')
plt.close()

# Find busiest month across the years
max_count = 0
busiest_month = ''
for _, row in monthly_flares.iterrows():
    if row['count'] > max_count:
        max_count = row['count']
        busiest_month = f'{row[