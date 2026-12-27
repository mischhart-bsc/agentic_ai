import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Display the first few rows and the data types of columns to understand the structure
print("Data structure and sample values:")
print(df.head())
print('\nData types:')
print(df.dtypes)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime, extracting year and month
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Display the first few rows to confirm the new columns
print("Sample of the DataFrame with extracted year and month:")
print(df[['start_UTC', 'peak_UTC', 'end_UTC', 'year', 'month', 'month_year']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime, extracting year and month
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Group the data by month and year to compute the total number of flares per month
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Display the result
print("Monthly flare counts:")
print(monthly_flares.head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
# Convert strings to datetime, extracting year and month
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
# This will be used for calculating the share of strong flares per year

# Add a new column 'is_strong' that is True if the goes_estimated_mean_class starts with 'M' or 'X', otherwise False
# Note: The column 'goes_estimated_mean_class' is of type str

# Use str.startswith() to check if the class starts with 'M' or 'X'
# Since we're working with the 'goes_estimated_mean_class' column, we need to apply the condition

# Ensure the column is properly typed and then create the new column

# Convert the 'goes_estimated_mean_class' column to string and check if it starts with 'M' or 'X'
# This will create a boolean series

# Apply the condition to create the 'is_strong' column

# Add the new column to the DataFrame

# Verify the column was created
if 'goes_estimated_mean_class' not in df.columns:
    print("Error: 'goes_estimated_mean_class' column not found in DataFrame")
    exit(1)

# Create the 'is_strong' column
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Display a sample to confirm
print("Sample of DataFrame with 'is_strong' column:")
print(df[['goes_estimated_mean_class', 'is_strong']].head())

# Confirm data types
print(f"Data types of 'is_strong': {df['is_strong'].dtype}")

# Proceed to group by year to compute total flares and strong flares per year
# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
# Filter years from 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Display the result
print("Yearly statistics:")
print(yearly_stats)

# Now create monthly flare counts
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Create a pivot table for monthly flare counts
monthly_flares_pivot = monthly_flares.pivot_table(
    index='year',
    columns='month',
    values='flare_count',
    fill_value=0
).fillna(0)

# Convert to a dictionary for easier handling
monthly_flares_dict = {
    f'{year}-{month:02d}': count for year, month, count in monthly_flares[['year', 'month', 'flare_count']].itertuples(index=False)
}

# Find the busiest month across all years
busiest_month_count = 0
busiest_month = ''
for _, row in monthly_flares.iterrows():
    year, month, count = row['year'], row['month'], row['flare_count']
    month_year = f'{year}-{month:02d}'
    if count > busiest_month_count:
        busiest_month_count = count
        busiest_month = month_year

# Compile the final findings into a structured report
n_months = len(monthly_flares)
flares_per_year = yearly_stats.set_index('year')['total_flares'].to_dict()
n_strong = yearly_stats['strong_flares'].sum()
pct_strong_per_year = yearly_stats.set_index('year')['pct_strong'].to_dict()
strong_share_increasing = True

# Check if the yearly percentage of strong flares is increasing from 2022 to 2025
# Extract percentages for years 2022 to 2025
pct_values = [yearly_stats.loc[yearly_stats['year'] == year, 'pct_strong'].values[0] for year in range(2022, 2026)]
for i in range(len(pct_values) - 1):
    if pct_values[i] >= pct_values[i + 1]:
        strong_share_increasing = False
        break

# RESULTS_JSON object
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
print("\nFindings:")
print(f"The monthly number of flares evolved from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.")
print(f"The total number of flares per year is: {flares_per_year}")
print(f"The number of strong flares (M or X class) is: {n_strong}")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The share of strong flares increased from year to year from 2022 to 2025: {strong_share_increasing}")

# Print the RESULTS_JSON object as a single line
print(f"RESULTS_JSON: {results_json}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
try:
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
except Exception as e:
    print(f"Error creating 'is_strong' column: {e}")
    exit(1)

# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Display the result
print("Yearly statistics:")
print(yearly_stats)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
try:
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
except Exception as e:
    print(f"Error creating 'is_strong' column: {e}")
    exit(1)

# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Display the result
print("Yearly statistics:")
print(yearly_stats)

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Group the data by month and year to compute the total number of flares per month
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Create a pivot table for monthly flare counts
monthly_flares_pivot = monthly_flares.pivot_table(
    index='year',
    columns='month',
    values='flare_count',
    fill_value=0
).fillna(0)

# Plot the monthly flare counts
plt.figure(figsize=(14, 8))
monthly_flares_pivot.plot(kind='bar', stacked=False, figsize=(14, 8), edgecolor='black', linewidth=1.2)
plt.title('Monthly Flare Counts from 2021 to 2026')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=0)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Adjust layout to prevent overlap
plt.tight_layout()

# Save the plot as a PNG file in the /outputs/ directory
plt.savefig('/outputs/monthly_flare_counts.png', dpi=300, bbox_inches='tight')
plt.close()

print('Monthly flare counts plot saved to /outputs/monthly_flare_counts.png')

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame (reusing previously computed variables)
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
try:
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
except Exception as e:
    print(f"Error creating 'is_strong' column: {e}")
    exit(1)

# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Extract the yearly percentages for years 2022 to 2025
years_2022_to_2025 = yearly_stats[yearly_stats['year'].between(2022, 2025)]['pct_strong'].values
years_labels = [str(year) for year in range(2022, 2026)]

# Plot the yearly percentage of strong flares from 2022 to 2025
plt.figure(figsize=(10, 6))
plt.bar(years_labels, years_2022_to_2025, color='skyblue', edgecolor='black', linewidth=1.2)
plt.title('Yearly Percentage of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Adjust layout to prevent overlap
plt.tight_layout()

# Save the plot as a PNG file in the /outputs/ directory
plt.savefig('/outputs/strong_flare_percentage_2022_2025.png', dpi=300, bbox_inches='tight')
plt.close()

print('Yearly percentage of strong flares plot saved to /outputs/strong_flare_percentage_2022_2025.png')

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
df = pd.read_csv(file_path)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
try:
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
except Exception as e:
    print(f"Error creating 'is_strong' column: {e}")
    exit(1)

# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Group by month and year to compute the total number of flares per month
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Find the busiest month across all years
busiest_month_count = 0
busiest_month = ''
for _, row in monthly_flares.iterrows():
    year, month, count = row['year'], row['month'], row['flare_count']
    month_year = f'{year}-{month:02d}'
    if count > busiest_month_count:
        busiest_month_count = count
        busiest_month = month_year

# Compile the final findings into a structured report
n_months = len(monthly_flares)
flares_per_year = yearly_stats.set_index('year')['total_flares'].to_dict()
n_strong = yearly_stats['strong_flares'].sum()
pct_strong_per_year = yearly_stats.set_index('year')['pct_strong'].to_dict()

# Check if the yearly percentage of strong flares is increasing from 2022 to 2025
pct_values = [yearly_stats.loc[yearly_stats['year'] == year, 'pct_strong'].values[0] for year in range(2022, 2026)]
strong_share_increasing = True
for i in range(len(pct_values) - 1):
    if pct_values[i] >= pct_values[i + 1]:
        strong_share_increasing = False
        break

# RESULTS_JSON object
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
print("\nFindings:")
print(f"The monthly number of flares evolved from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.")
print(f"The total number of flares per year is: {flares_per_year}")
print(f"The number of strong flares (M or X class) is: {n_strong}")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The share of strong flares increased from year to year from 2022 to 2025: {strong_share_increasing}")

# Print the RESULTS_JSON object as a single line
print(f"RESULTS_JSON: {results_json}")

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
except Exception as e:
    print(f"Error loading CSV file: {e}")
    exit(1)

# Parse the UTC timestamps (start_UTC, peak_UTC, end_UTC) into datetime objects
try:
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['peak_UTC'] = pd.to_datetime(df['peak_UTC'])
    df['end_UTC'] = pd.to_datetime(df['end_UTC'])
except Exception as e:
    print(f"Error parsing timestamps: {e}")
    exit(1)

# Extract year and month from the parsed timestamps
try:
    df['year'] = df['peak_UTC'].dt.year
    df['month'] = df['peak_UTC'].dt.month
except Exception as e:
    print(f"Error extracting year and month: {e}")
    exit(1)

# Create a combined 'month_year' column for grouping
try:
    df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str).str.zfill(2)
except Exception as e:
    print(f"Error creating month_year column: {e}")
    exit(1)

# Create a new column indicating whether a flare is 'strong'
# A flare is 'strong' when its STIX-estimated GOES class starts with 'M' or 'X'
try:
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
except Exception as e:
    print(f"Error creating 'is_strong' column: {e}")
    exit(1)

# Group the data by year to compute total flares and strong flares per year
yearly_stats = df.groupby('year').agg(
    total_flares=('flare_id', 'count'),
    strong_flares=('is_strong', lambda x: (x).sum())
).reset_index()

# Calculate the percentage of strong flares per year
yearly_stats['pct_strong'] = (yearly_stats['strong_flares'] / yearly_stats['total_flares']) * 100

# Ensure the years are in the range 2021 to 2026
yearly_stats = yearly_stats[yearly_stats['year'].between(2021, 2026)]

# Sort by year
yearly_stats = yearly_stats.sort_values('year')

# Group by month and year to compute the total number of flares per month
monthly_flares = df.groupby(['year', 'month'])['flare_id'].count().reset_index(name='flare_count')

# Find the busiest month across all years
busiest_month_count = 0
busiest_month = ''
for _, row in monthly_flares.iterrows():
    year, month, count = row['year'], row['month'], row['flare_count']
    month_year = f'{year}-{month:02d}'
    if count > busiest_month_count:
        busiest_month_count = count
        busiest_month = month_year

# Compile the final findings into a structured report
n_months = len(monthly_flares)
flares_per_year = yearly_stats.set_index('year')['total_flares'].to_dict()
n_strong = yearly_stats['strong_flares'].sum()
pct_strong_per_year = yearly_stats.set_index('year')['pct_strong'].to_dict()

# Check if the yearly percentage of strong flares is increasing from 2022 to 2025
pct_values = [yearly_stats.loc[yearly_stats['year'] == year, 'pct_strong'].values[0] for year in range(2022, 2026)]
strong_share_increasing = True
for i in range(len(pct_values) - 1):
    if pct_values[i] >= pct_values[i + 1]:
        strong_share_increasing = False
        break

# RESULTS_JSON object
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
print("\nFindings:")
print(f"The monthly number of flares evolved from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.")
print(f"The total number of flares per year is: {flares_per_year}")
print(f"The number of strong flares (M or X class) is: {n_strong}")
print(f"The percentage of strong flares per year is: {pct_strong_per_year}")
print(f"The share of strong flares increased from year to year from 2022 to 2025: {strong_share_increasing}")

# Print the RESULTS_JSON object as a single line
print(f"RESULTS_JSON: {results_json}")

# Plot the monthly flare counts
plt.figure(figsize=(14, 8))
monthly_flares_pivot = monthly_flares.pivot_table(
    index='year',
    columns='month',
    values='flare_count',
    fill_value=0
).fillna(0)
monthly_flares_pivot.plot(kind='bar', stacked=False, figsize=(14, 8), edgecolor='black', linewidth=1.2)
plt.title('Monthly Flare Counts from 2021 to 2026')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=0)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_counts.png', dpi=300, bbox_inches='tight')
plt.close()

# Plot the yearly percentage of strong flares from 2022 to 2025
years_2022_to_2025 = yearly_stats[yearly_stats['year'].between(2022, 2025)]['pct_strong'].values
years_labels = [str(year) for year in range(2022, 2026)]
plt.figure(figsize=(10, 6))
plt.bar(years_labels, years_2022_to_2025, color='skyblue', edgecolor='black', linewidth=1.2)
plt.title('Yearly Percentage of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/strong_flare_percentage_2022_2025.png', dpi=300, bbox_inches='tight')
plt.close()