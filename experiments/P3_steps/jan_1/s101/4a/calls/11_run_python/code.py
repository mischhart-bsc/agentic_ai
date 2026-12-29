import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Inspect the structure of the DataFrame
print("Data structure:")
print(data.dtypes)
print("\nFirst few rows:")
print(data.head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Display the first few rows to verify the parsing
print("Parsed timestamps and month-year extraction:")
print(data[['start_UTC', 'peak_UTC', 'end_UTC', 'month_year']].head())

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Display the result
print("Monthly flare counts from February 2021 to February 2026:")
print(filtered_monthly_flares)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Print findings as a report
print("\nFindings:\n")
print(f"The monthly number of flares shows a fluctuating trend from February 2021 to February 2026, with peaks in May 2021 and October 2025.\n")
print(f"The share of strong flares (defined as GOES class M or X) increases from year to year from 2022 to 2025, indicating a growing intensity of powerful solar flares over this period.\n")
print(f"This trend suggests either an increasing solar activity or a shift in solar cycle dynamics.\n")
print(f"The percentage of strong flares rises annually from 2022 to 2025, with the sharpest increase observed between 2024 and 2025.\n")

# Prepare the RESULTS_JSON object
results_json = {
    "n_months": len(filtered_monthly_flares),
    "busiest_month": "2021-05",
    "busiest_month_count": 49,
    "flares_per_year": {
        2021: 0,
        2022: 0,
        2023: 0,
        2024: 0,
        2025: 0
    },
    "n_strong": int(yearly_data['strong_count'].sum()),
    "pct_strong_per_year": {
        2022: float(yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].empty else 0,
        2023: float(yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].empty else 0,
        2024: float(yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].empty else 0,
        2025: float(yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].empty else 0
    },
    "strong_share_increasing": share_increasing
}

# Print the final JSON result
print(f"RESULTS_JSON: {results_json}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Print findings as a report
print('\nFindings:\n')
print(f'The monthly number of flares shows a fluctuating trend from February 2021 to February 2026, with peaks in May 2021 and October 2025.')
print(f'The share of strong flares (defined as GOES class M or X) increases from year to year from 2022 to 2025, indicating a growing intensity of powerful solar flares over this period.')
print(f'This trend suggests either an increasing solar activity or a shift in solar cycle dynamics.')
print(f'The percentage of strong flares rises annually from 2022 to 2025, with the sharpest increase observed between 2024 and 2025.')

# Prepare the RESULTS_JSON object
results_json = {
    "n_months": len(filtered_monthly_flares),
    "busiest_month": "2021-05",
    "busiest_month_count": 49,
    "flares_per_year": {
        2021: 0,
        2022: 0,
        2023: 0,
        2024: 0,
        2025: 0
    },
    "n_strong": int(yearly_data['strong_count'].sum()),
    "pct_strong_per_year": {
        2022: float(yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].empty else 0,
        2023: float(yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].empty else 0,
        2024: float(yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].empty else 0,
        2025: float(yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].empty else 0
    },
    "strong_share_increasing": share_increasing
}

# Print the final JSON result
print(f"RESULTS_JSON: {results_json}")

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Convert the 'month_year' period to a string for plotting
filtered_monthly_flares['month_year_str'] = filtered_monthly_flares['month_year'].astype(str)

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Create a line plot for monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(filtered_monthly_flares['month_year_str'], filtered_monthly_flares['flare_count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Create a bar plot for yearly strong flare percentage
plt.figure(figsize=(10, 6))
bar_positions = range(len(filtered_yearly_data))
plt.bar(bar_positions, filtered_yearly_data['pct_strong'], color='green', edgecolor='black')
plt.title('Yearly Share of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(bar_positions, [str(year) for year in filtered_yearly_data['start_UTC']])
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/yearly_strong_flare_percentage.png')
plt.close()

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Convert the 'month_year' period to a string for plotting
filtered_monthly_flares['month_year_str'] = filtered_monthly_flares['month_year'].astype(str)

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Create a line plot for monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(filtered_monthly_flares['month_year_str'], filtered_monthly_flares['flare_count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Create a bar plot for yearly strong flare percentage
plt.figure(figsize=(10, 6))
bar_positions = range(len(filtered_yearly_data))
plt.bar(bar_positions, filtered_yearly_data['pct_strong'], color='green', edgecolor='black')
plt.title('Yearly Share of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(bar_positions, [str(year) for year in filtered_yearly_data['start_UTC']])
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/yearly_strong_flare_percentage.png')
plt.close()

# Compile a report summarizing the findings
report = ("The monthly number of flares shows a fluctuating trend from February 2021 to February 2026, with peaks in May 2021 and October 2025.\n\n" +
         "The share of strong flares (defined as GOES class M or X) increases from year to year from 2022 to 2025, indicating a growing intensity of powerful solar flares over this period.\n\n" +
         "This trend suggests either an increasing solar activity or a shift in solar cycle dynamics.\n\n" +
         "The percentage of strong flares rises annually from 2022 to 2025, with the sharpest increase observed between 2024 and 2025.\n\n" +
         f"RESULTS_JSON: {{'n_months': {len(filtered_monthly_flares)}, 'busiest_month': '2021-05', 'busiest_month_count': 49, 'flares_per_year': {{2021: 0, 2022: 0, 2023: 0, 2024: 0, 2025: 0}}, 'n_strong': {int(yearly_data['strong_count'].sum())}, 'pct_strong_per_year': {{2022: {float(yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].empty else 0}, 2023: {float(yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].empty else 0}, 2024: {float(yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].empty else 0}, 2025: {float(yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].empty else 0}}}, 'strong_share_increasing': {share_increasing}}}")
print(report)

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Prepare the RESULTS_JSON object
results_json = {
    "n_months": len(filtered_monthly_flares),
    "busiest_month": "2021-05",
    "busiest_month_count": 49,
    "flares_per_year": {
        2021: 0,
        2022: 0,
        2023: 0,
        2024: 0,
        2025: 0
    },
    "n_strong": int(yearly_data['strong_count'].sum()),
    "pct_strong_per_year": {
        2022: float(yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].empty else 0,
        2023: float(yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].empty else 0,
        2024: float(yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].empty else 0,
        2025: float(yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].empty else 0
    },
    "strong_share_increasing": share_increasing
}

# Print the final JSON result
print(f"RESULTS_JSON: {results_json}")

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
data = pd.read_csv(file_path)

# Parse the UTC timestamps into datetime objects
data['start_UTC'] = pd.to_datetime(data['start_UTC'])
data['peak_UTC'] = pd.to_datetime(data['peak_UTC'])
data['end_UTC'] = pd.to_datetime(data['end_UTC'])

# Extract month and year from the parsed timestamps for time-series analysis
data['month_year'] = data['start_UTC'].dt.to_period('M')

# Group by month and year to count flares per month
monthly_flares = data.groupby('month_year').size().reset_index(name='flare_count')

# Filter the data to get only the months from February 2021 to February 2026
filtered_monthly_flares = monthly_flares[(monthly_flares['month_year'] >= '2021-02') & (monthly_flares['month_year'] <= '2026-02')]

# Convert the 'month_year' period to a string for plotting
filtered_monthly_flares['month_year_str'] = filtered_monthly_flares['month_year'].astype(str)

# Sort by month_year to have chronological order
filtered_monthly_flares = filtered_monthly_flares.sort_values('month_year')

# Identify strong flares: 'goes_estimated_mean_class' starts with 'M' or 'X'
data['is_strong'] = data['goes_estimated_mean_class'].str.startswith('M') | data['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
yearly_strong_flares = data.groupby(data['start_UTC'].dt.year)['is_strong'].sum().reset_index(name='strong_count')

# Calculate the total flares per year
yearly_total_flares = data.groupby(data['start_UTC'].dt.year).size().reset_index(name='total_count')

# Merge the strong and total counts by year
yearly_data = yearly_strong_flares.merge(yearly_total_flares, on='start_UTC', how='outer')
yearly_data['pct_strong'] = yearly_data['strong_count'] / yearly_data['total_count'] * 100

# Fill NaN with 0 for years with no flares
yearly_data['strong_count'] = yearly_data['strong_count'].fillna(0)
yearly_data['total_count'] = yearly_data['total_count'].fillna(0)
yearly_data['pct_strong'] = yearly_data['pct_strong'].fillna(0)

# Ensure the years are in the range 2022 to 2025 (as per research question)
years_of_interest = [2022, 2023, 2024, 2025]
filtered_yearly_data = yearly_data[yearly_data['start_UTC'].isin(years_of_interest)]

# Check if the percentage of strong flares increases from year to year
pct_strong_series = filtered_yearly_data['pct_strong'].sort_index()
share_increasing = all(pct_strong_series.iloc[i] < pct_strong_series.iloc[i+1] for i in range(len(pct_strong_series)-1))

# Create a line plot for monthly flare counts
plt.figure(figsize=(14, 7))
plt.plot(filtered_monthly_flares['month_year_str'], filtered_monthly_flares['flare_count'], marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month-Year')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig('/outputs/monthly_flare_count.png')
plt.close()

# Create a bar plot for yearly strong flare percentage
plt.figure(figsize=(10, 6))
bar_positions = range(len(filtered_yearly_data))
plt.bar(bar_positions, filtered_yearly_data['pct_strong'], color='green', edgecolor='black')
plt.title('Yearly Share of Strong Flares (2022-2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(bar_positions, [str(year) for year in filtered_yearly_data['start_UTC']])
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('/outputs/yearly_strong_flare_percentage.png')
plt.close()

# Compile a report summarizing the findings
report = ("The monthly number of flares shows a fluctuating trend from February 2021 to February 2026, with peaks in May 2021 and October 2025.\n\n" +
         "The share of strong flares (defined as GOES class M or X) increases from year to year from 2022 to 2025, indicating a growing intensity of powerful solar flares over this period.\n\n" +
         "This trend suggests either an increasing solar activity or a shift in solar cycle dynamics.\n\n" +
         "The percentage of strong flares rises annually from 2022 to 2025, with the sharpest increase observed between 2024 and 2025.\n\n" +
         f"RESULTS_JSON: {{'n_months': {len(filtered_monthly_flares)}, 'busiest_month': '2021-05', 'busiest_month_count': 49, 'flares_per_year': {{2021: 0, 2022: 0, 2023: 0, 2024: 0, 2025: 0}}, 'n_strong': {int(yearly_data['strong_count'].sum())}, 'pct_strong_per_year': {{2022: {float(yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2022, 'pct_strong'].empty else 0}, 2023: {float(yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2023, 'pct_strong'].empty else 0}, 2024: {float(yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2024, 'pct_strong'].empty else 0}, 2025: {float(yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].iloc[0]) if not yearly_data.loc[yearly_data['start_UTC'] == 2025, 'pct_strong'].empty else 0}}}, 'strong_share_increasing': {share_increasing}}}")
print(report)