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


# ---- Extract the list of unique months from the start_UTC column to determine the number of months and id
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC and compute the required metrics
months = df['start_UTC'].dt.to_period('M').dropna().unique()
n_months = len(months)
month_counts = df.groupby(df['start_UTC'].dt.to_period('M')).size()
busiest_month = month_counts.idxmax()
busiest_month_count = month_counts.max()

# Convert the busiest month to string format "YYYY-MM"
busiest_month_str = busiest_month.start_time.strftime('%Y-%m') if isinstance(busiest_month, pd.Period) else str(busiest_month)

# Store result in results dictionary
results["n_months"] = n_months
results["busiest_month"] = busiest_month_str
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the total number of flares and classify each flare as strong (M or X in goes_estimated_mean_cl
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count total flares per year and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_counts = df.groupby('year').size()
results["flares_per_year"] = yearly_counts.to_dict()

# Classify strong flares (M or X in goes_estimated_mean_class)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Total strong flares
results["n_strong"] = len(strong_flares)

# Calculate share of strong flares per year
for year in results["flares_per_year"]:
    year_flares = df[df['year'] == year]
    strong_in_year = strong_flares[strong_flares['year'] == year]
    if len(year_flares) > 0:
        share = len(strong_in_year) / len(year_flares)
        results["pct_strong_per_year"][year] = round(share * 100, 2)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Determine whether the yearly percentage of strong flares increases from 2022 to 2025 by comparing co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly percentage of strong flares increases from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]
years = ["2022", "2023", "2024", "2025"]

# Compare consecutive years: 2022->2023, 2023->2024, 2024->2025
for i in range(len(years) - 1):
    current_year = years[i]
    next_year = years[i + 1]
    if pct_strong_per_year[current_year] < pct_strong_per_year[next_year]:
        strong_share_increasing = True
    else:
        strong_share_increasing = False
        break

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a plot showing the monthly number of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create a plot of monthly flare counts from February 2021 to February 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()

plt.savefig("/outputs/monthly_flare_counts.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a plot showing the share of strong flares (M or X) across each year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the share of strong flares per year from 2022 to 2025
years = [2022, 2023, 2024, 2025]
shares = [results["pct_strong_per_year"][str(year)] for year in years]

# Create the plot
plt.figure(figsize=(10, 6))
plt.plot(years, shares, marker='o', linewidth=2, markersize=8)
plt.title('Share of Strong Flares (M or X) by Year from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.ylim(0, 10)

# Save the plot
plt.savefig("/outputs/share_strong_flares_2022_2025.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how many values are missing per column, only for the columns that have missing values. Print co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Print missing values per column only for columns with missing values
missing_per_column = df.isnull().sum()
missing_columns = missing_per_column[missing_per_column > 0]
for column in missing_columns.index:
    print(f"{column}: {missing_columns[column]}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux, which is a key indicator of flare intensity, usin
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV energy flux column and create a logarithmic histogram
flux_4_10 = df['4-10 keV']

# Create histogram with logarithmic scale
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10, bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Energy Flux (Log Scale)')
plt.xlabel('Energy Flux (4-10 keV)')
plt.ylabel('Logarithmic Frequency')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/flux_4_10_keV_log_distribution.png")
plt.close()

# Print key statistics for the distribution
print(f"Min 4-10 keV flux: {flux_4_10.min():.2e}")
print(f"Max 4-10 keV flux: {flux_4_10.max():.2e}")
print(f"Mean 4-10 keV flux: {flux_4_10.mean():.2e}")
print(f"Median 4-10 keV flux: {flux_4_10.median():.2e}")
print(f"Std 4-10 keV flux: {flux_4_10.std():.2e}")
print(f"Count of flares: {len(flux_4_10)}")
print(f"Skewness: {flux_4_10.skew():.2f}")
print(f"Kurtosis: {flux_4_10.kurtosis():.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how two important numeric columns relate to each other and print their rank correlation.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between 4-10 keV and 10-15 keV fluxes
correlation = df['4-10 keV'].corr(df['10-15 keV'], method='spearman')

# Create a plot of the two columns
plt.scatter(df['4-10 keV'], df['10-15 keV'], alpha=0.5)
plt.title('Scatter plot of 4-10 keV vs 10-15 keV fluxes')
plt.xlabel('4-10 keV flux')
plt.ylabel('10-15 keV flux')
plt.savefig("/outputs/fluxes_spearman.png")
plt.close()

# Print the rank correlation value
print(f"Rank correlation between 4-10 keV and 10-15 keV: {correlation:.4f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compare the 4-10 keV energy flux between strong flares (M or X class) and weaker flares (C or lower)
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract strong and weaker flares based on goes_estimated_mean_class
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
weaker_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Compute mean 4-10 keV energy flux for each group
mean_4_10_strong = strong_flares['4-10 keV'].mean()
mean_4_10_weaker = weaker_flares['4-10 keV'].mean()

# Compare the means
difference = mean_4_10_strong - mean_4_10_weaker

# Plot comparison
plt.figure(figsize=(8, 6))
plt.bar(['Strong Flares (M/X)', 'Weaker Flares (C or lower)'], [mean_4_10_strong, mean_4_10_weaker], color=['red', 'blue'])
plt.title('Mean 4-10 keV Energy Flux: Strong vs Weaker Flares')
plt.xlabel('Flare Strength Category')
plt.ylabel('Mean 4-10 keV Energy Flux')
plt.ylim(0, max(mean_4_10_strong, mean_4_10_weaker) * 1.2)
plt.savefig("/outputs/mean_4_10_keV_flux_comparison.png")
print(f"Mean 4-10 keV flux for strong flares (M/X): {mean_4_10_strong:.2f}")
print(f"Mean 4-10 keV flux for weaker flares (C or lower): {mean_4_10_weaker:.2f}")
print(f"Difference in mean 4-10 keV flux: {difference:.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
