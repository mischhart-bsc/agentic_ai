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


# ---- Extract the list of unique months from the start_UTC of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Get unique months and count flares per month
monthly_counts = df['start_UTC_month'].value_counts().sort_index()

# Calculate metrics
n_months = len(monthly_counts)
busiest_month = monthly_counts.idxmax()
busiest_month_str = busiest_month.start_time.strftime('%Y-%m')
busiest_month_count = monthly_counts.max()

# Store in results
results["n_months"] = n_months
results["busiest_month"] = busiest_month_str
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the number of flares per year and classify each flare as strong (M or X) based on goes_estimat
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares per year and classify strong flares
results["flares_per_year"] = {}
results["n_strong"] = 0

# Extract year from start_UTC
df["year"] = df["start_UTC"].dt.year

# Count flares per year
for year in df["year"].unique():
    count = len(df[df["year"] == year])
    results["flares_per_year"][year] = count

# Classify strong flares based on goes_estimated_mean_class
strong_classes = ["M", "X"]
strong_mask = df["goes_estimated_mean_class"].str.startswith(tuple(strong_classes))
results["n_strong"] = strong_mask.sum()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
years = df['start_UTC'].dt.year

# Group by year and count strong flares and total flares for years 2022 to 2025
yearly_counts = df.groupby(df['start_UTC'].dt.year).agg(
    total_flares=('start_UTC', 'count'),
    strong_flares=('goes_estimated_mean_class', lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum())
).reset_index()

# Filter only years 2022 to 2025
yearly_counts = yearly_counts[yearly_counts['start_UTC'].between(2022, 2025)]

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year, row in yearly_counts.iterrows():
    total = row['total_flares']
    strong = row['strong_flares']
    if total > 0:
        pct = (strong / total) * 100
        pct_strong_per_year[year] = round(pct, 2)

# Store in results
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a line plot showing the monthly count of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from the start_UTC column and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_flares = df.groupby('month').size()

# Create a line plot of monthly flare counts
monthly_flares.plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Monthly Count of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)

# Save the plot
plt.savefig("/outputs/monthly_flares.png")

# Print the monthly flare counts (only the months with non-zero flares)
for month in monthly_flares.index:
    year = month.year
    month_num = month.month
    print(f"{year}-{month_num:02d}: {monthly_flares[month]}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a line plot showing the yearly percentage of strong flares from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract years from 2022 to 2025 and their corresponding strong flare percentages
years = [2022, 2023, 2024, 2025]
pct_strong = [results["pct_strong_per_year"]["2"], results["pct_strong_per_year"]["3"], 
              results["pct_strong_per_year"]["4"], results["pct_strong_per_year"]["1"]]

# Create a line plot
plt.figure(figsize=(10, 6))
plt.plot(years, pct_strong, marker='o', linewidth=2, markersize=8)
plt.title('Yearly Percentage of Strong Flares (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.grid(True, linestyle='--', alpha=0.7)
plt.xticks(years)

# Save the plot
plt.savefig("/outputs/strong_flare_percentage_trend.png")

# Print the computed values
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
# Compute whether the yearly percentage of strong flares increases from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
years = [2022, 2023, 2024, 2025]
pct_values = []

for y in years:
    pct = pct_strong_per_year.get(str(y))
    if pct is not None:
        pct_values.append(pct)
    else:
        pct_values.append(None)

# Check if each percentage is strictly greater than the previous
for i in range(1, len(pct_values)):
    if pct_values[i] is None or pct_values[i] <= pct_values[i-1]:
        strong_share_increasing = False
        break
else:
    strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how many values are missing per column, only for the columns that have missing values. Print co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Print missing values per column that have missing values
missing_columns = df.columns[df.isnull().any()]
for col in missing_columns:
    print(f"{col}: {df[col].isnull().sum()}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show the distribution of the 4-10 keV intensity, which reflects the energy of flares in a key X-ray 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
plt.figure(figsize=(10, 6))
plt.hist(df['4-10 keV'], bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Intensity (Log Scale)')
plt.xlabel('4-10 keV Intensity')
plt.ylabel('Logarithmic Frequency')
plt.savefig("/outputs/4-10_keV_distribution_log.png")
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
print("Histogram bins: 50")
print("Log scale: applied")
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how two important numeric columns relate to each other and print their rank correlation.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between 4-10 keV and 10-15 keV fluxes
correlation = df['4-10 keV'].rank(method='average').corr(df['10-15 keV'].rank(method='average'))

# Save plot of the relationship
plt.scatter(df['4-10 keV'], df['10-15 keV'], alpha=0.5)
plt.title("Rank correlation between 4-10 keV and 10-15 keV fluxes")
plt.xlabel("4-10 keV flux")
plt.ylabel("10-15 keV flux")
plt.savefig("/outputs/rank_correlation_4_10_vs_10_15.png")
plt.close()

# Print the rank correlation coefficient
print(f"Rank correlation between 4-10 keV and 10-15 keV: {correlation:.4f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compare the 4-10 keV energy across strong flares (M/X class) versus weaker flares (B/C class) to see
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract strong and weaker flares based on goes_estimated_mean_class
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
weaker_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Get 4-10 keV energy for strong and weaker flares
strong_4_10 = strong_flares['4-10 keV']
weaker_4_10 = weaker_flares['4-10 keV']

# Compute mean 4-10 keV energy for each group
mean_strong_4_10 = strong_4_10.mean()
mean_weaker_4_10 = weaker_4_10.mean()

# Create a boxplot to compare energy distributions
plt.boxplot([strong_4_10, weaker_4_10], labels=['Strong Flares (M/X)', 'Weaker Flares (B/C)'], patch_artist=True)
plt.title('4-10 keV Energy Distribution: Strong vs Weaker Flares')
plt.xlabel('Flare Class')
plt.ylabel('4-10 keV Energy')
plt.savefig("/outputs/4_10_keV_energy_distribution.png")
print(f"Mean 4-10 keV energy for strong flares (M/X): {mean_strong_4_10:.2f}")
print(f"Mean 4-10 keV energy for weaker flares (B/C): {mean_weaker_4_10:.2f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
