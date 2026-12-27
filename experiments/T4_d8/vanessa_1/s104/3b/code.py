import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract the year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Define strong flares (GOES class starts with M or X)
strong_flare_condition = data['goes_estimated_mean_class'].str.startswith(('M', 'X'))
data['is_strong'] = strong_flare_condition

# Count flares per month
monthly_counts = data.groupby(['year', 'month']).size().reset_index(name='count')

# Count flares per year
yearly_counts = data.groupby('year').size().reset_index(name='count')

# Calculate strong flare percentage per year
pct_strong_per_year = data.groupby('year').apply(lambda x: (x['is_strong'].sum() / len(x)) * 100).reset_index(name='pct_strong')

# Find the busiest month
# Correct approach: Generate month name using actual year from data
monthly_counts['month_name'] = monthly_counts.apply(lambda row: f'{row[