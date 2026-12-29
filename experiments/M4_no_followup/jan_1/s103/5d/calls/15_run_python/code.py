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


def rank_correlation(x, y):
    """Spearman rank correlation of two numeric columns; rows with a missing value are left out."""
    both = pd.DataFrame({"x": np.asarray(x, dtype=float), "y": np.asarray(y, dtype=float)}).dropna()
    return float(both["x"].corr(both["y"], method="spearman"))


def report(name, value):
    """Reports a computed value: number, Series or DataFrame. Tables also get their largest and smallest entry."""
    def text(v):
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.number)):
            return str(v)
        return f"{v:,.0f}".replace(",", "") if abs(v) >= 1000 or float(v).is_integer() else f"{v:.4g}"

    if isinstance(value, dict):
        value = pd.Series(value)
    if isinstance(value, pd.DataFrame):
        labels = [c for c in value.columns if not pd.api.types.is_numeric_dtype(value[c]) or value[c].dtype == bool]
        if labels and isinstance(value.index, pd.RangeIndex) and value[labels[0]].is_unique:
            value = value.set_index(labels[0])  # the group names after reset_index()
        value = value.select_dtypes("number")
        if value.shape[1] > 6:
            print(f"{name}: table with {len(value)} rows and {value.shape[1]} columns, too large to report")
            return
        for col in value.columns:
            report(f"{name}, {col}" if value.shape[1] > 1 else name, value[col])
    elif isinstance(value, pd.Series):
        if not pd.api.types.is_numeric_dtype(value) or value.dropna().empty:
            return
        if value.name in DATA.columns and len(value) > 1 and value.index.isin(DATA.index).all() \
                and (DATA.loc[value.index, value.name].to_numpy() == value.to_numpy()).mean() > 0.9:
            return                              # rows of the data as they are, nothing computed
        shown = value if len(value) <= 15 else value.head(0)
        print(f"{name} ({len(value)} entries):" + "".join(f"\n  {text(i)}: {text(v)}" for i, v in shown.items()))
        if len({str(i).lower() for i in value.index} & {"count", "mean", "std", "min", "max", "median", "25%", "50%", "75%"}) >= 2:
            return                              # describe(): its entries are different measures, not groups to compare
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())})")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.05 else "a small difference" if ratio < 1.5 else "a moderate difference" if ratio < 2 else "a large difference"))
    elif isinstance(value, (int, float, np.number, np.bool_)):
        size = abs(value)
        meaning = "" if "corr" not in name.lower() or not size <= 1 else (
            " (no relationship)" if size < 0.1 else " (weak relationship)" if size < 0.3 else
            " (moderate relationship)" if size < 0.6 else " (strong relationship)")
        print(f"{name}: {text(value)}{meaning}")


def _show_new(space, old):
    """Nothing was reported: shows the small tables and numbers this cell has computed."""
    new = [(k, v) for k, v in space.items() if not k.startswith("_") and k not in ("df", "results") and old.get(k) != id(v)]
    tables = [(k, v) for k, v in new if isinstance(v, (pd.Series, pd.DataFrame)) and 1 < len(v) <= 30]
    numbers = [(k, v) for k, v in new if isinstance(v, (int, float, np.number)) and not isinstance(v, bool)]
    for k, v in tables[-3:] + numbers[-6:]:
        report(k.replace("_", " "), v)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Count the flares per calendar month (by `start_UTC`) and find the busiest month.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the start_UTC column and convert to calendar month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Create a series of months from start_UTC
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM format
flares_per_month_dict = {str(period): count for period, count in flares_per_month.items()}

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=lambda x: flares_per_month[x])
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month_dict
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_count = df.groupby('year').size()
results["flares_per_year"] = yearly_count.to_dict()

# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares per year
strong_yearly = strong_flares.groupby('year').size()
results["n_strong"] = strong_yearly.sum()

# Calculate percentage of strong flares per year
for year in yearly_count.index:
    total_count = yearly_count.loc[year]
    strong_count = strong_yearly.get(year, 0)
    results["pct_strong_per_year"][year] = (strong_count / total_count) * 100 if total_count > 0 else 0

# Report the computed values
report("flares_per_year", results["flares_per_year"])
report("n_strong", results["n_strong"])
report("pct_strong_per_year", results["pct_strong_per_year"])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = True
years = list(results["pct_strong_per_year"].keys())
pct_values = list(results["pct_strong_per_year"].values())
for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i-1]:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/flares_per_month_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare strength classes (M/X vs. weaker) and show how the median 4-10 keV
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by is_strong and month (extract month from start_UTC)
df['month'] = df['start_UTC'].dt.to_period('M')

# Filter only the period from Feb 2021 to Feb 2026
df_filtered = df[df['start_UTC'].dt.year >= 2021]

# Compute median 4-10 keV count rate for each group per month
grouped = df_filtered.groupby(['is_strong', 'month'])['4-10 keV'].median().reset_index()

# Pivot to have one row per group and month
pivot = grouped.pivot_table(index='month', columns='is_strong', values='4-10 keV', aggfunc='median').fillna(0)

# Create a Series with group names as index and median values
median_4_10_kev = pivot.stack().to_frame(name='median_4_10_keV').reset_index()
median_4_10_kev['group'] = median_4_10_kev['is_strong'].map({False: 'Weaker', True: 'Strong'})

