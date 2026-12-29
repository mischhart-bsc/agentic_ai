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
# Extract the month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_counts
results["n_months"] = len(flare_counts)
results["busiest_month"] = max(flare_counts, key=flare_counts.get)
results["busiest_month_count"] = flare_counts[results["busiest_month"]]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

years = df["start_UTC"].dt.year.unique()
for year in years:
    year_mask = df["start_UTC"].dt.year == year
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
    strong_mask = (df["goes_estimated_mean_class"].str.startswith('M')) | (df["goes_estimated_mean_class"].str.startswith('X'))
    strong_in_year = df[year_mask & strong_mask]
    strong_count = len(strong_in_year)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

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
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_trend.png")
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
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare strength (GOES class) against the 4-10 keV count rate to show how str
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select only the 4-10 keV column and group by is_strong
data = df[['is_strong', '4-10 keV']]

# Filter out any missing values in 4-10 keV
data = data.dropna(subset=['4-10 keV'])

# Group by is_strong and compute count and median of 4-10 keV
grouped = data.groupby('is_strong')['4-10 keV'].agg(['count', 'median'])

# Rename the index to be group names: 'strong' and 'other'
grouped.index = ['strong', 'other']

# Prepare the Series with group names as index
series = grouped[['count', 'median']]

# Ensure the median values are correctly interpreted (in the correct scale)
# The median should be a reasonable value in the 4-10 keV count rate (typically in range of hundreds to thousands)

# Create the plot
plt.figure(figsize=(10, 6))
ax = plt.subplot()
bar_width = 0.35
bar_positions = [0.25, 0.75]

# Bar for count
ax.bar(bar_positions[0], series.loc['strong', 'count'], width=bar_width, label='Strong Flares', color='red', edgecolor='black')
ax.bar(bar_positions[1], series.loc['other', 'count'], width=bar_width, label='Other Flares', color='blue', edgecolor='black')

# Median values as points
ax.scatter(bar_positions[0], series.loc['strong', 'median'], s=100, c='red', marker='s', edgecolors='black', zorder=5, label='Median (Strong)')
ax.scatter(bar_positions[1], series.loc['other', 'median'], s=100, c='blue', marker='s', edgecolors='black', zorder=5, label='Median (Other)')

# Labels and title
ax.set_xlabel('Flare Group')
ax.set_ylabel('4-10 keV Count Rate')
ax.set_title('Distribution of Flare Strength vs 4-10 keV Count Rate')
ax.set_xticks([0.5, 1.0])
ax.set_xticklabels(['Strong Flares', 'Other Flares'])

# Add value labels on top of bars
for i, group in enumerate(['strong', 'other']):
    ax.text(bar_positions[i], series.loc[group, 'count'] + 100, f'{series.loc[group, "count"]}', ha='center', va='bottom', fontsize=10, fontweight='bold')

# Adjust layout and save
plt.tight_layout()
plt.savefig("/outputs/flare_strength_vs_intensity.png")
plt.close()

# Report the computed series
report("flare_strength_distribution", series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the flare position in arcseconds (hpc_x_solo) across different distances of Solar Orbiter fr
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the column for flare position (arcseconds) and distance from Sun
x_pos_col = 'hpc_x_solo'
distance_col = 'solo_position_AU_distance'

# Extract the relevant columns
df_filtered = df[[x_pos_col, distance_col]]

# Ensure data is numeric and handle any issues
df_filtered = df_filtered.dropna()

# Create a scatter plot with logarithmic y-axis (x_pos_col)
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[x_pos_col], df_filtered[distance_col], s=1, alpha=0.6)

# Set logarithmic y-axis to visualize the spread
plt.yscale('log')

# Labels and title
plt.title('Flare Position (arcseconds) vs Solar Orbiter Distance from Sun (AU)')
plt.xlabel('Flare Position (arcseconds) from Disk Center')
plt.ylabel('Solar Orbiter Distance from Sun (AU) - Log Scale')

# Compute rank correlation between the two columns
rank_corr_value = rank_correlation(df_filtered[x_pos_col], df_filtered[distance_col])

# Divide the distance column into four equal groups using qcut
distance_groups = pd.qcut(df_filtered[distance_col], q=4, labels=False, duplicates='drop')

# Compute median of x_pos_col within each group
median_x_by_group = df_filtered[x_pos_col].groupby(distance_groups).median()

# Report the rank correlation and median values
report("rank_correlation_hpc_x_solo_distance", rank_corr_value)
report("median_hpc_x_solo_by_distance_quartile", median_x_by_group)

