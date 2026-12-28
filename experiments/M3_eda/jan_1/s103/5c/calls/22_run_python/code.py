import json
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def load_data(path, typed=True):
    """Load a CSV; text columns whose values are all ISO timestamps become datetime64."""
    data = pd.read_csv(path, low_memory=False)
    if typed:
        for col in data.columns:
            text = data[col].dropna()
            if len(text) and text.map(lambda v: isinstance(v, str)).all() \
                    and text.str.match(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}").all():
                data[col] = pd.to_datetime(data[col], format="ISO8601")
    return data


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from February 2021 to February 2026 by parsing the start_UTC datet
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC between February 2021 and February 2026
months = df['start_UTC'].dt.to_period('M').drop_duplicates()

# Count number of unique months
n_months = len(months)

# Store result in results
results["n_months"] = n_months
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Group the flares by month and count total flares and strong flares (those with goes_estimated_mean_c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by year and month to get total and strong flares per month
monthly_groups = df.groupby(pd.Grouper(key='start_UTC', freq='M')).agg({
    'goes_estimated_mean_class': lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum()
}).reset_index()

# Count total flares per month
total_flares = df.groupby(pd.Grouper(key='start_UTC', freq='M')).size().reset_index(name='total')

# Merge total and strong flares by month
monthly_combined = total_flares.merge(monthly_groups, on='start_UTC', how='outer')

# Add year column and aggregate by year
yearly_agg = monthly_combined.groupby('start_UTC').agg({
    'total': 'sum',
    'goes_estimated_mean_class': 'sum'
}).reset_index()

# Extract year and compute yearly totals and strong flares
yearly_agg['year'] = yearly_agg['start_UTC'].dt.year

# Correctly compute yearly totals and strong flares
total_flares_by_year = yearly_agg.groupby('year')['total'].sum()
strong_flares_by_year = yearly_agg.groupby('year')['goes_estimated_mean_class'].sum()

# Compute yearly percentages of strong flares
results["flares_per_year"] = {year: int(total) for year, total in total_flares_by_year.to_dict().items()}
results["n_strong"] = int(strong_flares_by_year.sum())
results["pct_strong_per_year"] = {
    year: float(round((strong_flares_by_year.get(year, 0) / total_flares_by_year.get(year, 1)), 4))
    for year in total_flares_by_year.index
}

# Save plot
plt.figure(figsize=(10, 6))
plt.plot(yearly_agg['year'], yearly_agg['total'], 'o-', label='Total Flares', markersize=4)
plt.plot(yearly_agg['year'], yearly_agg['goes_estimated_mean_class'], 's-', label='Strong Flares', markersize=4)
plt.title('Monthly Flare Counts and Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.legend()
plt.savefig("/outputs/flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Determine whether the yearly share of strong flares (defined as class starting with 'M' or 'X') incr
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly share of strong flares increases from 2022 to 2025
strong_share_increasing = False
shares = [results["pct_strong_per_year"]["2022"], results["pct_strong_per_year"]["2023"], results["pct_strong_per_year"]["2024"], results["pct_strong_per_year"]["2025"]]

# Check if each consecutive year has a higher share than the previous
for i in range(3):
    if shares[i] >= shares[i + 1]:
        strong_share_increasing = False
        break
else:
    strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing

# Save plot of yearly strong flare share from 2022 to 2025
years = ["2022", "2023", "2024", "2025"]
shares = [results["pct_strong_per_year"][y] for y in years]
plt.figure(figsize=(10, 6))
plt.plot(years, shares, marker='o', linestyle='-', color='blue')
plt.title('Yearly Share of Strong Flares (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.ylim(0, 1.0)
plt.grid(True)
plt.savefig("/outputs/strong_flare_share_trend.png")
plt.close()

# Print the computed values for understanding
print("2022 strong flare share:", results["pct_strong_per_year"]["2022"])
print("2023 strong flare share:", results["pct_strong_per_year"]["2023"])
print("2024 strong flare share:", results["pct_strong_per_year"]["2024"])
print("2025 strong flare share:", results["pct_strong_per_year"]["2025"])
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a line plot showing the number of flares per month from February 2021 to February 2026.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year and month from start_UTC to get monthly flare counts
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Group by year-month and count flares
monthly_flares = df.groupby('year_month').size().reset_index(name='flares_per_month')

# Convert period to string for plotting (e.g., '2021-02', '2022-03')
monthly_flares['year_month_str'] = monthly_flares['year_month'].astype(str)

# Create a line plot of flares per month
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month_str'], monthly_flares['flares_per_month'], marker='o', linewidth=2, markersize=4)
plt.title('Monthly Number of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, linestyle='--', alpha=0.7)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares.png")

# Print the computed monthly flare counts (rounded to nearest integer)
monthly_counts = monthly_flares['flares_per_month'].round().astype(int).tolist()
print(monthly_counts)
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compute the results listed below.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from the peak_UTC column and count flares per month
df['month'] = df['peak_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_counts = df.groupby('month').size()

# Find the busiest month and its count
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store in results
results["busiest_month"] = busiest_month.strftime("%Y-%m")
results["busiest_month_count"] = busiest_month_count

# Save plot
plt.figure(figsize=(10, 6))
monthly_counts.plot(kind='bar')
plt.title('Monthly Flare Count')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_count.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how many values are missing per column, for the columns that have missing values.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Print missing values per column that has missing data
missing_counts = df.isnull().sum()
missing_columns = missing_counts[missing_counts > 0]
print(missing_columns.values.tolist())

# Save plot showing missing values per column
plt.figure(figsize=(10, 6))
missing_columns_sorted = missing_columns.sort_values(ascending=False)
plt.bar(missing_columns_sorted.index, missing_columns_sorted.values, color='skyblue')
plt.title('Missing Values Per Column (Sorted by Count)')
plt.xlabel('Column Name')
plt.ylabel('Number of Missing Values')
plt.xticks(rotation=90)
plt.tight_layout()
plt.savefig("/outputs/missing_values_per_column.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the distribution of the solar orbiter's high-resolution position (hpc_x_solo and hpc_y_solo) in
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the months from the start_UTC column and group by month
df['month'] = df['start_UTC'].dt.to_period('M')

# Create a plot for hpc_x_solo and hpc_y_solo distribution over time
import matplotlib.pyplot as plt

# Filter data to only include flares with valid hpc_x_solo and hpc_y_solo
valid_data = df.dropna(subset=['hpc_x_solo', 'hpc_y_solo'])

# Group by month and compute mean position
monthly_mean = valid_data.groupby('month')[['hpc_x_solo', 'hpc_y_solo']].mean()

# Convert period index to string in YYYY-MM format for proper alignment
monthly_mean.index = monthly_mean.index.astype(str)

# Plot the distribution of hpc_x_solo and hpc_y_solo over time
plt.figure(figsize=(10, 6))
plt.plot(monthly_mean.index, monthly_mean['hpc_x_solo'], 'o-', label='hpc_x_solo (km)')
plt.plot(monthly_mean.index, monthly_mean['hpc_y_solo'], 'o-', label='hpc_y_solo (km)')
plt.title('Temporal Evolution of Solar Orbiter HPC Position (X, Y) in km')
plt.xlabel('Month')
plt.ylabel('Position (km)')
plt.legend()
plt.grid(True)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/hpc_position_evolution.png")

# Print only computed variables (mean values per month, rounded to nearest integer)
print(f"Mean hpc_x_solo (km) in Feb 2021: {monthly_mean.loc['2021-02'].hpc_x_solo:.0f}")
print(f"Mean hpc_y_solo (km) in Feb 2021: {monthly_mean.loc['2021-02'].hpc_y_solo:.0f}")
print(f"Mean hpc_x_solo (km) in Sep 2024: {monthly_mean.loc['2024-09'].hpc_x_solo:.0f}")
print(f"Mean hpc_y_solo (km) in Sep 2024: {monthly_mean.loc['2024-09'].hpc_y_solo:.0f}")
print(f"Mean hpc_x_solo (km) in Feb 2026: {monthly_mean.loc['2026-02'].hpc_x_solo:.0f}")
print(f"Mean hpc_y_solo (km) in Feb 2026: {monthly_mean.loc['2026-02'].hpc_y_solo:.0f}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