# Create the plot
plt.figure(figsize=(12, 6))
ax = pivot.plot(kind='bar', figsize=(14, 6), width=0.8, edgecolor='black', alpha=0.9)
plt.title('Median 4-10 keV Count Rate by Flare Strength Class Over Time')
plt.xlabel('Month')
plt.ylabel('Median 4-10 keV Count Rate')
plt.xticks(rotation=45)
plt.grid(axis='y', alpha=0.3)

# Add the median values on top of bars
for i, (month, row) in enumerate(pivot.iterrows()):
    for j, (group, value) in enumerate(row.items()):
        if value != 0:
            ax.text(i + 0.1, value + 50, f'{value}', ha='center', va='bottom', fontsize=9, color='black')

plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_strength_class.png")
plt.close()

# Report the distribution of flare strength classes and median values
report("median_4_10_kev_by_strength_class", median_4_10_kev[['group', 'median_4_10_keV']])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average GOES class by heliographic longitude bin to identify if strong flares are more like
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define longitude bins (from -180 to 180 degrees, 10-degree bins)
lon_bins = np.arange(-180, 181, 10)

# Function to check if a class is strong (starts with M or X)
def is_strong_class(cls):
    return cls.strip().startswith('M') or cls.strip().startswith('X')

# Filter flares: strong and non-strong
strong_flares = df[df['goes_estimated_mean_class'].apply(is_strong_class)]
non_strong_flares = df[~df['goes_estimated_mean_class'].apply(is_strong_class)]

# Function to compute count and median class number per longitude bin
def compute_by_lon_bin(group_data, group_name):
    # Filter valid data with hgs_lon and non-NaN
    valid_data = group_data.dropna(subset=['hgs_lon'])
    valid_data = valid_data[(valid_data['hgs_lon'] >= -180) & (valid_data['hgs_lon'] <= 180)]
    
    # If no valid data, return empty series
    if valid_data.empty:
        return pd.Series([0] * len(lon_bins), index=range(len(lon_bins))), pd.Series([0] * len(lon_bins), index=range(len(lon_bins)))
    
    # Bin hgs_lon
    binned = np.digitize(valid_data['hgs_lon'], bins=lon_bins)
    binned = binned.astype(int)
    
    # Extract numeric part from class (e.g., 'M1' -> 1, 'X5' -> 5)
    # Use str.extract to get digits, default to 0 if no digits
    valid_data['class_num'] = valid_data['goes_estimated_mean_class'].str.extract(r'(\d+)').fillna(0).astype(float)
    
    # Group by bin and aggregate: count and median of class_num
    grouped = valid_data.groupby(binned).agg({
        'goes_estimated_mean_class': 'count',
        'class_num': 'median'
    }).reset_index()
    
    # Reindex to match all bins (from 0 to 59)
    grouped = grouped.reindex(range(len(lon_bins)), fill_value=np.nan)
    
    # Extract count and median class_num as Series
    count_series = grouped['goes_estimated_mean_class'].fillna(0).astype(int)
    median_series = grouped['class_num'].fillna(0)
    
    return pd.Series(count_series, index=range(len(lon_bins))), pd.Series(median_series, index=range(len(lon_bins)))

# Compute for each group
count_strong, median_strong = compute_by_lon_bin(strong_flares, "strong")
count_non_strong, median_non_strong = compute_by_lon_bin(non_strong_flares, "non-strong")

# Create plot
fig, ax = plt.subplots(figsize=(12, 6))

# Plot counts for both groups
ax.bar(range(len(lon_bins)), count_strong, label="Strong Flares", alpha=0.7, color='red', edgecolor='black')
ax.bar(range(len(lon_bins)), count_non_strong, label="Non-Strong Flares", alpha=0.7, color='blue', hatch='//', edgecolor='black')

ax.set_title("Average GOES Class by Heliographic Longitude Bin")
ax.set_xlabel("Heliographic Longitude Bin (degrees)")
ax.set_ylabel("Count of Flares")
ax.set_xticks(range(len(lon_bins)))
ax.set_xticklabels([f"{(i*10)-180}°" for i in range(len(lon_bins))])
ax.legend()

# Ensure visible scale
max_count = max(max(count_strong), max(count_non_strong))
ax.set_ylim(0, max_count * 1.1)

plt.savefig("/outputs/flare_goest_class_by_lon_bin.png")
plt.close()

# Report the numbers: count and median class num per bin, with clear group labels
report("flare_goest_class_by_lon_bin_count", pd.Series(count_strong, index=range(len(lon_bins))))
report("flare_goest_class_by_lon_bin_median", pd.Series(median_strong, index=range(len(lon_bins))))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the estimated GOES flux varies with Solar Orbiter's distance from the Sun, to assess whethe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select numeric columns: goes_estimated_mean_flux and solo_position_AU_distance
flux = df['goes_estimated_mean_flux']
distance = df['solo_position_AU_distance']

# Ensure we only use valid numeric values
mask = (flux > 0) & (distance > 0)
flux = flux[mask]
distance = distance[mask]

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label="Flares")

# Use logarithmic scale for flux (spans several orders of magnitude)
plt.xscale('linear')
plt.yscale('log')

# Add title and labels
plt.title('Estimated GOES Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (log scale)')

# Compute rank correlation
rank_corr = rank_correlation(distance, flux)

# Split distance into 4 equal groups (quartiles) and get median flux in each
distance_quartiles = pd.qcut(distance, q=4, duplicates='drop')
median_flux_by_group = flux.groupby(distance_quartiles).median()

# Report the computed values
report("rank_correlation_goestix_flux_distance", rank_corr)
report("median_flux_by_distance_quartile", median_flux_by_group)

# Save the plot
plt.savefig("/outputs/goes_flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
