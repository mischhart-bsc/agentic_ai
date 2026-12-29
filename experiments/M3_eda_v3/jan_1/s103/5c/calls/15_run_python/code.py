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


class Years(dict):
    """{year: value}; results["x"][2024] and results["x"]["2024"] both work."""

    def __missing__(self, key):
        if isinstance(key, str):
            raise KeyError(key)
        return self[str(key)]

    def get(self, key, default=None):
        return dict.get(self, str(key), default)

    def __contains__(self, key):
        return dict.__contains__(self, str(key))


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from the start_UTC column to determine the span of the data and co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC and count total months from Feb 2021 to Feb 2026
start_UTC_months = df['start_UTC'].dt.to_period('M').dt.start_time
unique_months = start_UTC_months.unique()
n_months = len(unique_months)

results["n_months"] = n_months
print(n_months)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Group flares by month and count total flares and strong flares (those with goes_estimated_mean_class
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by month and count total and strong flares
df['month'] = df['peak_UTC'].dt.to_period('M')
monthly_summary = df.groupby('month').agg(
    total_flares=('goes_estimated_mean_class', 'count'),
    strong_flares=('goes_estimated_mean_class', lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum())
).reset_index()

# Convert month to string YYYY-MM
monthly_summary['month'] = monthly_summary['month'].astype(str)

# Find the busiest month (max total flares)
busiest_month_row = monthly_summary.loc[monthly_summary['total_flares'].idxmax()]
results["busiest_month"] = busiest_month_row["month"]
results["busiest_month_count"] = busiest_month_row["total_flares"]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Aggregate flares by year to compute the total number of flares per year and the number of strong fla
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = {}
results["n_strong"] = 0

# Extract year from start_UTC
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_flares = df.groupby('year').size()
results["flares_per_year"] = yearly_flares.to_dict()

# Identify strong flares (GOES class starts with M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares overall
results["n_strong"] = df[df['is_strong']].shape[0]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Calculate the percentage of strong flares (those with goes_estimated_mean_class starting with 'M' or
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Calculate percentage of strong flares per year, including 2021 and 2026
results["pct_strong_per_year"] = {}
years = [2021, 2022, 2023, 2024, 2025, 2026]
for year in years:
    year_data = df[df['start_UTC'].dt.year == year]
    strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = strong_flares[strong_flares['start_UTC'].dt.year == year].shape[0]
    total_count = year_data.shape[0]
    if total_count > 0:
        pct = strong_count / total_count * 100
    else:
        pct = 0
    results["pct_strong_per_year"][year] = round(pct, 2)

# Check if the percentage increases from year to year (2022 to 2025)
pct_values = [results["pct_strong_per_year"][year] for year in years[1:5]]  # 2022 to 2025
results["strong_share_increasing"] = all(pct_values[i] < pct_values[i+1] for i in range(len(pct_values)-1))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the total number of flares per month over the period from February 2021 to Feb
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Plot total number of flares per month from February 2021 to February 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o')

plt.title('Total Number of Solar Flares per Month (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

plt.savefig("/outputs/flare_count_per_month.png")
plt.close()

# Print the numbers needed to understand the result
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the share of strong flares (M or X class) across years from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract years and strong flare shares from results
years = list(range(2022, 2026))
shares = [results["pct_strong_per_year"][str(year)] for year in years]

# Create plot
plt.figure(figsize=(10, 6))
plt.plot(years, shares, marker='o', linestyle='-', color='blue')
plt.title('Share of Strong Flares (M or X Class) by Year from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True)
plt.xticks(years)
plt.ylim(0, 10)

# Save plot
plt.savefig("/outputs/strong_flare_share_by_year.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux across all flares, highlighting how the magnitude 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Create a logarithmic histogram of the 4-10 keV energy flux
plt.figure(figsize=(10, 6))
plt.hist(df['4-10 keV'], bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Energy Flux (Log Scale)')
plt.xlabel('4-10 keV Energy Flux')
plt.ylabel('Frequency (Log Scale)')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4-10_keV_flux_distribution_log.png")
plt.close()

# Print summary statistics computed from the data
min_flux = df['4-10 keV'].min()
max_flux = df['4-10 keV'].max()
mean_flux = df['4-10 keV'].mean()
median_flux = df['4-10 keV'].median()
std_flux = df['4-10 keV'].std()

print(f"4-10 keV energy flux range: {min_flux:.0f} to {max_flux:.0f}")
print(f"Mean flux: {mean_flux:.0f}")
print(f"Median flux: {median_flux:.0f}")
print(f"Standard deviation: {std_flux:.0f}")
print(f"Total number of flares: {len(df)}")
print(f"Min value: {min_flux:.0f}")
print(f"Max value: {max_flux:.0f}")
print(f"Mean value: {mean_flux:.0f}")
print(f"Median value: {median_flux:.0f}")
print(f"Std dev: {std_flux:.0f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the 4-10 keV energy flux between flares categorized by their GOES mean class (e.g., B, C, M,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by GOES mean class and compute mean 4-10 keV energy flux
flux_by_class = df.groupby('goes_estimated_mean_class')['4-10 keV'].mean().reset_index()

# Sort by class strength (B < C < M < X)
strength_order = ['B', 'C', 'M', 'X']
flux_by_class = flux_by_class.sort_values(by='goes_estimated_mean_class').reset_index(drop=True)

# Extract values for plotting
classes = flux_by_class['goes_estimated_mean_class'].values
mean_4_10_kev = flux_by_class['4-10 keV'].values

# Plot the energy flux by class
plt.figure(figsize=(10, 6))
plt.bar(classes, mean_4_10_kev, color=['skyblue', 'lightgreen', 'orange', 'red'])
plt.title('Mean 4-10 keV Energy Flux by GOES Mean Class')
plt.xlabel('GOES Mean Class (B, C, M, X)')
plt.ylabel('Mean 4-10 keV Energy Flux')
plt.ylim(0, max(mean_4_10_kev) * 1.1)
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/flux_by_class.png")
plt.close()

# Print the mean 4-10 keV values for each class
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
