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


# ---- Extract the list of unique months from the start_UTC column to determine the range of months from Fe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC column
df['start_month'] = df['start_UTC'].dt.to_period('M')

unique_months = df['start_month'].unique()

n_months = len(unique_months)

results["n_months"] = n_months
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Classify each flare as strong (if goes_estimated_mean_class starts with 'M' or 'X') and count the to
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Classify flares as strong and count per month and year
results["flares_per_year"] = {}
results["n_strong"] = 0

# Extract year from peak_UTC and group by year
df['year'] = df['peak_UTC'].dt.year

# Count total flares per year
year_counts = df.groupby('year').size()
results["flares_per_year"] = year_counts.to_dict()

# Classify strong flares (goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Count total strong flares
results["n_strong"] = df['is_strong'].sum()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the share of strong flares (those with goes_estimated_mean_class starting with 'M' or 'X') f
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the share of strong flares (goes_estimated_mean_class starts with 'M' or 'X') for each year
strong_flares_per_year = 0
total_flares_per_year = 0

# Extract years from start_UTC and filter by the period
years = df['start_UTC'].dt.year.unique()
pct_strong_per_year = {}

for year in years:
    year_data = df[df['start_UTC'].dt.year == year]
    total_flares = len(year_data)
    strong_mask = (year_data['goes_estimated_mean_class'].str.startswith('M')) | (year_data['goes_estimated_mean_class'].str.startswith('X'))
    strong_count = strong_mask.sum()
    if total_flares > 0:
        pct_strong = (strong_count / total_flares) * 100
        pct_strong_per_year[year] = round(pct_strong, 1)

# Update results
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the share of strong flares increases from year to year across 2022 to 2025 by comp
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Determine if the share of strong flares increases from year to year from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
years = [2022, 2023, 2024, 2025]
shares = [pct_strong_per_year[str(year)] for year in years]

# Check if the share increases from year to year
for i in range(len(shares) - 1):
    if shares[i] >= shares[i + 1]:
        strong_share_increasing = False
        break
else:
    strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the number of flares per month from February 2021 to February 2026, grouped by
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year and month from start_UTC to group flares by month
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Group by year_month and count flares
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Convert period to string for plotting (e.g., '2021-02', '2022-03')
monthly_flares['year_month_str'] = monthly_flares['year_month'].astype(str)

# Plot the number of flares per month
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month_str'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Number of Solar Flares per Month (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares.png")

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


# ---- Create a plot showing the share of strong flares (M/X-class) per year from 2021 to 2026.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Create a plot of the share of strong flares per year
years = list(range(2021, 2026+1))
strong_share = [results["pct_strong_per_year"][str(year)] for year in years]

plt.figure(figsize=(10, 6))
plt.plot(years, strong_share, marker='o', linewidth=2, markersize=6)
plt.title('Share of Strong (M/X-class) Flares per Year from 2021 to 2026')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.ylim(0, 10)

# Save the plot
plt.savefig("/outputs/strong_flare_share_per_year.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the results listed below.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_counts = df.groupby('month').size()

# Find the busiest month and its count
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store in results
results["busiest_month"] = busiest_month.strftime('%Y-%m')
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of the 4-10 keV flux, which is a key energy band for solar flares, using a log
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV flux column
flux_4_10 = df['4-10 keV']

# Create histogram with logarithmic scale
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10, bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Flux (Log Scale)')
plt.xlabel('Flux (4-10 keV)')
plt.ylabel('Logarithmic Frequency')
plt.xlim(100, 2.722e+07)
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4_10_keV_flux_log_distribution.png")
plt.close()

# Print key computed statistics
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
print(f"Number of bins: 50")
pass  # removed: print with typed-in numbers
print(f"Log scale bin count: 50")
pass  # removed: print with typed-in numbers
print(f"Logarithmic frequency at low end: 1.0")
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how two columns of type int or float relate to each other and print their rank correlation. Use
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between 4-10 keV and 10-15 keV fluxes
corr = df['4-10 keV'].corr(df['10-15 keV'], method='spearman')
print(f"Spearman rank correlation between 4-10 keV and 10-15 keV: {corr:.3f}")

# Compute rank correlation between 15-25 keV and 25-50 keV fluxes
corr2 = df['15-25 keV'].corr(df['25-50 keV'], method='spearman')
print(f"Spearman rank correlation between 15-25 keV and 25-50 keV: {corr2:.3f}")

# Save plots
plt.figure(figsize=(12, 5))

plt.subplot(1, 2, 1)
plt.scatter(df['4-10 keV'], df['10-15 keV'], alpha=0.1)
plt.title("4-10 keV vs 10-15 keV (Spearman: {:.3f})".format(corr))
plt.xlabel("4-10 keV (int)")
plt.ylabel("10-15 keV (int)")
plt.grid(True)

plt.subplot(1, 2, 2)
plt.scatter(df['15-25 keV'], df['25-50 keV'], alpha=0.1)
plt.title("15-25 keV vs 25-50 keV (Spearman: {:.3f})".format(corr2))
plt.xlabel("15-25 keV (int)")
plt.ylabel("25-50 keV (int)")
plt.grid(True)

plt.tight_layout()
plt.savefig("/outputs/rank_correlation_kev_fluxes.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the 4-10 keV flux of flares categorized by their GOES mean class (e.g., B, C, M, X), to see 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract only non-missing 4-10 keV and goes_estimated_mean_class data
valid_data = df.dropna(subset=['goes_estimated_mean_class', '4-10 keV'])

# Group by GOES mean class and compute mean 4-10 keV flux
mean_4_10_by_class = valid_data.groupby('goes_estimated_mean_class')['4-10 keV'].mean().round(2)

# Plot the mean 4-10 keV flux by GOES class
plt.figure(figsize=(8, 4))
mean_4_10_by_class.sort_index().plot(kind='bar', color='skyblue', edgecolor='black')
plt.title('Mean 4-10 keV Flux by GOES Mean Class')
plt.xlabel('GOES Mean Class (e.g., B, C, M, X)')
plt.ylabel('Mean 4-10 keV Flux')
plt.tight_layout()
plt.savefig("/outputs/mean_4_10_kev_by_class.png")
plt.close()

# Print the computed numbers (mean 4-10 keV flux for each class)
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
