import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Extract year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a monthly count of flares
monthly_counts = data.groupby(['year', 'month']).size().reset_index(name='count')

# Create a monthly count of strong flares (GOES class starts with M or X)
strong_condition = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')
strong_flare_data = data[strong_condition]

# Monthly count of strong flares
monthly_strong_counts = strong_flare_data.groupby(['year', 'month']).size().reset_index(name='strong_count')

# Fill missing months with 0
all_months = pd.date_range('2021-02', '2026-02', freq='MS')
all_months_df = pd.DataFrame({'year': [m.year for m in all_months], 'month': [m.month for m in all_months]})

# Ensure the data has proper indices and no missing values
monthly_counts = monthly_counts.merge(all_months_df, on=['year', 'month'], how='outer').fillna(0)
monthly_strong_counts = monthly_strong_counts.merge(all_months_df, on=['year', 'month'], how='outer').fillna(0)

# Calculate percentage of strong flares per year
yearly_strong_pct = {}
for year in data['year'].unique():
    year_data = data[data['year'] == year]
    total_flares = len(year_data)
    strong_flares = len(year_data[strong_condition])
    if total_flares > 0:
        yearly_strong_pct[year] = strong_flares / total_flares * 100
    else:
        yearly_strong_pct[year] = 0

# Find the busiest month (by count)
max_month_count = monthly_counts['count'].max()
# Find the corresponding year and month
busiest_month_row = monthly_counts[monthly_counts['count'] == max_month_count]
if not busiest_month_row.empty:
    busiest_month = busiest_month_row.iloc[0]
    busiest_month_str = f'{busiest_month[