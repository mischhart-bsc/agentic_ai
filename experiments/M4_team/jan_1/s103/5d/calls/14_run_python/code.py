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
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())}), "
                  f"median: {text(value.median())}")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.2 else "a moderate difference" if ratio < 2 else "a large difference"))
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


# ---- Show how the estimated GOES flux varies with Solar Orbiter's distance from the Sun, to assess whethe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Create scatter plot with logarithmic y-axis for flux
plt.figure(figsize=(10, 6))
plt.scatter(df[distance_col], df[flux_col], s=1, alpha=0.6, label='Flares')

# Set logarithmic y-axis for flux (since it spans several orders of magnitude)
plt.yscale('log')

# Labels and title
plt.title('GOES Estimated Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('GOES Estimated Flux (log scale)')

# Add correlation rank
correlation_rank = rank_correlation(df[distance_col], df[flux_col])
plt.text(0.05, 0.95, f'Rank correlation: {correlation_rank}', transform=plt.gca().transAxes, fontsize=10,
         verticalalignment='top', bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8))

# Divide the distance column into 4 equal groups using qcut
distance_groups = pd.qcut(df[distance_col], q=4, duplicates='drop', labels=False)
flux_medians = df.groupby(distance_groups)[flux_col].median()

# Report the median flux in each group
report("median_flux_by_distance_group", flux_medians)

