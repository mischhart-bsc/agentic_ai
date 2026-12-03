import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a new column to identify strong flares
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count flares per month
monthly_flares = data.groupby(['year', 'month']).size().reset_index(name='count')

# Count flares per year
yearly_flares = data.groupby('year').size().reset_index(name='count')

# Count strong flares per year
strong_flares_per_year = data.groupby('year')['is_strong'].sum()

# Calculate percentage of strong flares per year
pct_strong_per_year = (strong_flares_per_year / data.groupby('year').size()).fillna(0) * 100

# Find the busiest month
# Corrected approach: use the month and year from the start_UTC to create a month label
monthly_flares['month_name'] = data['start_UTC'].dt.to_period('M').dt.strftime('%Y-%m')
monthly_flares = monthly_flares.groupby(['year', 'month']).size().reset_index(name='count')
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: f'{monthly_flares[