# Save the plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M or X class) by solar orbiter's distance from the Sun, s
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong flares (GOES class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Group by solo_position_AU_distance and count flares for strong and other flares
# Use 20 bins to distribute the data across the range of distances
strong_distance_counts = strong_flares['solo_position_AU_distance'].value_counts(bins=20, dropna=False).sort_index()
other_distance_counts = other_flares['solo_position_AU_distance'].value_counts(bins=20, dropna=False).sort_index()

# Compute median of solo_position_AU_distance for each group
strong_medians = strong_flares['solo_position_AU_distance'].dropna().median()
other_medians = other_flares['solo_position_AU_distance'].dropna().median()

# Create a Series with group names as index for the median values
median_series = pd.Series({
    "strong_flares": strong_medians,
    "other_flares": other_medians
})

# Create a DataFrame with the counts per bin for both groups
distance_counts_df = pd.DataFrame({
    "strong_flares": strong_distance_counts,
    "other_flares": other_distance_counts
})

# Report the number of flares in each group
total_strong_flares = len(strong_flares)
total_other_flares = len(other_flares)
flare_count_series = pd.Series({
    "strong_flares": total_strong_flares,
    "other_flares": total_other_flares
})

report("flare_count_by_group", flare_count_series)
report("median_solo_position_AU_distance_by_group", median_series)
report("distribution_of_flares_by_solo_position_AU_distance", distance_counts_df)

# Create the plot: one bar or box per group showing the distribution by distance (counts per bin)
# Convert interval indices to float values for bin edges
bins = [float(interval.left) for interval in strong_distance_counts.index]
bins.append(float(strong_distance_counts.index[-1].right))

# Create the plot with proper bin edges
plt.figure(figsize=(12, 6))
plt.title("Distribution of Flares by Solar Orbiter Distance from Sun (AU)")
plt.xlabel("Solar Orbiter Distance from Sun (AU)")
plt.ylabel("Number of Flares")

# Plot strong flares
bars = plt.bar(
    bins[:-1], 
    strong_distance_counts.values, 
    width=0.4, 
    label="Strong Flares (M/X)", 
    color='skyblue', 
    edgecolor='black', 
    linewidth=1.2
)

# Plot other flares on the same axis
bars2 = plt.bar(
    bins[:-1], 
    other_distance_counts.values, 
    width=0.4, 
    label="Other Flares", 
    color='lightcoral', 
    edgecolor='black', 
    linewidth=1.2,
    alpha=0.8
)

plt.legend()
plt.xlim(0.29, 1.02)
max_count = max(max(strong_distance_counts.values), max(other_distance_counts.values)) * 1.1
plt.ylim(0, max_count)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/distribution_of_flares_by_solo_position_AU_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of 4-10 keV emission for strong flares (M/X class) across different distanc
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Filter strong flares (M or X class)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by solo_position_AU_distance for both strong and other flares
grouped_strong = strong_flares.groupby('solo_position_AU_distance')['4-10 keV'].agg(['count', 'median']).reset_index()
grouped_other = other_flares.groupby('solo_position_AU_distance')['4-10 keV'].agg(['count', 'median']).reset_index()

# Create a combined index with unique values from both groups
combined_index = pd.concat([
    grouped_strong['solo_position_AU_distance'],
    grouped_other['solo_position_AU_distance']
], axis=0).drop_duplicates().sort_values()

# Create a DataFrame with the median values for both groups
median_values = pd.DataFrame({
    'distance': combined_index,
    'strong_median': grouped_strong.set_index('solo_position_AU_distance')['median'].reindex(combined_index, method='ffill'),
    'other_median': grouped_other.set_index('solo_position_AU_distance')['median'].reindex(combined_index, method='ffill'),
    'strong_count': grouped_strong.set_index('solo_position_AU_distance')['count'].reindex(combined_index, method='ffill'),
    'other_count': grouped_other.set_index('solo_position_AU_distance')['count'].reindex(combined_index, method='ffill')
})

# Plot: one bar per group for median 4-10 keV emission at different distances
plt.figure(figsize=(10, 6))
bar_width = 0.35
x = median_values['distance'].values

# Create bars for strong and other flares
plt.bar(x - bar_width/2, median_values['strong_median'], width=bar_width, label='Strong Flares (M/X)', alpha=0.8)
plt.bar(x + bar_width/2, median_values['other_median'], width=bar_width, label='Other Flares', alpha=0.8)

plt.title('Median 4-10 keV Emission by Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('Median 4-10 keV Emission')
plt.xticks(x, [f'{d:.3f}' for d in x], rotation=45)
plt.legend()

# Save the plot
plt.savefig("/outputs/flare_intensity_by_distance.png")
plt.close()

# Report the median values and counts as a Series with group names as index
report("median_4_10_kev_by_distance", median_values[['strong_median', 'other_median']].T)
report("count_by_distance", median_values[['strong_count', 'other_count']].T)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
