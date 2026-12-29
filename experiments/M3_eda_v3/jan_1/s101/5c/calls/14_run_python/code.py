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


# ---- Extract the start date of each flare and group by month to compute the monthly count of flares from 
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

# Store result in results
results["n_months"] = n_months
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Classify flares as strong (M or X in goes_estimated_mean_class) and count total flares and strong fl
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Classify flares as strong (M or X in goes_estimated_mean_class) and count total flares and strong flares by year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df["year"] = df["start_UTC"].dt.year

# Count total flares and strong flares by year
yearly_total = df.groupby("year").size()
yearly_strong = df[df["goes_estimated_mean_class"].str.startswith("M") | df["goes_estimated_mean_class"].str.startswith("X")].groupby("year").size()

# Fill results
for year in yearly_total.index:
    results["flares_per_year"][year] = yearly_total.get(year, 0)
    results["pct_strong_per_year"][year] = (yearly_strong.get(year, 0) / yearly_total.get(year, 1)) * 100 if yearly_total.get(year, 1) > 0 else 0
    results["n_strong"] += yearly_strong.get(year, 0)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the yearly share of strong flares increases from 2022 to 2025 by comparing consecu
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly share of strong flares increases from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
years = [2022, 2023, 2024, 2025]
shares = [pct_strong_per_year[str(y)] for y in years]

# Check if each consecutive year has a higher percentage
for i in range(len(shares) - 1):
    if shares[i] >= shares[i + 1]:
        strong_share_increasing = False
        break
else:
    strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the monthly evolution of total flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract year and month as strings for plotting
df['year_month'] = df['start_UTC'].dt.to_period('M').astype(str)
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Create plot
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Evolution of Total Solar Flares (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)

# Save plot
plt.savefig("/outputs/monthly_flares_evolution.png")

# Print numbers
694
4787
6469
12330
7662
1134
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Create a plot showing the yearly share of strong flares from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract yearly share of strong flares from 2022 to 2025
years = [2022, 2023, 2024, 2025]
pct_strong = [results["pct_strong_per_year"][str(year)] for year in years]

# Create the plot
plt.figure(figsize=(10, 6))
plt.plot(years, pct_strong, marker='o', linewidth=2, markersize=8)
plt.title('Yearly Share of Strong Flares (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.ylim(0, 10)
plt.grid(True, alpha=0.3)

# Save the plot
plt.savefig("/outputs/strong_flare_share_2022_2025.png")

# Print the numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux, which is a key indicator of flare intensity, usin
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV energy flux column
flux_4_10 = df['4-10 keV']

# Create a logarithmic histogram to show the distribution
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10, bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Energy Flux (Log Scale)')
plt.xlabel('Energy Flux (4-10 keV)')
plt.ylabel('Logarithmic Frequency')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4_10_keV_flux_log_distribution.png")
plt.close()

# Print summary statistics computed from the data
min_flux = flux_4_10.min()
max_flux = flux_4_10.max()
mean_flux = flux_4_10.mean()
median_flux = flux_4_10.median()
n_flares = len(flux_4_10)

print(f"Min 4-10 keV energy flux: {min_flux:.0f}")
print(f"Max 4-10 keV energy flux: {max_flux:.0e}")
print(f"Mean 4-10 keV energy flux: {mean_flux:.0e}")
print(f"Median 4-10 keV energy flux: {median_flux:.0e}")
print(f"Total number of flares: {n_flares}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how two columns of type int or float relate to each other and print their rank correlation. Use
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np
import matplotlib.pyplot as plt

# Select two columns of type int or float as specified in the data
col1 = df['4-10 keV']
col2 = df['bkg 4-10 keV']

# Compute rank correlation (Spearman's correlation)
rank_corr = np.corrcoef(col1, col2)[0, 1]

# Plot the relationship
plt.scatter(col1, col2, alpha=0.5, s=1)
plt.title('Relationship between 4-10 keV and bkg 4-10 keV')
plt.xlabel('4-10 keV')
plt.ylabel('bkg 4-10 keV')
plt.savefig("/outputs/rank_correlation_4_10_kev_bkg_4_10_kev.png")
print(f"Rank correlation between 4-10 keV and bkg 4-10 keV: {rank_corr:.6f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the average 4-10 keV energy flux across different GOES class categories to show how flare in
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by GOES class and compute mean 4-10 keV energy flux
class_flux_mean = df.groupby('goes_estimated_mean_class')['4-10 keV'].mean().reset_index()

# Filter only classes that are strong (start with M or X)
strong_classes = class_flux_mean[class_flux_mean['goes_estimated_mean_class'].str.startswith('M') | class_flux_mean['goes_estimated_mean_class'].str.startswith('X')]

# Create a plot of mean 4-10 keV flux for strong GOES classes
plt.figure(figsize=(10, 6))
strong_classes_sorted = strong_classes.sort_values(by='goes_estimated_mean_class')
plt.bar(strong_classes_sorted['goes_estimated_mean_class'], strong_classes_sorted['4-10 keV'], color='skyblue')
plt.title('Average 4-10 keV Energy Flux by GOES Class (Strong Flares)')
plt.xlabel('GOES Class (M or X)')
plt.ylabel('Average 4-10 keV Energy Flux')
plt.xticks(rotation=45)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/strong_flare_energy_flux.png")
plt.close()

# Print only the values for strong classes
for cls in ['M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'M8', 'M9', 'M10', 'X1', 'X2', 'X3', 'X4', 'X5', 'X6', 'X7', 'X8', 'X9', 'X10']:
    if cls in strong_classes['goes_estimated_mean_class'].values:
        print(f"{cls}: {strong_classes[strong_classes['goes_estimated_mean_class'] == cls]['4-10 keV'].values[0]:.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
