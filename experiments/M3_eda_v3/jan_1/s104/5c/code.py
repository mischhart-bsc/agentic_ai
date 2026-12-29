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


# ---- Extract the list of unique months from the start_UTC of flares from February 2021 to February 2026, 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC and count flares per month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
months = df['start_UTC'].dt.to_period('M')
month_counts = months.value_counts().to_dict()

# Get number of months
n_months = len(month_counts)

# Find busiest month and its count
busiest_month = None
busiest_month_count = 0
for month, count in month_counts.items():
    if count > busiest_month_count:
        busiest_month_count = count
        busiest_month = str(month)

# Store result in results
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Group flares by year and count the total number of flares and the number of strong flares (those wit
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df.groupby(df["start_UTC"].dt.year).size().to_dict()
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
results["n_strong"] = len(strong_flares)
results["pct_strong_per_year"] = df.groupby(df["start_UTC"].dt.year).apply(
    lambda x: (x[x["goes_estimated_mean_class"].str.startswith(("M", "X"))].shape[0] / x.shape[0]) * 100
).to_dict()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Check whether the yearly percentage of strong flares increases from 2022 to 2025 by comparing consec
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check whether the yearly percentage of strong flares increases from 2022 to 2025
years = ["2022", "2023", "2024", "2025"]
pct_strong = [results["pct_strong_per_year"][year] for year in years]

# Check if each consecutive year's percentage is strictly greater than the previous
strong_share_increasing = True
for i in range(1, len(pct_strong)):
    if pct_strong[i] <= pct_strong[i-1]:
        strong_share_increasing = False
        break

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the number of flares per month over the period from February 2021 to February 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create a plot of flares per month from February 2021 to February 2026
df['year_month'] = df['start_UTC'].dt.to_period('M')
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Convert period to string for plotting
monthly_flares['year_month'] = monthly_flares['year_month'].astype(str)

# Plot the number of flares per month
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flare_count.png")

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


# ---- Create a plot showing the yearly percentage of strong flares from 2021 to 2026.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the yearly percentage of strong flares from results
pct_strong_per_year = results["pct_strong_per_year"]

# Create the plot
plt.figure(figsize=(10, 6))
years = list(pct_strong_per_year.keys())
values = list(pct_strong_per_year.values())
plt.plot(years, values, marker='o', linestyle='-', color='blue')

# Set title and labels
plt.title("Yearly Percentage of Strong Flares (2021–2026)")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares (%)")

# Save the plot
plt.savefig("/outputs/yearly_strong_flare_percentage.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of the 4-10 keV flux, which is a key indicator of flare intensity, using a log
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV flux column and create a logarithmic histogram
flux_4_10 = df['4-10 keV']

# Create histogram with logarithmic scale
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10, bins=100, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Flux (Log Scale)')
plt.xlabel('4-10 keV Flux (intensity)')
plt.ylabel('Logarithmic Frequency')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4-10_keV_flux_distribution_log.png")
plt.close()

# Print summary statistics
print(f"Min 4-10 keV flux: {flux_4_10.min():.2e}")
print(f"Max 4-10 keV flux: {flux_4_10.max():.2e}")
print(f"Mean 4-10 keV flux: {flux_4_10.mean():.2e}")
print(f"Median 4-10 keV flux: {flux_4_10.median():.2e}")
print(f"Standard deviation: {flux_4_10.std():.2e}")
print(f"Skewness: {flux_4_10.skew():.2f}")
print(f"Kurtosis: {flux_4_10.kurtosis():.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how two columns of type int or float relate to each other and print their rank correlation. Use
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np
from scipy.stats import spearmanr
import matplotlib.pyplot as plt

# Select two integer or float columns that are meaningful and relate to flare intensity or properties
# Using 4-10 keV and 10-15 keV as they are both intensity measures in keV bands
col1 = df['4-10 keV']
col2 = df['10-15 keV']

# Compute rank correlation (Spearman's rho)
corr, p_value = spearmanr(col1, col2)

# Create a scatter plot to visualize the relationship
plt.figure(figsize=(8, 6))
plt.scatter(col1, col2, alpha=0.5, s=1)
plt.title("Scatter plot of 4-10 keV vs 10-15 keV")
plt.xlabel("4-10 keV (intensity)")
plt.ylabel("10-15 keV (intensity)")
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4_10_vs_10_15_keV_scatter.png")
plt.close()

# Print the rank correlation and rounded p-value
print(f"Rank correlation between 4-10 keV and 10-15 keV: {corr:.4f}")
print(f"P-value: {p_value:.4f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median 4-10 keV flux across different GOES classes to identify how flare intensity varie
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Filter data to only strong flares (GOES class starts with M or X)
df_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Group by GOES class and compute median 4-10 keV flux
median_flux_by_class = df_strong.groupby('goes_estimated_mean_class')['4-10 keV'].median()

# Sort by class (alphabetically)
median_flux_by_class = median_flux_by_class.sort_index()

# Create plot
plt.figure(figsize=(10, 6))
median_flux_by_class.plot(kind='bar', color='skyblue', edgecolor='black')
plt.title('Median 4-10 keV Flux by GOES Class (Strong Flares Only)')
plt.xlabel('GOES Class')
plt.ylabel('Median 4-10 keV Flux')
plt.xticks(rotation=45)
plt.tight_layout()

# Save plot
plt.savefig("/outputs/median_flux_by_goes_class.png")

# Print results (only numbers, at most 20 lines)
print("Median 4-10 keV flux by GOES class (strong flares):")
for class_val in median_flux_by_class.index:
    print(f"{class_val}: {median_flux_by_class[class_val]:.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
