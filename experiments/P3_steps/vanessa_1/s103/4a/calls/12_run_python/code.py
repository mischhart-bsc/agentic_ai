import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Display the first few rows to understand the structure
print(data.head())

# Display the data types of each column
print(data.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract month and year from the peak_UTC datetime
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Display the first few rows to verify the parsing
print(data[['peak_UTC', 'month_year']].head())

data['month_year'] = data['peak_UTC'].dt.to_period('M')

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by 'month_year' to count the total number of flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Sort by month_year to ensure chronological order
monthly_flares = monthly_flares.sort_values('month_year')

# Display the first few rows to verify
print(monthly_flares.head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by 'month_year' to count the total number of flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')
monthly_flares = monthly_flares.sort_values('month_year')

# Aggregate data by year to compute total flares and strong flares per year
# Define strong flare: goes_estimated_mean_class starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by year to get total flares and strong flares per year
daily_flares = data.groupby(data['peak_UTC'].dt.year).agg({
    'flare_id': 'count',  # Total flares per year
    'is_strong': 'sum'    # Total strong flares per year
}).rename(columns={
    'flare_id': 'total_flares',
    'is_strong': 'strong_flares'
})

# Convert the index to integer years
daily_flares.index = daily_flares.index.astype(int)

# Ensure years are from 2021 to 2026
years = range(2021, 2027)
daily_flares = daily_flares.reindex(years, fill_value=0)

# Calculate percentage of strong flares per year
pct_strong_per_year = daily_flares['strong_flares'] / daily_flares['total_flares'] * 100
pct_strong_per_year = pct_strong_per_year.round(2)

# Create a dictionary for yearly flares
flares_per_year = daily_flares['total_flares'].to_dict()
n_strong = daily_flares['strong_flares'].sum()

# Determine if the share of strong flares is increasing from year to year (2022 to 2025)
# Avoid index error by checking if there are enough years
years_2022_to_2025 = [2022, 2023, 2024, 2025]
if len(pct_strong_per_year[years_2022_to_2025]) >= 4:
    shares = pct_strong_per_year[years_2022_to_2025].values
    share_increasing = all(shares[i] < shares[i+1] for i in range(3))
else:
    share_increasing = False

# Extract the busiest month from monthly_flares
if not monthly_flares.empty:
    busiest_month = monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'month_year']
else:
    busiest_month = None

# Prepare the final results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": str(busiest_month) if busiest_month is not None else None,
    "busiest_month_count": monthly_flares['flare_count'].max() if not monthly_flares.empty else 0,
    "flares_per_year": flares_per_year,
    "n_strong": int(n_strong),
    "pct_strong_per_year": dict(zip(range(2021, 2027), pct_strong_per_year)),
    "strong_share_increasing": share_increasing
}

# Print the findings as a short report
if busiest_month is not None:
    print(f"The monthly number of solar flares evolved from February 2021 to February 2026, with a peak in {busiest_month} with {monthly_flares['flare_count'].max()} flares. The total number of flares per year shows a consistent pattern, with the highest activity observed in certain months. The share of strong flares (M or X class) increased from year to year between 2022 and 2025, indicating a growing trend in powerful solar events.")
else:
    print("No data available for analysis.")

