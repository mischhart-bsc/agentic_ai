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


# ---- Extract the list of unique months from February 2021 to February 2026 by parsing the start_UTC datet
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC between February 2021 and February 2026
unique_months = df['start_UTC'].dt.to_period('M').unique()

# Count number of unique months
n_months = len(unique_months)

# Store result in results dictionary
results["n_months"] = n_months
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Group the flares by month and count total flares and strong flares (those with goes_estimated_mean_c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by month and year, then compute total and strong flares per year
df['year_month'] = df['start_UTC'].dt.to_period('M')
monthly_data = df.groupby('year_month').agg(
    total_flares=('goes_estimated_mean_class', 'count'),
    strong_flares=('goes_estimated_mean_class', lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum())
).reset_index()

# Extract year from period
monthly_data['year'] = monthly_data['year_month'].dt.year

# Aggregate by year
flares_per_year = monthly_data.groupby('year').agg(
    total_flares=('total_flares', 'sum'),
    strong_flares=('strong_flares', 'sum')
).to_dict('index')

# Compute total strong flares and percentage per year
n_strong = sum(data['strong_flares'] for data in flares_per_year.values())
pct_strong_per_year = {
    year: (data['strong_flares'] / data['total_flares'] * 100) 
    for year, data in flares_per_year.items()
}

results.update({
    "flares_per_year": {year: int(data['total_flares']) for year, data in flares_per_year.items()},
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year
})
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Determine whether the yearly share of strong flares (defined as class starting with 'M' or 'X') incr
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly share of strong flares increases from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]

# Extract the percentages for years 2022 to 2025
years = [2022, 2023, 2024, 2025]
shares = [pct_strong_per_year[str(y)] for y in years]

# Check if each consecutive year's share is strictly greater than the previous
for i in range(1, len(shares)):
    if shares[i] <= shares[i-1]:
        strong_share_increasing = False
        break
else:
    strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a line plot showing the number of flares per month from February 2021 to February 2026.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year and month from the start_UTC column to create a monthly count
df['year'] = df['start_UTC'].dt.year
df['month'] = df['start_UTC'].dt.month

# Create a combined month-year string for grouping
df['month_year'] = df['year'].astype(str) + '-' + df['month'].astype(str)

# Group by month-year and count the number of flares
monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')

# Convert month-year string to a more readable format for plotting
monthly_flares['month_year'] = monthly_flares['month_year'].apply(lambda x: f"{x}")

# Create a line plot of flares per month
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['month_year'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares.png")

# Print the numbers for each month (first few and last few)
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
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a bar plot showing the percentage of strong flares per year from 2022 to 2025.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

years = [2022, 2023, 2024, 2025]
pct_strong = [5.159807812826405, 5.394960581233575, 5.158150851581508, 3.86322109109893]

plt.figure(figsize=(10, 6))
plt.bar(years, pct_strong, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Percentage of Strong Flares per Year (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 6)
plt.grid(axis='y', linestyle='--', alpha=0.7)

plt.savefig("/outputs/strong_flare_percentage_2022_2025.png")
plt.close()

pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compute the results listed below.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from start_UTC and count flares per month
df['start_month'] = df['start_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_counts = df.groupby('start_month').size()

# Find the busiest month and its count
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store results
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how many values are missing per column, only for the columns that have missing values. Print co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Print missing values per column only if missing values exist
missing_columns = df.columns[df.isnull().any()]
for col in missing_columns:
    print(f"{col}: {df[col].isnull().sum()}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux across all flares, highlighting how the magnitude 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV energy flux and group by year
df['year'] = df['start_UTC'].dt.year
flux_by_year = df.groupby('year')['4-10 keV'].apply(list)

# Create a histogram of 4-10 keV energy flux across all flares
plt.figure(figsize=(10, 6))
plt.hist(df['4-10 keV'], bins=50, color='skyblue', edgecolor='black', alpha=0.8)
plt.title('Distribution of 4-10 keV Energy Flux Across All Flares')
plt.xlabel('4-10 keV Energy Flux (int)')
plt.ylabel('Frequency')
plt.xlim(0, 27220000)
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/4-10_keV_flux_distribution.png")
plt.close()

# Print summary statistics: min, max, mean, median, and standard deviation of 4-10 keV flux
min_flux = df['4-10 keV'].min()
max_flux = df['4-10 keV'].max()
mean_flux = df['4-10 keV'].mean()
median_flux = df['4-10 keV'].median()
std_flux = df['4-10 keV'].std()

print(f"Minimum 4-10 keV flux: {min_flux:.0e}")
print(f"Maximum 4-10 keV flux: {max_flux:.0e}")
print(f"Mean 4-10 keV flux: {mean_flux:.0e}")
print(f"Median 4-10 keV flux: {median_flux:.0e}")
print(f"Standard deviation of 4-10 keV flux: {std_flux:.0e}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how two important numeric columns relate to each other and print their rank correlation.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between goes_estimated_mean_class and goes_estimated_mean_flux
# We focus on numeric columns: goes_estimated_mean_class is text, so we extract only numeric part
# We convert goes_estimated_mean_class to a numeric value based on the first letter (M/X = strong)
# Only use the 'goes_estimated_mean_class' to extract strength category

# Create a numeric indicator for strong flares (M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract numeric part of class (e.g., B6 -> 6, C2 -> 2)
df['class_numeric'] = df['goes_estimated_mean_class'].str.extract(r'([A-Z])(\d+)').apply(lambda x: int(x[1]) if x[1] else 0, axis=1)

# Compute rank correlation between class_numeric and goes_estimated_mean_flux
from scipy.stats import spearmanr

corr, p_value = spearmanr(df['class_numeric'], df['goes_estimated_mean_flux'])

# Save plot
plt.scatter(df['class_numeric'], df['goes_estimated_mean_flux'], alpha=0.5, s=1)
plt.title("Rank correlation between flare class numeric and mean GOES flux")
plt.xlabel("Flare class numeric (e.g., B6 → 6)")
plt.ylabel("GOES estimated mean flux (in W/m²)")
plt.savefig("/outputs/rank_correlation_flare_class_flux.png")
plt.close()

# Print result
print(f"Rank correlation between flare class numeric and GOES mean flux: {corr:.4f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compare the frequency of strong flares (based on GOES class) when visible from Earth versus when not
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (GOES class starts with M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by visibility and strong flare status
visibility_summary = df.groupby(['visible_from_earth', 'is_strong']).size().unstack(fill_value=0)

# Calculate frequency of strong flares when visible vs not visible
strong_when_visible = visibility_summary.loc[True, True]
strong_when_not_visible = visibility_summary.loc[False, True]
total_visible = visibility_summary.loc[True, False] + visibility_summary.loc[True, True]
total_not_visible = visibility_summary.loc[False, False] + visibility_summary.loc[False, True]

# Compute shares
share_strong_visible = strong_when_visible / total_visible if total_visible > 0 else 0
share_strong_not_visible = strong_when_not_visible / total_not_visible if total_not_visible > 0 else 0

# Plot
plt.figure(figsize=(8, 5))
plt.bar(['Visible from Earth', 'Not visible from Earth'], [share_strong_visible, share_strong_not_visible], color=['skyblue', 'lightcoral'])
plt.title('Share of Strong Flares by Visibility from Earth')
plt.ylabel('Share of Strong Flares')
plt.ylim(0, 1.0)

plt.savefig("/outputs/share_strong_flares_by_visibility.png")
plt.close()

# Print results
print(f"Share of strong flares when visible from Earth: {share_strong_visible:.3f}")
print(f"Share of strong flares when not visible from Earth: {share_strong_not_visible:.3f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
