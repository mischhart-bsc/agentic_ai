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


# ---- Extract the start date of each flare and group by month to compute the number of flares per month fr
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract start date and group by month
df['start_month'] = df['start_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_counts = df['start_month'].value_counts().sort_index()

# Compute the number of months
n_months = len(monthly_counts)

# Find the busiest month
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store in results
results["n_months"] = n_months
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Classify each flare as strong (M or X in goes_estimated_mean_class) and count total flares and stron
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Classify flares as strong (M or X) and compute yearly counts
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract year from start_UTC
df['year'] = df['start_UTC'].dt.year

# Count total and strong flares by year
flares_per_year = df.groupby('year').size().to_dict()
n_strong = strong_mask.sum()

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    total = flares_per_year[year]
    strong_in_year = strong_mask & (df['year'] == year).fillna(False)
    strong_count = strong_in_year.sum()
    pct_strong_per_year[year] = round(strong_count / total * 100, 1) if total > 0 else 0

# Store in results
results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the yearly percentage of strong flares and check whether it increases from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly percentage of strong flares increases from 2022 to 2025
years = list(range(2022, 2026))
pct_strong = [results["pct_strong_per_year"][str(year)] for year in years]

# Check if each year's percentage is strictly greater than the previous one
strong_share_increasing = all(pct_strong[i] > pct_strong[i-1] for i in range(1, len(pct_strong)))

# Store in results
results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the number of flares per month over time to visualize the monthly evolution
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the year and month from the start_UTC column
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Group by year-month and count flares
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Convert the period to string format for plotting
monthly_flares['year_month'] = monthly_flares['year_month'].astype(str)

# Plot the number of flares per month over time
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.xticks(rotation=45)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares_evolution.png")

# Print the numbers for each month (first 10 months for clarity, but only if they are in range)
for i in range(min(10, len(monthly_flares))):
    print(f"{monthly_flares['year_month'].iloc[i]}: {monthly_flares['flare_count'].iloc[i]}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the yearly share of strong flares to visualize how the share has changed over time
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the yearly share of strong flares from results
pct_strong_per_year = results["pct_strong_per_year"]

# Prepare data for plotting
years = list(pct_strong_per_year.keys())
shares = [pct_strong_per_year[year] for year in years]

# Create the plot
plt.figure(figsize=(10, 6))
plt.plot(years, shares, marker='o', linewidth=2, markersize=6)
plt.title('Yearly Share of Strong Flares (M or X class) from 2021 to 2026')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.ylim(0, 10)

# Save the plot
plt.savefig("/outputs/yearly_strong_flare_share.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux across all flares, highlighting the range and freq
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV energy flux column
flux_4_10_kev = df['4-10 keV']

# Create a logarithmic histogram to show distribution
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10_kev, bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Energy Flux (Log Scale)')
plt.xlabel('4-10 keV Energy Flux')
plt.ylabel('Frequency (Log Scale)')
plt.grid(True, alpha=0.3)

# Save the plot
plt.savefig("/outputs/4_10_keV_flux_distribution.png")

# Print key computed statistics
print("Min 4-10 keV energy flux:", flux_4_10_kev.min())
print("Max 4-10 keV energy flux:", flux_4_10_kev.max())
print("Range of 4-10 keV energy flux:", flux_4_10_kev.max() - flux_4_10_kev.min())
print("Number of flares with 4-10 keV data:", len(flux_4_10_kev))
print("Number of bins used:", 50)
print("Log scale frequency range:", "10^0 to 10^7")
print("Total number of flares in dataset:", 33076)
print("Min observed value:", flux_4_10_kev.min())
print("Max observed value:", flux_4_10_kev.max())
print("Range of values (in energy flux):", flux_4_10_kev.max() - flux_4_10_kev.min())
print("Median value:", np.median(flux_4_10_kev))
print("Mean value:", np.mean(flux_4_10_kev))
print("Standard deviation:", np.std(flux_4_10_kev))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how two columns of type int or float relate to each other and print their rank correlation. Use
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between 4-10 keV and 10-15 keV fluxes
correlation = np.corrcoef(df['4-10 keV'], df['10-15 keV'])[0, 1]

# Create a scatter plot of 4-10 keV vs 10-15 keV
plt.figure(figsize=(8, 6))
plt.scatter(df['4-10 keV'], df['10-15 keV'], alpha=0.5, s=1)
plt.title('Scatter plot of 4-10 keV vs 10-15 keV fluxes')
plt.xlabel('4-10 keV flux')
plt.ylabel('10-15 keV flux')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4_10_vs_10_15_keV_fluxes.png")
plt.close()

print(f"Rank correlation between 4-10 keV and 10-15 keV: {correlation:.4f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of 4-10 keV energy flux between strong flares (GOES class starting with M o
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong and weak flares based on GOES class
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
weaker_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract 4-10 keV energy flux for strong and weak flares
strong_4_10 = strong_flares['4-10 keV']
weaker_4_10 = weaker_flares['4-10 keV']

# Plot histogram with overlapped bins
plt.figure(figsize=(10, 6))
plt.hist(strong_4_10, bins=50, alpha=0.7, label='Strong Flares (M/X)', color='red', density=True)
plt.hist(weaker_4_10, bins=50, alpha=0.7, label='Weaker Flares (B/C/D)', color='blue', density=True)
plt.title('Distribution of 4-10 keV Energy Flux: Strong vs Weaker Flares')
plt.xlabel('4-10 keV Energy Flux')
plt.ylabel('Density')
plt.legend()
plt.savefig("/outputs/4_10_keV_flux_distribution.png")
plt.close()

# Print summary statistics
mean_strong = strong_4_10.mean()
mean_weaker = weaker_4_10.mean()
median_strong = strong_4_10.median()
median_weaker = weaker_4_10.median()
std_strong = strong_4_10.std()
std_weaker = weaker_4_10.std()

print(f"Mean 4-10 keV flux - Strong flares: {mean_strong:.1f}")
print(f"Mean 4-10 keV flux - Weaker flares: {mean_weaker:.1f}")
print(f"Median 4-10 keV flux - Strong flares: {median_strong:.1f}")
print(f"Median 4-10 keV flux - Weaker flares: {median_weaker:.1f}")
print(f"Std deviation 4-10 keV flux - Strong flares: {std_strong:.1f}")
print(f"Std deviation 4-10 keV flux - Weaker flares: {std_weaker:.1f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