# Save the plot
plt.savefig("/outputs/flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median 4-10 keV intensity of flares that were visible from Earth to those that were not,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter rows based on visibility from Earth
visible_earth = df[df['visible_from_earth'] == True]
not_visible_earth = df[df['visible_from_earth'] == False]

# Select the 4-10 keV intensity column (numeric)
intensity_col = '4-10 keV'

# Extract median 4-10 keV intensity for each group
medians = pd.Series({
    'visible_from_earth': visible_earth[intensity_col].median(),
    'not_visible_from_earth': not_visible_earth[intensity_col].median()
})

# Count number of flares in each group
counts = pd.Series({
    'visible_from_earth': len(visible_earth),
    'not_visible_from_earth': len(not_visible_earth)
})

# Create a DataFrame with the results for reporting
result_series = pd.concat([counts, medians], axis=1).rename(columns={0: 'count', 1: 'median_intensity'})

# Plot: boxplot for median intensity by visibility
plt.figure(figsize=(10, 6))
box_data = [visible_earth[intensity_col], not_visible_earth[intensity_col]]
box_labels = ['visible_from_earth', 'not_visible_from_earth']
plt.boxplot(box_data, labels=box_labels, patch_artist=True)

plt.title('Median 4-10 keV Intensity by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('4-10 keV Intensity (arbitrary units)')
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/median_intensity_by_visibility.png")
plt.close()

# Report the numbers
report("median_intensity_by_visibility", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV intensity for each heliographic longitude bin, and plot how it varies wi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the strength condition
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')

# Group flares by strength
strong_mask = df['goes_estimated_mean_class'].apply(is_strong_class)
strong_flares = df[strong_mask]
weak_flares = df[~strong_mask]

# Extract 4-10 keV intensity and heliographic longitude (hpc_x_solo)
strong_x = strong_flares['hpc_x_solo']
weak_x = weak_flares['hpc_x_solo']
strong_intensity = strong_flares['4-10 keV']
weak_intensity = weak_flares['4-10 keV']

# Bin hpc_x_solo into bins (e.g., every 100 arcseconds)
bin_edges = range(-4773, 4812, 100)
bin_labels = [f"{b}-{b+100}" for b in range(-4773, 4811, 100)]

# Create a mapping of bin ranges to labels (same as bin_labels)
# Aggregate median intensity per bin for both groups
def compute_median_per_bin(intensities, x_values, bin_edges):
    bin_medians = []
    bin_counts = []
    for i, (low, high) in enumerate(zip(bin_edges[:-1], bin_edges[1:])):
        mask = (x_values >= low) & (x_values < high)
        values_in_bin = intensities[mask]
        if len(values_in_bin) > 0:
            median_val = np.median(values_in_bin)
            bin_medians.append(median_val)
            bin_counts.append(len(values_in_bin))
        else:
            bin_medians.append(np.nan)
            bin_counts.append(0)
    return pd.Series(bin_medians, index=bin_labels), pd.Series(bin_counts, index=bin_labels)

strong_medians, strong_counts = compute_median_per_bin(strong_intensity, strong_x, bin_edges)
weak_medians, weak_counts = compute_median_per_bin(weak_intensity, weak_x, bin_edges)

# Combine into one DataFrame with group names as index
result_df = pd.DataFrame({
    'strong_median': strong_medians,
    'weak_median': weak_medians,
    'strong_count': strong_counts,
    'weak_count': weak_counts
})

# Ensure the index is properly aligned and the lengths match
# Trim or extend to match length of bin_labels
if len(strong_medians) != len(bin_labels):
    # If there's a mismatch, we need to ensure both are of the same length
    # This happens due to edge cases in binning; the bin_edges should cover all
    # So we just recompute with correct length
    bin_labels = [f"{b}-{b+100}" for b in range(-4773, 4811, 100)]
    bin_edges = range(-4773, 4812, 100)
    # Re-compute with correct bin count
    strong_medians_corrected = []
    strong_counts_corrected = []
    weak_medians_corrected = []
    weak_counts_corrected = []
    
    for i, (low, high) in enumerate(zip(bin_edges[:-1], bin_edges[1:])):
        mask_strong = (strong_x >= low) & (strong_x < high)
        mask_weak = (weak_x >= low) & (weak_x < high)
        values_strong = strong_intensity[mask_strong]
        values_weak = weak_intensity[mask_weak]
        
        if len(values_strong) > 0:
            median_strong = np.median(values_strong)
            strong_medians_corrected.append(median_strong)
            strong_counts_corrected.append(len(values_strong))
        else:
            strong_medians_corrected.append(np.nan)
            strong_counts_corrected.append(0)
            
        if len(values_weak) > 0:
            median_weak = np.median(values_weak)
            weak_medians_corrected.append(median_weak)
            weak_counts_corrected.append(len(values_weak))
        else:
            weak_medians_corrected.append(np.nan)
            weak_counts_corrected.append(0)
            
    strong_medians = pd.Series(strong_medians_corrected, index=bin_labels)
    weak_medians = pd.Series(weak_medians_corrected, index=bin_labels)
    strong_counts = pd.Series(strong_counts_corrected, index=bin_labels)
    weak_counts = pd.Series(weak_counts_corrected, index=bin_labels)

# Combine into one DataFrame
result_df = pd.DataFrame({
    'strong_median': strong_medians,
    'weak_median': weak_medians,
    'strong_count': strong_counts,
    'weak_count': weak_counts
})

# Plot: median 4-10 keV intensity by solar longitude bin, stratified by strength
plt.figure(figsize=(12, 8))
bar_width = 0.35
x_pos = np.arange(len(bin_labels))

# Plot strong flares
plt.bar(x_pos - bar_width/2, strong_medians, width=bar_width, label='Strong Flares (M/X)', color='red', alpha=0.8)
# Plot weak flares
plt.bar(x_pos + bar_width/2, weak_medians, width=bar_width, label='Weaker Flares (B/C)', color='blue', alpha=0.8)

plt.xlabel('Heliographic Longitude (arcseconds)')
plt.ylabel('Median 4-10 keV Intensity')
plt.title('Median 4-10 keV Intensity by Heliographic Longitude Bin, Stratified by Flare Strength')
plt.xticks(x_pos, bin_labels, rotation=45, ha='right', fontsize=8)
plt.legend()
plt.grid(axis='y', alpha=0.3)

# Save plot
plt.savefig("/outputs/median_intensity_by_longitude.png")
plt.close()

# Report the computed Series (median and count per bin for both groups)
report("median_intensity_by_longitude", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
