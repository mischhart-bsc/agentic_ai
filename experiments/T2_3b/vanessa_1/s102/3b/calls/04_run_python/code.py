import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Check if any data is present
if df.empty:
    print('Error: The dataset is empty.')
    exit(1)

# Convert peak_UTC to datetime
try:
    peak_UTC_dt = pd.to_datetime(df['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')
except Exception as e:
    print(f'Error parsing peak_UTC: {e}')
    peak_UTC_dt = pd.to_datetime(df['peak_UTC'], errors='coerce')

# Handle invalid or missing peak_UTC
if peak_UTC_dt.isna().any():
    print('Warning: Some peak_UTC values are NaN. Dropping these rows.')
    df = df.dropna(subset=['peak_UTC'])

# Ensure the DataFrame is not empty after filtering
if df.empty:
    print('Error: After dropping NaN peak_UTC, the DataFrame is empty.')
    exit(1)

# Extract year and month from peak_UTC
df['year'] = peak_UTC_dt.dt.year
df['month'] = peak_UTC_dt.dt.month

# Validate that year and month are present
if df['year'].isna().any() or df['month'].isna().any():
    print('Error: Missing or invalid year/month data after parsing.')
    exit(1)

# Define strong flares (GOES class starts with M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Count flares per month and per year
monthly_counts = df.groupby(['year', 'month']).size().reset_index(name='count')
yearly_counts = df.groupby('year').size().reset_index(name='count')

# Validate that monthly_counts is non-empty
if monthly_counts.empty:
    print('Error: No monthly flare data available.')
    exit(1)

# Count strong flares per year
strong_flares_per_year = df.groupby('year')['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = (strong_flares_per_year / yearly_counts['count'] * 100).round(2).to_dict()

# Find the busiest month across all years
max_month_count = monthly_counts['count'].max()
# Find the specific month with the max count
busiest_month_row = monthly_counts[monthly_counts['count'] == max_month_count].iloc[0]

# Ensure the row exists and contains valid values
if busiest_month_row is None or pd.isna(busiest_month_row['year']) or pd.isna(busiest_month_row['month']):
    print('Error: Could not find valid busiest month data.')
    exit(1)

busiest_month_str = f'{int(busiest_month_row[