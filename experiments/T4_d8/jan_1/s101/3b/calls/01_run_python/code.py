import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load the data
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Convert start_UTC to datetime
data['start_UTC'] = pd.to_datetime(data['start_UTC'])

# Extract the year and month from start_UTC
data['year'] = data['start_UTC'].dt.year
data['month'] = data['start_UTC'].dt.month

# Create a new column for the month name
data['month_name'] = data['start_UTC'].dt.to_period('M')

# Filter data from February 2021 to February 2026
start_date = '2021-02-01'
end_date = '2026-02-28'
data_filtered = data[(data['start_UTC'] >= pd.to_datetime(start_date)) & (data['start_UTC'] <= pd.to_datetime(end_date))]

# Define strong flares
strong_flare_condition = data_filtered['goes_estimated_mean_class'].str.startswith('M') | data_filtered['goes_estimated_mean_class'].str.startswith('X')
strong_flares = data_filtered[strong_flare_condition]

# Monthly count of flares
monthly_flares = data_filtered.groupby(['year', 'month']).size().reset_index(name='count')
monthly_flares['month_name'] = monthly_flares['month'].apply(lambda x: f'{monthly_flares[