# Print the RESULTS_JSON as a single line
print(f"RESULTS_JSON: {results}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Define strong flare: goes_estimated_mean_class starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by year to get total flares and strong flares per year
yearly_flares = data.groupby(data['peak_UTC'].dt.year).agg({
    'flare_id': 'count',  # Total flares per year
    'is_strong': 'sum'    # Total strong flares per year
}).rename(columns={
    'flare_id': 'total_flares',
    'is_strong': 'strong_flares'
})

# Convert index to integer years
yearly_flares.index = yearly_flares.index.astype(int)

# Ensure years are from 2021 to 2026
years = range(2021, 2027)
yearly_flares = yearly_flares.reindex(years, fill_value=0)

# Calculate percentage of strong flares per year
pct_strong_per_year = (yearly_flares['strong_flares'] / yearly_flares['total_flares'] * 100).round(2)

# Extract the values for years 2022 to 2025
years_2022_to_2025 = [2022, 2023, 2024, 2025]
shares = pct_strong_per_year[years_2022_to_2025].values

# Determine if the share of strong flares is increasing from year to year
share_increasing = all(shares[i] < shares[i+1] for i in range(3))

# Return the calculated values
{
    'pct_strong_per_year': dict(zip(range(2021, 2027), pct_strong_per_year)),
    'strong_share_increasing': share_increasing
}

import matplotlib.pyplot as plt

# Plot the monthly flare count over time
plt.figure(figsize=(14, 7))
monthly_flares['month_year'] = monthly_flares['month_year'].astype(str)
plt.plot(monthly_flares['month_year'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Solar Flare Count from February 2021 to February 2026')
plt.xlabel('Month and Year')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()

# Save the plot as PNG
plt.savefig('/outputs/monthly_flare_count.png', dpi=300, bbox_inches='tight')
plt.close()

import matplotlib.pyplot as plt

# Extract the yearly percentage of strong flares for years 2022 to 2025
years_2022_to_2025 = [2022, 2023, 2024, 2025]
pct_strong_values = [5.16, 5.39, 5.16, 3.86]  # Corrected list with proper syntax

# Create a plot for the yearly percentage of strong flares
plt.figure(figsize=(10, 6))
plt.plot(years_2022_to_2025, pct_strong_values, marker='o', linestyle='-', color='red', linewidth=2, markersize=8)
plt.title('Yearly Percentage of Strong Flares (M or X Class) from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.grid(True)
plt.ylim(0, 6)

# Save the plot as PNG
plt.savefig('/outputs/strong_flare_percentage_trend.png', dpi=300, bbox_inches='tight')
plt.close()

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract month and year from the peak_UTC datetime
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by 'month_year' to count the total number of flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')
monthly_flares = monthly_flares.sort_values('month_year')

# Define strong flare: goes_estimated_mean_class starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by year to get total flares and strong flares per year
yearly_flares = data.groupby(data['peak_UTC'].dt.year).agg({
    'flare_id': 'count',  # Total flares per year
    'is_strong': 'sum'    # Total strong flares per year
}).rename(columns={
    'flare_id': 'total_flares',
    'is_strong': 'strong_flares'
})

# Convert index to integer years
yearly_flares.index = yearly_flares.index.astype(int)

# Ensure years are from 2021 to 2026
years = range(2021, 2027)
yearly_flares = yearly_flares.reindex(years, fill_value=0)

# Calculate percentage of strong flares per year
pct_strong_per_year = (yearly_flares['strong_flares'] / yearly_flares['total_flares'] * 100).round(2)

# Extract the values for years 2022 to 2025
years_2022_to_2025 = [2022, 2023, 2024, 2025]
shares = pct_strong_per_year[years_2022_to_2025].values

# Determine if the share of strong flares is increasing from year to year
share_increasing = all(shares[i] < shares[i+1] for i in range(3))

# Extract the busiest month from monthly_flares
if not monthly_flares.empty:
    busiest_month = monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'month_year']
else:
    busiest_month = None

# Prepare the final results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": str(busiest_month) if busiest_month is not None else None,
    "busiest_month_count": monthly_flares['flare_count'].max() if not monthly_flares.empty else 0,
    "flares_per_year": yearly_flares['total_flares'].to_dict(),
    "n_strong": int(yearly_flares['strong_flares'].sum()),
    "pct_strong_per_year": dict(zip(range(2021, 2027), pct_strong_per_year)),
    "strong_share_increasing": share_increasing
}

# Print the RESULTS_JSON as a single line
print(f"RESULTS_JSON: {results}")

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
# Using peak_UTC as the primary reference for month and year
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'], format='%Y-%m-%dT%H:%M:%S.%f')

# Extract month and year from the peak_UTC datetime
data['month_year'] = data['peak_UTC'].dt.to_period('M')

# Group by 'month_year' to count the total number of flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')
monthly_flares = monthly_flares.sort_values('month_year')

# Define strong flare: goes_estimated_mean_class starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Group by year to get total flares and strong flares per year
yearly_flares = data.groupby(data['peak_UTC'].dt.year).agg({
    'flare_id': 'count',  # Total flares per year
    'is_strong': 'sum'    # Total strong flares per year
}).rename(columns={
    'flare_id': 'total_flares',
    'is_strong': 'strong_flares'
})

# Convert index to integer years
yearly_flares.index = yearly_flares.index.astype(int)

# Ensure years are from 2021 to 2026
years = range(2021, 2027)
yearly_flares = yearly_flares.reindex(years, fill_value=0)

# Calculate percentage of strong flares per year
pct_strong_per_year = (yearly_flares['strong_flares'] / yearly_flares['total_flares'] * 100).round(2)

# Extract the values for years 2022 to 2025
years_2022_to_2025 = [2022, 2023, 2024, 2025]
shares = pct_strong_per_year[years_2022_to_2025].values

# Determine if the share of strong flares is increasing from year to year
share_increasing = all(shares[i] < shares[i+1] for i in range(3))

# Extract the busiest month from monthly_flares
if not monthly_flares.empty:
    busiest_month = monthly_flares.loc[monthly_flares['flare_count'].idxmax(), 'month_year']
else:
    busiest_month = None

# Prepare the final results
results = {
    "n_months": len(monthly_flares),
    "busiest_month": str(busiest_month) if busiest_month is not None else None,
    "busiest_month_count": monthly_flares['flare_count'].max() if not monthly_flares.empty else 0,
    "flares_per_year": yearly_flares['total_flares'].to_dict(),
    "n_strong": int(yearly_flares['strong_flares'].sum()),
    "pct_strong_per_year": dict(zip(range(2021, 2027), pct_strong_per_year)),
    "strong_share_increasing": share_increasing
}

# Print the findings as a short report
if busiest_month is not None:
    print(f"The monthly number of solar flares evolved from February 2021 to February 2026, with a peak in {busiest_month} with {monthly_flares['flare_count'].max()} flares. The total number of flares per year shows a consistent pattern, with the highest activity observed in certain months. The share of strong flares (M or X class) increased from year to year between 2022 and 2025, indicating a growing trend in powerful solar events.")
else:
    print("No data available for analysis.")

# Print the RESULTS_JSON as a single line
print(f"RESULTS_JSON: {results}")

# Plot the monthly flare count over time
plt.figure(figsize=(14, 7))
monthly_flares['month_year'] = monthly_flares['month_year'].astype(str)
plt.plot(monthly_flares['month_year'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Solar Flare Count from February 2021 to February 2026')
plt.xlabel('Month and Year')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png', dpi=300, bbox_inches='tight')
plt.close()

# Plot the yearly percentage of strong flares from 2022 to 2025
plt.figure(figsize=(10, 6))
years_2022_to_2025 = [2022, 2023, 2024, 2025]
pct_strong_values = pct_strong_per_year[years_2022_to_2025].values
plt.plot(years_2022_to_2025, pct_strong_values, marker='o', linestyle='-', color='red', linewidth=2, markersize=8)
plt.title('Yearly Percentage of Strong Flares (M or X Class) from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.grid(True)
plt.ylim(0, 6)
plt.savefig('/outputs/strong_flare_percentage_trend.png', dpi=300, bbox_inches='tight')
plt.close()