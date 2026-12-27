import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path, dtype={'flare_id': 'int64', 'goes_estimated_mean_class': 'str'})

# Parse start_UTC to datetime
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract year and month from start_UTC
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Group by year-month to count flares per month
monthly_counts = df.groupby(['year', 'month']).size().reset_index(name='flare_count')

# Aggregate flares per year
yearly_flares = df.groupby('year').size().reset_index(name='total_flares')
yearly_flares = yearly_flares.rename(columns={"total_flares": "flares_per_year"})

# Identify strong flares (GOES class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
strong_count = strong_flares.shape[0]

# Compute strong flare share per year
strong_share_per_year = {}
for year in df['year'].unique():
    year_data = df[df['year'] == year]
    strong_count_year = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')].shape[0]
    total_flares_year = year_data.shape[0]
    if total_flares_year > 0:
        share = strong_count_year / total_flares_year
        strong_share_per_year[year] = float(share)
    else:
        strong_share_per_year[year] = 0.0

# Check if strong share increased from year to year (2022-2025)
years_to_check = [2022, 2023, 2024, 2025]
share_increasing = True
for i in range(len(years_to_check) - 1):
    if strong_share_per_year[years_to_check[i]] >= strong_share_per_year[years_to_check[i + 1]]:
        share_increasing = False
        break

# Find the busiest month (by flare count)
max_flare_count = monthly_counts['flare_count'].max()
busiest_month_idx = monthly_counts[monthly_counts['flare_count'] == max_flare_count].index[0]
busiest_month = monthly_counts.loc[busiest_month_idx, ['year', 'month']]
busiest_month_str = f'{busiest_month[